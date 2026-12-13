# Bantmetor 新 Agent 部署交接说明

更新时间：2026-12-08

这份文档面向第一次接触本项目的 Agent。目标是把新代码、模板、样式或文章安全发布到现有网站，同时不破坏数据库、账号、会话、评论和点赞数据。

最近一次成功发布：2026-12-08，新增《珂学算法》八篇分组博客与 B 站播放器嵌入。

---

## 1. 当前生产环境

| 项目 | 当前值 |
| --- | --- |
| 网站地址 | `http://43.128.47.72` |
| SSH 用户 | `ubuntu` |
| SSH 端口 | `22` |
| SSH 私钥 | `C:\Users\Admin\.ssh\task-ledger-hk` |
| 云服务器 | 腾讯云中国香港轻量应用服务器 |
| 系统 | Ubuntu 24.04 LTS |
| 项目目录 | `/srv/task-ledger` |
| Node.js | 24.x |
| PM2 进程名 | `task-ledger` |
| Node 监听 | `127.0.0.1:3000` |
| Caddy | `*:80` 反向代理到 Node |
| 数据库 | `/srv/task-ledger/data/tasks.db` |
| 公开入口 | Caddy 80 → Node 3000 |
| HTTPS | 尚未配置 |
| 域名 | 尚未配置 |
| 搜索引擎 | `noindex, nofollow` + `robots.txt` |
| 注册 | 当前开放 |
| 管理员 | 当前没有配置 `ADMIN_USERNAME` |

验证服务器：

```powershell
ssh -i "C:\Users\Admin\.ssh\task-ledger-hk" ubuntu@43.128.47.72
```

```bash
pm2 status
curl http://127.0.0.1:3000/healthz
systemctl is-active caddy
sudo ss -ltnp | grep -E ':(80|443|3000)'
```

预期：

```text
task-ledger  online
{"status":"ok"}
active
Node 监听 127.0.0.1:3000
Caddy 监听 *:80
```

---

## 2. 必须先知道的限制

### 服务器不是 Git 部署

`/srv/task-ledger` 当前没有 `.git` 目录。不要尝试：

```bash
cd /srv/task-ledger
git pull
```

当前发布方式是“本地制作归档 → 上传服务器 → 解压覆盖 → 安装依赖 → 重启 PM2”。

### 本地 Git 工作区不是完全干净

社区版与后续认证页、缓存修复、双主题、文章迁移、LaTeX、洛谷文章索引、平衡树讲义和《珂学算法》目前存在于本地工作区，部分改动尚未提交；服务器内容与 `site-release-kexue-algorithm.tar.gz` 对应。

新 Agent 不可以执行：

```text
git reset --hard
git checkout -- .
git restore .
git clean -fd
```

这会删除用户尚未提交的社区功能。开始工作前先运行：

```powershell
cd C:\Users\Admin\Desktop\研讨课论文要求\node-task-app
git status --short --branch
```

保留所有已有修改，不要擅自丢弃。

### 数据库必须原样保留

线上 SQLite 包含：

- 注册用户；
- 密码哈希；
- 登录会话；
- 点赞；
- 评论；
- 评论隐藏状态。

发布代码时不得删除或覆盖：

```text
/srv/task-ledger/data/
/srv/task-ledger/backups/
/srv/task-ledger/.env
```

当前 `.env` 不存在，但以后可能配置管理员或其他秘密。

### 不要直接复制运行中的数据库

SQLite 使用 WAL 模式。备份数据库应使用项目脚本：

```bash
cd /srv/task-ledger
npm run backup
```

它会生成：

```text
/srv/task-ledger/backups/tasks-时间.db
```

---

## 3. 当前已部署版本

当前线上版本来源于：

```text
C:\Users\Admin\Desktop\研讨课论文要求\node-task-app\site-release-kexue-algorithm.tar.gz
```

SHA-256：

```text
C436956FFB29A87C877F8DAC1FEA073ED947C1EBB2AEC7991259AB0A608F6B6F
```

最近一次部署前备份：

