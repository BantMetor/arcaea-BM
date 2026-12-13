# Discourse OIDC 双邮箱账号关联实施方案（逐条注解版）

> 本文是《Discourse-OIDC-双邮箱账号关联实施方案.md》的注解副本。  
> 操作顺序与可执行版一致，但会解释每一步为什么做、命令在哪里执行、每个参数和关键代码分别代表什么。  
> 适用场景：旧 Discourse 账号使用邮箱 A，新 authentik 账号使用邮箱 B，两个邮箱都属于同一个人。  
> 文档日期：2026-12-10。

## 1. 先理解目标

### 1.1 这一步的作用

在开始操作前，需要先明确最终要建立什么关系。

目标不是“把两个邮箱强行合并成一个”，而是建立：

```text
旧 Discourse user_id  <->  authentik 用户的稳定 sub
```

这条关系告诉 Discourse：

> 以后看到某个 authentik `sub`，就把它当作旧 Discourse `user_id` 对应用户本人。

关联建立后，用户继续使用 authentik 邮箱 B 登录，Discourse 会直接进入旧账号，历史帖子、私信和等级都由旧 `user_id` 管理。

### 1.2 为什么不能仅靠两个邮箱自动判断

服务器只能看到一个 OIDC 邮箱声明，例如 B。它并不知道旧账号邮箱 A 是否属于同一个自然人。

如果允许系统按以下逻辑自动认领：

```text
用户名相似
姓名相似
邮箱看起来像同一个人
    -> 自动绑定旧账号
```

攻击者只要修改 authentik 用户名或姓名，就可能尝试接管旧账号。

因此必须采用以下任一可信证明：

1. 用户能登录旧 Discourse 账号；
2. 用户能接收旧邮箱 A 的验证或重置邮件；
3. 管理员审核并明确批准 `legacy_user_id <-> authentik_sub` 映射。

## 2. 成功标准

### 2.1 这一步的作用

先定义验收条件，避免出现“看起来能登录，但实际上绑定了错误账号”。

完成后必须检查：

- `provider_name` 是 `oidc`；
- `provider_uid` 是该 authentik 用户的真实 `sub`；
- `user_id` 是拥有历史内容的旧 Discourse 用户；
- 用户使用 authentik 登录后显示旧用户名；
- 旧帖子、私信、等级和阅读记录仍然存在；
- 没有生成第二条 OIDC 关联；
- 旧邮箱 A 没有被意外覆盖。

## 3. 操作准备

### 3.1 这一步的作用

准备所有必需信息，避免执行到一半才发现缺少 `sub` 或旧用户 ID。

需要：

- 服务器 SSH 权限；
- Discourse 管理员权限；
- authentik 管理员权限；
- 旧 Discourse 用户 ID；
- 旧 Discourse 用户名；
- 旧邮箱 A；
- authentik 邮箱 B；
- authentik 用户的 OIDC `sub`；
- 变更负责人、复核人和回滚负责人。

本文使用以下占位符：

```text
<服务器IP>
<LEGACY_USER_ID>
<LEGACY_USERNAME>
<AUTHENTIK_SUB>
<APPROVER>
```

占位符只是示例，执行命令前必须替换，不能原样运行。

## 4. 确认服务器部署方式

### 4.1 这一步的作用

Discourse 可能由官方 Docker 安装，也可能由源码、非官方 Docker 或托管平台运行。不同部署方式进入 Rails 环境的方法不同。

### 4.2 登录服务器

```bash
ssh root@<服务器IP>
```

命令说明：

- `ssh`：建立加密远程终端连接；
- `root`：使用 root 用户登录；
- `<服务器IP>`：实际服务器地址，必须替换；
- 登录后执行的所有宿主机命令都发生在这台服务器上。

如果组织不允许直接使用 root，可改用具有 sudo 权限的运维账号。

### 4.3 查看 Docker 容器

```bash
sudo docker ps --format 'table {{.Names}}\t{{.Image}}\t{{.Status}}'
```

命令说明：

