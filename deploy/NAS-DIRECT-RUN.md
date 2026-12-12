# 群晖 NAS 直接运行部署指南（无需 Docker）

## 概述
- **部署方式**: 直接在 NAS 上运行 Python + Node.js，不依赖 Docker
- **适用场景**: 局域网使用，快速部署，无需构建镜像
- **数据存储**: `/volume1/docker/rental-lcm/`

---

## 前置条件

群晖 DS1621+ 需要安装以下套件：

| 组件 | 安装方式 |
|------|---------|
| Python 3.12 | Package Center → 搜索 "Python" → 安装 |
| Node.js 22 | 官网下载或使用 nvm |
| MariaDB 10 / MySQL 8 | Package Center → 搜索 "MariaDB" → 安装 |
| MongoDB | 手动安装或使用 Docker 运行 MongoDB |

---

## 第一步：在 Mac 上打包代码

```bash
# 进入项目目录
cd /Users/chiyuanwu/Downloads/rental-lcm-main

# 创建部署包
mkdir -p ~/Desktop/rental-lcm-deploy
tar czf ~/Desktop/rental-lcm-deploy/code.tar.gz \
  --exclude='.git' \
  --exclude='node_modules' \
  --exclude='__pycache__' \
  --exclude='dist' \
  --exclude='.vite' \
  --exclude='*.pyc' \
  --exclude='venv' \
  backend frontend deploy docs README.md .gitignore

# 查看包大小
ls -lh ~/Desktop/rental-lcm-deploy/code.tar.gz
```

---

## 第二步：上传到群晖 NAS

### 方式 A：SCP 上传
```bash
# 创建 NAS 目录
ssh admin@<NAS_IP> "mkdir -p /volume1/docker/rental-lcm"

# 上传代码
scp ~/Desktop/rental-lcm-deploy/code.tar.gz admin@<NAS_IP>:/volume1/docker/rental-lcm/
```

### 方式 B：File Station 上传
1. 打开 DSM → File Station
2. 进入 `/volume1/docker/`（如不存在则创建）
3. 新建文件夹 `rental-lcm`
4. 上传 `code.tar.gz`

---

## 第三步：在 NAS 上解压代码

SSH 登录 NAS：
```bash
ssh admin@<NAS_IP>

cd /volume1/docker/rental-lcm
tar xzf code.tar.gz

# 创建日志目录
mkdir -p logs backups

# 查看目录结构
ls -la
```

---

## 第四步：安装依赖

### 4.1 检查已安装的组件
```bash
# 检查 Python
python3 --version  # 应该 >= 3.10

# 检查 Node
node --version     # 应该 >= 18
npm --version

# 检查 MySQL/MariaDB
mysql --version

# 检查 MongoDB
mongod --version
```

### 4.2 安装缺失的组件

#### A. 安装 Python 3.12（如果版本低于 3.10）
```bash
# 通过 Synology Package Center 安装
# 或手动安装
wget https://www.python.org/ftp/python/3.12.0/Python-3.12.0.tgz
tar xzf Python-3.12.0.tgz
cd Python-3.12.0
./configure --prefix=/usr/local
make && sudo make install
```

#### B. 安装 Node.js 22
```bash
# 使用 nvm 安装
curl -o- https://raw.githubusercontent.com/nvm-sh/nvm/v0.39.0/install.sh | bash
source ~/.bashrc
nvm install 22
nvm use 22
```

#### C. 安装 MongoDB（最简单的方式：Docker 运行）
```bash
# 只需要 MongoDB 容器，其他服务用宿主机运行
docker run -d \
  --name mongo \
  -p 27017:27017 \
  -v /volume1/docker/rental-lcm/mongo:/data/db \
  mongo:7
```

#### D. 安装 MySQL/MariaDB
```bash
# 通过 Package Center 安装 MariaDB 10
# 或使用 Docker
docker run -d \
  --name mysql \
  -p 3306:3306 \
  -e MYSQL_ROOT_PASSWORD=CHANGE_ME_ROOT_PASS \
  -e MYSQL_DATABASE=rental_lcm \
  -e MYSQL_USER=rental \
  -e MYSQL_PASSWORD=CHANGE_ME_MYSQL_PASS \
  -v /volume1/docker/rental-lcm/mysql:/var/lib/mysql \
  mysql:8.4 \
  --character-set-server=utf8mb4 \
  --collation-server=utf8mb4_0900_ai_ci
```

