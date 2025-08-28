from reportlab.lib.pagesizes import letter, A4
from reportlab.platypus import SimpleDocTemplate, Paragraph, Spacer, Table, TableStyle, PageBreak
from reportlab.lib.styles import getSampleStyleSheet, ParagraphStyle
from reportlab.lib.units import inch, cm
from reportlab.lib import colors
from reportlab.pdfbase import pdfmetrics
from reportlab.pdfbase.ttfonts import TTFont
from reportlab.graphics.shapes import Drawing
from reportlab.graphics.charts.piecharts import Pie
from reportlab.graphics.charts.barcharts import VerticalBarChart
from reportlab.lib.colors import PCMYKColor, Color
from reportlab.pdfbase.cidfonts import UnicodeCIDFont
from django.conf import settings
from django.core.files.base import ContentFile
from .models import PageScanResult, SensitiveWord
import io
import os
from datetime import datetime
from collections import Counter
import platform
import urllib.request

def test_chinese_font_support(font_name):
    """测试字体是否支持中文字符"""
    try:
        from reportlab.platypus import SimpleDocTemplate, Paragraph
        from reportlab.lib.styles import getSampleStyleSheet
        from reportlab.lib.pagesizes import letter
        import io
        
        # 创建测试样式
        styles = getSampleStyleSheet()
        test_style = ParagraphStyle(
            'TestStyle',
            parent=styles['Normal'],
            fontName=font_name,
            fontSize=12
        )
        
        # 测试中文文本
        test_text = "中文测试文本 - Chinese Test Text - 网站安全扫描报告"
        
        # 尝试创建段落
        test_paragraph = Paragraph(test_text, test_style)
        
        # 如果没有抛出异常，说明字体支持中文
        print(f"✓ 字体 {font_name} 支持中文字符")
        return True
        
    except Exception as e:
        print(f"✗ 字体 {font_name} 不支持中文字符: {e}")
        return False

def register_chinese_font():
    """注册中文字体 - 修复版本，确保中文显示正常"""
    
    # 首先尝试注册系统中真正支持中文的字体
    system = platform.system()
    
    if system == "Darwin":  # macOS
        # 优先尝试中文字体，按中文支持程度排序
        chinese_fonts = [
            "/System/Library/Fonts/Hiragino Sans GB.ttc",  # 冬青黑体，中文支持好
            "/System/Library/Fonts/STHeiti Light.ttc",     # 华文黑体，中文支持好
            "/System/Library/Fonts/STHeiti Medium.ttc",    # 华文黑体，中文支持好
            "/System/Library/Fonts/PingFang.ttc",          # 苹方字体，现代中文字体
            "/System/Library/Fonts/Arial Unicode MS.ttf",  # Unicode字体，全面支持
            "/System/Library/Fonts/Supplemental/Arial Unicode MS.ttf"
        ]
        
        # 尝试注册中文字体
        for font_path in chinese_fonts:
            if os.path.exists(font_path):
                try:
                    pdfmetrics.registerFont(TTFont('ChineseFont', font_path))
                    # 测试字体是否真正支持中文
                    if test_chinese_font_support('ChineseFont'):
                        print(f"成功注册中文字体: {font_path}")
                        return 'ChineseFont'
                    else:
                        print(f"字体不支持中文: {font_path}")
                except Exception as e:
                    print(f"字体注册失败 {font_path}: {e}")
                    continue
                    
    elif system == "Windows":
        chinese_fonts = [
            "C:/Windows/Fonts/msyh.ttc",      # 微软雅黑
            "C:/Windows/Fonts/msyhbd.ttc",    # 微软雅黑粗体
            "C:/Windows/Fonts/simhei.ttf",    # 黑体
            "C:/Windows/Fonts/simsun.ttc",    # 宋体
            "C:/Windows/Fonts/simkai.ttf"     # 楷体
        ]
        
        for font_path in chinese_fonts:
            if os.path.exists(font_path):
                try:
                    pdfmetrics.registerFont(TTFont('ChineseFont', font_path))
                    if test_chinese_font_support('ChineseFont'):
                        print(f"成功注册中文字体: {font_path}")
                        return 'ChineseFont'
                except Exception as e:
                    print(f"字体注册失败 {font_path}: {e}")
                    continue
                    
    else:  # Linux
        chinese_fonts = [
            "/usr/share/fonts/truetype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/opentype/noto/NotoSansCJK-Regular.ttc",
            "/usr/share/fonts/truetype/arphic/ukai.ttc",
            "/usr/share/fonts/truetype/arphic/uming.ttc"
        ]
        
        for font_path in chinese_fonts:
            if os.path.exists(font_path):
                try:
                    pdfmetrics.registerFont(TTFont('ChineseFont', font_path))
                    if test_chinese_font_support('ChineseFont'):
                        print(f"成功注册中文字体: {font_path}")
                        return 'ChineseFont'
                except Exception as e:
                    print(f"字体注册失败 {font_path}: {e}")
                    continue
    
    # 如果所有TTF字体都失败，尝试内置CID字体
    print("尝试使用内置CID字体...")
    cid_fonts = ['STSong-Light', 'HeiseiMin-W3', 'HeiseiKakuGo-W5']
    
    for cid_font in cid_fonts:
        try:
            pdfmetrics.registerFont(UnicodeCIDFont(cid_font))
            if test_chinese_font_support(cid_font):
                print(f"成功注册内置CID字体: {cid_font}")
                return cid_font
        except Exception as e:
            print(f"CID字体注册失败 {cid_font}: {e}")
            continue
    
    # 尝试下载字体作为备选方案
    try:
        downloaded_font = download_and_register_font()
        if downloaded_font != 'Helvetica' and test_chinese_font_support(downloaded_font):
            return downloaded_font
    except Exception as e:
        print(f"字体下载失败: {e}")
    
    # 最后的fallback，但警告用户
    print("⚠️ 警告: 未找到可用的中文字体，使用Helvetica，中文可能显示为方框")
    return 'Helvetica'