- `sudo`：以管理员权限执行；
- `docker ps`：列出正在运行的容器；
- `--format`：自定义输出格式；
- `{{.Names}}`：容器名；
- `{{.Image}}`：镜像名；
- `{{.Status}}`：运行状态；
- `\t`：列之间的制表符。

官方 Discourse Docker 通常能看到名为 `app` 的容器。

### 4.4 进入官方安装目录

```bash
cd /var/discourse
```

命令说明：

- `cd`：切换当前目录；
- `/var/discourse`：官方一键安装器通常所在目录；
- 该目录中有 `launcher` 脚本和 `shared` 持久化目录。

如果目录不存在，说明 Discourse 不是这里安装的官方 Docker，不要继续照抄。

### 4.5 进入应用容器

```bash
sudo ./launcher enter app
```

命令说明：

- `./launcher`：执行当前目录下的 Discourse 启动/管理脚本；
- `enter`：进入正在运行的容器；
- `app`：官方安装中默认的 Web 应用容器名。

进入后，命令提示符会变成容器内环境，不再直接操作宿主机。

### 4.6 进入容器内 Rails 目录

```bash
cd /var/www/discourse
```

命令说明：

- 这是 Discourse 容器内代码和 Rails 程序所在目录；
- 后续 `bundle exec rails runner` 必须在这里执行；
- 在这个目录中 Rails 才能加载正确的 Gemfile 和配置。

### 4.7 退出容器

```bash
exit
```

命令说明：

- `exit` 结束当前容器内 shell；
- 会回到宿主机 shell；
- 不会停止 Discourse 容器。

### 4.8 源码部署确认

```bash
test -f /var/www/discourse/config/database.yml && echo /var/www/discourse
```

命令说明：

- `test -f 文件`：检查该路径是否是存在的普通文件；
- `&&`：只有前一条命令成功时才执行后面命令；
- `echo /var/www/discourse`：存在时输出目录；
- 该命令用于确认 Rails 安装位置。

进入确认后的目录：

```bash
cd /var/www/discourse
```

设置生产环境：

```bash
export RAILS_ENV=production
```

命令说明：

- `export`：设置当前 shell 的环境变量；
- `RAILS_ENV=production`：告诉 Rails 使用生产配置和生产数据库；
- 不设置可能导致 Rails 读取 development 配置或连接错误数据库。

## 5. 完整备份

### 5.1 这一步的作用

后面的操作会修改 `user_associated_accounts` 中的 OIDC 关联。虽然操作范围有限，但仍必须准备可恢复点。

### 5.2 官方 Docker 备份命令

```bash
cd /var/discourse
```

作用：回到宿主机上的官方安装目录。

```bash
sudo ./launcher enter app
```

作用：进入运行 Discourse 的应用容器。

```bash
discourse backup
```

作用：调用 Discourse 内部备份工具，备份数据库和相关应用数据。

```bash
exit
```

作用：退出容器。

检查备份：

```bash
sudo ls -lh /var/discourse/shared/standalone/backups/default/
```

命令说明：

- `ls`：列出文件；
- `-l`：显示权限、大小、时间和文件名；
- `-h`：以 KB、MB、GB 等易读单位显示；
- `/var/discourse/shared/standalone/backups/default/`：官方 Docker 默认备份目录。

必须确认生成了新的 `.tar.gz` 文件。只看到旧文件不算本次备份成功。

### 5.3 管理员页面备份

如果命令行备份工具不存在，使用：

```text
管理 -> 备份 -> 立即备份
```

作用：让 Discourse 后台执行同一类完整备份。

### 5.4 源码部署查看备份任务

```bash
RAILS_ENV=production bundle exec rake -T | grep -i backup
```

命令说明：

- `RAILS_ENV=production`：使用生产环境；
- `bundle exec`：通过项目锁定的 Ruby Gem 版本执行；
- `rake -T`：列出 Rake 任务；
- `|`：把前一条命令输出传给后一条；
- `grep -i backup`：忽略大小写筛选包含 `backup` 的行。

只有确认存在 `backup:create` 后才执行：

```bash
RAILS_ENV=production bundle exec rake backup:create
```

命令说明：