---

## 第五步：配置后端

### 5.1 创建 Python 虚拟环境
```bash
cd /volume1/docker/rental-lcm/backend

# 创建虚拟环境
python3 -m venv venv

# 激活
source venv/bin/activate

# 升级 pip
pip install --upgrade pip
```

### 5.2 安装依赖
```bash
# 安装编译依赖（如果需要）
sudo apt-get update 2>/dev/null || opkg update
sudo apt-get install -y build-essential pkg-config default-libmysqlclient-dev 2>/dev/null || true

# 安装 Python 依赖
pip install -r requirements/prod.txt

# 如果 mysqlclient 安装失败，改用 pymysql
pip install pymysql
```

### 5.3 配置数据库连接
编辑 `backend/config/settings/local.py`：
```python
DATABASES = {
    "default": {
        "ENGINE": "django.db.backends.mysql",
        "NAME": "rental_lcm",
        "USER": "rental",
        "PASSWORD": "CHANGE_ME_MYSQL_PASS",
        "HOST": "127.0.0.1",  # 或 Docker IP
        "PORT": "3306",
        "OPTIONS": {"charset": "utf8mb4"},
    }
}
MONGO_URL = "mongodb://127.0.0.1:27017/rental_lcm_docs"
```

### 5.4 执行数据库迁移
```bash
# 确保在虚拟环境中
source venv/bin/activate

# 设置环境变量
export DJANGO_SETTINGS_MODULE=config.settings.local

# 执行迁移
cd /volume1/docker/rental-lcm/backend
python manage.py migrate --noinput

# 初始化角色权限
python manage.py seed_rbac
```

### 5.5 创建管理员账号
```bash
cd /volume1/docker/rental-lcm/backend
python manage.py shell << 'PYTHON'
from apps.accounts.models import User, Role

# 获取或创建系统管理员角色
role = Role.objects.filter(name='系统管理员').first()
if not role:
    role = Role.objects.create(
        name='系统管理员',
        is_system=True,
        description='系统管理员'
    )

# 创建或重置管理员账号
u = User.objects.filter(username='admin').first()
if not u:
    u = User.objects.create_user(
        username='admin',
        password='CHANGE_ME_ADMIN_PASS',
        name='管理员',
        main_role=role
    )
    u.status = '启用'
    u.save()
    print('✓ 创建管理员: admin / CHANGE_ME_ADMIN_PASS')
else:
    u.set_password('CHANGE_ME_ADMIN_PASS')
    u.save()
    print('✓ 重置密码: admin / CHANGE_ME_ADMIN_PASS')
PYTHON
```

---

## 第六步：配置前端

### 6.1 安装 Node 依赖
```bash
cd /volume1/docker/rental-lcm/frontend

# 安装依赖（需要较长时间）
npm ci

# 如果卡住，可以尝试使用淘宝镜像
npm config set registry https://registry.npmmirror.com
npm ci
```

### 6.2 配置 API 地址
编辑 `frontend/.env` 或 `vite.config.ts`：
```javascript
// vite.config.ts 中修改 proxy
export default defineConfig({
  server: {
    proxy: {
      '/api': 'http://127.0.0.1:8000'
    }
  }
})
```

---

## 第七步：启动服务

### 7.1 创建启动脚本
```bash
cat > /volume1/docker/rental-lcm/start.sh << 'EOF'
#!/bin/bash
set -e

cd /volume1/docker/rental-lcm

echo "=== 启动 Rental LCM ==="

# 启动后端
echo "[1/2] 启动后端..."
cd backend
source venv/bin/activate
export DJANGO_SETTINGS_MODULE=config.settings.local
export PYTHONPATH=/volume1/docker/rental-lcm/backend:$PYTHONPATH

nohup python manage.py runserver 0.0.0.0:8000 > ../logs/backend.log 2>&1 &
echo $! > ../backend.pid
echo "后端 PID: $(cat ../backend.pid)"

# 等待后端启动
sleep 3

# 启动前端
echo ""
echo "[2/2] 启动前端..."
cd ../frontend
nohup npm run dev -- --host 0.0.0.0 --port 80 > ../logs/frontend.log 2>&1 &
echo $! > ../web.pid
echo "前端 PID: $(cat ../web.pid)"

echo ""
echo "=== 启动完成 ==="
echo "访问地址: http://$(hostname -I | awk '{print $1}')/"
echo ""
echo "查看日志:"
echo "  tail -f /volume1/docker/rental-lcm/logs/backend.log"
echo "  tail -f /volume1/docker/rental-lcm/logs/frontend.log"
echo ""
echo "停止服务:"
echo "  kill \$(cat /volume1/docker/rental-lcm/backend.pid)"
echo "  kill \$(cat /volume1/docker/rental-lcm/web.pid)"
EOF

chmod +x /volume1/docker/rental-lcm/start.sh
```

