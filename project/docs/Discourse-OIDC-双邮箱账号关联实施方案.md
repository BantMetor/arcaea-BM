# Discourse OIDC 双邮箱账号关联实施方案

> 适用场景：旧 Discourse 账号使用邮箱 A，新 authentik 账号使用邮箱 B，两个邮箱都属于同一个人；希望最终仍登录旧 Discourse 账号，并尽量实现后续自动登录。  
> 适用角色：Discourse 管理员、服务器运维人员。  
> 文档日期：2026-12-10。

## 1. 目标与安全边界

最终目标是建立一条可信映射：

```text
旧 Discourse user_id  <->  authentik 用户稳定 sub
```

映射建立后，用户继续使用 authentik 登录，Discourse 会根据 OIDC 的 `sub` 自动进入旧账号。之后不需要再次人工关联。

不能直接根据以下信息自动判断两个账号属于同一人：

- 两个邮箱是否都“看起来像本人”；
- 两个用户名是否相同；
- 两个姓名是否相同。

系统必须拿到一种可信证明：

1. 用户能够登录旧 Discourse 账号；或
2. 用户能够接收旧邮箱的确认邮件；或
3. 管理员经过审核后建立明确的 `user_id <-> sub` 映射。

本文不采用“按用户名自动接管旧账号”的方案。

## 2. 成功标准

完成后必须同时满足：

- `user_associated_accounts.provider_name = 'oidc'`；
- `provider_uid` 等于该 authentik 用户的真实 `sub`；
- `user_id` 等于拥有历史帖子的旧 Discourse 用户 ID；
- 用户使用 authentik 登录后进入旧用户名；
- 旧帖子、私信、等级和历史记录仍属于同一个用户；
- 没有创建重复的 OIDC 关联；
- 没有意外改写旧邮箱、用户名或姓名。

## 3. 操作前准备

需要准备好：

- 服务器 SSH 权限；
- Discourse 管理员权限；
- authentik 管理员权限；
- 旧 Discourse 用户 ID；
- 旧 Discourse 用户名；
- 旧邮箱 A；
- authentik 用户邮箱 B；
- authentik 用户的稳定 OIDC `sub`；
- 变更窗口和回滚负责人。

本方案使用以下占位符：

```text
<服务器IP>
<LEGACY_USER_ID>
<LEGACY_USERNAME>
<AUTHENTIK_SUB>
<APPROVER>
```

实际执行时必须替换成真实值。

## 4. 确认 Discourse 部署方式

### 4.1 官方 Docker 部署

登录服务器：

```bash
ssh root@<服务器IP>
```

查看容器：

```bash
sudo docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
```

进入官方安装目录：

```bash
cd /var/discourse
```

进入 Discourse 应用容器：

```bash
sudo ./launcher enter app
```

进入 Rails 工作目录：

```bash
cd /var/www/discourse
```

后面的 `rails runner` 命令都在该容器和目录中执行。

退出容器：

```bash
exit
```

### 4.2 源码或非官方 Docker 部署

先定位真实 Rails 目录。常见位置：

```bash
test -f /var/www/discourse/config/database.yml && echo /var/www/discourse
```

进入真实目录后执行：

```bash
cd /var/www/discourse
export RAILS_ENV=production
```

如果 Discourse 安装在别的路径，应替换为实际路径。

## 5. 完整备份

### 5.1 官方 Docker

在宿主机执行：

```bash
cd /var/discourse
sudo ./launcher enter app
discourse backup
exit
```

检查备份文件：

```bash
sudo ls -lh /var/discourse/shared/standalone/backups/default/
```

如果当前版本没有 `discourse backup` 命令，使用管理员页面：

```text
管理 -> 备份 -> 立即备份
```

至少确认生成了一份新的 `.tar.gz` 备份，并记录文件名。

### 5.2 源码部署

查看可用的备份任务：

```bash
cd /var/www/discourse
RAILS_ENV=production bundle exec rake -T | grep -i backup
```

如果存在 `backup:create`：

```bash
RAILS_ENV=production bundle exec rake backup:create
```

备份尚未完成时，不要继续后续写操作。

## 6. 检查当前 OIDC 设置

进入 Discourse 容器和 Rails 目录：

```bash
cd /var/discourse
sudo ./launcher enter app
cd /var/www/discourse
```

执行只读检查：

```bash
RAILS_ENV=production bundle exec rails runner '
keys = %w[
  openid_connect_enabled
  openid_connect_match_by_email
  openid_connect_overrides_email
  openid_connect_allow_association_change
  openid_connect_email_verified_claim_fallback
  auth_overrides_email
  enable_local_logins
]

keys.each do |key|
  puts "#{key}=#{SiteSetting.public_send(key)}"
end
'
```