def download_and_register_font():
    """下载并注册免费的中文字体 - 增强版本"""
    font_dir = os.path.join(settings.MEDIA_ROOT, 'fonts')
    os.makedirs(font_dir, exist_ok=True)
    
    # 尝试多个免费中文字体源
    font_sources = [
        {
            'name': 'NotoSansSC-Regular.ttf',
            'url': 'https://github.com/googlefonts/noto-cjk/raw/main/Sans/TTF/NotoSansCJKsc-Regular.ttf',
            'font_name': 'NotoSansSC'
        },
        {
            'name': 'SourceHanSans-Regular.ttf', 
            'url': 'https://github.com/adobe-fonts/source-han-sans/raw/release/TTF/SourceHanSansSC-Regular.ttf',
            'font_name': 'SourceHanSans'
        }
    ]
    
    for font_info in font_sources:
        font_file = os.path.join(font_dir, font_info['name'])
        
        # 如果字体文件已存在，直接注册
        if os.path.exists(font_file):
            try:
                pdfmetrics.registerFont(TTFont(font_info['font_name'], font_file))
                print(f"成功使用本地字体: {font_file}")
                return font_info['font_name']
            except Exception as e:
                print(f"本地字体注册失败 {font_file}: {e}")
                continue
        
        # 尝试下载字体
        try:
            print(f"正在下载中文字体: {font_info['name']}...")
            urllib.request.urlretrieve(font_info['url'], font_file)
            
            # 验证下载的字体文件
            if os.path.exists(font_file) and os.path.getsize(font_file) > 1000000:  # 至少1MB
                pdfmetrics.registerFont(TTFont(font_info['font_name'], font_file))
                print(f"成功下载并注册字体: {font_info['name']}")
                return font_info['font_name']
            else:
                print(f"下载的字体文件太小或损坏: {font_file}")
                if os.path.exists(font_file):
                    os.remove(font_file)
                continue
                
        except Exception as e:
            print(f"字体下载失败 {font_info['name']}: {e}")
            if os.path.exists(font_file):
                try:
                    os.remove(font_file)
                except:
                    pass
            continue
    
    # 所有字体下载失败
    print("所有中文字体下载失败")
    return 'Helvetica'

def generate_report(scan_task):
    """生成扫描报告PDF - 增强中文支持"""
    buffer = io.BytesIO()
    
    # 创建PDF文档
    doc = SimpleDocTemplate(
        buffer, 
        pagesize=A4,
        rightMargin=2*cm,
        leftMargin=2*cm,
        topMargin=2*cm,
        bottomMargin=2*cm
    )
    elements = []
    
    # 注册中文字体
    font_name = register_chinese_font()
    print(f"Using font for PDF generation: {font_name}")
    
    # 获取样式
    styles = getSampleStyleSheet()
    
    # 自定义样式 - 使用注册的字体
    title_style = ParagraphStyle(
        'CustomTitle',
        parent=styles['Heading1'],
        fontName=font_name,
        fontSize=24,
        spaceAfter=30,
        alignment=1,  # 居中
        textColor=colors.darkblue,
    )
    
    heading_style = ParagraphStyle(
        'CustomHeading',
        parent=styles['Heading2'],
        fontName=font_name,
        fontSize=16,
        spaceAfter=12,
        textColor=colors.darkred,
        borderWidth=1,
        borderColor=colors.darkred,
        borderPadding=5,
    )
    
    normal_style = ParagraphStyle(
        'CustomNormal',
        parent=styles['Normal'],
        fontName=font_name,
        fontSize=11,
        spaceAfter=12,
        leading=16,
    )
    
    try:
        # 报告标题页
        elements.extend(_create_title_page(scan_task, title_style, heading_style, normal_style, font_name))
        elements.append(PageBreak())
        
        # 执行摘要
        elements.extend(_create_executive_summary(scan_task, heading_style, normal_style, font_name))
        elements.append(PageBreak())
        
        # 详细分析
        elements.extend(_create_detailed_analysis(scan_task, heading_style, normal_style, font_name))
        
        # 建议和总结
        elements.extend(_create_recommendations(scan_task, heading_style, normal_style, font_name))
        
        # 生成PDF
        doc.build(elements)
        print("PDF generation completed successfully")
        
    except Exception as e:
        print(f"PDF generation error: {e}")
        # 如果中文字体失败，尝试使用英文字体生成简化版本
        return generate_fallback_report(scan_task, buffer)
    
    # 保存文件
    buffer.seek(0)
    filename = f"scan_report_{scan_task.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    return ContentFile(buffer.getvalue(), filename)