```text
/home/ubuntu/bantmetor-backups/bantmetor-before-kexue-20261208-101409.tar.gz
```

最近一次数据库备份：

```text
/srv/task-ledger/backups/tasks-2026-12-08T02-14-09Z.db
```

部署后的服务器测试结果：

```text
11 tests passed
0 vulnerabilities
```

本次发布新增《珂学算法》八个大编号分组：

```text
content/posts/ke-xue-algorithm-0.md
content/posts/ke-xue-algorithm-1.md
content/posts/ke-xue-algorithm-2.md
content/posts/ke-xue-algorithm-3.md
content/posts/ke-xue-algorithm-4.md
content/posts/ke-xue-algorithm-5.md
content/posts/ke-xue-algorithm-6.md
content/posts/ke-xue-algorithm-7.md
src/posts.js
src/app.js
public/styles.css
test/app.test.js
```

认证流程、数据库结构、会话、CSRF、点赞和评论逻辑没有改动。

### 本次认证页面改版记录

- 登录与注册页改为“观测站通行凭证”式布局，保留站点的黑色事件视界、余烬橙和冷蓝色视觉语言。
- 页面结构采用方形面板、细边框和明确的状态行，只在品牌符号等既有元素中保留圆形；没有引入卡片海或大圆角。
- 登录/注册字段增加可读的分组标题、长度提示、自动填充样式和清晰的键盘焦点状态。
- 主操作使用唯一的高对比余烬色按钮，错误信息紧随安全提示显示。
- 已在 1160px、390px 和 320px 宽度检查，无横向滚动。
- 登录页错误状态已验证，错误信息正常显示且不会清空用户名。
- 第一次发布后发现浏览器仍可能继续使用旧的 `/styles.css` 一小时。原因是静态文件带有 `public, max-age=3600` 响应头。
- 页面样式与浏览器脚本地址携带静态资源修改时间版本。每次资源改变后，浏览器会自动请求新地址，不再等待旧缓存过期。
- 全站新增无文字图标主题切换按钮；页面现有标题、说明、导航和正文文案保持不变。
- 首次访问默认仍为黑色黑洞模式。没有保存过主题时不会跟随系统自动变白。
- 选择浅色模式后，全站使用暖白背景、深色文字和暖橙色强调；入口画布的黑色事件视界会重绘为金黄橙色日面。
- 主题保存在浏览器 `localStorage` 的 `bantmetor-theme` 键中，刷新和跨页面导航后继续使用上次选择。
- 主题在 CSS 前由 `/theme.js` 同步应用，避免刷新时先闪黑再变白或先闪白再变黑。
- 桌面、390px 和 320px 宽度已检查双主题，均无横向溢出。
- 正式文章来自 `C:\blog\BM\source\_posts`，三篇源文件分别是 `essay1.md`、`essayfrance.md`、`tree.md`；`hello-world.md` 未迁入。
- 文章时间保留源文件日期：`essayfrance.md` 为 `2026-09-02`，`essay1.md` 为 `2026-09-01`，`tree.md` 为 `2026-08-28`。
- 原默认四篇文章 `first-light.md`、`why-a-black-hole.md`、`reading-in-the-dark.md`、`systems-outside-the-screen.md` 已从本地和服务器文章目录移除；数据库中的旧互动记录未删除。
- 首页按发布日期倒序显示，当前顺序为：洛谷专栏文章索引、平衡树讲义、珂学算法 7 至 0、法语报告、AI 论文翻译、树链剖分模板。
- Markdown 支持 GFM 表格、代码块、引用和目录；宽表格使用独立横向滚动容器，不撑宽整页。
- LaTeX 使用服务端 KaTeX 渲染，支持 `$...$`、`$$...$$`、`\(...\)` 和 `\[...\]`。KaTeX CSS 与字体从本站 `/vendor/katex/` 加载，不依赖 CDN。
- 新增文章 `luogu-column-index.md`，标题为“洛谷专栏文章索引：2022–2024”，发布日期为 2026-12-08。
- 索引文章包含 79 篇公开文章和 2 篇私密文章，共 81 条记录，全部保留洛谷页面上的原始发布时间。
- 文章按发布时间倒序排列，并附洛谷专栏总入口：`https://www.luogu.com.cn/user/389729/article`。
- 对 34 个主题明确的条目增加了一句话概括；其余标题因内容不够明确，不进行猜测。
- 两篇私密文章为“算法简述”和“CSP-2023 游记”，在索引中标记为私密。
- 平衡树文章标题为“Treap 与红黑树：从旋转到删除的完整实现”，发布日期固定为 `2026-12-05`。
- 平衡树文章整合工作区中的 `平衡树实现讲义_Treap与红黑树.md` 和 `红黑树删除详解.md`，去掉重复导航，并把删除专题嵌入红黑树章节。
- 文章包含 Treap 与红黑树的完整 C++17 实现、删除修复分析、对拍和验证方法；两个完整类实现均通过 `g++ -std=c++17 -Wall -Wextra -pedantic -fsyntax-only`。
- 《珂学算法》按大编号 `0–7` 拆成 8 篇文章，共保留 22 集正文和 22 个 B 站视频。
- 每篇发布日期取该组第一集的原发布时间；组内每集仍保留源文件中的精确发布时间、时长和原视频链接。
- `src/posts.js` 新增受控的 `::bilibili BV号 | 标题` Markdown 区块，生成固定来源的 B 站 iframe；BVID 大小写原样保留。
- CSP 的 `frame-src` 只额外允许 `https://player.bilibili.com`，其他原始 HTML 仍由渲染器过滤。
- 视频组件使用 16:9 自适应容器，并提供“在 B 站打开”链接。