迁移期间的推荐值：

```text
openid_connect_enabled=true
openid_connect_match_by_email=true
openid_connect_overrides_email=false
openid_connect_allow_association_change=true
auth_overrides_email=false
enable_local_logins=true
```

关于 `openid_connect_email_verified_claim_fallback`：

- 最好由 authentik 明确签发可信的 `email_verified=true`；
- 不建议为完成迁移而无条件信任未经验证的邮箱；
- 是否开启 fallback，应由管理员根据身份源可信度决定。

## 7. 修改迁移期间的设置

优先通过管理员页面修改：

```text
Discourse 管理端 -> 设置 -> 搜索 openid_connect
```

需要对应以下设置键：

| 设置键 | 迁移期间建议 |
|---|---|
| `openid_connect_match_by_email` | 开启 |
| `openid_connect_overrides_email` | 关闭 |
| `openid_connect_allow_association_change` | 开启 |
| `auth_overrides_email` | 关闭 |
| `enable_local_logins` | 开启 |

如果必须使用命令行，可在确认环境后执行：

```bash
RAILS_ENV=production bundle exec rails runner '
SiteSetting.openid_connect_match_by_email = true
SiteSetting.openid_connect_overrides_email = false
SiteSetting.openid_connect_allow_association_change = true
SiteSetting.auth_overrides_email = false
SiteSetting.enable_local_logins = true

puts "OIDC migration settings applied"
'
```

注意：

- `openid_connect_allow_association_change` 主要用于迁移期间；
- 如果站点关闭本地登录且只有 OIDC 一种认证方式，部分版本可能无法显示自助连接入口；
- 完成全部迁移后，应重新评估是否关闭账号关联变更和本地登录。

## 8. 方案一：用户自助关联旧账号

这是单账号或少量账号的首选方案。

### 8.1 前提

以下任一条件成立：

- 用户仍知道旧 Discourse 密码；
- 用户能够接收旧邮箱 A 的邮件；
- 管理员能够通过其他已经验证的方式确认旧账号所有权。

### 8.2 用户操作

1. 打开论坛：

   ```text
   https://bbs.scumaker.org/
   ```

2. 使用旧账号和旧密码登录。

3. 如果忘记密码，打开：

   ```text
   https://bbs.scumaker.org/password-reset
   ```

4. 向旧邮箱 A 发送重置邮件。

5. 登录旧账号后，打开用户设置：

   ```text
   用户设置 -> 安全 / 账户 -> 已关联账号
   ```

6. 找到 OIDC 或 authentik，点击“连接”。

7. 在 `auth.scumaker.org` 使用邮箱 B 登录。

8. 返回 Discourse，确认关联成功。

9. 退出后重新登录，确认进入旧用户名。

### 8.3 备用入口

用户也可以先发起 OIDC 登录。如果页面显示新用户注册界面，查找类似以下入口：

```text
已经有账号？登录并关联
Already have an account? Log In
```

点击后使用旧账号登录，将当前 OIDC 身份绑定到旧用户。

## 9. 方案二：管理员审核后批量映射

适用于用户较多、两套邮箱不同、无法逐个手动点击的场景。

### 9.1 获取真实的 authentik `sub`

如果该用户曾经通过 OIDC 登录过 Discourse，可以查看现有关联记录：

```bash
RAILS_ENV=production bundle exec rails runner '
UserAssociatedAccount.where(provider_name: "oidc").find_each do |account|
  puts({
    id: account.id,
    user_id: account.user_id,
    username: account.user&.username,
    provider_uid: account.provider_uid,
    email: account.info["email"]
  }.to_json)
end
'
```

其中的 `provider_uid` 就是 Discourse 实际保存的 authentik OIDC `sub`。

如果还没有关联记录，应从 authentik 用户资料或 ID Token 中取得真实 `sub`。不要用用户名、邮箱或姓名代替。

### 9.2 准备审核映射表

在宿主机的标准共享目录创建：

```text
/var/discourse/shared/standalone/oidc-map.csv
```

内容：

```csv
legacy_user_id,legacy_username,authentik_sub,approved_by,approved_at
123,old-user,a1b2c3,admin-a,2026-12-10T10:00:00+08:00
```

限制文件权限：

```bash
sudo chmod 600 /var/discourse/shared/standalone/oidc-map.csv
```

在标准 Docker 安装中：

```text
宿主机：/var/discourse/shared/standalone/oidc-map.csv
容器内：/shared/oidc-map.csv
```

### 9.3 创建批量关联脚本

在宿主机执行：