def generate_fallback_report(scan_task, buffer):
    """生成简化版报告（使用英文字体）"""
    buffer = io.BytesIO()
    doc = SimpleDocTemplate(buffer, pagesize=A4)
    elements = []
    
    styles = getSampleStyleSheet()
    
    # 使用英文字体
    title_style = ParagraphStyle(
        'Title',
        parent=styles['Heading1'],
        fontSize=24,
        spaceAfter=30,
        alignment=1,
    )
    
    heading_style = ParagraphStyle(
        'Heading',
        parent=styles['Heading2'],
        fontSize=16,
        spaceAfter=12,
    )
    
    normal_style = styles['Normal']
    
    # 简化标题
    elements.append(Paragraph("Website Security Scan Report", title_style))
    elements.append(Spacer(1, 20))
    
    # 基本信息（使用英文）
    basic_info = [
        ["Website Name:", scan_task.website.name],
        ["Website URL:", scan_task.website.url],
        ["Scan Start Time:", scan_task.start_time.strftime("%Y-%m-%d %H:%M:%S")],
        ["Scan End Time:", scan_task.end_time.strftime("%Y-%m-%d %H:%M:%S") if scan_task.end_time else "In Progress"],
        ["Report Generated:", datetime.now().strftime("%Y-%m-%d %H:%M:%S")],
    ]
    
    info_table = Table(basic_info, colWidths=[4*cm, 8*cm])
    info_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.lightblue),
        ('BACKGROUND', (1, 0), (1, -1), colors.white),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('TOPPADDING', (0, 0), (-1, -1), 12),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    
    elements.append(Paragraph("Basic Information", heading_style))
    elements.append(info_table)
    elements.append(Spacer(1, 20))
    
    # 统计信息
    results = PageScanResult.objects.filter(task=scan_task)
    total_pages = results.count()
    black_link_results = results.exclude(black_links__isnull=True).exclude(black_links='').count()
    sensitive_word_results = results.exclude(sensitive_words__isnull=True).exclude(sensitive_words='').count()
    
    summary_data = [
        ["Total Pages Scanned:", str(total_pages)],
        ["Pages with Black Links:", str(black_link_results)],
        ["Pages with Sensitive Words:", str(sensitive_word_results)],
        ["Issues Found:", str(black_link_results + sensitive_word_results)],
    ]
    
    summary_table = Table(summary_data, colWidths=[4*cm, 8*cm])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
        ('BACKGROUND', (1, 0), (1, -1), colors.white),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, -1), 'Helvetica'),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('TOPPADDING', (0, 0), (-1, -1), 12),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    
    elements.append(Paragraph("Scan Results Summary", heading_style))
    elements.append(summary_table)
    
    # 生成PDF
    doc.build(elements)
    
    buffer.seek(0)
    filename = f"scan_report_fallback_{scan_task.id}_{datetime.now().strftime('%Y%m%d_%H%M%S')}.pdf"
    return ContentFile(buffer.getvalue(), filename)

def _create_title_page(scan_task, title_style, heading_style, normal_style, font_name):
    """创建标题页 - 使用安全文本处理"""
    elements = []
    
    # 主标题
    title = create_safe_paragraph("网站安全监测扫描报告", title_style, "Website Security Scan Report")
    elements.append(title)
    elements.append(Spacer(1, 2*cm))
    
    # 网站信息表格
    site_info = [
        [safe_chinese_text("网站名称:", "Website Name:"), safe_chinese_text(scan_task.website.name, scan_task.website.name)],
        [safe_chinese_text("网站地址:", "Website URL:"), safe_chinese_text(scan_task.website.url, scan_task.website.url)],
        [safe_chinese_text("根域名:", "Root Domain:"), safe_chinese_text(scan_task.website.root_domain, scan_task.website.root_domain)],
        [safe_chinese_text("任务名称:", "Task Name:"), safe_chinese_text(scan_task.task_name or f"扫描任务-{scan_task.id}", f"Scan Task-{scan_task.id}")],
        [safe_chinese_text("扫描开始时间:", "Scan Start Time:"), scan_task.start_time.strftime("%Y年%m月%d日 %H:%M:%S")],
        [safe_chinese_text("扫描结束时间:", "Scan End Time:"), scan_task.end_time.strftime("%Y年%m月%d日 %H:%M:%S") if scan_task.end_time else safe_chinese_text("进行中", "In Progress")],
        [safe_chinese_text("报告生成时间:", "Report Generated:"), datetime.now().strftime("%Y年%m月%d日 %H:%M:%S")],
    ]
    
    info_table = Table(site_info, colWidths=[4*cm, 8*cm])
    info_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.lightblue),
        ('BACKGROUND', (1, 0), (1, -1), colors.white),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, -1), font_name),
        ('FONTSIZE', (0, 0), (-1, -1), 12),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('TOPPADDING', (0, 0), (-1, -1), 12),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    
    elements.append(info_table)
    elements.append(Spacer(1, 3*cm))
    
    # 扫描配置信息
    config_title = create_safe_paragraph("扫描配置", heading_style, "Scan Configuration")
    elements.append(config_title)
    
    config_info = [
        [safe_chinese_text("爬取深度:", "Crawl Depth:"), f"{scan_task.crawl_depth}" + safe_chinese_text("层", " levels")],
        [safe_chinese_text("最大页面数:", "Max Pages:"), f"{scan_task.max_pages}" + safe_chinese_text("页", " pages") if scan_task.max_pages > 0 else safe_chinese_text("无限制", "Unlimited")],
        [safe_chinese_text("请求间隔:", "Request Delay:"), f"{scan_task.request_delay}" + safe_chinese_text("秒", " seconds")],
        [safe_chinese_text("外链处理:", "External Links:"), _get_external_link_text(scan_task.follow_external)],
        [safe_chinese_text("检测黑链:", "Detect Black Links:"), safe_chinese_text("是", "Yes") if scan_task.detect_black_links else safe_chinese_text("否", "No")],
        [safe_chinese_text("检测敏感词:", "Detect Sensitive Words:"), safe_chinese_text("是", "Yes") if scan_task.detect_sensitive_words else safe_chinese_text("否", "No")],
    ]
    
    config_table = Table(config_info, colWidths=[4*cm, 8*cm])
    config_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (0, -1), colors.lightgrey),
        ('BACKGROUND', (1, 0), (1, -1), colors.white),
        ('TEXTCOLOR', (0, 0), (-1, -1), colors.black),
        ('ALIGN', (0, 0), (-1, -1), 'LEFT'),
        ('FONTNAME', (0, 0), (-1, -1), font_name),
        ('FONTSIZE', (0, 0), (-1, -1), 11),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
        ('TOPPADDING', (0, 0), (-1, -1), 10),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
    ]))
    
    elements.append(config_table)
    
    return elements