- 运行 Discourse 的备份创建任务；
- 执行期间不要退出或重启容器；
- 结束后应检查备份目录和日志。

## 6. 检查当前 OIDC 设置

### 6.1 这一步的作用

先读取实际设置，不能仅根据默认值推断当前生产配置。

### 6.2 进入 Rails 环境

```bash
cd /var/discourse
sudo ./launcher enter app
cd /var/www/discourse
```

三条命令分别完成：

1. 进入官方安装目录；
2. 进入应用容器；
3. 进入容器内 Rails 目录。

### 6.3 只读检查脚本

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

逐部分解释：

- `rails runner`：在不进入交互式 Rails console 的情况下执行一段 Ruby 代码；
- `keys = %w[...]`：创建一个字符串数组，每个值都是一个设置键；
- `keys.each`：遍历数组；
- `do |key|`：把当前设置键放入 `key`；
- `SiteSetting.public_send(key)`：动态读取 Discourse 后台设置；
- `puts`：输出结果；
- `#{...}`：Ruby 字符串插值。

设置含义：

| 设置 | 作用 |
|---|---|
| `openid_connect_enabled` | 是否启用 OIDC |
| `openid_connect_match_by_email` | 是否允许用可信邮箱匹配旧用户 |
| `openid_connect_overrides_email` | OIDC 登录是否覆盖论坛邮箱 |
| `openid_connect_allow_association_change` | 是否允许用户连接或解除外部账号 |
| `openid_connect_email_verified_claim_fallback` | Provider 未提供验证状态时是否按已验证处理 |
| `auth_overrides_email` | 全局认证是否覆盖论坛邮箱 |
| `enable_local_logins` | 是否允许本地密码登录 |

## 7. 修改迁移期间设置

### 7.1 这一步的作用

为旧账号认领和自助关联创建安全窗口，同时避免 OIDC 登录覆盖旧论坛邮箱。

### 7.2 后台界面方式

打开：

```text
Discourse 管理端 -> 设置 -> 搜索 openid_connect
```

优点：

- 有中文说明和开关；
- 减少手输设置键出错；
- 更容易让第二个人复核。

建议值：

| 设置 | 迁移期间 |
|---|---|
| `openid_connect_match_by_email` | 开启 |
| `openid_connect_overrides_email` | 关闭 |
| `openid_connect_allow_association_change` | 开启 |
| `auth_overrides_email` | 关闭 |
| `enable_local_logins` | 开启 |

### 7.3 命令行方式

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

逐行说明：

- `SiteSetting.openid_connect_match_by_email = true`：允许可信邮箱匹配旧用户；
- `SiteSetting.openid_connect_overrides_email = false`：不在每次 OIDC 登录时覆盖论坛邮箱；
- `SiteSetting.openid_connect_allow_association_change = true`：允许迁移期连接或解除 OIDC；
- `SiteSetting.auth_overrides_email = false`：关闭全局认证邮箱覆盖；
- `SiteSetting.enable_local_logins = true`：暂时保留本地密码登录入口；
- `puts ...`：执行结束后输出确认文字。

注意：命令行修改会立即影响生产站点。通常应优先使用后台界面，并记录修改前后值。

## 8. 用户自助关联旧账号

### 8.1 这一步的作用

让用户本人证明旧账号所有权，然后把 authentik 身份连接到旧账号。

这是单账号或少量账号的首选方式。

### 8.2 找回旧账号密码

打开：

```text
https://bbs.scumaker.org/password-reset
```

含义：

- 该页面用于请求密码重置；
- 邮件会发送到旧账号登记的邮箱 A；
- 能打开 A 邮箱并完成重置，本身就是旧账号所有权证明。

### 8.3 连接 authentik

用户操作路径：

```text
登录旧账号
-> 用户设置
-> 安全 / 账户
-> 已关联账号
-> OIDC / authentik
-> 连接
```

作用：

1. 用户先以旧账号 A 登录；
2. Discourse 把当前用户 ID 放入临时关联会话；
3. 点击连接后跳转 authentik；
4. 用户用邮箱 B 登录；
5. 回调时 Discourse 将 B 对应的 `sub` 绑定到当前旧用户 ID。

