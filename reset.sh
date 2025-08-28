#!/bin/bash

# 设置颜色输出
RED='\033[0;31m'
GREEN='\033[0;32m'
YELLOW='\033[1;33m'
BLUE='\033[0;34m'
PURPLE='\033[0;35m'
CYAN='\033[0;36m'
NC='\033[0m' # No Color

# 打印带颜色的信息
print_info() {
    echo -e "${BLUE}[INFO]${NC} $1"
}

print_success() {
    echo -e "${GREEN}[SUCCESS]${NC} $1"
}

print_warning() {
    echo -e "${YELLOW}[WARNING]${NC} $1"
}

print_error() {
    echo -e "${RED}[ERROR]${NC} $1"
}

print_header() {
    echo -e "${PURPLE}===============================================${NC}"
    echo -e "${PURPLE}       网站监测系统 - 数据库重置脚本 (Unix)${NC}"
    echo -e "${PURPLE}===============================================${NC}"
    echo
}

# 确认操作
confirm_reset() {
    echo -e "${RED}⚠️  警告: 此操作将完全清空数据库和所有数据！${NC}"
    echo -e "${CYAN}📋 将要执行的操作:${NC}"
    echo "   - 删除SQLite数据库文件"
    echo "   - 删除所有Django迁移文件"
    echo "   - 重新创建数据库结构"
    echo "   - 创建默认管理员账户"
    echo
    
    read -p "确定要继续吗？(输入 YES 确认): " confirm
    if [ "$confirm" != "YES" ]; then
        print_error "操作已取消"
        exit 0
    fi
}

# 检测操作系统
detect_os() {
    if [[ "$OSTYPE" == "linux-gnu"* ]]; then
        OS="Linux"
    elif [[ "$OSTYPE" == "darwin"* ]]; then
        OS="macOS"
    else
        OS="Unknown"
    fi
    print_info "检测到操作系统: $OS"
}

# 激活虚拟环境
activate_venv() {
    print_info "[1/6] 激活虚拟环境..."
    
    if [ -f "venv/bin/activate" ]; then
        source venv/bin/activate
        print_success "虚拟环境已激活"
        PYTHON_CMD="python"
    else
        print_warning "未找到虚拟环境，使用系统Python"
        # 尝试不同的Python命令
        for cmd in python3 python python3.11 python3.10 python3.9 python3.8; do
            if command -v "$cmd" >/dev/null 2>&1; then
                PYTHON_CMD="$cmd"
                break
            fi
        done
        
        if [ -z "$PYTHON_CMD" ]; then
            print_error "未找到Python解释器"
            exit 1
        fi
    fi
}

# 停止运行中的服务器
stop_servers() {
    print_info "[2/6] 检查运行中的服务器进程..."
    
    # 查找并终止Django开发服务器
    if command -v pgrep >/dev/null 2>&1; then
        pids=$(pgrep -f "manage.py runserver" 2>/dev/null)
        if [ ! -z "$pids" ]; then
            echo "$pids" | xargs kill -TERM 2>/dev/null
            sleep 2
            # 如果还在运行，强制终止
            pids=$(pgrep -f "manage.py runserver" 2>/dev/null)
            if [ ! -z "$pids" ]; then
                echo "$pids" | xargs kill -KILL 2>/dev/null
            fi
            print_success "已停止Django开发服务器"
        fi
    fi
    
    # 查找占用8000端口的进程
    if command -v lsof >/dev/null 2>&1; then
        port_pids=$(lsof -ti:8000 2>/dev/null)
        if [ ! -z "$port_pids" ]; then
            echo "$port_pids" | xargs kill -TERM 2>/dev/null
            sleep 1
            port_pids=$(lsof -ti:8000 2>/dev/null)
            if [ ! -z "$port_pids" ]; then
                echo "$port_pids" | xargs kill -KILL 2>/dev/null
            fi
            print_success "已释放端口8000"
        fi
    fi
    
    print_success "服务器进程检查完成"
}

# 删除数据库文件
remove_database() {
    print_info "[3/6] 删除数据库文件..."
    
    # 删除SQLite数据库文件
    if [ -f "db.sqlite3" ]; then
        rm -f db.sqlite3
        print_success "已删除 db.sqlite3"
    fi
    
    # 删除其他可能的数据库文件
    for db_file in *.db *.sqlite *.sqlite3; do
        if [ -f "$db_file" ]; then
            rm -f "$db_file"
            print_success "已删除 $db_file"
        fi
    done
    
    print_success "数据库文件清理完成"
}

