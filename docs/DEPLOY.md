# 部署手册（dev / test / prod）

架构：**Cloudflare（公网网关）⇄ 出站隧道 ⇄ NAS 内网**。数据库、文件、备份只在 NAS；NAS 不开任何入站端口。

```
浏览器 / 小程序 ─HTTPS─▶ Cloudflare（WAF · 限流 · Access/MFA）
                              ▲ cloudflared 由 NAS 主动外连（无端口映射、无需公网 IP）
NAS（Docker）：cloudflared ─▶ web(nginx) ─▶ backend(Django) ─▶ MySQL / MongoDB（不对外）
```

| 环境 | 位置 | 镜像标签 | 数据 | 域名 |
|---|---|---|---|---|
| dev | 开发者本机 | 本地构建 | 假数据 | 127.0.0.1 |
| test | NAS（独立目录/库/隧道） | `staging`（跟随 main） | 脱敏/演示数据 | rental-test.你的域名 |
| prod | NAS | `vX.Y.Z`（不可变） | 真实数据 | rental.你的域名 |

---

## 0. 前置条件
- NAS 能运行 Docker / Docker Compose v2（群晖 Container Manager、QNAP Container Station、TrueNAS 均可），建议独立数据盘。
- 一个托管在 Cloudflare 的域名；Cloudflare 账号（Zero Trust 免费档即可）。
- GitHub 账号。**注意**：你在大陆机房/运营商环境时，Cloudflare 的访问速度与小程序的 ICP 备案要求需自行评估（小程序服务器域名必须已备案）。

## 1. GitHub 私有仓库（已创建：https://github.com/wuchini0601/rental-lcm ）
以下为从零复现的步骤；本仓库已按此推送，CI（`ci`）与镜像构建（`images`）随 push 自动运行。
```powershell
gh auth login                      # 浏览器授权，凭据由你输入，不要告诉任何人/工具
cd rental-lcm
gh repo create rental-lcm --private --source . --remote origin --push
```
然后在仓库 **Settings → Environments** 新建 `staging` 与 `production`，`production` 勾选 *Required reviewers*（发版需你本人批准）。
**Settings → Branches**：保护 `main`，要求 PR + CI 通过。

镜像发布到 GHCR（私有）。NAS 拉镜像需要一个只读令牌：GitHub → Settings → Developer settings → Fine-grained/classic PAT，仅 `read:packages`；在 NAS 上：
```bash
echo "<PAT>" | docker login ghcr.io -u <你的GitHub用户名> --password-stdin
```

## 2. Cloudflare 隧道与访问控制
为 test 与 prod **各建一条隧道**（Zero Trust → Networks → Tunnels → Create → Cloudflared）：
1. 复制隧道 **Token** 填入对应 `env/*.env` 的 `CLOUDFLARE_TUNNEL_TOKEN`。
2. Public hostname：`rental.你的域名` → Service `HTTP` → `web:80`（test 同理）。
3. **Access 应用（必做）**：Zero Trust → Access → Applications → Self-hosted，保护以下路径，Policy 选“指定邮箱 + 要求 MFA”：
   - `rental.你的域名/api/v1/admin/*`
   - `rental.你的域名/api/v1/exports/*`、`/api/v1/imports/*`
   - 整站 Web 管理端也建议整体放在 Access 之后（仅小程序所需的 `/api/v1/mp/*`、`/api/v1/auth/login`、`/api/v1/reminders*` 设为 Bypass 或单独应用）。
   源站 nginx 对 admin/exports/imports 还会再校验 Access 注入的身份头（纵深防御）。
4. **WAF → Rate limiting**：`/api/v1/auth/login` 每 IP 10 次/分钟；全站每 IP 300 次/分钟。
5. **SSL/TLS** 设为 *Full (strict)*；开启 *Always Use HTTPS*、*Bot Fight Mode*。
6. 不要在路由器做端口映射；NAS 防火墙仅允许出站。

