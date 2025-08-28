from django.shortcuts import render, redirect, get_object_or_404
from django.contrib.auth.decorators import login_required
from django.contrib.auth import authenticate, login, logout
from django.contrib import messages
from django.http import JsonResponse, HttpResponse
from django.views.decorators.csrf import csrf_exempt
from django.core.paginator import Paginator
from django.db.models import Q, Sum
from django.utils import timezone
from datetime import datetime, timedelta
from .models import Website, ScanTask, PageScanResult, SensitiveWord, ScanReport, BlackLink
from .forms import WebsiteForm, SensitiveWordForm, BlackLinkForm, BatchBlackLinkForm
from .crawler import WebCrawler
from .utils import generate_report
import json
import threading
import os

def login_view(request):
    if request.method == 'POST':
        username = request.POST.get('username')
        password = request.POST.get('password')
        user = authenticate(request, username=username, password=password)
        if user is not None:
            login(request, user)
            return redirect('dashboard')
        else:
            messages.error(request, '用户名或密码错误')
    return render(request, 'auth/login.html')

def logout_view(request):
    logout(request)
    return redirect('login')

@login_required
def dashboard(request):
    websites = Website.objects.all()[:5]
    recent_tasks = ScanTask.objects.all().order_by('-start_time')[:5]
    total_websites = Website.objects.count()
    total_tasks = ScanTask.objects.count()
    pending_tasks = ScanTask.objects.filter(status='pending').count()
    running_tasks = ScanTask.objects.filter(status='running').count()
    completed_tasks = ScanTask.objects.filter(status='completed').count()
    
    context = {
        'websites': websites,
        'recent_tasks': recent_tasks,
        'total_websites': total_websites,
        'total_tasks': total_tasks,
        'pending_tasks': pending_tasks,
        'running_tasks': running_tasks,
        'completed_tasks': completed_tasks,
    }
    return render(request, 'dashboard.html', context)

@login_required
def website_list(request):
    websites = Website.objects.all().order_by('-created_at')
    paginator = Paginator(websites, 10)
    page = request.GET.get('page')
    websites = paginator.get_page(page)
    return render(request, 'websites/list.html', {'websites': websites})

@login_required
def website_add(request):
    if request.method == 'POST':
        # 检查是否是批量添加
        if 'batch_urls' in request.POST:
            batch_urls = request.POST.get('batch_urls', '').strip()
            if batch_urls:
                urls = [url.strip() for url in batch_urls.split('\n') if url.strip()]
                success_count = 0
                for url in urls:
                    try:
                        from urllib.parse import urlparse
                        parsed = urlparse(url if url.startswith(('http://', 'https://')) else 'http://' + url)
                        domain = parsed.netloc
                        if domain:
                            # 检查是否已存在
                            if not Website.objects.filter(url=url).exists():
                                Website.objects.create(
                                    url=url,
                                    name=domain,
                                    root_domain=domain,
                                    cross_domain=False
                                )
                                success_count += 1
                    except Exception:
                        continue
                messages.success(request, f'成功添加 {success_count} 个网站')
                return redirect('website_list')
        else:
            form = WebsiteForm(request.POST)
            if form.is_valid():
                form.save()
                messages.success(request, '网站添加成功')
                return redirect('website_list')
    else:
        form = WebsiteForm()
    return render(request, 'websites/add.html', {'form': form})

@login_required
def website_edit(request, website_id):
    website = get_object_or_404(Website, id=website_id)
    if request.method == 'POST':
        form = WebsiteForm(request.POST, instance=website)
        if form.is_valid():
            form.save()
            messages.success(request, '网站信息更新成功')
            return redirect('website_list')
    else:
        form = WebsiteForm(instance=website)
    return render(request, 'websites/edit.html', {'form': form, 'website': website})

@login_required
def website_delete(request, website_id):
    website = get_object_or_404(Website, id=website_id)
    if request.method == 'POST':
        website.delete()
        messages.success(request, '网站删除成功')
        return redirect('website_list')
    return render(request, 'websites/delete.html', {'website': website})