### 8.4 备用关联入口

如果用户先点击 OIDC 登录，可能出现：

```text
已经有账号？登录并关联
Already have an account? Log In
```

作用：

- 不立即创建新账号；
- 先登录已有旧 Discourse 账号；
- 证明所有权后再保存 OIDC 关联。

## 9. 管理员批量审核映射

### 9.1 这一步的作用

当用户数量较多，且无法逐个手动连接时，管理员可以建立经过审核的批量映射。

这不是系统自动猜测，而是把“人工确认过的事实”转成数据库关联。

### 9.2 查看已有 OIDC 关联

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

逐项解释：

- `UserAssociatedAccount`：保存外部身份与 Discourse 用户对应关系的模型；
- `.where(provider_name: "oidc")`：只选择 OIDC 提供商；
- `.find_each`：分批遍历，避免一次加载大量记录；
- `account.id`：关联记录 ID；
- `account.user_id`：关联到哪个 Discourse 用户；
- `account.user&.username`：用户存在时读取用户名，`&.` 防止空值报错；
- `account.provider_uid`：外部 Provider 的稳定用户标识，即本次需要的 authentik `sub`；
- `account.info["email"]`：上次登录记录的邮箱声明；
- `to_json`：输出为方便检查的 JSON。

### 9.3 创建审核映射表

目标路径：

```text
/var/discourse/shared/standalone/oidc-map.csv
```

示例：

```csv
legacy_user_id,legacy_username,authentik_sub,approved_by,approved_at
123,old-user,a1b2c3,admin-a,2026-12-10T10:00:00+08:00
```

各列含义：

- `legacy_user_id`：旧 Discourse 用户数字 ID；
- `legacy_username`：用于二次核对，防错填 user ID；
- `authentik_sub`：authentik 的稳定 OIDC 用户 ID；
- `approved_by`：审核管理员；
- `approved_at`：审核时间。

设置文件权限：

```bash
sudo chmod 600 /var/discourse/shared/standalone/oidc-map.csv
```

命令说明：

- `chmod`：修改文件权限；
- `600`：只有文件所有者可读、可写，其他用户不可读；
- 映射表包含身份关联信息，不应允许普通系统用户读取。

标准 Docker 中宿主机和容器的路径映射：

```text
宿主机：/var/discourse/shared/standalone/oidc-map.csv
容器内：/shared/oidc-map.csv
```

### 9.4 创建批量关联脚本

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

外壳命令说明：

- `sudo`：以管理员权限运行；
- `tee 文件`：同时写入文件；
- `>/dev/null`：把屏幕上原本重复显示的脚本内容丢弃；
- `<<'RUBY'`：开始 here-document；
- 单引号包裹的 `RUBY`：关闭 shell 变量展开，保证 Ruby 代码原样写入；
- 最后单独一行 `RUBY`：结束输入。

Ruby 代码逐项说明：

| 代码 | 作用 |
|---|---|
| `require "json"` | 加载 JSON 输出功能 |
| `require "csv"` | 加载 CSV 解析功能 |
| `ENV.fetch("MAP_FILE")` | 从环境变量读取映射表路径，缺失则报错 |
| `ENV["APPLY"] == "1"` | 只有明确设置 `APPLY=1` 才写数据库 |
| `ENV["ALLOW_MOVE"] == "1"` | 只有明确允许时才移动已绑到其他用户的 sub |
| `Hash.new(0)` | 默认计数为 0 的统计数据 |
| `errors = []` | 收集每条失败原因 |
| `CSV.foreach` | 逐行读取映射表 |
| `headers: true` | 用第一行作为列名 |
| `with_index(2)` | 行号从 2 开始，对应 CSV 的物理行号 |
| `Integer(...)` | 把 user ID 字符串转换为整数 |
| `.strip` | 去掉首尾空格 |
| `raise ... if ...empty?` | 拒绝空字段 |
| `User.find_by!` | 按 ID 查找，找不到立即报错 |
| `casecmp?` | 忽略大小写比较用户名，防止 ID 与用户名错配 |
| `find_or_initialize_by` | 找已有的 provider/sub 关联，没有则初始化新记录 |
| `persisted?` | 是否已经存在数据库中 |
| `association.user_id == user.id` | 已经绑定正确用户，直接跳过 |
| `ALLOW_MOVE` 检查 | 防止脚本无意间把身份从另一个用户移走 |
| `other` 查询 | 防止同一个旧用户已经绑定另一个 OIDC 身份 |
| `unless apply` | dry-run 模式只打印计划，不写入 |
| `ActiveRecord::Base.transaction` | 单条写入失败时自动回滚 |
| `association.user = user` | 建立与旧 Discourse 用户的关联 |
| `info/credentials/extra ||= {}` | 满足数据库非空字段要求 |
| `last_used = Time.zone.now` | 写入最近使用时间 |
| `save!` | 保存，失败立即报错 |
| `rescue StandardError` | 单条出错时不中断整批检查 |
| `exit 1 if errors.any?` | 只要有错误，命令返回非零状态 |

