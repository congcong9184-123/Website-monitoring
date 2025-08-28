from django.urls import path
from . import views

urlpatterns = [
    # 认证
    path('', views.login_view, name='login'),
    path('logout/', views.logout_view, name='logout'),
    
    # 仪表板
    path('dashboard/', views.dashboard, name='dashboard'),
    path('api/dashboard-stats/', views.dashboard_stats, name='dashboard_stats'),
    
    # 网站管理
    path('websites/', views.website_list, name='website_list'),
    path('websites/add/', views.website_add, name='website_add'),
    path('websites/<int:website_id>/edit/', views.website_edit, name='website_edit'),
    path('websites/<int:website_id>/delete/', views.website_delete, name='website_delete'),
    path('websites/<int:website_id>/scan/', views.start_scan, name='start_scan'),
    
    # 任务管理
    path('tasks/', views.scan_task_list, name='task_list'),
    path('tasks/create/', views.create_task, name='create_task'),
    path('tasks/<int:task_id>/', views.task_detail, name='task_detail'),
    path('tasks/<int:task_id>/progress/', views.task_progress, name='task_progress'),
    path('tasks/<int:task_id>/pause/', views.pause_task, name='pause_task'),
    path('tasks/<int:task_id>/resume/', views.resume_task, name='resume_task'),
    path('tasks/<int:task_id>/stop/', views.stop_task, name='stop_task'),
    path('tasks/<int:task_id>/cancel/', views.cancel_task, name='cancel_task'),
    path('tasks/<int:task_id>/delete/', views.delete_task, name='delete_task'),
    path('tasks/<int:task_id>/restart/', views.restart_task, name='restart_task'),
    
    # 敏感词管理
    path('sensitive-words/', views.sensitive_words, name='sensitive_words'),
    path('sensitive-words/<int:word_id>/edit/', views.edit_sensitive_word, name='edit_sensitive_word'),
    path('sensitive-words/<int:word_id>/delete/', views.delete_sensitive_word, name='delete_sensitive_word'),
    
    # 黑链管理
    path('black-links/', views.black_links, name='black_links'),
    path('black-links/<int:link_id>/edit/', views.edit_black_link, name='edit_black_link'),
    path('black-links/<int:link_id>/delete/', views.delete_black_link, name='delete_black_link'),
    path('black-links/batch/', views.batch_add_black_links, name='batch_add_black_links'),
    
    # 报告生成和管理
    path('tasks/<int:task_id>/report/', views.generate_report_view, name='generate_report'),
    path('reports/', views.report_list, name='report_list'),
    path('reports/<int:report_id>/download/', views.download_report, name='download_report'),
    path('reports/<int:report_id>/delete/', views.delete_report, name='delete_report'),
    path('reports/batch/', views.generate_batch_reports, name='report_batch'),
    path('reports/clean-old/', views.clean_old_reports, name='clean_old_reports'),
    path('reports/generate-missing/', views.generate_missing_reports, name='generate_missing_reports'),
]