@login_required
def scan_task_list(request):
    tasks = ScanTask.objects.all().order_by('-start_time')
    paginator = Paginator(tasks, 10)
    page = request.GET.get('page')
    tasks = paginator.get_page(page)
    return render(request, 'tasks/list.html', {'tasks': tasks})

@login_required
def start_scan(request, website_id):
    website = get_object_or_404(Website, id=website_id)
    task = ScanTask.objects.create(website=website, status='running')
    
    # 启动爬虫任务（在后台线程中运行）
    crawler_thread = threading.Thread(target=run_crawler, args=(task,))
    crawler_thread.daemon = True
    crawler_thread.start()
    
    messages.success(request, f'开始扫描网站：{website.name}')
    return redirect('task_detail', task_id=task.id)

def run_crawler(task):
    """在后台运行爬虫任务"""
    try:
        crawler = WebCrawler(task)
        crawler.start()
    except Exception as e:
        task.status = 'error'
        task.save()

@login_required
def task_detail(request, task_id):
    task = get_object_or_404(ScanTask, id=task_id)
    
    # 获取筛选参数
    filter_type = request.GET.get('filter', 'all')
    per_page = request.GET.get('per_page', '10')
    
    # 验证并设置默认值
    try:
        per_page = int(per_page)
        if per_page not in [10, 20, 50, 100]:
            per_page = 10
    except ValueError:
        per_page = 10
    
    # 获取所有结果
    all_results = PageScanResult.objects.filter(task=task)
    
    # 统计数量
    total_count = all_results.count()
    black_links_count = all_results.exclude(black_links__isnull=True).exclude(black_links='').count()
    sensitive_words_count = all_results.exclude(sensitive_words__isnull=True).exclude(sensitive_words='').count()
    high_risk_count = all_results.filter(risk_level='high').count()
    medium_risk_count = all_results.filter(risk_level='medium').count()
    low_risk_count = all_results.filter(risk_level='low').count()
    no_risk_count = all_results.filter(risk_level='none').count()
    
    # 根据筛选条件过滤
    if filter_type == 'black_links':
        results = all_results.exclude(black_links__isnull=True).exclude(black_links='')
    elif filter_type == 'sensitive_words':
        results = all_results.exclude(sensitive_words__isnull=True).exclude(sensitive_words='')
    elif filter_type == 'high_risk':
        results = all_results.filter(risk_level='high')
    elif filter_type == 'medium_risk':
        results = all_results.filter(risk_level='medium')
    elif filter_type == 'low_risk':
        results = all_results.filter(risk_level='low')
    elif filter_type == 'no_risk':
        results = all_results.filter(risk_level='none')
    else:
        results = all_results
    
    # 排序
    results = results.order_by('-created_at')
    
    # 分页
    paginator = Paginator(results, per_page)
    page = request.GET.get('page')
    results = paginator.get_page(page)
    
    context = {
        'task': task,
        'results': results,
        'filter_type': filter_type,
        'per_page': per_page,
        'total_count': total_count,
        'black_links_count': black_links_count,
        'sensitive_words_count': sensitive_words_count,
        'high_risk_count': high_risk_count,
        'medium_risk_count': medium_risk_count,
        'low_risk_count': low_risk_count,
        'no_risk_count': no_risk_count,
    }
    
    return render(request, 'tasks/detail.html', context)

@login_required
def task_progress(request, task_id):
    """获取任务进度的API接口"""
    task = get_object_or_404(ScanTask, id=task_id)
    return JsonResponse({
        'status': task.status,
        'progress': task.progress,
        'total_pages': task.total_pages,
        'completed_pages': task.completed_pages,
    })