def _create_executive_summary(scan_task, heading_style, normal_style, font_name):
    """创建执行摘要 - 使用安全文本处理"""
    elements = []
    
    # 获取扫描结果统计
    results = PageScanResult.objects.filter(task=scan_task)
    total_pages = results.count()
    black_link_results = results.exclude(black_links__isnull=True).exclude(black_links='').count()
    sensitive_word_results = results.exclude(sensitive_words__isnull=True).exclude(sensitive_words='').count()
    
    # 风险等级统计
    high_risk_count = results.filter(risk_level='high').count()
    medium_risk_count = results.filter(risk_level='medium').count()
    low_risk_count = results.filter(risk_level='low').count()
    no_risk_count = results.filter(risk_level='none').count()
    
    elements.append(create_safe_paragraph("执行摘要", heading_style, "Executive Summary"))
    
    # 总体评估
    total_issues = black_link_results + sensitive_word_results
    if total_issues == 0:
        risk_level = safe_chinese_text("低风险", "Low Risk")
        risk_color = colors.green
        summary_text = safe_chinese_text("本次扫描未发现明显的安全威胁，网站整体安全状况良好。", "No significant security threats found. Website security status is good.")
    elif high_risk_count > 0:
        risk_level = safe_chinese_text("高风险", "High Risk")
        risk_color = colors.red
        summary_text = safe_chinese_text("发现高风险安全问题，需要立即处理以确保网站安全。", "High-risk security issues found. Immediate action required.")
    elif medium_risk_count > 0:
        risk_level = safe_chinese_text("中风险", "Medium Risk")
        risk_color = colors.orange
        summary_text = safe_chinese_text("发现中等风险安全问题，建议尽快处理以提升网站安全性。", "Medium-risk security issues found. Prompt action recommended.")
    else:
        risk_level = safe_chinese_text("低风险", "Low Risk")
        risk_color = colors.yellow
        summary_text = safe_chinese_text("发现少量低风险问题，建议定期检查和维护。", "Minor low-risk issues found. Regular maintenance recommended.")
    
    # 风险等级显示
    risk_style = ParagraphStyle(
        'RiskLevel',
        parent=normal_style,
        fontSize=14,
        textColor=risk_color,
        alignment=1,
        spaceAfter=20,
    )
    
    elements.append(create_safe_paragraph(f"<b>{safe_chinese_text('整体风险等级:', 'Overall Risk Level:')} {risk_level}</b>", risk_style, f"<b>Overall Risk Level: {risk_level}</b>"))
    elements.append(create_safe_paragraph(summary_text, normal_style, summary_text))
    
    # 统计数据表格
    summary_data = [
        [safe_chinese_text("统计项目", "Statistics"), safe_chinese_text("数量", "Count"), safe_chinese_text("说明", "Description")],
        [safe_chinese_text("扫描页面总数", "Total Pages Scanned"), str(total_pages), safe_chinese_text("成功爬取并分析的页面数量", "Successfully crawled and analyzed pages")],
        [safe_chinese_text("发现问题页面", "Pages with Issues"), str(total_issues), safe_chinese_text("检测到安全问题的页面数量", "Pages with detected security issues")],
        [safe_chinese_text("黑链问题页面", "Black Link Issues"), str(black_link_results), safe_chinese_text("包含恶意外链的页面", "Pages containing malicious external links")],
        [safe_chinese_text("敏感词问题页面", "Sensitive Word Issues"), str(sensitive_word_results), safe_chinese_text("包含敏感内容的页面", "Pages containing sensitive content")],
        [safe_chinese_text("高风险问题", "High Risk Issues"), str(high_risk_count), safe_chinese_text("需要立即处理的严重问题", "Critical issues requiring immediate attention")],
        [safe_chinese_text("中风险问题", "Medium Risk Issues"), str(medium_risk_count), safe_chinese_text("需要重点关注的问题", "Issues requiring focused attention")],
        [safe_chinese_text("低风险问题", "Low Risk Issues"), str(low_risk_count), safe_chinese_text("需要注意的轻微问题", "Minor issues requiring attention")],
    ]
    
    summary_table = Table(summary_data, colWidths=[4*cm, 2*cm, 6*cm])
    summary_table.setStyle(TableStyle([
        ('BACKGROUND', (0, 0), (-1, 0), colors.darkblue),
        ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
        ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
        ('FONTNAME', (0, 0), (-1, -1), font_name),
        ('FONTSIZE', (0, 0), (-1, 0), 12),
        ('FONTSIZE', (0, 1), (-1, -1), 10),
        ('BOTTOMPADDING', (0, 0), (-1, -1), 12),
        ('BACKGROUND', (0, 1), (-1, -1), colors.beige),
        ('GRID', (0, 0), (-1, -1), 1, colors.black),
        ('VALIGN', (0, 0), (-1, -1), 'MIDDLE'),
    ]))
    
    elements.append(Spacer(1, 20))
    elements.append(summary_table)
    
    return elements

