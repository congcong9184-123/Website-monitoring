import requests
from bs4 import BeautifulSoup
from urllib.parse import urljoin, urlparse, parse_qs
import time
import re
from collections import deque
from .models import PageScanResult, SensitiveWord, BlackLink
import logging
from django.utils import timezone

logger = logging.getLogger(__name__)

class WebCrawler:
    def __init__(self, scan_task):
        self.task = scan_task
        self.website = scan_task.website
        self.visited_urls = set()
        self.url_queue = deque([(self.website.url, 0)])  # (url, depth)
        self.session = requests.Session()
        self.session.headers.update({
            'User-Agent': 'Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36'
        })
        # 获取敏感词及其风险等级
        self.sensitive_words = list(SensitiveWord.objects.all())
        # 获取黑链列表
        self.black_links = list(BlackLink.objects.all())
        # 保留一些通用的黑链检测模式作为备用
        self.black_link_patterns = [
            r'gambling|casino|poker|betting',
            r'porn|adult|xxx|sex',
            r'viagra|cialis|pharmacy',
            r'hack|crack|keygen|serial',
            r'download.*free.*software',
        ]
        
        # 任务配置参数
        self.max_depth = scan_task.crawl_depth if scan_task.crawl_depth > 0 else float('inf')
        self.max_pages = scan_task.max_pages if scan_task.max_pages > 0 else 1000
        self.request_delay = scan_task.request_delay
        self.follow_external = scan_task.follow_external
        
    def start(self):
        """开始爬取任务"""
        try:
            self.task.status = 'running'
            self.task.save()
            
            while self.url_queue and len(self.visited_urls) < self.max_pages:
                # 检查是否被要求暂停或停止
                self.task.refresh_from_db()
                if self.task.pause_requested:
                    logger.info(f"任务被暂停: {self.task.id}")
                    break
                if self.task.stop_requested:
                    logger.info(f"任务被停止: {self.task.id}")
                    self.task.status = 'stopped'
                    self.task.end_time = timezone.now()
                    self.task.save()
                    return
                
                current_url, depth = self.url_queue.popleft()
                
                # 检查层级限制
                if depth >= self.max_depth:
                    continue
                
                if current_url in self.visited_urls:
                    continue
                    
                # 检查是否需要跨域
                if self.follow_external == 0:  # 忽略外链
                    if not self._is_same_domain(current_url):
                        continue
                elif self.follow_external == 1:  # 检测但不爬取
                    if not self._is_same_domain(current_url):
                        # 记录外链但不爬取
                        continue
                # follow_external == 2 则完全爬取
                
                self.visited_urls.add(current_url)
                
                # 更新进度
                self.task.completed_pages = len(self.visited_urls)
                self.task.progress = min(100, (self.task.completed_pages / max(self.task.total_pages, 1)) * 100)
                self.task.save()
                
                try:
                    self._crawl_page(current_url, depth)
                    time.sleep(self.request_delay)  # 使用配置的延迟
                except Exception as e:
                    logger.error(f"爬取页面失败 {current_url}: {str(e)}")
                    continue
            
            # 检查最终状态
            self.task.refresh_from_db()
            if not self.task.pause_requested and not self.task.stop_requested:
                self.task.status = 'completed'
                self.task.end_time = timezone.now()
                self.task.progress = 100
                self.task.total_pages = len(self.visited_urls)
                self.task.completed_pages = len(self.visited_urls)
                self.task.save()
            
        except Exception as e:
            logger.error(f"爬取任务失败: {str(e)}")
            self.task.status = 'error'
            self.task.save()
    
    def _crawl_page(self, url, depth):
        """爬取单个页面"""
        try:
            response = self.session.get(url, timeout=10)
            response.raise_for_status()
            
            # 只处理HTML页面
            content_type = response.headers.get('content-type', '')
            if 'text/html' not in content_type:
                return
            
            soup = BeautifulSoup(response.content, 'html.parser')
            
            # 获取页面标题
            title = soup.find('title')
            title_text = title.get_text().strip() if title else ''
            
            # 获取页面文本内容
            content = self._extract_text_content(soup)
            
            # 检测黑链（返回检测结果和触发的黑链）
            black_link_result = self._detect_black_links(soup)
            black_links = black_link_result['links']
            triggered_black_links = black_link_result['triggered_urls']
            black_link_risk = black_link_result['risk_level']
            
            # 检测敏感词（返回触发的关键词和最高风险等级）
            sensitive_result = self._detect_sensitive_words(content)
            triggered_keywords = sensitive_result['keywords']
            sensitive_risk = sensitive_result['risk_level']
            sensitive_words_text = sensitive_result['text']
            
            # 合并触发的关键词（敏感词 + 黑链URL）
            all_triggered_keywords = []
            if triggered_keywords:
                all_triggered_keywords.append(triggered_keywords)
            if triggered_black_links:
                all_triggered_keywords.append(triggered_black_links)
            
            # 确定最终风险等级（取最高风险）
            risk_weights = {'high': 3, 'medium': 2, 'low': 1, 'none': 0}
            final_risk = 'none'
            max_weight = 0
            
            for risk in [sensitive_risk, black_link_risk]:
                if risk_weights.get(risk, 0) > max_weight:
                    max_weight = risk_weights[risk]
                    final_risk = risk
            
            # 保存结果
            PageScanResult.objects.create(
                task=self.task,
                url=url,
                title=title_text,
                content=content[:5000],  # 限制内容长度
                black_links='\n'.join(black_links) if black_links else '',
                sensitive_words=sensitive_words_text,
                triggered_keywords=', '.join(all_triggered_keywords) if all_triggered_keywords else '',
                risk_level=final_risk
            )
            
            # 提取新的URL
            self._extract_urls(soup, url, depth)
            
        except requests.RequestException as e:
            logger.error(f"请求失败 {url}: {str(e)}")
        except Exception as e:
            logger.error(f"处理页面失败 {url}: {str(e)}")
    
    def _extract_text_content(self, soup):
        """提取页面文本内容"""
        # 移除脚本和样式标签
        for script in soup(["script", "style"]):
            script.decompose()
        
        # 获取文本内容
        text = soup.get_text()
        
        # 清理文本
        lines = (line.strip() for line in text.splitlines())
        chunks = (phrase.strip() for line in lines for phrase in line.split("  "))
        text = '\n'.join(chunk for chunk in chunks if chunk)
        
        return text
    
    def _detect_black_links(self, soup):
        """检测黑链并返回详细信息"""
        detected_links = []
        triggered_urls = []
        highest_risk = 'none'
        
        # 风险等级权重
        risk_weights = {'high': 3, 'medium': 2, 'low': 1, 'none': 0}
        max_weight = 0
        
        # 检查所有链接
        for link in soup.find_all('a', href=True):
            href = link.get('href', '').strip()
            text = link.get_text().strip()
            full_url = href
            
            if not href:
                continue
                
            # 构建完整URL（如果是相对路径）
            if href.startswith(('http://', 'https://')):
                full_url = href
            elif href.startswith('//'):
                full_url = 'https:' + href
            elif href.startswith('/'):
                # 相对路径，暂时跳过检测
                continue
            else:
                # 其他相对路径，暂时跳过检测
                continue
            
            # 检查是否匹配数据库中的黑链
            for black_link in self.black_links:
                # 支持域名和完整URL匹配
                black_url = black_link.url.lower().strip()
                current_url_lower = full_url.lower()
                
                # 如果黑链是域名格式，检查域名匹配
                if not black_url.startswith(('http://', 'https://')):
                    # 黑链是域名格式，提取当前URL的域名部分进行匹配
                    from urllib.parse import urlparse
                    try:
                        parsed_current = urlparse(current_url_lower if current_url_lower.startswith(('http://', 'https://')) else 'https://' + current_url_lower)
                        current_domain = parsed_current.netloc.lower()
                        
                        # 检查域名匹配（精确匹配或子域名匹配）
                        if black_url == current_domain or black_url in current_domain or current_domain.endswith('.' + black_url):
                            description = black_link.description or "域名黑链匹配"
                            detected_links.append(f"黑链匹配: {full_url} - {description} (风险等级: {black_link.get_risk_level_display()})")
                            triggered_urls.append(black_link.url)
                            
                            # 更新最高风险等级
                            if risk_weights.get(black_link.risk_level, 0) > max_weight:
                                max_weight = risk_weights[black_link.risk_level]
                                highest_risk = black_link.risk_level
                            break
                    except Exception:
                        continue
                else:
                    # 黑链是完整URL格式，使用原有的URL匹配逻辑
                    if black_url in current_url_lower or self._url_similarity_check(black_url, current_url_lower):
                        description = black_link.description or "数据库黑链"
                        detected_links.append(f"黑链匹配: {full_url} - {description} (风险等级: {black_link.get_risk_level_display()})")
                        triggered_urls.append(black_link.url)
                        
                        # 更新最高风险等级
                        if risk_weights.get(black_link.risk_level, 0) > max_weight:
                            max_weight = risk_weights[black_link.risk_level]
                            highest_risk = black_link.risk_level
                        break
            
            # 检查隐藏链接
            style = link.get('style', '')
            css_class = link.get('class', [])
            if isinstance(css_class, list):
                css_class = ' '.join(css_class)
            
            # 检查隐藏样式
            is_hidden = False
            hidden_indicators = ['display:none', 'visibility:hidden', 'opacity:0', 'opacity: 0']
            for indicator in hidden_indicators:
                if indicator in style.lower():
                    is_hidden = True
                    break
            
            # 检查可疑的CSS类名
            suspicious_classes = ['hidden', 'hide', 'invisible', 'seo-link']
            for sus_class in suspicious_classes:
                if sus_class in css_class.lower():
                    is_hidden = True
                    break
                    
            if is_hidden:
                detected_links.append(f"隐藏链接: {full_url} - {text}")
                # 隐藏链接默认为中风险
                if risk_weights.get('medium', 0) > max_weight:
                    max_weight = risk_weights['medium']
                    highest_risk = 'medium'
            
            # 检查通用可疑模式（作为补充检测）
            for pattern in self.black_link_patterns:
                if re.search(pattern, full_url + ' ' + text, re.IGNORECASE):
                    detected_links.append(f"可疑链接: {full_url} - {text}")
                    # 模式匹配的链接默认为低风险
                    if risk_weights.get('low', 0) > max_weight:
                        max_weight = risk_weights['low']
                        highest_risk = 'low'
                    break
        
        # 检查隐藏容器中的链接
        for container in soup.find_all(['div', 'span', 'p'], style=True):
            style = container.get('style', '')
            if any(hidden in style.lower() for hidden in ['display:none', 'visibility:hidden']):
                for link in container.find_all('a', href=True):
                    href = link.get('href', '')
                    text = link.get_text().strip()
                    if href:
                        detected_links.append(f"隐藏容器中的链接: {href} - {text}")
                        # 隐藏容器中的链接默认为中风险
                        if risk_weights.get('medium', 0) > max_weight:
                            max_weight = risk_weights['medium']
                            highest_risk = 'medium'
        
        return {
            'links': detected_links,
            'triggered_urls': ', '.join(triggered_urls) if triggered_urls else '',
            'risk_level': highest_risk
        }
    
    def _url_similarity_check(self, black_url, check_url):
        """URL相似性检查，支持域名和路径的模糊匹配"""
        try:
            from urllib.parse import urlparse
            
            # 解析URL
            parsed_black = urlparse(black_url if black_url.startswith(('http://', 'https://')) else 'https://' + black_url)
            parsed_check = urlparse(check_url if check_url.startswith(('http://', 'https://')) else 'https://' + check_url)
            
            # 域名匹配
            if parsed_black.netloc and parsed_check.netloc:
                # 精确匹配
                if parsed_black.netloc == parsed_check.netloc:
                    return True
                # 子域名匹配
                if parsed_black.netloc in parsed_check.netloc or parsed_check.netloc in parsed_black.netloc:
                    return True
            
            # 路径匹配
            if parsed_black.path and parsed_check.path:
                if parsed_black.path in parsed_check.path:
                    return True
                    
            return False
        except Exception:
            # 如果解析失败，使用简单字符串包含检查
            return black_url in check_url
    
    def _detect_sensitive_words(self, content):
        """检测敏感词并返回触发关键词和风险等级"""
        found_words = []
        triggered_keywords = []
        highest_risk = 'none'
        content_lower = content.lower()
        
        # 风险等级权重
        risk_weights = {'high': 3, 'medium': 2, 'low': 1, 'none': 0}
        max_weight = 0
        
        for word_obj in self.sensitive_words:
            word = word_obj.word
            risk_level = word_obj.risk_level
            
            if word.lower() in content_lower:
                # 统计出现次数
                count = content_lower.count(word.lower())
                found_words.append(f"{word} (出现{count}次)")
                triggered_keywords.append(word)
                
                # 更新最高风险等级
                if risk_weights.get(risk_level, 0) > max_weight:
                    max_weight = risk_weights[risk_level]
                    highest_risk = risk_level
        
        return {
            'keywords': ', '.join(triggered_keywords),
            'text': '\n'.join(found_words) if found_words else '',
            'risk_level': highest_risk
        }
    
    def _extract_urls(self, soup, base_url, current_depth):
        """提取页面中的URL"""
        # 检查是否已达到最大深度
        if current_depth >= self.max_depth - 1:
            return
            
        for link in soup.find_all('a', href=True):
            href = link.get('href')
            if not href:
                continue
            
            # 构建完整URL
            full_url = urljoin(base_url, href)
            
            # 过滤掉不需要的URL
            if self._should_skip_url(full_url):
                continue
            
            # 检查跨域设置
            if self.follow_external == 0 and not self._is_same_domain(full_url):
                continue
            
            # 添加到队列（带上下一层的深度）
            url_depth_tuple = (full_url, current_depth + 1)
            if full_url not in self.visited_urls and url_depth_tuple not in self.url_queue:
                self.url_queue.append(url_depth_tuple)
                
                # 更新总页面数估计
                if len(self.url_queue) + len(self.visited_urls) > self.task.total_pages:
                    self.task.total_pages = len(self.url_queue) + len(self.visited_urls)
                    self.task.save()
    
    def _should_skip_url(self, url):
        """判断是否应该跳过某个URL"""
        parsed = urlparse(url)
        
        # 跳过非HTTP(S)协议
        if parsed.scheme not in ['http', 'https']:
            return True
        
        # 跳过文件下载链接
        path = parsed.path.lower()
        skip_extensions = ['.pdf', '.doc', '.docx', '.xls', '.xlsx', '.zip', '.rar', '.exe', '.dmg']
        if any(path.endswith(ext) for ext in skip_extensions):
            return True
        
        # 跳过图片链接
        image_extensions = ['.jpg', '.jpeg', '.png', '.gif', '.bmp', '.svg', '.webp']
        if any(path.endswith(ext) for ext in image_extensions):
            return True
        
        # 跳过媒体文件
        media_extensions = ['.mp3', '.mp4', '.avi', '.mov', '.wmv', '.flv']
        if any(path.endswith(ext) for ext in media_extensions):
            return True
        
        return False
    
    def _is_same_domain(self, url):
        """检查URL是否属于同一域名"""
        parsed = urlparse(url)
        return parsed.netloc == urlparse(self.website.url).netloc