@login_required
def sensitive_words(request):
    if request.method == 'POST':
        form = SensitiveWordForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, '敏感词添加成功')
            return redirect('sensitive_words')
    else:
        form = SensitiveWordForm()
    
    # 获取筛选参数
    risk_filter = request.GET.get('risk', 'all')
    
    # 根据风险等级筛选
    words = SensitiveWord.objects.all()
    if risk_filter != 'all':
        words = words.filter(risk_level=risk_filter)
    
    words = words.order_by('-created_at')
    
    # 统计数量
    total_count = SensitiveWord.objects.count()
    high_count = SensitiveWord.objects.filter(risk_level='high').count()
    medium_count = SensitiveWord.objects.filter(risk_level='medium').count()
    low_count = SensitiveWord.objects.filter(risk_level='low').count()
    
    paginator = Paginator(words, 20)
    page = request.GET.get('page')
    words = paginator.get_page(page)
    
    context = {
        'form': form,
        'words': words,
        'risk_filter': risk_filter,
        'total_count': total_count,
        'high_count': high_count,
        'medium_count': medium_count,
        'low_count': low_count,
    }
    
    return render(request, 'sensitive_words.html', context)

@login_required
def edit_sensitive_word(request, word_id):
    word = get_object_or_404(SensitiveWord, id=word_id)
    if request.method == 'POST':
        form = SensitiveWordForm(request.POST, instance=word)
        if form.is_valid():
            form.save()
            messages.success(request, '敏感词更新成功')
            return redirect('sensitive_words')
    else:
        form = SensitiveWordForm(instance=word)
    
    return render(request, 'sensitive_words_edit.html', {'form': form, 'word': word})

@login_required
def delete_sensitive_word(request, word_id):
    word = get_object_or_404(SensitiveWord, id=word_id)
    if request.method == 'POST':
        word.delete()
        messages.success(request, '敏感词删除成功')
    return redirect('sensitive_words')

# 黑链管理相关视图
@login_required
def black_links(request):
    if request.method == 'POST':
        form = BlackLinkForm(request.POST)
        if form.is_valid():
            form.save()
            messages.success(request, '黑链添加成功')
            return redirect('black_links')
    else:
        form = BlackLinkForm()
    
    # 获取筛选参数
    risk_filter = request.GET.get('risk', 'all')
    
    # 根据风险等级筛选
    links = BlackLink.objects.all()
    if risk_filter != 'all':
        links = links.filter(risk_level=risk_filter)
    
    links = links.order_by('-created_at')
    
    # 统计数量
    total_count = BlackLink.objects.count()
    high_count = BlackLink.objects.filter(risk_level='high').count()
    medium_count = BlackLink.objects.filter(risk_level='medium').count()
    low_count = BlackLink.objects.filter(risk_level='low').count()
    
    paginator = Paginator(links, 20)
    page = request.GET.get('page')
    links = paginator.get_page(page)
    
    context = {
        'form': form,
        'links': links,
        'risk_filter': risk_filter,
        'total_count': total_count,
        'high_count': high_count,
        'medium_count': medium_count,
        'low_count': low_count,
    }
    
    return render(request, 'black_links.html', context)

@login_required
def edit_black_link(request, link_id):
    link = get_object_or_404(BlackLink, id=link_id)
    if request.method == 'POST':
        form = BlackLinkForm(request.POST, instance=link)
        if form.is_valid():
            form.save()
            messages.success(request, '黑链更新成功')
            return redirect('black_links')
    else:
        form = BlackLinkForm(instance=link)
    
    return render(request, 'black_links_edit.html', {'form': form, 'link': link})

@login_required
def delete_black_link(request, link_id):
    link = get_object_or_404(BlackLink, id=link_id)
    if request.method == 'POST':
        link.delete()
        messages.success(request, '黑链删除成功')
    return redirect('black_links')

@login_required
def batch_add_black_links(request):
    if request.method == 'POST':
        form = BatchBlackLinkForm(request.POST)
        if form.is_valid():
            urls = form.cleaned_data['urls']
            risk_level = form.cleaned_data['risk_level']
            
            # 批量创建黑链
            black_links = [
                BlackLink(url=url, risk_level=risk_level)
                for url in urls
            ]
            BlackLink.objects.bulk_create(black_links)
            
            messages.success(request, f'成功批量添加 {len(urls)} 个黑链')
            return redirect('black_links')
    else:
        form = BatchBlackLinkForm()
    
    return render(request, 'black_links_batch.html', {'form': form})