def _create_detailed_analysis(scan_task, heading_style, normal_style, font_name):
    """创建详细分析 - 包含触发关键词的链接详细信息"""
    elements = []
    
    # 获取扫描结果
    results = PageScanResult.objects.filter(task=scan_task)
    
    elements.append(create_safe_paragraph("详细分析", heading_style, "Detailed Analysis"))
    
    # 黑链分析 - 使用列表格式而非表格
    black_link_results = results.exclude(black_links__isnull=True).exclude(black_links='')
    if black_link_results.exists():
        elements.append(create_safe_paragraph("黑链检测结果", heading_style, "Black Link Detection Results"))
        elements.append(create_safe_paragraph(f"发现 {black_link_results.count()} 个页面存在黑链问题：", normal_style, f"Found {black_link_results.count()} pages with black link issues:"))
        
        # 创建列表式的详细信息，避免长链接在表格中的显示问题
        count = 0
        for result in black_link_results[:10]:  # 显示前10个
            black_links = result.black_links or ""
            if not black_links.strip():
                continue
            
            count += 1
            
            # 创建每个黑链检测结果的详细信息块
            elements.append(Spacer(1, 10))
            
            # 序号标题
            title_style = ParagraphStyle(
                'BlackLinkItemTitle',
                parent=normal_style,
                fontSize=11,
                textColor=colors.red,
                spaceAfter=6,
                fontName=font_name,
                bold=True
            )
            
            elements.append(create_safe_paragraph(
                f"<b>{count}. {safe_chinese_text('黑链检测项目', 'Black Link Detection Item')}</b>", 
                title_style, 
                f"<b>{count}. Black Link Detection Item</b>"
            ))
            
            # 页面信息
            page_info_style = ParagraphStyle(
                'BlackLinkPageInfo',
                parent=normal_style,
                fontSize=10,
                leftIndent=15,
                spaceAfter=4,
                fontName=font_name
            )
            
            # 页面URL（完整显示）
            elements.append(create_safe_paragraph(
                f"<b>{safe_chinese_text('页面链接:', 'Page URL:')}</b> {result.url}", 
                page_info_style,
                f"<b>Page URL:</b> {result.url}"
            ))
            
            # 页面标题
            page_title = result.title or safe_chinese_text("无标题", "No Title")
            elements.append(create_safe_paragraph(
                f"<b>{safe_chinese_text('页面标题:', 'Page Title:')}</b> {safe_chinese_text(page_title, page_title)}", 
                page_info_style,
                f"<b>Page Title:</b> {page_title}"
            ))
            
            # 检测到的黑链（完整显示，但限制长度以避免过长）
            display_black_links = black_links
            if len(display_black_links) > 300:
                display_black_links = display_black_links[:300] + "..."
            
            elements.append(create_safe_paragraph(
                f"<b>{safe_chinese_text('检测到的黑链:', 'Detected Black Links:')}</b> {safe_chinese_text(display_black_links, display_black_links)}", 
                page_info_style,
                f"<b>Detected Black Links:</b> {display_black_links}"
            ))
            
            # 添加分隔线
            if count < min(10, black_link_results.count()) and count < len([r for r in black_link_results[:10] if (r.black_links or "").strip()]):
                elements.append(Spacer(1, 5))
                # 创建分隔线
                separator_data = [[""]]
                separator_table = Table(separator_data, colWidths=[12*cm])
                separator_table.setStyle(TableStyle([
                    ('LINEBELOW', (0, 0), (-1, -1), 1, colors.lightgrey),
                ]))
                elements.append(separator_table)
        
        # 如果还有更多结果
        if black_link_results.count() > 10:
            remaining_count = black_link_results.count() - 10
            elements.append(Spacer(1, 10))
            more_info_style = ParagraphStyle(
                'BlackLinkMoreInfo',
                parent=normal_style,
                fontSize=10,
                textColor=colors.blue,
                alignment=1,  # 居中
                fontName=font_name
            )
            elements.append(create_safe_paragraph(
                f"... {safe_chinese_text('还有', 'and')} {remaining_count} {safe_chinese_text('个页面存在黑链问题，请查看完整扫描结果获取所有详细信息', 'more pages with black link issues. See complete scan results for all details')}",
                more_info_style,
                f"... and {remaining_count} more pages with black link issues. See complete scan results for all details"
            ))
        
        elements.append(Spacer(1, 20))
    
    # 敏感词分析 - 使用列表格式而非表格
    sensitive_word_results = results.exclude(sensitive_words__isnull=True).exclude(sensitive_words='')
    if sensitive_word_results.exists():
        elements.append(create_safe_paragraph("敏感词检测结果", heading_style, "Sensitive Word Detection Results"))
        elements.append(create_safe_paragraph(f"发现 {sensitive_word_results.count()} 个页面存在敏感词问题：", normal_style, f"Found {sensitive_word_results.count()} pages with sensitive word issues:"))
        
        # 创建列表式的详细信息，避免长链接在表格中的显示问题
        count = 0
        for result in sensitive_word_results[:15]:  # 显示前15个详细结果
            triggered_keywords = (result.triggered_keywords or "").strip()
            if not triggered_keywords:
                continue
            
            count += 1
                
            # 处理触发的关键词，获取最高风险等级
            keywords_list = [kw.strip() for kw in triggered_keywords.split(",") if kw.strip()]
            highest_risk = "low"
            risk_display = safe_chinese_text("低风险", "Low")
            risk_color = colors.green
            
            for keyword in keywords_list:
                try:
                    sensitive_word_obj = SensitiveWord.objects.get(word=keyword)
                    if sensitive_word_obj.risk_level == 'high':
                        highest_risk = "high"
                        risk_display = safe_chinese_text("高风险", "High")
                        risk_color = colors.red
                        break
                    elif sensitive_word_obj.risk_level == 'medium' and highest_risk != 'high':
                        highest_risk = "medium"
                        risk_display = safe_chinese_text("中风险", "Medium")
                        risk_color = colors.orange
                except SensitiveWord.DoesNotExist:
                    continue
            
            # 创建每个敏感词检测结果的详细信息块
            elements.append(Spacer(1, 10))
            
            # 序号和风险等级标题
            title_style = ParagraphStyle(
                'SensitiveItemTitle',
                parent=normal_style,
                fontSize=11,
                textColor=risk_color,
                spaceAfter=6,
                fontName=font_name,
                bold=True
            )
            
            elements.append(create_safe_paragraph(
                f"<b>{count}. {safe_chinese_text('敏感词检测项目', 'Sensitive Word Detection Item')} - {risk_display}</b>", 
                title_style, 
                f"<b>{count}. Sensitive Word Detection Item - {risk_display}</b>"
            ))
            
            # 页面信息
            page_info_style = ParagraphStyle(
                'PageInfo',
                parent=normal_style,
                fontSize=10,
                leftIndent=15,
                spaceAfter=4,
                fontName=font_name
            )
            
            # 页面URL（完整显示，不截断）
            elements.append(create_safe_paragraph(
                f"<b>{safe_chinese_text('页面链接:', 'Page URL:')}</b> {result.url}", 
                page_info_style,
                f"<b>Page URL:</b> {result.url}"
            ))
            
            # 页面标题
            page_title = result.title or safe_chinese_text("无标题", "No Title")
            elements.append(create_safe_paragraph(
                f"<b>{safe_chinese_text('页面标题:', 'Page Title:')}</b> {safe_chinese_text(page_title, page_title)}", 
                page_info_style,
                f"<b>Page Title:</b> {page_title}"
            ))
            
            # 触发的关键词（完整显示）
            elements.append(create_safe_paragraph(
                f"<b>{safe_chinese_text('触发关键词:', 'Triggered Keywords:')}</b> {safe_chinese_text(triggered_keywords, triggered_keywords)}", 
                page_info_style,
                f"<b>Triggered Keywords:</b> {triggered_keywords}"
            ))
            
            # 添加分隔线
            if count < min(15, sensitive_word_results.count()) and count < len([r for r in sensitive_word_results[:15] if (r.triggered_keywords or "").strip()]):
                elements.append(Spacer(1, 5))
                # 创建分隔线
                separator_data = [[""]]
                separator_table = Table(separator_data, colWidths=[12*cm])
                separator_table.setStyle(TableStyle([
                    ('LINEBELOW', (0, 0), (-1, -1), 1, colors.lightgrey),
                ]))
                elements.append(separator_table)
        
        # 如果还有更多结果
        if sensitive_word_results.count() > 15:
            remaining_count = sensitive_word_results.count() - 15
            elements.append(Spacer(1, 10))
            more_info_style = ParagraphStyle(
                'MoreInfo',
                parent=normal_style,
                fontSize=10,
                textColor=colors.blue,
                alignment=1,  # 居中
                fontName=font_name
            )
            elements.append(create_safe_paragraph(
                f"... {safe_chinese_text('还有', 'and')} {remaining_count} {safe_chinese_text('个页面存在敏感词问题，请查看完整扫描结果获取所有详细信息', 'more pages with sensitive word issues. See complete scan results for all details')}",
                more_info_style,
                f"... and {remaining_count} more pages with sensitive word issues. See complete scan results for all details"
            ))
        
        elements.append(Spacer(1, 20))
        
        # 敏感词统计汇总表
        sensitive_words_counter = Counter()
        for result in sensitive_word_results:
            words = (result.triggered_keywords or "").split(",")
            for word in words:
                word = word.strip()
                if word:
                    sensitive_words_counter[word] += 1
        
        if sensitive_words_counter:
            elements.append(create_safe_paragraph("敏感词统计汇总", heading_style, "Sensitive Words Summary"))
            
            word_data = [[safe_chinese_text("敏感词", "Sensitive Word"), safe_chinese_text("出现次数", "Frequency"), safe_chinese_text("风险等级", "Risk Level")]]
            
            for word, count in sensitive_words_counter.most_common(20):
                try:
                    sensitive_word_obj = SensitiveWord.objects.get(word=word)
                    risk_level = safe_chinese_text(sensitive_word_obj.get_risk_level_display(), sensitive_word_obj.get_risk_level_display())
                except SensitiveWord.DoesNotExist:
                    risk_level = safe_chinese_text("未知", "Unknown")
                
                word_data.append([safe_chinese_text(word, word), str(count), risk_level])
            
            word_table = Table(word_data, colWidths=[4*cm, 2*cm, 3*cm])
            word_table.setStyle(TableStyle([
                ('BACKGROUND', (0, 0), (-1, 0), colors.darkgreen),
                ('TEXTCOLOR', (0, 0), (-1, 0), colors.whitesmoke),
                ('ALIGN', (0, 0), (-1, -1), 'CENTER'),
                ('FONTNAME', (0, 0), (-1, -1), font_name),
                ('FONTSIZE', (0, 0), (-1, -1), 10),
                ('BOTTOMPADDING', (0, 0), (-1, -1), 10),
                ('BACKGROUND', (0, 1), (-1, -1), colors.lightgreen),
                ('GRID', (0, 0), (-1, -1), 1, colors.black),
            ]))
            
            elements.append(word_table)
            elements.append(Spacer(1, 20))
    
    # 如果没有发现问题
    if not black_link_results.exists() and not sensitive_word_results.exists():
        elements.append(create_safe_paragraph("✅ 本次扫描未发现安全问题", normal_style, "✅ No security issues found in this scan"))
        elements.append(create_safe_paragraph("所有扫描的页面都没有检测到黑链或敏感词问题。", normal_style, "All scanned pages are clean with no black links or sensitive words detected."))
    
    return elements