### 7.2 创建停止脚本
```bash
cat > /volume1/docker/rental-lcm/stop.sh << 'EOF'
#!/bin/bash
cd /volume1/docker/rental-lcm

echo "停止服务..."

if [ -f backend.pid ]; then
    kill $(cat backend.pid) 2>/dev/null || true
    rm backend.pid
    echo "后端已停止"
fi

if [ -f web.pid ]; then
    kill $(cat web.pid) 2>/dev/null || true
    rm web.pid
    echo "前端已停止"
fi

echo "完成"
EOF

chmod +x /volume1/docker/rental-lcm/stop.sh
```

### 7.3 执行启动
```bash
cd /volume1/docker/rental-lcm
./start.sh
```

---

## 第八步：验证访问

```
http://<NAS_IP>/          # 前端界面
http://<NAS_IP>:8000/     # 后端 API
http://<NAS_IP>:8000/api/v1/healthz  # 健康检查
```

**默认账号**:
- 用户名: `admin`
- 密码: `CHANGE_ME_ADMIN_PASS`
- **首次登录必须修改密码**

---

## 常用命令速查

```bash
# SSH 登录 NAS
ssh admin@<NAS_IP>

# 进入项目目录
cd /volume1/docker/rental-lcm

# 启动
./start.sh

# 停止
./stop.sh

# 查看日志
tail -f logs/backend.log
tail -f logs/frontend.log

# 进入后端环境
cd backend
source venv/bin/activate
python manage.py shell

# 查看进程
ps aux | grep python
ps aux | grep node

# 重启后端
kill $(cat backend.pid)
cd backend && source venv/bin/activate && nohup python manage.py runserver 0.0.0.0:8000 > ../logs/backend.log 2>&1 &

# 重启前端
kill $(cat web.pid)
cd frontend && nohup npm run dev -- --host 0.0.0.0 --port 80 > ../logs/frontend.log 2>&1 &
```

---

## 故障排查

### Q1: Python 版本太低
```bash
# 检查版本
python3 --version

# 如果低于 3.10，安装新版本
# Synology Package Center → Python 3.12
# 或使用 pyenv
```

### Q2: npm install 卡住
```bash
# 切换镜像源
npm config set registry https://registry.npmmirror.com
npm ci
```

### Q3: MySQL 连接失败
```bash
# 检查 MySQL 是否运行
docker ps | grep mysql

# 检查连接
mysql -u rental -p -h 127.0.0.1 -e "SELECT 1"
```

### Q4: 端口被占用
```bash
# 检查占用
sudo netstat -tlnp | grep 8000
sudo netstat -tlnp | grep 80

# 杀掉进程
kill -9 <PID>
```

---

## 自动启动配置

添加到群晖 Task Scheduler（控制面板 → 任务计划）：

```bash
# 开机启动脚本
cat > /volume1/docker/rental-lcm/autostart.sh << 'EOF'
#!/bin/bash
cd /volume1/docker/rental-lcm
sleep 30  # 等待系统就绪
./start.sh
EOF

chmod +x /volume1/docker/rental-lcm/autostart.sh
```

在 DSM 中：
1. 控制面板 → 任务计划 → 新增 → 触发的任务 → 用户定义的脚本
2. 常规：
   - 任务名称：Rental LCM 启动
   - 用户：root
3. 触发事件：开机
4. 任务设置：
   - 运行命令：`/volume1/docker/rental-lcm/autostart.sh`
