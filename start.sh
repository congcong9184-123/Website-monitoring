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
    echo -e "${PURPLE}       网站监测系统 - Unix 一键启动脚本${NC}"
    echo -e "${PURPLE}===============================================${NC}"
    echo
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

# 检查命令是否存在
check_command() {
    if command -v "$1" >/dev/null 2>&1; then
        return 0
    else
        return 1
    fi
}

# 检查Python环境
check_python() {
    print_info "[1/7] 检查Python环境..."
    
    # 尝试不同的Python命令
    for cmd in python3 python python3.11 python3.10 python3.9 python3.8; do
        if check_command "$cmd"; then
            PYTHON_CMD="$cmd"
            PYTHON_VERSION=$($PYTHON_CMD --version 2>&1)
            print_success "Python版本: $PYTHON_VERSION"
            
            # 检查Python版本是否满足要求
            VERSION_CHECK=$($PYTHON_CMD -c "
import sys
version = sys.version_info
if version >= (3, 8):
    print('ok')
else:
    print('too_old')
" 2>/dev/null)
            
            if [ "$VERSION_CHECK" = "ok" ]; then
                return 0
            else
                print_warning "$PYTHON_CMD 版本过低，需要Python 3.8+"
            fi
        fi
    done
    
    print_error "未找到合适的Python版本（需要Python 3.8+）"
    print_info "请安装Python 3.8或更高版本:"
    if [ "$OS" = "macOS" ]; then
        print_info "  brew install python3"
        print_info "  或访问: https://www.python.org/downloads/"
    elif [ "$OS" = "Linux" ]; then
        print_info "  Ubuntu/Debian: sudo apt-get install python3 python3-pip python3-venv"
        print_info "  CentOS/RHEL: sudo yum install python3 python3-pip"
        print_info "  或访问: https://www.python.org/downloads/"
    fi
    exit 1
}

# 检查并创建虚拟环境
setup_venv() {
    print_info "[2/7] 检查虚拟环境..."
    
    if [ ! -d "venv" ]; then
        print_info "创建虚拟环境..."
        $PYTHON_CMD -m venv venv
        if [ $? -ne 0 ]; then
            print_error "虚拟环境创建失败"
            exit 1
        fi
        print_success "虚拟环境创建成功"
    else
        print_success "虚拟环境已存在"
    fi
}

# 激活虚拟环境
activate_venv() {
    print_info "[3/7] 激活虚拟环境..."
    
    if [ -f "venv/bin/activate" ]; then
        source venv/bin/activate
        print_success "虚拟环境已激活"
        # 更新Python命令为虚拟环境中的Python
        PYTHON_CMD="python"
    else
        print_error "虚拟环境激活脚本未找到"
        exit 1
    fi
}

# 安装依赖
install_dependencies() {
    print_info "[4/7] 检查项目依赖..."
    
    if [ ! -f "requirements.txt" ]; then
        print_warning "未找到requirements.txt文件，创建基本依赖文件..."
        cat > requirements.txt << EOF
Django>=4.2.0
requests>=2.31.0
beautifulsoup4>=4.12.0
reportlab>=4.0.0
EOF
    fi
    
    print_info "安装Python依赖包..."
    pip install -r requirements.txt
    if [ $? -ne 0 ]; then
        print_error "依赖安装失败"
        exit 1
    fi
    print_success "依赖安装完成"
}

# 数据库迁移
migrate_database() {
    print_info "[5/7] 执行数据库迁移..."
    
    $PYTHON_CMD manage.py makemigrations
    $PYTHON_CMD manage.py migrate
    if [ $? -ne 0 ]; then
        print_error "数据库迁移失败"
        exit 1
    fi
    print_success "数据库迁移完成"
}

# 创建管理员账户
create_admin() {
    print_info "[6/7] 检查管理员账户..."
    
    $PYTHON_CMD manage.py shell -c "
from django.contrib.auth.models import User
if not User.objects.filter(username='admin').exists():
    User.objects.create_superuser('admin', 'admin@example.com', 'admin')
    print('✅ 管理员账户创建成功 (用户名: admin, 密码: admin)')
else:
    print('✅ 管理员账户已存在')
"
}

# 启动开发服务器
start_server() {
    print_info "[7/7] 启动开发服务器..."
    echo
    echo -e "${PURPLE}===============================================${NC}"
    echo -e "${GREEN}🚀 网站监测系统启动成功！${NC}"
    echo -e "${CYAN}📱 访问地址: http://127.0.0.1:8000${NC}"
    echo -e "${CYAN}👤 管理员账户: admin / admin${NC}"
    echo -e "${YELLOW}💡 按 Ctrl+C 停止服务器${NC}"
    echo -e "${PURPLE}===============================================${NC}"
    echo
    
    $PYTHON_CMD manage.py runserver 8000
}

# 清理函数
cleanup() {
    echo
    print_info "正在停止服务器..."
    print_success "服务器已停止"
    exit 0
}

# 捕获Ctrl+C信号
trap cleanup SIGINT

# 主函数
main() {
    print_header
    detect_os
    
    # 检查是否在项目目录中
    if [ ! -f "manage.py" ]; then
        print_error "请在Django项目根目录中运行此脚本"
        exit 1
    fi
    
    check_python
    setup_venv
    activate_venv
    install_dependencies
    migrate_database
    create_admin
    start_server
}

# 检查脚本权限
if [ ! -x "$0" ]; then
    print_warning "脚本没有执行权限，正在添加执行权限..."
    chmod +x "$0"
fi

# 运行主函数
main "$@"