本次发布验收：

```text
本地归档独立测试：12 passed / 0 vulnerabilities
服务器临时目录测试：12 passed / 0 vulnerabilities
PM2：task-ledger online
Node：127.0.0.1:3000
Caddy：active，*:80
公网 /、/blog、/blog/first-light、/register、/login、/healthz：全部 200
桌面与手机浏览器：无 JavaScript 控制台错误，无横向溢出
公网登录页：引用带版本的样式地址，正式方形面板样式已生效
默认主题：dark
切换后主题：light，并可在刷新、跨页面导航后保持
主题切换前后可见文字：完全一致
新文章 `/blog/essayfrance`、`/blog/essay1`、`/blog/tree`：全部 200
旧文章四个地址：全部 404
KaTeX CSS 与字体资源：全部 200
首页文章顺序与发布时间：符合源文件日期倒序
博客首页最新记录仍为洛谷专栏文章索引；平衡树讲义显示在第二条
索引详情：81 条标题与发布时间，2 条私密标记
洛谷总链接：正确渲染
平衡树讲义路由：`/blog/treap-red-black-tree`，日期 `2026/12/05`
平衡树讲义代码与结构块：76 个
《珂学算法》8 个路由：全部 200
《珂学算法》视频 iframe：共 22 个，B 站播放器实际加载
```

本次发布前已保留数据库备份与完整代码快照。发布归档不包含 `.env`、`data/`、`backups/`、`node_modules/` 或 `.git/`，因此线上数据库和账号数据未被覆盖。

---

## 4. 哪些文件可以更新

### 常见可更新目录

```text
src/           Node/Express 路由、认证和数据库代码
views/         EJS 页面模板
public/        CSS、Canvas/浏览器 JavaScript、静态资源
content/posts/ Markdown 文章
deploy/        PM2 和 Caddy 配置模板
test/          自动化测试
docs/          文档
```

### 绝对不能放进发布归档

```text
.env
data/*.db
data/*.db-wal
data/*.db-shm
backups/*
node_modules/
.git/
SSH 私钥
API Key
管理员明文密码
```

`.env.example` 可以发布，但其中不能出现真实密码或密钥。

---

## 5. 部署前检查归档

以下以新归档路径为例：

```powershell
$archive = "C:\path\to\new-release.tar.gz"
```

### 5.1 检查文件存在与哈希

```powershell
Get-Item -LiteralPath $archive
Get-FileHash -Algorithm SHA256 -LiteralPath $archive
```

