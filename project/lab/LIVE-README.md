# Discourse + authentik 练习环境

## 地址

- 论坛：<https://bbs.43-128-47-72.sslip.io>
- 认证中心：<https://auth.43-128-47-72.sslip.io>
- 测试邮箱：<https://mail.43-128-47-72.sslip.io>

## 预置账号

### 旧 Discourse 账号

- 用户名：`legacyuser`
- 邮箱：`legacy@example.test`
- 角色：管理员

### authentik OIDC 账号

- 用户名：`oidcuser`
- 邮箱：`auth@example.test`

### authentik 管理后台

- 用户名：`akadmin`
- 邮箱：`admin@example.test`

所有随机密码保存在服务器：

```bash
sudo cat /opt/scumaker-lab/credentials.txt
```

## 建议练习流程

1. 打开论坛，用 `legacyuser` 和本地密码登录。
2. 进入 `Preferences → Account`。
3. 在 `Associated Accounts` 中找到 `OpenID Connect`，点击 `Connect`。
4. 使用 authentik 的 `oidcuser` 登录并确认。
5. 退出论坛，再打开无痕窗口。
6. 只使用 `with OpenID Connect` 登录。
7. 确认最终进入的仍然是 `legacyuser`，user ID 为 `1`。

## 当前配置

- Discourse OpenID Connect：开启
- 本地密码登录：开启
- 按邮箱匹配：开启
- OIDC 覆盖邮箱：关闭
- 账号自助关联：开启
- OIDC Provider：`Discourse`
- Application slug：`discourse`
- 测试邮件：只进入 Mailpit，不会发送到外网

## 运维命令

```bash
cd /opt/scumaker-lab
sudo docker compose ps
sudo docker compose logs -f discourse
sudo docker compose logs -f authentik-server authentik-worker
sudo docker compose restart discourse
sudo docker compose down
sudo docker compose up -d
```

当前服务器只有 2 GB 内存，系统已增加 4 GB 实验 Swap。适合单用户练习，不适合多用户生产使用。
