# Bantmetor 服务器备份

本目录来自 `2026-12-08 10:17:47` 的服务器快照。公开仓库只保存可安全共享的
源码、内容、部署配置和操作脚本；运行数据与凭据必须单独私密备份。

## 已纳入 Git

- `project/`：Bantmetor 站点源码、页面、文章、测试、脚本、实验室配置和
  非敏感部署文档。
- `system/Caddyfile`：站点入口的反向代理与安全响应头配置。
- `system/ecosystem.config.cjs`：已移除会话信息和真实密钥的 PM2 配置模板。
- `arcaea-public-deployment/`：Arcaea 公网服务端的 Compose、配置模板、脚本与
  交接文档。

`project/.gitignore` 会继续排除其依赖目录、数据库和本地环境文件。

## 仅保留本地或私密备份

- `database/tasks.db*`：站点任务和用户相关的 SQLite 运行数据。
- `project/backups/*.db`：SQLite 历史快照。
- `system/pm2-dump.json`：包含 SSH 连接来源、端口和完整进程环境。
- `.env`、`secrets/`、API Token、Session Secret、管理员密码和账号资料。
- `*.keystore`、`*.jks`、SSH 私钥和无线调试配对信息。
- `project/lab/browser-test/node_modules/`：可从锁文件重新安装的依赖。

## 不纳入普通 Git 的资源

- `arcaea-client-work/output/*.apk`：最终 APK 约 2.6 GB。
- `arcaea-client-work/output/*.zip`：服务端下载曲库约 753 MB。
- `to-do-songs/`：歌曲、谱面、音频和封面，约 1.45 GB。
- `bg.zip`：约 216 MB 的游戏资源归档。

这些文件超过 GitHub 普通 Git 的 100 MB 单文件限制，也包含有独立版权或
安全风险的运行资源。发布时应使用私密对象存储、GitHub Release 的合理资产
或带访问控制的制品库。

## 恢复顺序

1. 复制 `project/`，根据 `project/.env.example` 在服务器上重新创建 `.env`。
2. 运行 `npm ci` 和 `npm test`，再将运行数据恢复到私密目录。
3. 使用 `system/Caddyfile` 配置反向代理，并按服务器实际路径调整
   `system/ecosystem.config.cjs`。
4. 通过私密渠道恢复数据库、`secrets/` 和密钥，再启动服务。
5. 对照 `arcaea-public-deployment/HANDOFF.md` 恢复 Arcaea 服务端。

任何被排除的数据库、密钥和资源都不在本公开仓库中，因此仅靠克隆仓库不能
恢复完整生产状态。