需要把哈希记录在交付信息中。

### 5.2 检查归档结构

```powershell
tar -tzf $archive
```

确认：

- 顶层是项目文件或单一的发行目录；
- 没有绝对路径；
- 没有 `../`；
- 没有 `.env`、数据库、私钥和 `node_modules`。

检查危险路径：

```powershell
tar -tzf $archive | Select-String '(^/|\.\./)'
```

检查敏感文件：

```powershell
tar -tzf $archive |
  Select-String '(^|/)\.env$|\.db($|-)|\.pem$|id_ed25519|node_modules/'
```

预期不返回任何内容。`.env.example` 允许存在。

### 5.3 检查项目配置

至少读取：

```powershell
tar -xOzf $archive ./package.json
tar -xOzf $archive ./deploy/ecosystem.config.cjs
tar -xOzf $archive ./src/server.js
```

如果归档顶层不是 `./`，需要调整后面的解压参数。

重点检查：

- `npm start` 指向正确入口；
- PM2 进程名仍为 `task-ledger`；
- 监听地址仍为 `127.0.0.1`；
- 数据库路径仍指向 `/srv/task-ledger/data/tasks.db`；
- 没有新增未知的 `postinstall` 或外部下载脚本。

---

## 6. 本地测试归档

不要只看当前工作区测试结果，要在归档解压后的独立目录测试。

```powershell
$tempRoot = Join-Path $env:TEMP ("bantmetor-release-" + [guid]::NewGuid())
New-Item -ItemType Directory -Path $tempRoot | Out-Null
tar -xzf $archive -C $tempRoot
Set-Location $tempRoot
npm ci
npm test
npm audit --omit=dev
```

全部通过后才能继续。

测试至少应覆盖：

- 首页；
- 博客列表；
- 文章详情；
- 注册和登录；
- CSRF 拒绝；
- 点赞；
- 评论；
- 评论权限；
- 数据库健康检查；
- 禁止搜索引擎抓取。

---

## 7. 只新增或修改 Markdown 文章

如果只发布 `content/posts/*.md`，这是最低风险操作。

项目每次请求都会重新读取文章，因此新增文章后不需要重启 PM2。

先确认线上现状：

```powershell
ssh -i "C:\Users\Admin\.ssh\task-ledger-hk" ubuntu@43.128.47.72 `
  "curl --fail --silent http://127.0.0.1:3000/healthz"
```

上传一个文章文件：

```powershell
scp -i "C:\Users\Admin\.ssh\task-ledger-hk" `
  ".\content\posts\new-post.md" `
  ubuntu@43.128.47.72:/srv/task-ledger/content/posts/new-post.md
```

验证：

```powershell
Invoke-WebRequest -Uri "http://43.128.47.72/blog/new-post" -TimeoutSec 15
Invoke-WebRequest -Uri "http://43.128.47.72/blog" -TimeoutSec 15
```

文章 Markdown 必须使用现有 frontmatter 格式：

```markdown
---
title: "标题"
date: "2026-12-08"
description: "摘要"
tags:
  - 笔记
featured: false
draft: false
---

正文。
```

如果是替换已有文章，先备份原文件：

```bash
cp /srv/task-ledger/content/posts/existing.md \
   /srv/task-ledger/backups/existing-$(date +%Y%m%d-%H%M%S).md
```

---

## 8. 完整代码发布

### 8.1 检查当前线上状态

```powershell
Invoke-WebRequest -Uri "http://43.128.47.72/healthz" -TimeoutSec 15
ssh -i "C:\Users\Admin\.ssh\task-ledger-hk" ubuntu@43.128.47.72 "pm2 status"
```

如果线上当前已经异常，先记录错误，不要继续覆盖。

### 8.2 服务器端备份

```bash
cd /srv/task-ledger
npm run backup
```

创建完整代码与数据快照：

```bash
stamp=$(date +%Y%m%d-%H%M%S)
mkdir -p /home/ubuntu/bantmetor-backups
tar \
  --exclude=task-ledger/node_modules \
  --exclude=task-ledger/.git \
  -czf "/home/ubuntu/bantmetor-backups/bantmetor-before-$stamp.tar.gz" \
  -C /srv task-ledger