@login_required
def generate_report_view(request, task_id):
    task = get_object_or_404(ScanTask, id=task_id)
    if task.status != 'completed':
        messages.error(request, '只能为已完成的任务生成报告')
        return redirect('task_detail', task_id=task_id)
    
    report_file = generate_report(task)
    report = ScanReport.objects.create(task=task, report_file=report_file)
    
    messages.success(request, '报告生成成功')
    return redirect('download_report', report_id=report.id)

@login_required
def download_report(request, report_id):
    report = get_object_or_404(ScanReport, id=report_id)
    response = HttpResponse(report.report_file.read(), content_type='application/pdf')
    response['Content-Disposition'] = f'attachment; filename="scan_report_{report.task.id}.pdf"'
    return response

@login_required
def pause_task(request, task_id):
    task = get_object_or_404(ScanTask, id=task_id)
    if task.status == 'running':
        task.pause_requested = True
        task.status = 'paused'
        task.save()
        messages.success(request, f'任务已暂停: {task.website.name}')
    else:
        messages.error(request, '只有进行中的任务才能暂停')
    return redirect('task_detail', task_id=task_id)

@login_required
def resume_task(request, task_id):
    task = get_object_or_404(ScanTask, id=task_id)
    if task.status == 'paused':
        task.pause_requested = False
        task.status = 'running'
        task.save()
        
        # 重新启动爬虫任务
        crawler_thread = threading.Thread(target=run_crawler, args=(task,))
        crawler_thread.daemon = True
        crawler_thread.start()
        
        messages.success(request, f'任务已继续: {task.website.name}')
    else:
        messages.error(request, '只有暂停的任务才能继续')
    return redirect('task_detail', task_id=task_id)

@login_required
def stop_task(request, task_id):
    task = get_object_or_404(ScanTask, id=task_id)
    if task.status in ['running', 'paused', 'pending']:
        task.stop_requested = True
        task.status = 'stopped'
        task.end_time = timezone.now()
        task.save()
        messages.success(request, f'任务已停止: {task.website.name}')
    else:
        messages.error(request, '该任务无法停止')
    return redirect('task_list')

@login_required
def cancel_task(request, task_id):
    task = get_object_or_404(ScanTask, id=task_id)
    if task.status in ['pending', 'running', 'paused']:
        task.stop_requested = True
        task.status = 'cancelled'
        task.end_time = timezone.now()
        task.save()
        messages.success(request, f'任务已取消: {task.website.name}')
    else:
        messages.error(request, '该任务无法取消')
    return redirect('task_list')

@login_required
def delete_task(request, task_id):
    task = get_object_or_404(ScanTask, id=task_id)
    if request.method == 'POST':
        website_name = task.website.name
        task.delete()
        messages.success(request, f'任务已删除: {website_name}')
        return redirect('task_list')
    return render(request, 'tasks/delete.html', {'task': task})

@login_required
def dashboard_stats(request):
    """获取仪表盘统计数据的API接口"""
    stats = {
        'total_websites': Website.objects.count(),
        'total_tasks': ScanTask.objects.count(),
        'pending_tasks': ScanTask.objects.filter(status='pending').count(),
        'running_tasks': ScanTask.objects.filter(status='running').count(),
        'completed_tasks': ScanTask.objects.filter(status='completed').count(),
        'paused_tasks': ScanTask.objects.filter(status='paused').count(),
        'error_tasks': ScanTask.objects.filter(status='error').count(),
    }
    return JsonResponse(stats)

