from django.contrib import admin
from .models import Website, ScanTask, PageScanResult, SensitiveWord, ScanReport, BlackLink

@admin.register(Website)
class WebsiteAdmin(admin.ModelAdmin):
    list_display = ('name', 'url', 'root_domain', 'cross_domain', 'created_at')
    list_filter = ('cross_domain', 'created_at')
    search_fields = ('name', 'url', 'root_domain')
    ordering = ('-created_at',)

@admin.register(ScanTask)
class ScanTaskAdmin(admin.ModelAdmin):
    list_display = ('website', 'start_time', 'end_time', 'status', 'progress', 'total_pages', 'completed_pages')
    list_filter = ('status', 'start_time')
    search_fields = ('website__name', 'website__url')
    ordering = ('-start_time',)

@admin.register(PageScanResult)
class PageScanResultAdmin(admin.ModelAdmin):
    list_display = ('url', 'title', 'task', 'created_at')
    list_filter = ('created_at',)
    search_fields = ('url', 'title', 'content')
    ordering = ('-created_at',)

@admin.register(SensitiveWord)
class SensitiveWordAdmin(admin.ModelAdmin):
    list_display = ('word', 'risk_level', 'created_at')
    list_filter = ('risk_level', 'created_at')
    search_fields = ('word',)
    ordering = ('-created_at',)

@admin.register(BlackLink)
class BlackLinkAdmin(admin.ModelAdmin):
    list_display = ('url', 'description', 'risk_level', 'created_at')
    list_filter = ('risk_level', 'created_at')
    search_fields = ('url', 'description')
    ordering = ('-created_at',)

@admin.register(ScanReport)
class ScanReportAdmin(admin.ModelAdmin):
    list_display = ('task', 'report_file', 'created_at')
    list_filter = ('created_at',)
    ordering = ('-created_at',)