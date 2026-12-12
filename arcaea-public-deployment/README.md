# Arcaea-server 公网隔离部署

部署进度、当前入口和后续接手步骤见
[HANDOFF.md](HANDOFF.md)。

当前稳定的公网入口为：

```text
https://arcaea.bantmetor.com
https://auth.bantmetor.com
```

公网入口由现有服务器 `43.128.47.72` 承载。`bm` 主动建立反向 SSH 隧道，
因此不需要 `bm` 所在 NAT 开放入站 80/443：

```text
Internet -> 43.128.47.72:443 -> 127.0.0.1:18080
         -> bm:127.0.0.1:8080 -> Arcaea
```

ngrok 地址 `https://garden-banked-sash.ngrok-free.dev` 仅作为临时备用入口。

## 客户端

Android 16 / arm64 真机验证通过的客户端和完整打包记录：

```text
../arcaea-client-work/output/Arcaea-Local-Final.apk
../arcaea-client-work/CLIENT-PACKAGING.md
```

客户端登录请求最终到达 `/auth/login`，登录后的初始化请求使用
`/concentrateavailable/43/compose/aggregate`。服务端 `GAME_API_PREFIX` 必须
同时保留这两个兼容路由。

此目录用于部署
[Lost-MSth/Arcaea-server](https://github.com/Lost-MSth/Arcaea-server)。
源码固定在提交 `c751b283bc4f4c02e0d99bcedb596a3599888128`，避免每次重建时
意外拉入未经测试的更新。

## 安全边界

- Arcaea 在非 root Docker 容器中运行。
- 主机的 8080 端口只绑定到 `127.0.0.1`。
- 公网服务器只通过 Caddy 暴露 80/443，`bm` 的 Arcaea 端口仍只绑定
  `127.0.0.1:8080`。
- 容器使用只读根文件系统、独立网络和受限能力。
- SQLite 与日志位于宿主机独立目录，重建容器不会删除数据。
- Link Play 默认关闭，等基础 API 和客户端兼容性验证后再单独开放端口。

## 部署前提

- Debian 13。
- 公网入口服务器 `43.128.47.72` 的 Caddy 监听 TCP 80、443。
- `bm` 能主动连接公网入口服务器的 SSH 22 端口。
- `arcaea.bantmetor.com`、`auth.bantmetor.com` 解析到公网入口服务器
  `43.128.47.72`。

## 腾讯云 DNS

在腾讯云 DNSPod 中为 `bantmetor.com` 添加以下记录：

| 字段 | 值 |
| --- | --- |
| 记录类型 | `A` |
| 主机记录 | `arcaea` |
| 记录值 | 公网入口服务器 `43.128.47.72` |
| 线路类型 | 默认 |
| TTL | `600` |

另需同样添加一条主机记录为 `auth` 的 A 记录，值也是 `43.128.47.72`。

添加后得到完整地址：

```text
arcaea.bantmetor.com
```

不要修改现有的根域名 `@` 和 `www` 记录。它们目前仍可继续指向原来的
轻量应用服务器；新增子域名的 A 记录是独立入口。

解析配置后检查：

```bash
getent ahostsv4 arcaea.bantmetor.com
```

返回地址必须与公网入口服务器 `43.128.47.72` 一致。HTTPS 由该服务器上的
Caddy 自动申请和续期。`218.88.32.111` 只是 `bm` 的 NAT 公网出口，不再作为
`arcaea.bantmetor.com` 的 A 记录。

该 A 记录已于 2026-12-11 切换到 `43.128.47.72`。DNSPod 权威服务器和
Google Public DNS 均已验证。Let's Encrypt 证书已通过 HTTP-01 challenge
签发成功。

上游仓库把实际程序放在 `latest version/` 子目录中，因此 Dockerfile 的
构建上下文必须复制该子目录，而不是整个仓库根目录。

## 安装 Docker

```bash
sudo apt-get update
sudo apt-get install -y docker.io docker-compose docker-buildx git openssl
sudo systemctl enable --now docker
sudo usermod -aG docker "$USER"
```

退出当前 SSH 会话并重新登录，然后确认：

```bash
docker version
docker compose version
docker buildx version
```

Debian 13 的 Compose 包名是 `docker-compose`，不是
`docker-compose-v2`。Debian 13 提供的 Compose 2.x 可以直接通过
`docker compose` 使用。

## 首次部署

以下命令在包含本目录的父目录中执行：

```bash
cd /srv
sudo mkdir -p /srv/arcaea-public
sudo chown "$USER":"$USER" /srv/arcaea-public
```

把本目录的文件复制到 `/srv/arcaea-public`，然后：

```bash
cd /srv/arcaea-public
cp .env.example .env
nano .env
bash scripts/prepare-source.sh
```

把 `.env` 中的 `ARCAEA_DOMAIN` 改成真实域名，例如：

```dotenv
ARCAEA_DOMAIN=arcaea.bantmetor.com
ARCAEA_ADMIN_USER=admin
TZ=Asia/Shanghai
```

运行初始化脚本。它会拉取固定版本的源码、生成三个独立密钥并创建目录：

```bash
bash scripts/init.sh
```

脚本不会覆盖已经存在的 `.env`、配置文件、密钥或数据目录。需要了解它执行
的底层操作时，可以参考下面的等价步骤：

```bash
mkdir -p secrets config data logs
openssl rand -base64 36 > secrets/admin_password.txt
openssl rand -hex 48 > secrets/session_secret.txt
openssl rand -hex 48 > secrets/api_token.txt
chmod 700 secrets
chmod 600 secrets/*.txt .env
cp config/config.py.example config/config.py
chmod 644 config/config.py
sudo chown 10001:10001 secrets/*.txt
sudo chown -R 10001:10001 data logs
```

不要把 `secrets/`、`.env` 或 `config/config.py` 上传到公开仓库。

构建并启动：

```bash
docker compose config
docker compose up -d --build
docker compose ps
docker compose logs --tail=100 arcaea
docker compose logs --tail=100 caddy
```

容器内部检查：

```bash
docker compose exec arcaea python -c \
  "import urllib.request; print(urllib.request.urlopen('http://127.0.0.1:8080/').read().decode())"
```

预期得到：

```text
Hello World!
```

然后访问：

```text
https://你的域名/
https://你的域名/web/login
```

## 更新

修改 `scripts/prepare-source.sh` 中的提交号，先备份，然后：

```bash
cd /srv/arcaea-public
bash scripts/backup.sh
bash scripts/prepare-source.sh
docker compose up -d --build
```

更新前必须阅读项目的数据库迁移说明。不要删除 `data/`。

## 备份

```bash
cd /srv/arcaea-public
bash scripts/backup.sh
```

备份输出在 `backups/时间戳/`。日志和配置也应该定期复制到另一台机器。

## Link Play

当前配置关闭了 Link Play。上游的
`linkplay_server/config.py` 含有独立默认认证值；在公开 UDP 10900 和 TCP
10901 前，必须修改该认证值和密钥，并确保主服务配置与联机服务一致。

启用时还需要在云防火墙和本机防火墙中分别开放：

```text
UDP 10900
TCP 10901
```

不要直接复制示例默认值后就把端口公开。

## 合规提示

仓库采用 MIT 许可证，但 README 明确说明项目主要用于学习研究，并声明不应
用于商业行为。项目从 v2.9 起不提供歌曲数据。公开运行、分发客户端或游戏
资源之前，应自行确认 Arcaea 服务条款、客户端分发和资源版权要求。