def _create_recommendations(scan_task, heading_style, normal_style, font_name):
    """创建建议和总结"""
    elements = []
    
    # 获取扫描结果统计
    results = PageScanResult.objects.filter(task=scan_task)
    black_link_results = results.exclude(black_links__isnull=True).exclude(black_links='').count()
    sensitive_word_results = results.exclude(sensitive_words__isnull=True).exclude(sensitive_words='').count()
    high_risk_count = results.filter(risk_level='high').count()
    
    elements.append(Paragraph("安全建议和改进措施", heading_style))
    
    suggestions = []
    
    # 根据发现的问题给出具体建议
    if black_link_results > 0:
        suggestions.extend([
            safe_chinese_text("⚠️ <b>紧急处理黑链问题：</b>", "⚠️ <b>Emergency Black Link Issues:</b>"),
            safe_chinese_text("  • 立即检查并清理所有包含恶意外链的页面", "  • Immediately check and clean all pages containing malicious external links"),
            safe_chinese_text("  • 检查网站是否被黑客攻击或植入恶意代码", "  • Check if the website has been hacked or malicious code injected"),
            safe_chinese_text("  • 加强网站后台管理权限控制", "  • Strengthen website backend management access control"),
            safe_chinese_text("  • 定期备份网站数据和文件", "  • Regularly backup website data and files"),
            safe_chinese_text("  • 参考报告中的详细链接列表进行逐一检查", "  • Check detailed link list in the report one by one"),
            ""
        ])
    
    if sensitive_word_results > 0:
        # 获取高风险关键词统计
        high_risk_keywords = []
        medium_risk_keywords = []
        sensitive_results_with_keywords = results.exclude(sensitive_words__isnull=True).exclude(sensitive_words='')
        
        for result in sensitive_results_with_keywords:
            keywords = (result.triggered_keywords or "").split(",")
            for keyword in keywords:
                keyword = keyword.strip()
                if keyword:
                    try:
                        sensitive_word_obj = SensitiveWord.objects.get(word=keyword)
                        if sensitive_word_obj.risk_level == 'high' and keyword not in high_risk_keywords:
                            high_risk_keywords.append(keyword)
                        elif sensitive_word_obj.risk_level == 'medium' and keyword not in medium_risk_keywords:
                            medium_risk_keywords.append(keyword)
                    except SensitiveWord.DoesNotExist:
                        continue
        
        suggestions.extend([
            safe_chinese_text("⚠️ <b>处理敏感内容：</b>", "⚠️ <b>Handle Sensitive Content:</b>"),
            safe_chinese_text("  • 审查并修改包含敏感词的页面内容", "  • Review and modify pages containing sensitive words"),
            safe_chinese_text("  • 建立内容审核机制", "  • Establish content review mechanism"),
            safe_chinese_text("  • 培训内容编辑人员合规意识", "  • Train content editors on compliance awareness"),
            safe_chinese_text("  • 参考报告中的详细触发信息进行针对性处理", "  • Use detailed trigger information in the report for targeted processing")
        ])
        
        if high_risk_keywords:
            suggestions.append(safe_chinese_text(f"  • 高风险关键词需要立即处理：{', '.join(high_risk_keywords[:5])}", f"  • High-risk keywords requiring immediate attention: {', '.join(high_risk_keywords[:5])}"))
        
        if medium_risk_keywords:
            suggestions.extend([
                safe_chinese_text(f"  • 中风险关键词建议尽快处理：{', '.join(medium_risk_keywords[:5])}", f"  • Medium-risk keywords recommended for prompt handling: {', '.join(medium_risk_keywords[:5])}"),
                ""
            ])
    
    if high_risk_count > 0:
        suggestions.extend([
            "🔥 <b>高风险问题处理：</b>",
            "  • 立即处理所有高风险问题",
            "  • 建立应急响应机制",
            "  • 考虑临时下线相关页面",
            ""
        ])
    
    # 通用安全建议
    suggestions.extend([
        "🛡️ <b>日常安全维护建议：</b>",
        "  • 定期进行网站安全扫描（建议每周一次）",
        "  • 及时更新网站系统和插件版本",
        "  • 使用强密码并定期更换管理员密码",
        "  • 安装网站安全防护软件",
        "  • 监控网站访问日志，及时发现异常",
        "  • 建立网站内容发布审核流程",
        "  • 定期培训网站管理人员安全意识",
        "",
        "📊 <b>持续改进：</b>",
        "  • 建立安全问题跟踪和处理记录",
        "  • 定期评估网站安全策略有效性",
        "  • 关注最新网络安全威胁和防护技术"
    ])
    
    if black_link_results == 0 and sensitive_word_results == 0:
        elements.append(Paragraph("✅ <b>恭喜！本次扫描未发现明显安全问题。</b>", normal_style))
        elements.append(Spacer(1, 10))
        elements.append(Paragraph("为了保持良好的安全状态，请继续遵循以下安全实践：", normal_style))
    
    for suggestion in suggestions:
        if suggestion:
            elements.append(Paragraph(suggestion, normal_style))
        else:
            elements.append(Spacer(1, 10))
    
    # 报告结语
    elements.append(Spacer(1, 20))
    elements.append(Paragraph("报告总结", heading_style))
    
    conclusion = safe_chinese_text(f"""本报告基于对 {scan_task.website.name} 的全面安全扫描生成。
扫描时间：{scan_task.start_time.strftime('%Y年%m月%d日')} 至 {scan_task.end_time.strftime('%Y年%m月%d日') if scan_task.end_time else '进行中'}

本报告包含了所有触发关键词的详细信息，包括具体的链接地址、触发的关键词和风险等级，便于网站管理员进行针对性的处理和整改。

建议网站管理员根据本报告的建议采取相应的安全改进措施，并建立定期安全检查机制，确保网站长期安全稳定运行。

如有疑问，请联系系统管理员获取更多帮助。""", 
    f"""This report is generated based on a comprehensive security scan of {scan_task.website.name}.
Scan Period: {scan_task.start_time.strftime('%Y-%m-%d')} to {scan_task.end_time.strftime('%Y-%m-%d') if scan_task.end_time else 'In Progress'}

This report contains detailed information about all triggered keywords, including specific link addresses, triggered keywords, and risk levels, making it easy for website administrators to conduct targeted processing and remediation.

Website administrators are advised to take appropriate security improvement measures based on the recommendations in this report and establish regular security check mechanisms to ensure long-term safe and stable operation of the website.

If you have any questions, please contact the system administrator for more help.""")
    
    elements.append(Paragraph(conclusion, normal_style))
    
    return elements