```bash
sudo tee /var/discourse/shared/standalone/link_oidc_map.rb >/dev/null <<'RUBY'
require "json"
require "csv"

path = ENV.fetch("MAP_FILE")
apply = ENV["APPLY"] == "1"
allow_move = ENV["ALLOW_MOVE"] == "1"

stats = Hash.new(0)
errors = []

CSV.foreach(path, headers: true).with_index(2) do |row, line_no|
  begin
    legacy_id = Integer(row.fetch("legacy_user_id"))
    legacy_username = row.fetch("legacy_username").strip
    provider_uid = row.fetch("authentik_sub").strip
    approved_by = row.fetch("approved_by").strip
    approved_at = row.fetch("approved_at").strip

    raise "legacy_username 为空" if legacy_username.empty?
    raise "authentik_sub 为空" if provider_uid.empty?
    raise "缺少审核管理员" if approved_by.empty?
    raise "缺少审核时间" if approved_at.empty?

    user = User.find_by!(id: legacy_id)
    unless user.username.casecmp?(legacy_username)
      raise "用户名不一致：数据库=#{user.username}，映射表=#{legacy_username}"
    end

    association = UserAssociatedAccount.find_or_initialize_by(
      provider_name: "oidc",
      provider_uid: provider_uid
    )

    if association.persisted? && association.user_id == user.id
      stats[:unchanged] += 1
      puts JSON.generate(
        line: line_no,
        action: "unchanged",
        user_id: user.id,
        username: user.username,
        provider_uid: provider_uid
      )
      next
    end

    if association.persisted? &&
       association.user_id.present? &&
       association.user_id != user.id
      unless allow_move
        raise "该 sub 已绑定到 user_id=#{association.user_id}；需要人工确认并设置 ALLOW_MOVE=1"
      end
    end

    other = UserAssociatedAccount
      .where(provider_name: "oidc", user_id: user.id)
      .where.not(id: association.id)
      .first

    if other
      raise "目标用户已存在另一条 OIDC 绑定：association_id=#{other.id}"
    end

    stats[:to_link] += 1

    unless apply
      puts JSON.generate(
        line: line_no,
        action: "dry_run_link",
        old_user_id: association.user_id,
        target_user_id: user.id,
        username: user.username,
        provider_uid: provider_uid
      )
      next
    end

    ActiveRecord::Base.transaction do
      association.user = user
      association.info ||= {}
      association.credentials ||= {}
      association.extra ||= {}
      association.last_used = Time.zone.now
      association.save!
    end

    stats[:linked] += 1

    puts JSON.generate(
      line: line_no,
      action: "linked",
      user_id: user.id,
      username: user.username,
      provider_uid: provider_uid,
      approved_by: approved_by,
      approved_at: approved_at
    )
  rescue StandardError => e
    errors << {
      line: line_no,
      error: e.message
    }
  end
end

puts JSON.pretty_generate(
  stats: stats,
  errors: errors
)

exit 1 if errors.any?
RUBY
```

### 9.4 执行 dry-run

```bash
cd /var/discourse
sudo ./launcher enter app
cd /var/www/discourse

APPLY=0 \
ALLOW_MOVE=0 \
MAP_FILE=/shared/oidc-map.csv \
RAILS_ENV=production \
bundle exec rails runner /shared/link_oidc_map.rb
```

必须检查输出中的：

- `target_user_id`；
- `username`；
- `provider_uid`；
- `errors`。

存在任何错误时，不要执行正式写入。

### 9.5 执行正式映射

```bash
APPLY=1 \
ALLOW_MOVE=0 \
MAP_FILE=/shared/oidc-map.csv \
RAILS_ENV=production \
bundle exec rails runner /shared/link_oidc_map.rb
```

### 9.6 验证单条映射

```bash
RAILS_ENV=production bundle exec rails runner '
legacy_id = 123
uid = "a1b2c3"

user = User.find(legacy_id)
association = UserAssociatedAccount.find_by(
  provider_name: "oidc",
  provider_uid: uid
)

puts({
  legacy_user_exists: !user.nil?,
  legacy_user_id: user&.id,
  legacy_username: user&.username,
  association_id: association&.id,
  association_user_id: association&.user_id,
  provider_uid: association&.provider_uid,
  is_correct: association&.user_id == legacy_id
}.to_json)
'
```

必须看到：

```json
"is_correct":true
```

随后让用户退出，再使用 authentik 邮箱 B 登录，确认进入旧用户名。

## 10. 修复已经绑定到错误账号的情况

假设：

```text
旧账号 user_id = 123
错误新账号 user_id = 456
authentik sub 当前绑定到 456
```

### 10.1 只读检查