### 2.0 企业微信单点登录与应用消息推送（可选，配置后启用）
1. 企微管理后台建自建网页应用，记录 CorpID / AgentID / Secret；在「网页授权及 JS-SDK」配置可信域名并完成域名归属校验（域名需可公网访问，主体与企微认证主体一致）。
2. 把 `WECOM_CORP_ID / WECOM_AGENT_ID / WECOM_SECRET / WECOM_REDIRECT_URI` 写入 `env/*.env`（示例见模板）；回调地址必须是 `https://<你的域名>/api/v1/auth/wecom/callback`，其域名/端口需与企微后台配置一致。
3. 绑定账号：管理员执行 `python manage.py wecom_bind <企微userid> <本地username>`；确认稳定后也可设 `WECOM_AUTO_BIND=1`，由 `WECOM_DEFAULT_ROLE` 指定的角色自动建号（此时新用户无口令，仅可从企微入口登录）。
4. 若整站受 Cloudflare Access 保护，必须为 `/api/v1/auth/wecom/*` 与站点根路径（前端 `/#/wecom/callback` 回调页）设 **Bypass**，否则企微内置浏览器会先被 Cloudflare 登录页拦截；`/admin/*`、`/exports/*`、`/imports/*` 仍保持 Access + MFA。
5. 在企微后台把 NAS 调 API 的出网 IP 加入「企业可信 IP」；成员需在应用可见范围内。企微登录后仍走本地 RBAC，登出、停用、改密逻辑与账号口令登录一致，审计来源记为 `wecom`。
6. 提醒推送：设 `WECOM_PUSH_ENABLED=1`，`WECOM_APP_URL` 填站点根地址（留空则从回调地址推导）。每日 08:00 的 `scheduler` 在生成站内提醒后，按规则的「角色」找**已绑定企微且启用**的成员发 textcard；只有规则 `channels` 含「企微」才推送，可在规则编辑页移除该值单独关闭。未绑定、停用或尚未改密的成员不会收到消息。
7. 消息卡片链接是 `authorize?next=/reminders`：点击后静默授权并直达提醒页，`next` 随签名 state 传递，不接受外部拼接的跳转目标。
8. 每次投递写入 `WecomPush` 台账（同提醒同成员只发一次）；失败最多自动尝试 3 次，可运行 `python manage.py wecom_push_retry --limit 50` 手动重投。access_token 由服务端缓存，企微报告失效时自动刷新重试。推送故障不会中断站内提醒与变更生效。
9. prod 的 `backend` 与 `scheduler` 都必须注入同一组 `WECOM_*` 环境变量（模板已更新），否则调度容器不会推送。
10. 通讯录对账：`WECOM_DIRECTORY_SYNC=1` 后 prod 的 `wecom-sync` 容器每 6 小时拉一次部门与成员。普通自建应用只能读**应用可见范围内**的部门/成员，所以可见范围要覆盖需要管理的成员；`user/simplelist` 不支持一次拉子部门，服务会逐部门拉取并按 userid 去重。
11. 同步动作：按工号/账号唯一匹配建立绑定（`bound_by=directory`），**不自动建号**；调岗更新本地 `dept` 并留审计；首次同步只建快照不停用，之后从快照消失的成员视为离职 → 本地 `status=停用`、吊销全部会话令牌并留审计。
12. 安全阈值：部门/成员列表为空，或离职比例超过 `WECOM_DIRECTORY_MAX_DEPART_RATIO`（默认 0.5）时，只写 `WecomDirectorySync` 台账、不执行停用，避免管理员调整可见范围时误伤；设 `WECOM_DIRECTORY_DISABLE_DEPARTED=0` 可完全关闭自动停用。可先跑 `python manage.py wecom_sync_directory --dry-run` 预览，`--loop --hours 6` 为容器常驻模式。

### 2.1 test 环境对公网开放（不加 Access）
仅当 test 库**只含演示 / 脱敏数据**时使用，仍然走 Cloudflare Tunnel，不做端口映射：
1. `env/test.env` 设 `REQUIRE_ACCESS=0`，重新 `./scripts/deploy.sh test staging`（web 容器启动时把它代入 nginx 配置；镜像默认 1，prod 不传该变量，因此 prod 永远强制 Access）。
2. Tunnel 的 Public hostname 指向 `web:80`；不建 Access 应用。此时登录页、管理 / 导入 / 导出接口都对公网可达，只靠应用自身的账号、5 次失败锁定、RBAC 和审计。
3. 保留 §2 第 4、5 条：WAF 登录限流（每 IP 10 次/分钟）、SSL Full (strict)、Bot Fight Mode。
4. 管理员初始口令用一次性口令，首次登录会被强制改密；不要把 test 管理员口令复用到 prod。
5. test 环境不要放真实合同 / 租户数据；一旦要放，把 `REQUIRE_ACCESS` 改回 1 并配置 Access + MFA。