@login_required
def create_task(request):
    websites = Website.objects.all().order_by('name')
    
    if request.method == 'POST':
        selected_websites = request.POST.getlist('selected_websites')
        
        if not selected_websites:
            messages.error(request, '请至少选择一个网站进行扫描')
            return render(request, 'tasks/create.html', {'websites': websites})
        
        # 获取配置参数
        crawl_depth = int(request.POST.get('crawl_depth', 2))
        max_pages = int(request.POST.get('max_pages', 100))
        request_delay = float(request.POST.get('request_delay', 1))
        follow_external = int(request.POST.get('follow_external', 0))
        task_name = request.POST.get('task_name', '').strip()
        task_description = request.POST.get('task_description', '').strip()
        
        # 检测配置
        detect_black_links = 'detect_black_links' in request.POST
        detect_sensitive_words = 'detect_sensitive_words' in request.POST
        check_images = 'check_images' in request.POST
        check_forms = 'check_forms' in request.POST
        
        created_tasks = []
        
        # 为每个选中的网站创建任务
        for website_id in selected_websites:
            try:
                website = Website.objects.get(id=website_id)
                
                # 生成任务名称
                if not task_name:
                    from datetime import datetime
                    auto_name = f"{website.name}_扫描_{datetime.now().strftime('%Y%m%d_%H%M%S')}"
                else:
                    auto_name = f"{task_name}_{website.name}" if len(selected_websites) > 1 else task_name
                
                # 创建任务
                task = ScanTask.objects.create(
                    website=website,
                    status='pending',
                    task_name=auto_name,
                    description=task_description,
                    crawl_depth=crawl_depth,
                    max_pages=max_pages,
                    request_delay=request_delay,
                    follow_external=follow_external,
                    detect_black_links=detect_black_links,
                    detect_sensitive_words=detect_sensitive_words,
                    check_images=check_images,
                    check_forms=check_forms
                )
                
                created_tasks.append(task)
                
                # 启动爆虫任务
                crawler_thread = threading.Thread(target=run_crawler, args=(task,))
                crawler_thread.daemon = True
                crawler_thread.start()
                
            except Website.DoesNotExist:
                continue
        
        if created_tasks:
            if len(created_tasks) == 1:
                messages.success(request, f'成功创建扫描任务：{created_tasks[0].task_name}')
                return redirect('task_detail', task_id=created_tasks[0].id)
            else:
                messages.success(request, f'成功创建 {len(created_tasks)} 个扫描任务')
                return redirect('task_list')
        else:
            messages.error(request, '任务创建失败，请检查选择的网站')
    
    return render(request, 'tasks/create.html', {'websites': websites})

@login_required
def restart_task(request, task_id):
    old_task = get_object_or_404(ScanTask, id=task_id)
    if old_task.status in ['completed', 'error', 'stopped', 'cancelled']:
        # 创建新任务
        new_task = ScanTask.objects.create(
            website=old_task.website,
            status='running'
        )
        
        # 启动爬虫任务
        crawler_thread = threading.Thread(target=run_crawler, args=(new_task,))
        crawler_thread.daemon = True
        crawler_thread.start()
        
        messages.success(request, f'已重新开始扫描: {old_task.website.name}')
        return redirect('task_detail', task_id=new_task.id)
    else:
        messages.error(request, '只有已完成或失败的任务才能重新开始')
        return redirect('task_detail', task_id=task_id)

# ================= 报告管理相关视图 =================

@login_required
def report_list(request):
    """报告列表页面"""
    reports = ScanReport.objects.all().order_by('-created_at')
    
    # 分页
    paginator = Paginator(reports, 15)
    page = request.GET.get('page')
    reports = paginator.get_page(page)
    
    # 统计信息
    total_reports = ScanReport.objects.count()
    recent_reports = ScanReport.objects.filter(
        created_at__gte=timezone.now() - timedelta(days=7)
    ).count()
    
    # 计算总文件大小
    total_size = 0
    for report in ScanReport.objects.all():
        if report.report_file and os.path.exists(report.report_file.path):
            total_size += report.report_file.size
    
    # 格式化文件大小
    if total_size > 1024*1024*1024:  # GB
        total_size_formatted = f"{total_size / (1024*1024*1024):.1f} GB"
    elif total_size > 1024*1024:  # MB
        total_size_formatted = f"{total_size / (1024*1024):.1f} MB"
    else:  # KB
        total_size_formatted = f"{total_size / 1024:.1f} KB"
    
    # 待生成报告的任务数
    completed_tasks = ScanTask.objects.filter(status='completed')
    tasks_with_reports = ScanReport.objects.values_list('task_id', flat=True)
    tasks_without_reports = completed_tasks.exclude(id__in=tasks_with_reports).count()
    
    context = {
        'reports': reports,
        'total_reports': total_reports,
        'recent_reports': recent_reports,
        'total_size': total_size_formatted,
        'tasks_without_reports': tasks_without_reports,
    }
    
    return render(request, 'reports/list.html', context)

