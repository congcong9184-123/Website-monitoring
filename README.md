# 网站监测系统 - 脚本使用说明

本系统提供了跨平台的一键启动和数据库重置脚本，支持Windows、Linux和macOS环境。


## 🔧 功能特性

### 启动脚本功能
1. **环境检查** - 自动检查Python版本和依赖
2. **虚拟环境管理** - 自动创建和激活虚拟环境
3. **依赖安装** - 自动安装requirements.txt中的依赖包
4. **数据库迁移** - 自动执行数据库迁移
5. **管理员创建** - 自动创建默认管理员账户（admin/admin）
6. **服务器启动** - 启动Django开发服务器

### 重置脚本功能
1. **进程停止** - 自动停止运行中的Django服务器
2. **数据库清理** - 删除SQLite数据库文件
3. **迁移清理** - 清理所有Django迁移文件
4. **缓存清理** - 清理Python缓存文件
5. **数据库重建** - 重新创建数据库结构
6. **初始数据** - 创建默认管理员账户和可选示例数据

## ⚡ 快速开始

### 首次使用
```bash
# 1. 克隆或下载项目到本地
# 2. 进入项目目录
cd website

# 3. 运行启动脚本
# Linux/macOS:
./start.sh

# 4. 访问系统
# 浏览器打开: http://127.0.0.1:8000
# 登录账户: admin / admin
```

### 重置环境
如果需要清空所有数据，恢复到最初状态：

```bash

# Linux/macOS:
./reset.sh
```

## 📋 系统要求

### 基础要求
- **Python**: 3.8或更高版本
- **操作系统**: Windows 10+, Linux (Ubuntu 18.04+), macOS 10.15+

### 自动安装的Python包
- Django >= 4.2.0
- requests >= 2.31.0
- beautifulsoup4 >= 4.12.0
- reportlab >= 4.0.0

## 🛠️ 故障排除

### 常见问题

#### Python未找到
```bash
# 错误: 未找到Python
# 解决: 安装Python 3.8+
# Windows: https://www.python.org/downloads/
# macOS: brew install python3
# Linux: sudo apt-get install python3 python3-pip python3-venv
```

#### 权限问题（Linux/macOS）
```bash
# 错误: Permission denied
# 解决: 添加执行权限
chmod +x start.sh reset.sh
```

#### 端口占用
```bash
# 错误: 端口8000被占用
# 解决方案1: 停止占用进程
# Windows: netstat -ano | findstr :8000
# Linux/macOS: lsof -ti:8000

# 解决方案2: 使用其他端口（PowerShell）
.\start.ps1 -Port 9000
```