### 9.5 Dry-run 命令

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

逐项解释：

- `APPLY=0`：只检查，不写数据库；
- `ALLOW_MOVE=0`：发现 `sub` 已绑到其他用户时直接报错；
- `MAP_FILE=/shared/oidc-map.csv`：告诉脚本读取哪个映射表；
- `RAILS_ENV=production`：加载生产 Rails 环境；
- `bundle exec`：使用 Discourse 锁定的依赖；
- `rails runner`：执行脚本；
- `/shared/link_oidc_map.rb`：容器内脚本路径；
- 行末 `\`：把一条命令分成多行输入。

### 9.6 正式写入

```bash
APPLY=1 \
ALLOW_MOVE=0 \
MAP_FILE=/shared/oidc-map.csv \
RAILS_ENV=production \
bundle exec rails runner /shared/link_oidc_map.rb
```

与 dry-run 的区别：

- `APPLY=1` 表示允许写入；
- `ALLOW_MOVE=0` 仍然禁止把身份从其他用户移动过来；
- 适合首次正常建立映射。

### 9.7 验证结果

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

代码说明：

- `legacy_id`：要核验的旧用户 ID；
- `uid`：要核验的 authentik `sub`；
- `User.find`：获取旧用户；
- `find_by`：按 provider 和 sub 获取 OIDC 关联；
- `association.user_id == legacy_id`：判断是否绑定正确；
- `&.`：对象为空时返回空值而不报错。

必须看到：

```json
"is_correct":true
```

## 10. 修复错误绑定

### 10.1 这一步的作用

如果 OIDC 身份已经绑定到错误的新账号，需要先查清两个 user ID，再决定是否移动。

假设：

```text
旧账号 = 123
错误新账号 = 456
sub 当前绑定到 456
```

### 10.2 只读检查命令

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

代码说明：

- 分别查询旧账号、新账号和 OIDC 关联；
- `Post.where(user_id: ...).count`：统计该用户帖子数；
- `Topic.where(user_id: ...).count`：统计该用户主题数；
- `old_user && {...}`：用户存在时才生成详情；
- 通过内容数量判断哪个才是需要保留的主账号。

### 10.3 Dry-run 移动

```bash
APPLY=0 \
ALLOW_MOVE=1 \
MAP_FILE=/shared/oidc-map.csv \
RAILS_ENV=production \
bundle exec rails runner /shared/link_oidc_map.rb
```

关键区别：

- `ALLOW_MOVE=1`：允许脚本把已绑定的 sub 作为“计划移动对象”处理；
- `APPLY=0`：仍不实际写入；
- 必须确认输出里的 `old_user_id` 和 `target_user_id`。

### 10.4 正式移动

```bash
APPLY=1 \
ALLOW_MOVE=1 \
MAP_FILE=/shared/oidc-map.csv \
RAILS_ENV=production \
bundle exec rails runner /shared/link_oidc_map.rb
```

含义：

- 正式把该 `sub` 从错误账号移动到审核后的旧账号；
- `ActiveRecord::Base.transaction` 保证单条修改原子完成；
- 之后重新登录应进入旧账号。

### 10.5 检查新账号是否有内容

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

含义：

- 检查原来错误的新账号下是否还有帖子或主题；
- 没有内容时才可以考虑停用或删除；
- 有内容时优先使用管理端用户合并；
- 不要直接执行 SQL 修改帖子归属。

## 11. 完成后的收紧

### 11.1 这一步的作用

迁移期间为了自助关联而临时开放了入口。完成后必须重新收紧权限。

关闭账号关联变更：

```bash
RAILS_ENV=production bundle exec rails runner '
SiteSetting.openid_connect_allow_association_change = false
puts "association changes disabled"
'
```

解释：

- 设置值改为 `false`；
- 普通用户不能继续任意解除或重连 OIDC；
- 已建立的关联不受影响；
- `puts` 用来确认代码已执行。

是否关闭本地登录需要单独决策。关闭前必须保证所有管理员都能使用 authentik 登录，并保留紧急恢复路径。

## 12. 回滚

### 12.1 设置回滚

```bash
RAILS_ENV=production bundle exec rails runner '
SiteSetting.openid_connect_allow_association_change = false
SiteSetting.enable_local_logins = true
puts "emergency access preserved"
'
```

作用：

- 停止新的自助关联；
- 恢复本地登录作为紧急通道；
- 防止管理员被完全锁在站点外。

### 12.2 单条关联回滚

先查看：

```bash
RAILS_ENV=production bundle exec rails runner '
UserAssociatedAccount.where(provider_name: "oidc").find_each do |account|
  puts({
    id: account.id,
    user_id: account.user_id,
    provider_uid: account.provider_uid,
    email: account.info["email"]
  }.to_json)
