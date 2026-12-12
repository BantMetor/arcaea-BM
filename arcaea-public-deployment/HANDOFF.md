# Arcaea-server 公网部署交接文档

更新时间：2026-12-11（Asia/Shanghai）

## 目标

在 Debian 主机 `bm` 上，用 Docker 隔离运行
[Lost-MSth/Arcaea-server](https://github.com/Lost-MSth/Arcaea-server)，并通过
`arcaea.bantmetor.com` 公开访问。

用户明确要求公网服务。部署初期，`bm` 所在 NAT 的公网 80/443 入站被阻断，
导致该主机上的 Caddy 无法完成 TLS 证书挑战；该问题已于 2026-12-11
通过公网服务器反向隧道解决。

## 当前状态：已上线

截至 2026-12-11，公网入口已经通过现有公网服务器反向 SSH 隧道完成：

```text
https://arcaea.bantmetor.com/
https://arcaea.bantmetor.com/web/login
```

当前链路：

```text
Internet
  -> 43.128.47.72:80/443 (Caddy, Let's Encrypt)
  -> 127.0.0.1:18080 (reverse SSH tunnel)
  -> bm:127.0.0.1:8080 (Arcaea)
```

已验证根路径、登录页、favicon 和静态样式均返回 `200`；HTTP 返回 `308`
并跳转到 HTTPS。证书由 Let's Encrypt 为 `arcaea.bantmetor.com` 签发。
根域名和 `www` 仍由原站点正常提供服务。

加入 Arcaea 站点前的公网 Caddyfile 备份位于：

```text
/home/ubuntu/bantmetor-backups/Caddyfile-before-arcaea-20261211-194849
```

## 不要重复执行的操作

以下工作已经完成，不要重新创建或覆盖：

- 腾讯云 DNS 记录已添加。
- Debian 上的 Docker、Compose、Buildx 已安装。
- Docker Hub 不可用时，已通过 DaoCloud 镜像拉取并重新标记基础镜像。
- Arcaea 源码已克隆并固定到提交
  `c751b283bc4f4c02e0d99bcedb596a3599888128`。
- 三个密钥已经生成。
- SQLite 数据库和日志数据库已经初始化。
- 不要删除 `/srv/arcaea-public/data`。

## 域名与 DNS

- 域名：`bantmetor.com`
- Arcaea 子域名：`arcaea.bantmetor.com`
- A 记录：`43.128.47.72`（2026-12-11 切换；此前为 `218.88.32.111`）
- TTL：`600`
- DNS 服务商：腾讯云 DNSPod
- DNSPod 权威服务器：`arcturus.dnspod.net`、`nurse.dnspod.net`

已验证 DNSPod 主权威节点和 Google Public DNS `8.8.8.8` 均返回：

```text
arcaea.bantmetor.com -> 43.128.47.72
```

现有记录保持不变：

```text
bantmetor.com       -> 43.128.47.72
www.bantmetor.com   -> 43.128.47.72
```

不要修改根域名和 `www`。它们仍属于原来的轻量应用服务器。

## 主机与网络

- 主机名：`bm`
- 系统：Debian GNU/Linux 13（trixie）
- 内核：`6.12.121+deb13-amd64`
- CPU：4 vCPU
- 内存：约 7.76 GiB
- 根分区：约 38 GiB，部署时可用约 34 GiB
- 私网地址：`10.20.41.135`
- 网关：`10.20.41.1`
- 公网出口检测值：`218.88.32.111`
- 登录方式：Warpgate Web SSH

该主机很可能位于 NAT 后面。`218.88.32.111` 只是公网出口，不证明入站
80/443 已映射到 `10.20.41.135`。

2026-12-11 在采用反向隧道前，从外部进行验证：

```text
218.88.32.111:80  CLOSED_OR_FILTERED
218.88.32.111:443 CLOSED_OR_FILTERED
http://arcaea.bantmetor.com/   timeout
https://arcaea.bantmetor.com/  timeout
```

上述结果仅表示 `bm` 所在 NAT 不提供入站映射。当前域名已经切换到
`43.128.47.72`，不再依赖 `218.88.32.111` 的入站端口。

## Docker 镜像来源

Docker Hub 的 `registry-1.docker.io` 在当前网络超时。已使用：

```text
docker.m.daocloud.io
```

拉取并重新标记：

```text
python:3.12-slim-bookworm
caddy:2.10-alpine
```

不要直接再次执行依赖 Docker Hub 的拉取，除非网络或镜像源已经改变。

## 部署目录与运行状态

部署目录：

```text
/srv/arcaea-public
```

主要路径：

```text
/srv/arcaea-public/app/latest version   Arcaea 源码
/srv/arcaea-public/config/config.py     运行配置
/srv/arcaea-public/data                 SQLite 数据库
/srv/arcaea-public/logs                 应用日志
/srv/arcaea-public/secrets              管理员密码、会话密钥、API Token
```

Compose 容器：

```text
arcaea-public-arcaea-1
arcaea-public-caddy-1
```

已完成或需要保持的兼容修正：

- 源码位于仓库的 `latest version/` 子目录，Dockerfile 必须复制该目录。
- Compose 中 Arcaea 只在宿主机 `127.0.0.1:8080` 发布。
- 容器内 Gunicorn 必须监听 `0.0.0.0:8080`。
- `config.py` 必须显式包含 `DEPLOY_OPTIONS`，只设置 `PORT=8080` 不会修改
  Gunicorn 已预先计算的默认绑定地址。
- 密钥文件必须归 `10001:10001` 所有、权限 `0600`，与容器用户一致。
- `data/`、`logs/` 也必须归 `10001:10001` 所有。

## 历史阻塞问题：NAT 入站

最新截图中的 Caddy 日志并不是“没有报错”。实际错误是：

```text
challenge failed
identifier: arcaea.bantmetor.com
challenge_type: tls-alpn-01
218.88.32.111: Timeout during connect
```

Arcaea 应用已经完成数据库初始化，并启动 Gunicorn，因此 Caddy 才进入了证书
申请阶段。问题位于公网入口，不在 Python、Flask、数据库或 Docker 构建。

Caddy 使用 `tls-alpn-01` 验证域名时，外部必须能够访问该公网 IP 的 443。
当前 TCP 80/443 都无法从外网建立连接，所以自动 HTTPS 无法完成。

该问题已通过 `43.128.47.72` 上的反向 SSH 隧道绕过，不再是当前阻塞。

2026-12-11 已通过临时第三方隧道验证应用公网可用：

```text
https://647e02b9f090be.app.lhr.life
```

从外部测试结果：

```text
/            200  Hello World!
/web/login   200  Arcaea Server 登录页
/favicon.ico 200
/static/style.css 200
```

这说明 Docker 网络、Gunicorn、Flask、数据库和公开访问链路都正常。临时地址由
`localhost.run` 免费实例提供，会轮换且带宽共享，不能作为长期生产地址。

Cloudflare Quick Tunnel 曾尝试，但服务端返回：

```text
quick tunnel provisioning failed with status 429
```

随后已建立稳定的 ngrok 免费开发域名：

```text
https://garden-banked-sash.ngrok-free.dev
```

从外部复测结果：

```text
/                 200
/web/login        200
/favicon.ico      200
/static/style.css 200
```

地址由 `bantmetor` 的 ngrok Free 账户提供。`localhost.run` 临时隧道仅用于排障。
两者现在都只是备用入口，正式入口为 `https://arcaea.bantmetor.com`。

## 历史备选：NAT 入站

该路线没有作为最终方案。若以后仍希望让流量直接进入 `bm`，需要联系负责
该网络或路由器的管理员，确认 NAT/防火墙是否能把：

```text
公网 TCP 80  -> 10.20.41.135:80
公网 TCP 443 -> 10.20.41.135:443
```

如果当前公网出口不是固定 IP，还必须先申请或绑定固定公网 IP/弹性 IP。

端口映射完成后，从外网重新测试。然后重启 Caddy：

```bash
cd /srv/arcaea-public
docker compose restart caddy
docker compose logs -f --tail=100 caddy
```

如果端口映射和固定公网 IP 都无法提供，需要选择替代入口：

1. Warpgate HTTP Target 经过核实不适合公开游戏客户端，因为目标访问仍要求
   Warpgate 会话或专用 Ticket。不要采用该方案。
2. 把现有公网服务器 `43.128.47.72` 用作轻量反向代理或隧道中继。Arcaea 仍
   在 `bm` 运行，轻量服务器只承载反向 SSH、Caddy 或类似的小型转发组件。
   该方案已采用并上线。
3. 使用 Cloudflare Tunnel、Tailscale Funnel 或其他受控隧道。执行前必须
   确认适用条款、域名归属和 GPU 无关的后台运行要求；不要自动更改现有 DNS
   托管方式。

不要把这些方案混在一起同时尝试。先确认实际可用的公网入口。

### 隧道方案的当前选择

- 当前公网入口为 `https://arcaea.bantmetor.com`，使用现有公网服务器
  `43.128.47.72` 和反向 SSH 隧道，不再依赖 ngrok。
- ngrok 免费开发域名 `https://garden-banked-sash.ngrok-free.dev` 仅保留为
  临时排障/备用入口。
- 如果必须使用 `arcaea.bantmetor.com`：ngrok 自定义域名需要
  Pay-as-you-go；Cloudflare Named Tunnel 可免费使用自定义域名，但需要把
  `bantmetor.com` 的 DNS 托管迁移到 Cloudflare。
- `localhost.run` 免费域名会轮换，只适合当前连通性验证。

ngrok 常驻服务文件位于 `systemd/arcaea-ngrok.service`，部署到：

```text
/etc/systemd/system/arcaea-ngrok.service
```

启用：

```bash
sudo systemctl daemon-reload
sudo systemctl enable --now arcaea-ngrok
sudo systemctl status arcaea-ngrok --no-pager
```

### 2026-12-11 公网入口决定：不使用 Warpgate

已核对 Warpgate 官方 HTTP Target 文档和当前实现。Warpgate 的域名绑定能按
`Host`/SNI 选择目标，但访问目标仍必须通过 Warpgate 登录，或携带
`warpgate-ticket`/Warpgate 专用请求头。Arcaea 游戏客户端不会发送这些凭据，
因此 Warpgate 不能提供真正的匿名公开游戏入口。不要为了这个部署把
`arcaea.bantmetor.com` 切到 Warpgate。

采用现有公网服务器 `43.128.47.72` 作为入口，由 `bm` 主动建立反向 SSH 隧道，
从而绕过 `bm` 的 NAT 入站限制：

```text
Internet
  -> 43.128.47.72:80/443 (existing Caddy)
  -> 127.0.0.1:18080 (VPS loopback, reverse tunnel)
  -> bm:127.0.0.1:8080 (existing Arcaea/Caddy stack)
```

该方案需要：

- DNSPod 中只把 `arcaea` 的 A 记录从 `218.88.32.111` 改为
  `43.128.47.72`，根域名和 `www` 保持不变。此项已完成。
- 在 `43.128.47.72` 的 Caddyfile 中加入
  `deploy/public-ingress/Caddyfile.arcaea.snippet`。此项已完成。
- 在 `bm` 上安装并启用 `systemd/arcaea-reverse-tunnel.service`。
  此项已完成。
- 在公网服务器的云防火墙中确认 TCP 80/443 对全网开放。
  此项已通过 Let's Encrypt HTTP-01 挑战和公网访问验证。

回滚时停止 `arcaea-reverse-tunnel` 服务、移除对应 Caddy 站点块，并把
`arcaea` A 记录恢复为原来的 `218.88.32.111`。不要改动根域名和 `www` 记录。

## 应用本地检查

应用容器正常时：

```bash
cd /srv/arcaea-public
docker compose ps
curl -I http://127.0.0.1:8080/
docker compose logs --tail=100 arcaea
```

预期 Arcaea 日志包含：

```text
Listening at: http://0.0.0.0:8080
```

管理员密码位于：

```text
/srv/arcaea-public/secrets/admin_password.txt
```

只能在服务器上使用 `sudo` 查看。不要把密码、`api_token.txt` 或
`session_secret.txt` 的内容写进聊天、交接文档或公开仓库。

Web 管理入口预计为：

```text
/web/login
```

## 客户端游玩准备

服务端仓库只提供服务端代码，不提供破解或修改后的客户端，也不提供官方歌曲、
谱面、音频或客户端 APK。当前固定的服务端提交版本为 `v2.13.0.0`，上游 README
声明的客户端兼容范围是 Arcaea `6.8.0` 到 `7.1.0`。

官方客户端把 API 地址和版本前缀硬编码在客户端中，必须使用自己合法持有的
兼容版本 APK，并完成以下客户端侧修改后才能连接：

- 将游戏 API 主机 `arcapi-v4.lowiro.com`、`arcapi-v3.lowiro.com` 指向
  `arcaea.bantmetor.com`。
- 将账号 API 主机 `auth-v2.lowiro.com`、`auth.lowiro.com` 指向
  `arcaea.bantmetor.com`。
- 客户端登录会被运行时改写为 `https://arcaea.bantmetor.com/auth/login`；
  登录后的聚合初始化请求使用 `/concentrateavailable/43/compose/aggregate`。
- 处理客户端的 TLS certificate pinning。公网服务使用有效的 Let's Encrypt
  证书，但原版客户端仍可能因为硬编码 pin 而拒绝自定义主机。

服务端配置必须包含客户端实际请求的前缀。部署时应使用：

```python
GAME_API_PREFIX = [
    "/concentrateavailable/43",
    "/brieflywingtip/41",
    "/steeptennis/40",
    "/join/21",
    "/",
]
```

不要修改或公开 `secrets/` 中的密钥。网页 `/web/login` 是管理员后台。官方
7.1.0c 客户端的注册页走 OAuth 流程，不适合当前私服；普通玩家账号应由管理员
通过服务端 API 或数据库预先创建。用户名 3–16 字符，密码 8–32 字符，并需要
唯一邮箱。默认单账号只允许一个设备登录；通过 API 创建账号后，应在玩家首次
登录前清除 `login` 表中的 bootstrap 设备记录。

上游仓库自 v2.9 起不提供歌曲数据。当前仓库只带一首示例
`dement` 的谱面条目，而且没有完整音频；服务端数据库初始化也不包含官方谱面
定数。因此“能登录”和“有完整歌曲库/正常计算 PTT”是两个阶段。完整游玩应在
确认客户端版本后，另行导入自己有权使用的兼容歌曲、谱面和定数数据。

最终客户端已经完成 Android 16 / arm64 真机验证：

```text
../arcaea-client-work/output/Arcaea-Local-Final.apk
package: moe.ext.arc
size: 2,146,708,035 bytes
SHA256: 947A7A33D5486EE7F497666A85675EEB63216D8D48E994812B9E6B9A2ED76ACB
```

说明和完整踩坑记录见：

```text
../arcaea-client-work/README.md
../arcaea-client-work/CLIENT-PACKAGING.md
```

最终方案使用已修复的 `libext.so` 在运行时改写 libcurl URL，并绕过 SSL
Pinning。不要回退到静态原生域名替换；7.1.0c 的实际 URL 构造不会使用那些
静态字符串。补丁脚本会先验证输入 APK 的 ZIP 中央目录和
`AndroidManifest.xml`。2026-12-11 曾收到一个被截断且没有 ZIP 结束记录的
`arcaea_7.1.0c.apk`；此类文件不能补丁，必须重新取得完整文件。

## Link Play 状态

当前 Link Play 关闭：

```text
SET_LINKPLAY_SERVER_AS_SUB_PROCESS = False
LINKPLAY_HOST = ""
```

不要先公开 UDP 10900/TCP 10901。上游 `linkplay_server/config.py` 含有独立
的示例认证值和密钥。启用前必须同时修改联机服务配置和主服务配置，再开放：

```text
UDP 10900
TCP 10901
```

## 合规与数据注意事项

- 项目 README 声明主要用于学习研究，并提示不要用于商业行为。
- 项目采用 MIT 许可证，但游戏客户端兼容、商标和游戏资源版权需要自行确认。
- 从 v2.9 起项目不提供歌曲数据。
- 更新源码前先备份 `/srv/arcaea-public/data`。
- 不要删除或重建现有数据库，除非已经确认备份可用。
- 不要执行 `docker compose down -v`，该命令会删除 Caddy 的持久卷。

## 常用命令

```bash
cd /srv/arcaea-public
docker compose ps
docker compose logs --tail=100 arcaea
docker compose logs --tail=100 caddy
docker compose up -d --build
docker compose restart caddy
curl -I http://127.0.0.1:8080/
```

备份：

```bash
cd /srv/arcaea-public
bash scripts/backup.sh
```

## 本地交付文件

- `compose.yaml`：Arcaea 与 Caddy 的容器编排。
- `Dockerfile`：Python 应用镜像。
- `Caddyfile`：HTTPS 和反向代理。
- `config/config.py.example`：运行配置模板。
- `scripts/init.sh`：初次初始化。
- `scripts/prepare-source.sh`：固定版本源码。
- `scripts/backup.sh`：SQLite 在线备份。
- `scripts/prepare-reverse-tunnel-key.sh`：生成反向隧道的受限 ED25519
  密钥和公网服务器主机指纹。
- `systemd/arcaea-reverse-tunnel.service`：`bm` 到公网服务器的持久反向
  SSH 隧道。
- `deploy/public-ingress/Caddyfile.arcaea.snippet`：公网服务器上的 Arcaea
  Caddy 站点配置。