```

记录输出的备份路径。没有成功备份时不要部署。

### 8.3 上传归档

```powershell
scp -i "C:\Users\Admin\.ssh\task-ledger-hk" `
  "C:\path\to\new-release.tar.gz" `
  ubuntu@43.128.47.72:/tmp/bantmetor-release.tar.gz
```

### 8.4 服务器试安装和测试

不要直接在线上目录解压测试。先使用临时目录：

```bash
rm -rf /tmp/bantmetor-release-test
mkdir -p /tmp/bantmetor-release-test
tar -xzf /tmp/bantmetor-release.tar.gz \
  -C /tmp/bantmetor-release-test
cd /tmp/bantmetor-release-test
npm ci --omit=dev
npm test
```

只有测试通过才继续。

### 8.5 更新线上文件

先停止 PM2，避免代码更新期间进程读取到一半新一半旧的模板：

```bash
pm2 stop task-ledger
```

解压到现有项目目录：

```bash
tar -xzf /tmp/bantmetor-release.tar.gz \
  -C /srv/task-ledger
cd /srv/task-ledger
npm ci --omit=dev
```

归档不会包含 `.env` 和数据库，因此这两个文件应继续保留。

如果新版本删除了旧文件，不要使用 `rm -rf` 清理整个目录。先检查差异，只删除明确废弃的路径。

### 8.6 重启 PM2

如果 `deploy/ecosystem.config.cjs` 没有变化：

```bash
pm2 restart task-ledger --update-env
```

如果 PM2 配置、Node 参数或环境变量加载方式变化：

```bash
pm2 delete task-ledger
pm2 start deploy/ecosystem.config.cjs
pm2 save
```

不要修改进程名 `task-ledger`，除非同步修改全部操作和监控命令。

### 8.7 健康检查

```bash
curl --fail --silent http://127.0.0.1:3000/healthz
curl --fail --silent http://127.0.0.1/ | grep -o '<title>[^<]*</title>'
curl --fail --silent http://127.0.0.1/register | grep -o '<title>[^<]*</title>'
```

预期：

```text
{"status":"ok"}
<title>越过事件视界 / Bantmetor</title>
<title>建立观测身份 / Bantmetor</title>
```

查看日志：

```bash
pm2 logs task-ledger --lines 100 --nostream
```

如果出现错误：

```bash
pm2 status
pm2 logs task-ledger --lines 200 --nostream
sudo systemctl status caddy --no-pager
sudo ss -ltnp | grep -E ':(80|443|3000)'
df -h
free -h
```

---

## 9. 公网验收

在本地 PowerShell 检查：

```powershell
$paths = @(
  "/",
  "/blog",
  "/blog/first-light",
  "/register",
  "/login",
  "/healthz"
)

