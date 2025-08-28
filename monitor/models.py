from django.db import models
from django.contrib.auth.models import User

class Website(models.Model):
    url = models.URLField('网站地址')
    name = models.CharField('网站名称', max_length=200)
    root_domain = models.CharField('根域名', max_length=200)
    cross_domain = models.BooleanField('是否跨域爬取', default=False)
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        verbose_name = '网站'
        verbose_name_plural = '网站管理'
        
    def __str__(self):
        return self.name

class ScanTask(models.Model):
    STATUS_CHOICES = [
        ('pending', '等待中'),
        ('running', '进行中'),
        ('paused', '已暂停'),
        ('stopped', '已停止'),
        ('completed', '已完成'),
        ('error', '错误'),
        ('cancelled', '已取消'),
    ]
    
    website = models.ForeignKey(Website, on_delete=models.CASCADE)
    start_time = models.DateTimeField('开始时间', auto_now_add=True)
    end_time = models.DateTimeField('结束时间', null=True, blank=True)
    status = models.CharField('状态', max_length=50, choices=STATUS_CHOICES, default='pending')
    progress = models.IntegerField('进度', default=0)
    total_pages = models.IntegerField('总页面数', default=0)
    completed_pages = models.IntegerField('已完成页面数', default=0)
    pause_requested = models.BooleanField('请求暂停', default=False)
    stop_requested = models.BooleanField('请求停止', default=False)
    last_activity = models.DateTimeField('最后活动时间', auto_now=True)
    
    # 新增任务配置字段
    task_name = models.CharField('任务名称', max_length=200, blank=True)
    description = models.TextField('任务描述', blank=True)
    crawl_depth = models.IntegerField('爬取深度', default=2)
    max_pages = models.IntegerField('最大页面数', default=100)
    request_delay = models.FloatField('请求间隔', default=1.0)
    follow_external = models.IntegerField('外链处理', default=0)
    detect_black_links = models.BooleanField('检测黑链', default=True)
    detect_sensitive_words = models.BooleanField('检测敏感词', default=True)
    check_images = models.BooleanField('检测图片', default=False)
    check_forms = models.BooleanField('检测表单', default=False)
    
    class Meta:
        verbose_name = '扫描任务'
        verbose_name_plural = '扫描任务管理'
        
    def __str__(self):
        return f'{self.task_name or self.website.name} - {self.start_time}'

class PageScanResult(models.Model):
    task = models.ForeignKey(ScanTask, on_delete=models.CASCADE)
    url = models.URLField('页面地址')
    title = models.CharField('页面标题', max_length=500)
    content = models.TextField('页面内容')
    black_links = models.TextField('黑链检测结果', blank=True, null=True)
    sensitive_words = models.TextField('敏感词检测结果', blank=True, null=True)
    triggered_keywords = models.TextField('触发的关键词', blank=True, null=True)
    risk_level = models.CharField('风险等约', max_length=10, default='none')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        verbose_name = '页面扫描结果'
        verbose_name_plural = '页面扫描结果管理'
        
    def __str__(self):
        return self.url
    
    def get_risk_display(self):
        risk_map = {
            'high': '高风险',
            'medium': '中风险',
            'low': '低风险',
            'none': '无风险'
        }
        return risk_map.get(self.risk_level, '未知')
    
    def get_risk_color(self):
        color_map = {
            'high': 'danger',
            'medium': 'warning',
            'low': 'info',
            'none': 'success'
        }
        return color_map.get(self.risk_level, 'secondary')

class SensitiveWord(models.Model):
    RISK_LEVEL_CHOICES = [
        ('low', '低风险'),
        ('medium', '中风险'),
        ('high', '高风险'),
    ]
    
    word = models.CharField('敏感词', max_length=100)
    risk_level = models.CharField('风险等级', max_length=10, choices=RISK_LEVEL_CHOICES, default='medium')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        verbose_name = '敏感词'
        verbose_name_plural = '敏感词管理'
        
    def __str__(self):
        return f"{self.word} ({self.get_risk_level_display()})"
    
    def get_risk_color(self):
        color_map = {
            'low': 'success',
            'medium': 'warning', 
            'high': 'danger'
        }
        return color_map.get(self.risk_level, 'secondary')

class BlackLink(models.Model):
    RISK_LEVEL_CHOICES = [
        ('low', '低风险'),
        ('medium', '中风险'),
        ('high', '高风险'),
    ]
    
    url = models.CharField('黑链地址', max_length=500)
    description = models.CharField('描述', max_length=200, blank=True, null=True)
    risk_level = models.CharField('风险等级', max_length=10, choices=RISK_LEVEL_CHOICES, default='medium')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        verbose_name = '黑链'
        verbose_name_plural = '黑链管理'
        
    def __str__(self):
        return f"{self.url} ({self.get_risk_level_display()})"
    
    def get_risk_color(self):
        color_map = {
            'low': 'success',
            'medium': 'warning', 
            'high': 'danger'
        }
        return color_map.get(self.risk_level, 'secondary')

class ScanReport(models.Model):
    task = models.ForeignKey(ScanTask, on_delete=models.CASCADE)
    report_file = models.FileField('报告文件', upload_to='reports/')
    created_at = models.DateTimeField('创建时间', auto_now_add=True)
    
    class Meta:
        verbose_name = '扫描报告'
        verbose_name_plural = '扫描报告管理'
        
    def __str__(self):
        return f'报告 - {self.task.id}'

# Create your models here.