# 清理迁移文件
clean_migrations() {
    print_info "[4/6] 清理迁移文件..."
    
    # 查找所有Django应用目录
    for app_dir in */; do
        if [ -d "${app_dir}migrations" ]; then
            app_name=$(basename "$app_dir")
            print_info "  清理 $app_name 应用的迁移文件..."
            
            # 删除迁移文件，但保留 __init__.py
            find "${app_dir}migrations" -name "*.py" ! -name "__init__.py" -delete 2>/dev/null
            find "${app_dir}migrations" -name "*.pyc" -delete 2>/dev/null
            
            # 删除 __pycache__ 目录
            if [ -d "${app_dir}migrations/__pycache__" ]; then
                rm -rf "${app_dir}migrations/__pycache__"
            fi
        fi
    done
    
    # 清理Python缓存文件
    print_info "📦 清理Python缓存文件..."
    find . -type d -name "__pycache__" -exec rm -rf {} + 2>/dev/null
    find . -name "*.pyc" -delete 2>/dev/null
    find . -name "*.pyo" -delete 2>/dev/null
    
    print_success "迁移文件和缓存清理完成"
}

# 重新创建数据库
recreate_database() {
    print_info "[5/6] 重新创建数据库结构..."
    
    # 创建新的迁移文件
    $PYTHON_CMD manage.py makemigrations
    if [ $? -ne 0 ]; then
        print_error "创建迁移文件失败"
        exit 1
    fi
    
    # 应用迁移
    $PYTHON_CMD manage.py migrate
    if [ $? -ne 0 ]; then
        print_error "数据库迁移失败"
        exit 1
    fi
    
    print_success "数据库结构重建完成"
}

# 创建管理员账户和初始数据
create_initial_data() {
    print_info "[6/6] 创建默认管理员账户..."
    
    # 创建超级用户
    $PYTHON_CMD manage.py shell -c "
from django.contrib.auth.models import User
try:
    admin_user = User.objects.create_superuser('admin', 'admin@example.com', 'admin')
    print('✅ 管理员账户创建成功')
    print('   用户名: admin')
    print('   密码: admin')
    print('   邮箱: admin@example.com')
except Exception as e:
    print(f'❌ 创建管理员账户失败: {e}')
"
    
    # 询问是否创建示例数据
    echo
    read -p "是否要初始化一些示例敏感词数据？(y/N): " init_data
    if [[ $init_data =~ ^[Yy]$ ]]; then
        print_info "📝 正在创建示例数据..."
        $PYTHON_CMD manage.py shell -c "
from monitor.models import SensitiveWord
sample_words = [
    ('赌博', 'high'),
    ('彩票', 'medium'), 
    ('博彩', 'high'),
    ('暴力', 'medium'),
    ('色情', 'high'),
    ('毒品', 'high'),
    ('诈骗', 'high'),
    ('传销', 'medium'),
]
created_count = 0
for word, risk in sample_words:
    try:
        obj, created = SensitiveWord.objects.get_or_create(word=word, defaults={'risk_level': risk})
        if created:
            created_count += 1
    except Exception as e:
        print(f'创建敏感词 {word} 失败: {e}')
        continue
print(f'✅ 创建了 {created_count} 个示例敏感词')
"
        print_success "示例数据创建完成"
    fi
}

# 显示完成信息
show_completion() {
    echo
    echo -e "${PURPLE}===============================================${NC}"
    echo -e "${GREEN}🎉 数据库重置完成！${NC}"
    echo -e "${CYAN}📊 系统已恢复到最纯净状态${NC}"
    echo -e "${CYAN}👤 管理员账户: admin / admin${NC}"
    echo -e "${YELLOW}💡 现在可以运行 ./start.sh 启动系统${NC}"
    echo -e "${PURPLE}===============================================${NC}"
    echo
    
    # 询问是否立即启动
    read -p "是否立即启动系统？(y/N): " start_now
    if [[ $start_now =~ ^[Yy]$ ]]; then
        print_info "🚀 正在启动系统..."
        if [ -f "./start.sh" ]; then
            chmod +x ./start.sh
            ./start.sh
        else
            print_error "未找到启动脚本 start.sh"
        fi
    else
        print_info "💡 请运行 ./start.sh 启动系统"
    fi
}

# 清理函数
cleanup() {
    echo
    print_info "正在清理..."
    exit 0
}

# 捕获Ctrl+C信号
trap cleanup SIGINT

# 主函数
main() {
    print_header
    
    # 检查是否在项目目录中
    if [ ! -f "manage.py" ]; then
        print_error "请在Django项目根目录中运行此脚本"
        exit 1
    fi
    
    detect_os
    confirm_reset
    
    print_success "🚀 开始重置数据库..."
    
    activate_venv
    stop_servers
    remove_database
    clean_migrations
    recreate_database
    create_initial_data
    show_completion
}

# 检查脚本权限
if [ ! -x "$0" ]; then
    print_warning "脚本没有执行权限，正在添加执行权限..."
    chmod +x "$0"
fi

# 运行主函数
main "$@"