```bash
RAILS_ENV=production bundle exec rails runner '
uid = "a1b2c3"

association = UserAssociatedAccount.find_by(
  provider_name: "oidc",
  provider_uid: uid
)

old_user = User.find_by(id: 123)
new_user = User.find_by(id: 456)

puts({
  association_id: association&.id,
  association_user_id: association&.user_id,
  old_user: old_user && {
    id: old_user.id,
    username: old_user.username,
    post_count: Post.where(user_id: old_user.id).count,
    topic_count: Topic.where(user_id: old_user.id).count
  },
  new_user: new_user && {
    id: new_user.id,
    username: new_user.username,
    post_count: Post.where(user_id: new_user.id).count,
    topic_count: Topic.where(user_id: new_user.id).count
  }
}.to_json)
'
```

### 10.2 先 dry-run 移动绑定

```bash
APPLY=0 \
ALLOW_MOVE=1 \
MAP_FILE=/shared/oidc-map.csv \
RAILS_ENV=production \
bundle exec rails runner /shared/link_oidc_map.rb
```

确认 `target_user_id` 是旧账号。

### 10.3 正式移动绑定

```bash
APPLY=1 \
ALLOW_MOVE=1 \
MAP_FILE=/shared/oidc-map.csv \
RAILS_ENV=production \
bundle exec rails runner /shared/link_oidc_map.rb
```

### 10.4 检查重复账号内容

```bash
RAILS_ENV=production bundle exec rails runner '
user = User.find_by(id: 456)

puts({
  user_id: user&.id,
  username: user&.username,
  posts: user ? Post.where(user_id: user.id).count : nil,
  topics: user ? Topic.where(user_id: user.id).count : nil
}.to_json)
'
```

如果新账号没有内容，可以确认后停用或删除。

如果新账号也有内容，优先使用 Discourse 管理端的“合并用户”。合并前必须备份，并确认保留哪个 user ID。

## 11. 迁移完成后的设置

全部用户完成关联后，建议关闭自助关联变更：

```bash
RAILS_ENV=production bundle exec rails runner '
SiteSetting.openid_connect_allow_association_change = false
puts "association changes disabled"
'
```

是否关闭本地登录按站点政策决定。关闭前必须确认：

- 全部管理员都已关联 authentik；
- 至少保留一个紧急恢复入口；
- 所有目标用户都已验证；
- 没有未处理的重复账号或错误关联；
- 已有新备份。

## 12. 回滚原则

### 12.1 设置回滚

出现问题时先恢复设置：

```bash
RAILS_ENV=production bundle exec rails runner '
SiteSetting.openid_connect_allow_association_change = false
SiteSetting.enable_local_logins = true
puts "emergency access preserved"
'
```

不要在所有管理员都不能登录时关闭本地登录。

### 12.2 错误关联回滚

对于单条错误映射，先 dry-run，再根据审核结果执行：

```bash
APPLY=0 \
ALLOW_MOVE=1 \
MAP_FILE=/shared/oidc-map.csv \
RAILS_ENV=production \
bundle exec rails runner /shared/link_oidc_map.rb
```

不要直接运行 SQL 修改 `user_associated_accounts`。

### 12.3 严重故障

严重故障时：

1. 停止继续执行批量脚本；
2. 保留当前日志和 CSV；
3. 关闭自助关联；
4. 恢复本地登录；
5. 必要时恢复数据库备份。

## 13. 最终检查清单

- [ ] 已备份数据库和管理员配置。
- [ ] 已确认官方 Docker 或源码部署路径。
- [ ] 已检查 OIDC 设置实际值。
- [ ] 已确认旧邮箱 A 或旧密码仍可证明账号所有权。
- [ ] 已确认 authentik 用户的真实 `sub`。
- [ ] 已确认旧 Discourse 的 `user_id` 和用户名。
- [ ] 批量映射先执行过 `APPLY=0`。
- [ ] dry-run 没有用户名、sub 或关联冲突。
- [ ] 正式写入后能看到 `is_correct:true`。
- [ ] 用户实际使用 authentik 登录后进入旧账号。
- [ ] 旧帖子、私信、等级仍然存在。
- [ ] 没有重复 OIDC 关联。
- [ ] 邮箱 A 没有被意外覆盖。
- [ ] 完成后已关闭不必要的临时设置。

## 14. 结论

两个邮箱属于同一个人时，不应让服务器仅凭字符串猜测。最安全的自动化方式是：

1. 用户登录旧账号完成一次自助关联；或
2. 管理员审核并生成 `legacy_user_id <-> authentik_sub` 映射；
3. 批量脚本先 dry-run，再建立关联；
4. 关联完成后，后续登录按 `sub` 自动进入旧账号。

这样既保留了旧账号历史，也避免按用户名或相似邮箱自动接管带来的安全风险。