foreach ($path in $paths) {
  $response = Invoke-WebRequest `
    -Uri ("http://43.128.47.72" + $path) `
    -SkipHttpErrorCheck `
    -TimeoutSec 15

  [pscustomobject]@{
    Path = $path
    Status = [int]$response.StatusCode
    Robots = $response.Headers."X-Robots-Tag"
  }
}
```

所有路径应为 200。

再用真实浏览器检查：

1. 黑洞首页正常渲染；
2. 拖动时吸积盘和粒子响应；
3. 点击“进入观测站”能进入 `/blog`；
4. 文章页面可打开；
5. 注册与登录页面可打开；
6. 手机宽度下没有横向滚动；
7. 浏览器控制台没有 JavaScript 错误。

---

## 10. Caddy 配置

线上配置：

```text
/etc/caddy/Caddyfile
```

项目模板：

```text
/srv/task-ledger/deploy/Caddyfile.ip
```

只有确实需要修改反向代理或响应头时才动 Caddy。

修改前备份：

```bash
sudo cp /etc/caddy/Caddyfile \
  /home/ubuntu/bantmetor-backups/Caddyfile-$(date +%Y%m%d-%H%M%S)
```

修改后：

```bash
sudo caddy validate --config /etc/caddy/Caddyfile
sudo systemctl reload caddy
sudo systemctl status caddy --no-pager
```

不要：

- 把 Node 改回监听 `0.0.0.0`；
- 在腾讯云防火墙重新开放 3000；
- 删除 80 端口规则；
- 未经用户确认配置域名、证书或 ICP。

当前没有 HTTPS。端口 443 当前也没有 Caddy 站点配置。

---

## 11. 环境变量和管理员

示例文件：

```text
/srv/task-ledger/.env.example
```

线上当前没有 `.env`。

如用户明确要求配置管理员，在服务器创建：

```bash
cd /srv/task-ledger
cp .env.example .env
chmod 600 .env
nano .env
```

填写：

```text
ADMIN_USERNAME=用户指定的用户名
ADMIN_PASSWORD=用户指定的强密码
SESSION_DAYS=7
```

不要自行生成并公开管理员密码，也不要把 `.env` 上传到 Git 或发布归档。

配置后使用：

```bash
pm2 delete task-ledger
pm2 start deploy/ecosystem.config.cjs
pm2 save
```

因为当前是 HTTP，必须同时提醒用户：在启用 HTTPS 前不要使用常用密码。

---

## 12. 数据备份与恢复

### 仅备份数据库

```bash
cd /srv/task-ledger
npm run backup
```

### 恢复数据库

恢复会影响用户账号、点赞和评论。未获得用户明确要求时，不要自行恢复数据库。

确认需要恢复后：

```bash
cd /srv/task-ledger
pm2 stop task-ledger
cp data/tasks.db /home/ubuntu/bantmetor-backups/tasks-before-restore-$(date +%Y%m%d-%H%M%S).db
cp backups/要恢复的文件.db data/tasks.db
rm -f data/tasks.db-wal data/tasks.db-shm
pm2 start task-ledger
curl --fail --silent http://127.0.0.1:3000/healthz
```

`rm -f data/tasks.db-wal data/tasks.db-shm` 只应在 PM2 已停止、准备整体替换数据库时执行。

### 代码回滚

完整回滚快照：

```text
/home/ubuntu/bantmetor-backups/bantmetor-before-时间.tar.gz
```

回滚步骤：

1. 先停止 PM2；
2. 将当前数据库单独备份；
3. 将快照解压到临时目录；
4. 只替换代码、模板和静态文件；
5. 保留当前 `data/` 和 `.env`；
6. 安装依赖并启动；
7. 做健康检查。

不要直接解压整个快照覆盖 `data/`，除非用户明确同意同时回滚数据库。

---

## 13. 常见失败处理

### `MODULE_NOT_FOUND`

```bash
cd /srv/task-ledger
npm ci --omit=dev
pm2 restart task-ledger
```

### PM2 显示 online，但页面 502

```bash
curl -v http://127.0.0.1:3000/healthz
pm2 logs task-ledger --lines 100 --nostream
```

### 无法写数据库

```bash
ls -ld /srv/task-ledger/data
df -h
pm2 logs task-ledger --lines 100 --nostream
```

目录所有者应为 `ubuntu`，不能通过 `chmod 777` 解决权限问题。

### 浏览器仍显示旧 CSS/JS

静态文件缓存时间为 1 小时。先做强制刷新，再确认：

```bash
curl -I http://43.128.47.72/styles.css
```

必要时在后续发布中给静态文件名增加版本号。

---

## 14. 发布完成标准

只有同时满足以下条件才算部署完成：

- 发布前备份已生成并记录路径；
- 归档本地测试通过；
- 服务器临时目录测试通过；
- `npm ci --omit=dev` 成功；
- PM2 为 `online`；
- `/healthz` 返回 `{"status":"ok"}`；
- 首页、博客、文章、注册、登录均返回 200；
- Caddy 为 `active`；
- Node 仍只监听 `127.0.0.1:3000`；
- 数据库和 `.env` 没有被覆盖；
- 公网浏览器检查无 JavaScript 错误；
- 交付信息中记录了归档 SHA-256 和备份路径。