@login_required
def delete_report(request, report_id):
    """删除报告"""
    report = get_object_or_404(ScanReport, id=report_id)
    
    if request.method == 'POST':
        # 删除文件
        if report.report_file and os.path.exists(report.report_file.path):
            os.remove(report.report_file.path)
        
        # 删除数据库记录
        task_name = report.task.task_name or f"任务-{report.task.id}"
        report.delete()
        
        messages.success(request, f'报告已删除: {task_name}')
        return redirect('report_list')
    
    return render(request, 'reports/delete.html', {'report': report})

@login_required
def clean_old_reports(request):
    """清理旧报告文件"""
    if request.method != 'POST':
        return JsonResponse({'error': '仅支持POST请求'}, status=405)
    
    try:
        # 获取30天前的日期
        cutoff_date = timezone.now() - timedelta(days=30)
        
        # 查找旧报告
        old_reports = ScanReport.objects.filter(created_at__lt=cutoff_date)
        deleted_count = 0
        
        for report in old_reports:
            # 删除文件
            if report.report_file and os.path.exists(report.report_file.path):
                try:
                    os.remove(report.report_file.path)
                    deleted_count += 1
                except:
                    continue
            
            # 删除数据库记录
            report.delete()
        
        return JsonResponse({
            'success': True,
            'deleted_count': deleted_count,
            'message': f'已清理 {deleted_count} 个旧报告文件'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

@login_required
def generate_missing_reports(request):
    """为缺失报告的已完成任务生成报告"""
    if request.method != 'POST':
        return JsonResponse({'error': '仅支持POST请求'}, status=405)
    
    try:
        # 查找已完成但无报告的任务
        completed_tasks = ScanTask.objects.filter(status='completed')
        tasks_with_reports = ScanReport.objects.values_list('task_id', flat=True)
        tasks_without_reports = completed_tasks.exclude(id__in=tasks_with_reports)
        
        generated_count = 0
        
        for task in tasks_without_reports:
            try:
                # 生成报告
                report_file = generate_report(task)
                ScanReport.objects.create(task=task, report_file=report_file)
                generated_count += 1
            except Exception as e:
                continue  # 跳过失败的任务
        
        return JsonResponse({
            'success': True,
            'generated_count': generated_count,
            'message': f'已为 {generated_count} 个任务生成报告'
        })
        
    except Exception as e:
        return JsonResponse({
            'success': False,
            'error': str(e)
        }, status=500)

@login_required
def generate_batch_reports(request):
    """批量生成报告页面"""
    if request.method == 'POST':
        task_ids = request.POST.getlist('task_ids')
        
        if not task_ids:
            messages.error(request, '请选择要生成报告的任务')
            return redirect('report_batch')
        
        generated_count = 0
        error_count = 0
        
        for task_id in task_ids:
            try:
                task = ScanTask.objects.get(id=task_id, status='completed')
                
                # 检查是否已有报告
                if not ScanReport.objects.filter(task=task).exists():
                    report_file = generate_report(task)
                    ScanReport.objects.create(task=task, report_file=report_file)
                    generated_count += 1
                    
            except Exception as e:
                error_count += 1
                continue
        
        if generated_count > 0:
            messages.success(request, f'成功生成 {generated_count} 个报告')
        if error_count > 0:
            messages.warning(request, f'{error_count} 个任务报告生成失败')
        
        return redirect('report_list')
    
    # 获取已完成但无报告的任务
    completed_tasks = ScanTask.objects.filter(status='completed').order_by('-end_time')
    tasks_with_reports = ScanReport.objects.values_list('task_id', flat=True)
    available_tasks = completed_tasks.exclude(id__in=tasks_with_reports)
    
    context = {
        'available_tasks': available_tasks,
    }
    
    return render(request, 'reports/batch_generate.html', context)