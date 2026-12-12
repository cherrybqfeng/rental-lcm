# 群晖 DS1621+ 部署指南

## 概述
- NAS: 群晖 DS1621+ DSM 7.2.1
- 数据目录: `/volume1/docker/rental-lcm`
- GitHub: `cherrybqfeng/rental-lcm`
- 分支: `20261212`

---

## 第一步：在 NAS 上准备环境

### 1.1 SSH 登录 NAS
```bash
ssh admin@<你的NAS_IP>
cd /volume1/docker
```

### 1.2 创建目录结构
```bash
mkdir -p rental-lcm/{deploy,mysql,mongo,backups}
cd rental-lcm
```

### 1.3 克隆代码
```bash
git clone https://github.com/cherrybqfeng/rental-lcm.git code
cd code
```

如果网络问题无法 clone，可以：
- 在本机打包代码上传：
```bash
# 在 Mac 上执行
cd /Users/chiyuanwu/Downloads/rental-lcm-main
git archive -o ../rental-lcm-20261212.tar.gz 20261212
# 然后上传到 NAS
```

---

## 第二步：配置环境变量

### 2.1 复制示例配置文件
```bash
cd /volume1/docker/rental-lcm/code/deploy
cp env/prod.env.example env/prod.env
cp env/test.env.example env/test.env
```

### 2.2 编辑 test.env
```bash
nano env/test.env
```

填写以下内容：
```
REGISTRY=ghcr.io/cherrybqfeng
IMAGE_TAG=staging
PUBLIC_HOST=rental-test.你的域名
DJANGO_SECRET_KEY=你的密钥

DATA_DIR=/volume1/docker/rental-lcm/data
BACKUP_DIR=/volume1/docker/rental-lcm/backups

MYSQL_DB=rental_lcm_test
MYSQL_USER=rental
MYSQL_PASSWORD=CHANGE_ME_MYSQL_PASS
MYSQL_ROOT_PASSWORD=CHANGE_ME_ROOT_PASS
MONGO_USER=rental
MONGO_PASSWORD=CHANGE_ME_MONGO_PASS

CLOUDFLARE_TUNNEL_TOKEN=你的隧道Token
BACKUP_AGE_RECIPIENT=你的age公钥
```

---

## 第三步：配置 Cloudflare Tunnel

### 3.1 创建隧道
1. 登录 https://dash.cloudflare.com
2. 进入 Zero Trust → Networks → Tunnels
3. 点击 Create a tunnel
4. 选择 Cloudflared
5. 命名：`rental-lcm-test`
6. 复制 **Token**（很长的字符串）

### 3.2 配置 Public Hostname
- Subdomain: `rental-test`
- Domain: 你的域名
- Service: HTTP
- URL: `web:80`

### 3.3 配置 Access（可选但推荐）
Zero Trust → Access → Applications → Self-hosted
- 保护路径：`/api/v1/admin/*`, `/api/v1/exports/*`, `/api/v1/imports/*`
- Policy: 指定邮箱 + 要求 MFA

---

## 第四步：构建和推送镜像

### 4.1 在 Mac 上构建镜像（需要 Docker Desktop）
```bash
cd /Users/chiyuanwu/Downloads/rental-lcm-main

# 登录 GitHub Container Registry
echo "<PAT>" | docker login ghcr.io -u cherrybqfeng --password-stdin

# 构建后端镜像
cd backend
docker build -t ghcr.io/cherrybqfeng/rental-lcm-backend:staging --build-arg REQS=dev .

# 构建前端镜像
cd ../frontend
docker build -t ghcr.io/cherrybqfeng/rental-lcm-web:staging .

# 推送镜像
docker push ghcr.io/cherrybqfeng/rental-lcm-backend:staging
docker push ghcr.io/cherrybqfeng/rental-lcm-web:staging
```

**PAT 获取方式**：GitHub → Settings → Developer settings → Personal access tokens → Fine-grained tokens → Generate new token
- 权限：`read:packages`, `write:packages`

---

## 第五步：在 NAS 上部署

### 5.1 登录 GitHub Container Registry
```bash
echo "<PAT>" | docker login ghcr.io -u cherrybqfeng --password-stdin
```

### 5.2 执行部署脚本
```bash
cd /volume1/docker/rental-lcm/code/deploy
./scripts/deploy.sh test staging
```

### 5.3 执行数据库迁移
```bash
docker compose --env-file env/test.env -f docker-compose.test.yml run --rm backend python manage.py migrate
```

### 5.4 创建管理员账号
```bash
docker compose --env-file env/test.env -f docker-compose.test.yml run --rm \
  -e ADMIN_USERNAME=admin -e ADMIN_INITIAL_PASSWORD='Admin@123' backend python manage.py seed_rbac --admin
```

### 5.5 查看服务状态
```bash
docker compose --env-file env/test.env -f docker-compose.test.yml ps
```

---

## 第六步：验证访问

1. **健康检查**：
   ```
   https://rental-test.你的域名/api/v1/healthz
   ```
   应返回：`{"status":"ok"}`

2. **Web 界面**：
   ```
   https://rental-test.你的域名
   ```

3. **管理员登录**：
   - 用户名：`admin`
   - 密码：`Admin@123`（首次登录会强制改密）

---

## 第七步：备份配置

### 7.1 生成 age 密钥（在 Mac 上）
```bash
brew install age
age-keygen -o age-key.txt
```

- 公钥：填入 `prod.env` 的 `BACKUP_AGE_RECIPIENT`
- 私钥：离线保管，不要留在 NAS

### 7.2 备份策略
- 每小时自动备份：MySQL + MongoDB
- 保留 100 份历史
- 每周异地备份到另一设备

---

## 常见问题

### Q1: 端口冲突
如果 3306/27017 被占用，修改 `docker-compose.test.yml` 中的端口映射：
```yaml
ports:
  - "127.0.0.1:3307:3306"  # 改为 3307
```

### Q2: 内存不足
DS1621+ 建议至少 8GB 内存。如果内存不足：
```bash
# 限制容器内存
deploy:
  resources:
    limits:
      memory: 1G
```

### Q3: 权限问题
确保 Container Manager 有权限访问数据目录：
```bash
sudo chmod -R 777 /volume1/docker/rental-lcm
```

---

## 下一步：生产环境

test 环境验证无误后，按同样流程部署 prod：

1. 创建新的 Cloudflare 隧道：`rental-lcm-prod`
2. 域名：`rental.你的域名`
3. 打版本 tag：`git tag v1.0.0 && git push origin v1.0.0`
4. 部署：`./scripts/deploy.sh prod v1.0.0`

---

## 联系方式

部署过程中遇到问题，请提供：
- 错误截图
- `docker compose logs` 输出
- NAS 系统日志