### 2.2 给 test 环境灌演示数据
全部为虚构数据（10 份合同 / 79 条台账，含在租、临近到期、已到期、退租中、已终止、逾期未收、部分收款）。日期相对基准日生成，所以建议在灌库当天生成：
```powershell
cd backend
.venv\Scripts\python ..\deploy\demo-data\make_demo_data.py ..\deploy\demo-data\out
```
然后用管理员登录 test 站点 → 系统管理 → 存量导入：先上传 `演示_合同目录.xlsx`（来源「合同目录」），校验无误后执行；再上传 `演示_台账.xlsx`（来源「台账」）同样执行。两次都应显示三总数吻合。生成器由 `backend/tests/test_demo_data.py` 在 CI 里保证能无错误导入。

## 3. NAS 首次准备
```bash
git clone <你的仓库> && cd rental-lcm/deploy
./scripts/bootstrap-nas.sh /volume1/rental
cp env/test.env.example env/test.env      # 填写，口令全部用 openssl rand -base64 32
cp env/prod.env.example env/prod.env
# 生成备份加密密钥：私钥离线保管（不要留在 NAS），公钥填入 prod.env 的 BACKUP_AGE_RECIPIENT
age-keygen -o age-key.txt
```

## 4. 部署 test 环境
```bash
./scripts/deploy.sh test staging
# 创建首个管理员（口令走环境变量，首次登录强制改密）
docker compose --env-file env/test.env -f docker-compose.test.yml run --rm \
  -e ADMIN_USERNAME=admin -e ADMIN_INITIAL_PASSWORD='<一次性口令>' backend python manage.py seed_rbac --admin
```
验收：`https://rental-test.你的域名/api/v1/healthz` 返回 `{"status":"ok"}`；用 admin 登录并改密；跑一遍合同→收款→退租流程。

## 5. 发布到 prod
```bash
git tag v1.0.0 && git push origin v1.0.0      # 触发镜像构建（需 production 审批）
cd deploy && ./scripts/deploy.sh prod v1.0.0  # 自动：备份 → 拉镜像 → 迁移 → 重启 → 健康检查 → 失败回滚
```
**上线检查单**
1. 三层备份各执行一次并验证可恢复（见 §7）。
2. 存量数据核对：合同份数 / 面积合计 / 月租金合计三总数与财务一致并签收。
3. Cloudflare Access 与 WAF 规则已生效；匿名访问 `/api/v1/admin/users` 得到 403。
4. 首个管理员已改密并绑定二次验证；离职/测试账号已清理。
5. `/healthz` 与告警通知已配置；培训完成；旧 Excel 标记为只读档案。

## 6. 开发环境（本机）
```powershell
cd deploy; docker compose -f docker-compose.dev.yml up -d
docker compose -f docker-compose.dev.yml exec backend python manage.py migrate
docker compose -f docker-compose.dev.yml exec backend python manage.py seed_rbac
# 前端 http://127.0.0.1:5173  后端 http://127.0.0.1:8000/api/v1/healthz
```
无 Docker 时：`cd backend; .venv\Scripts\python -m pytest`、`cd frontend; npm test`。

## 7. 备份与恢复
- **第 ① 层** 应用内快照：对账 / 批量操作前手动（`backup.sh daily`）。
- **第 ② 层** `backup` 容器：每小时 + 每日一份，MySQL 逻辑全量 + MongoDB 归档，**age 公钥加密**，各保留 100 份，写入 `BACKUP_DIR`。
- **第 ③ 层** 异地：每周把 `BACKUP_DIR` 最新一份拷到**另一台设备**（加密文件，可放心外存）。**NAS 整机损坏时，最坏丢失一周数据——如不可接受，请改为每日自动同步到异地（如另一地点的 NAS / 对象存储）。**
- **恢复演练**（上线前必做一次，之后每季度）：
  ```bash
  age -d -i age-key.txt rental-daily-XXXX.tar.age | tar -x -C /tmp/restore
  cd /tmp/restore && sha256sum -c SHA256SUMS
  docker compose ... exec backup restore.sh /tmp/restore   # 输入 RESTORE 确认
  ```
  恢复后立即做三总数核对并留痕。
- 说明：MySQL 与 MongoDB 的备份不在同一瞬间；恢复后用 `Document.file_hash` 校验扫描件完整性。

## 8. 回滚
`deploy.sh` 健康检查失败会自动把镜像回滚到上一个标签。若本次迁移改过表结构，镜像回滚不会回退数据库：用升级前的 `daily` 备份恢复，并重跑三总数核对。