end
'
```

再用映射脚本的 dry-run 确认新的目标：

```bash
APPLY=0 \
ALLOW_MOVE=1 \
MAP_FILE=/shared/oidc-map.csv \
RAILS_ENV=production \
bundle exec rails runner /shared/link_oidc_map.rb
```

不要直接使用 SQL：

```sql
UPDATE user_associated_accounts SET user_id = ...;
```

原因：SQL 绕过模型回调、唯一约束检查、头像清理和 Rails 侧审计逻辑，容易造成更难恢复的错误。

### 12.3 严重故障回滚

严重故障时按顺序：

1. 停止运行批量脚本；
2. 保存 `/shared/oidc-map.csv` 和终端输出；
3. 关闭自助关联变更；
4. 恢复本地登录；
5. 必要时从本次备份恢复；
6. 检查所有管理员和普通测试用户是否可以登录。

## 13. 最终检查

### 13.1 这一步的作用

防止只验证了“能登录”，却没有验证“登录到了正确的人”。

逐项确认：

- [ ] 已完成新的完整备份。
- [ ] 已确认部署方式。
- [ ] 已读取当前设置，而不是只看默认值。
- [ ] 已确认旧账号 user ID 和用户名。
- [ ] 已确认 authentik 的真实 `sub`。
- [ ] 用户或管理员已经证明旧账号所有权。
- [ ] 批量脚本先执行过 `APPLY=0`。
- [ ] dry-run 没有冲突。
- [ ] 正式写入后 `is_correct` 为 `true`。
- [ ] 用户实际登录后进入旧用户名。
- [ ] 旧帖子、私信和等级仍在。
- [ ] 旧邮箱没有被意外覆盖。
- [ ] 没有重复 OIDC 关联。
- [ ] 所有管理员都有可用登录方式。
- [ ] 完成后关闭了不必要的临时入口。

## 14. 最重要的理解

“两个邮箱都是他的”只能作为管理员审核的背景信息，不能直接代替系统身份证明。

真正安全的自动化流程是：

```text
用户登录旧账号或管理员审核
        ↓
确认旧 user_id 和 authentik sub
        ↓
写入经过审核的映射
        ↓
以后每次 authentik 登录按 sub 自动进入旧账号
```

关联完成后可以全自动登录，但首次关联必须有一个可信的认领依据。
