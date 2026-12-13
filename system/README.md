# 系统运行配置

`Caddyfile` 是公开可审阅的入口代理配置。

`ecosystem.config.cjs` 是根据服务器 PM2 进程重建的无密钥配置模板。原
`pm2-dump.json` 不应提交到 GitHub，因为其中包含 SSH 连接地址、端口和完整
进程环境。应用密钥应通过服务器上的 `.env` 或 PM2 Secret 注入。
