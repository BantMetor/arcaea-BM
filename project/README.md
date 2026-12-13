# Bantmetor

一座带交互天体入口的个人记录站。默认使用黑色黑洞，也可以切换为暖白浅色与橙黄日面；首页使用 Canvas 绘制吸积盘、光子环、星场和鼠标粒子拖尾。游客可以阅读全部公开记录，注册用户可以对文章点赞和评论。

![黑洞入口](artifacts/blog-redesign/landing-canvas2d.png)

![博客首页](artifacts/blog-redesign/blog-desktop.png)

## 页面

- `/`：交互黑洞入口
- `/blog`：文章列表与标签筛选
- `/blog/:slug`：GFM Markdown、KaTeX 公式、目录和阅读进度
- `/archive`：按年份与标签归档
- `/about`：站点介绍
- `/login`：登录
- `/register`：公开注册
- `/healthz`：服务健康检查

## 账号与互动

- 未登录：阅读全部文章，不显示评论输入框和点赞按钮。
- 已登录：每篇文章可点赞或取消点赞，每篇每账号只计一次。
- 已登录：可发表最长 1000 个字符的评论，并移除自己的评论。
- 管理员：可移除任何用户的评论，但没有文章编辑后台。
- 游客注册后可立即使用，无需邮件验证。

文章内容仍来自 `content/posts/*.md`。Markdown 支持 GFM 表格与代码块，LaTeX 支持 `$...$`、`$$...$$`、`\(...\)` 和 `\[...\]`；互动数据保存在 SQLite。

## 配置管理员

复制配置：

```powershell
Copy-Item .env.example .env
```

在 `.env` 中设置：

```text
ADMIN_USERNAME=你的管理员用户名
ADMIN_PASSWORD=至少十个字符的强密码
SESSION_DAYS=7
```

应用启动时会创建管理员，或者同步该管理员的最新密码。密码使用 Node.js `scrypt` 哈希后存入数据库，`.env` 不提交 Git。

如果未配置管理员，普通注册、点赞和评论仍可使用，但没有人能跨账号移除评论。

> 当前线上入口仍是 HTTP。HTTP 只能用于内部测试；不要在未启用 HTTPS 时公开邀请他人注册或使用常用密码。

## 本地运行

```powershell
cd C:\Users\Admin\Desktop\研讨课论文要求\node-task-app
npm install
npm run dev
```

浏览器打开 <http://localhost:3000>。入口动画位于首页，博客正文可直接通过 `/blog` 访问。

注册一个账号后即可测试点赞和评论。会话 Cookie 为 HttpOnly、SameSite=Lax，在 HTTPS 下会自动添加 Secure 标记。

## 添加文章

在 `content/posts/` 新建 `.md` 文件，文件名会成为 URL：

```text
content/posts/my-note.md -> /blog/my-note
```

文件头格式：

```markdown
---
title: "文章标题"
date: "2026-12-08"
description: "列表页摘要"
tags:
  - 笔记
featured: false
draft: false
---

从这里开始写正文。
```

标题、日期、摘要、标签和正文会自动进入列表、归档、文章目录与阅读时间计算。草稿设置 `draft: true` 后不会显示。

## 视觉与交互

- 入口和博客共用深色、暖金色、冷蓝色和细线体系
- 页面区块不使用圆角卡片，只有确实需要的元素使用小圆角
- 文章列表采用纵向编排与横线分隔，不使用卡片网格
- 手机降低粒子数量并调整黑洞位置
- 支持键盘进入、`prefers-reduced-motion` 和直接访问 `/blog`
- Canvas 不可用时仍有可读的深色 CSS 背景和进入链接

## 测试

```powershell
npm test
```

测试覆盖入口、博客列表、文章、标签、归档、关于页、404、健康检查和隐私响应头。

## 搜索与访问

页面返回 `X-Robots-Tag: noindex, nofollow`，并提供禁止抓取的 `robots.txt`。这只能降低被搜索引擎收录的概率，不能限制知道 IP 的人访问。

认证与互动已包含：

- 密码哈希；
- 数据库会话；
- HttpOnly Cookie；
- CSRF 表单令牌；
- 登录失败次数限制；
- 评论长度和发送频率限制；
- EJS 自动转义和参数化 SQL；
- 本人/管理员评论移除权限。

生产配置位于 `deploy/`。新 Agent 接手发布时，先阅读
[新 Agent 部署交接说明](docs/新Agent部署交接说明.md)；云服务器背景操作见
[部署手册](docs/部署手册.md)。