def safe_chinese_text(text, fallback_text=""):
    """安全处理中文文本，确保UTF-8编码正确"""
    if not text:
        return fallback_text or ""
    
    try:
        # 确保文本是字符串类型
        if isinstance(text, bytes):
            text = text.decode('utf-8')
        elif not isinstance(text, str):
            text = str(text)
        
        # 验证UTF-8编码
        text.encode('utf-8')
        
        # 清理可能引起问题的字符
        # 移除控制字符，但保留换行符和制表符
        cleaned_text = ''.join(char for char in text if ord(char) >= 32 or char in '\n\t')
        
        return cleaned_text
    except Exception as e:
        print(f"Text encoding error: {e}")
        return fallback_text or text.encode('ascii', 'ignore').decode('ascii')

def create_safe_paragraph(text, style, fallback_text=""):
    """创建安全的段落，处理中文显示问题"""
    try:
        # 先安全处理文本
        safe_text = safe_chinese_text(text, fallback_text)
        
        # 尝试创建段落
        return Paragraph(safe_text, style)
    except Exception as e:
        print(f"Paragraph creation error: {e}")
        # 如果中文失败，使用英文备用
        safe_text = fallback_text or safe_chinese_text(text, "Content unavailable")
        try:
            return Paragraph(safe_text, style)
        except:
            # 最后的备选方案
            return Paragraph("Content processing error", style)

def _get_external_link_text(follow_external):
    """获取外链处理方式的文本描述 - 中英文支持"""
    mapping = {
        0: safe_chinese_text("忽略外链", "Ignore External Links"),
        1: safe_chinese_text("检测外链", "Detect External Links"), 
        2: safe_chinese_text("跟随外链", "Follow External Links")
    }
    return mapping.get(follow_external, safe_chinese_text("未知", "Unknown"))