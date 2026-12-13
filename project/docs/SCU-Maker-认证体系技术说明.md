# SCU Maker 认证体系技术说明

> 主题：`bbs.scumaker.org`、`auth.scumaker.org`、Discourse、authentik 之间的关系，以及 OIDC 账号关联和旧账号迁移方案。  
> 核对日期：2026-12-09。  
> 说明：本文中的“线上当前观察”来自公开页面、HTTP 跳转和公开接口；“后台实际配置”无法从外网可靠确认，需要在 Discourse 和 authentik 管理端复核。

## 1. 结论先行

这不是两个独立论坛，也不是同一个程序的两个页面，而是“论坛业务系统 + 统一身份认证系统”的组合：

- `bbs.scumaker.org` 是实际运行的 Discourse 论坛站点。
- `auth.scumaker.org` 是实际运行的 authentik 身份认证站点。
- Discourse 是论坛软件，负责帖子、分类、用户资料、等级、论坛权限等业务。
- authentik 是身份与访问管理软件，负责账号、密码、多因素认证、单点登录和应用访问控制。
- 两者通过 **OpenID Connect（OIDC）** 连接。Discourse 是 OIDC 客户端/依赖方，authentik 是 OIDC Provider/身份提供商。

一句话概括：

> **authentik 负责证明“你是谁”，Discourse 负责管理“你在这个论坛里能做什么”。**

## 2. 四个对象的准确对应关系

| 对象 | 层次 | 实际身份 | 主要职责 |
|---|---|---|---|
| `bbs.scumaker.org` | 站点/地址 | 一个具体的 Discourse 实例 | 提供论坛页面、帖子、搜索、用户资料和社区功能 |
| Discourse | 软件/产品 | 开源论坛平台 | 保存论坛内容、用户等级、分组、权限和本地用户记录 |
| `auth.scumaker.org` | 站点/地址 | 一个具体的 authentik 实例 | 提供登录页面、认证流程、MFA、SSO 和应用访问策略 |
| authentik | 软件/产品 | 开源身份与访问管理平台 | 管理身份、凭据、OIDC/OAuth2 Provider、认证流程和应用授权 |

可以把它理解成两层：

```text
业务层
┌──────────────────────────────┐
│ bbs.scumaker.org             │
│ 由 Discourse 提供论坛业务    │
└──────────────┬───────────────┘
               │ OIDC
               │ 授权码 + 身份信息
┌──────────────┴───────────────┐
│ auth.scumaker.org            │
│ 由 authentik 提供身份认证    │
└──────────────────────────────┘
身份层
```

## 3. 线上观察证据

### 3.1 `bbs.scumaker.org` 是 Discourse

公开页面显示：

- 页面生成器为 `Discourse 2026.12.0-latest`。
- 站点名称为 `discussMaker`，描述为“SCU Maker 论坛”。
- 首页、登录页、用户页、话题页都使用 Discourse 的前端结构。
- 公开的 `/about.json` 返回 Discourse 站点统计。

### 3.2 `auth.scumaker.org` 是 authentik

公开登录页显示：

- 页面脚本包含 `window.authentik` 配置。
- 前端版本族为 `2026.8`，静态资源带有 `2026.8.6` 版本标识。
- 认证流程路径为 `/if/flow/default-authentication-flow/`。
- 页面品牌为 `SCU Maker`。
- 页脚显示 `Powered by authentik`。

### 3.3 论坛登录确实跳转到 authentik

访问论坛的 `/auth/oidc`，会收到 `302` 跳转，目标地址包含：

```text
https://auth.scumaker.org/application/o/authorize/
  ?client_id=<论坛应用的客户端 ID>
  &redirect_uri=https://bbs.scumaker.org/auth/oidc/callback
  &response_type=code
  &scope=openid email profile
  &state=<随机防伪值>
  &nonce=<随机防重放值>
```

这些参数明确表明：

1. 使用的是 OAuth 2.0 授权码模式。
2. `scope` 包含 `openid`，因此这是 OpenID Connect，而不只是普通 OAuth 2.0。
3. 身份申请范围包括邮箱和基础资料。
4. 认证成功后，浏览器会回到 Discourse 的 `/auth/oidc/callback`。

### 3.4 两个域名的运行基础设施是分开的

公开 DNS 查询显示：

- `bbs.scumaker.org` 别名到 `tai1.host.scumaker.org`，属于自有的论坛源站入口。
- `auth.scumaker.org` 解析到 Cloudflare 地址，说明认证站前有 Cloudflare 代理。

这只能证明两个域名在前端部署和网络入口上分离，不能单凭 DNS 断定后端数据库是否位于同一台物理服务器。就功能关系而言，它们是两个独立服务。

## 4. OIDC 中的角色和协议

### 4.1 OAuth 2.0 与 OIDC 的关系

- **OAuth 2.0** 主要解决“应用怎样获得授权和令牌”。
- **OpenID Connect** 建立在 OAuth 2.0 之上，增加标准化的身份层。
- `openid` scope 是 OIDC 请求的标志。
- `email`、`profile` scope 用于获取邮箱和基础资料。

在本系统中：

| 角色 | 对应对象 | 含义 |
|---|---|---|
| Resource Owner | 论坛用户 | 身份和账号的所有者 |
| Client / Relying Party | `bbs.scumaker.org` 上的 Discourse | 请求身份认证的业务应用 |
| OpenID Provider / Identity Provider | `auth.scumaker.org` 上的 authentik | 认证用户并签发身份声明 |
| Authorization Server | authentik 的 OAuth2/OIDC Provider | 处理授权、签发授权码和令牌 |

### 4.2 为什么不把密码交给论坛

在标准授权码流程中：

1. 用户在 `auth.scumaker.org` 输入密码或使用安全密钥。
2. authentik 验证成功后给浏览器一个短期授权码。
3. Discourse 后端用授权码向 authentik 换取令牌。
4. Discourse 再读取用户 ID、邮箱、姓名等声明。

论坛只得到授权码和身份声明，不直接得到用户在 authentik 的密码。

## 5. 完整登录流程

```text
用户浏览器                 Discourse/bbs                 authentik/auth
    |                           |                              |
    | 1. 点击“登录”              |                              |
    |-------------------------->|                              |
    |                           |                              |
    | 2. 302 到 /auth/oidc       |                              |
    |<--------------------------|                              |
    |                                                          |
    | 3. 跳转 /application/o/authorize/                        |
    |--------------------------------------------------------->|
    |                                                          |
    | 4. 在 authentik 登录、MFA、执行访问策略                   |
    |--------------------------------------------------------->|
    |                                                          |
    | 5. 带 code 和 state 回到论坛回调                           |
    |<---------------------------------------------------------|
    |                           |                              |
    | 6. 浏览器请求论坛回调       |                              |
    |-------------------------->|                              |
    |                           | 7. 后端用 code 换 token       |
    |                           |----------------------------->|
    |                           |                              |
    |                           | 8. authentik 返回 token/claims|
    |                           |<-----------------------------|
    |                           |                              |
    |                           | 9. 查找或创建本地 Discourse 用户
    |                           |    并保存 OIDC 关联
    |                           |                              |
    | 10. Discourse 建立自己的会话，写入论坛 Cookie             |
    |<--------------------------|                              |
```

### 5.1 关键安全参数

- `state`：防止登录回调被跨站请求伪造。
- `nonce`：防止 ID Token 被重放。
- `code`：短期授权码，不等于用户密码，也不等同于长期令牌。
- `client_id`：标识“哪个应用在请求身份”，这里代表论坛。
- `client_secret`：Discourse 后端与 authentik 通信时使用的机密，正常情况下不会出现在浏览器跳转参数里。

### 5.2 登录后的会话

登录完成后：

- authentik 可能保留自己的登录会话，用于其他已接入 authentik 的应用实现单点登录。
- Discourse 也会建立自己的论坛会话。
- 两个站点各有自己的 Cookie 和会话机制，不应把它们理解为“只有一个共享 Cookie”。

## 6. “注册”“同步”和“开户”的区别

### 6.1 在 authentik 注册不会立刻向 Discourse 推送账号

用户在 `auth.scumaker.org` 注册，通常只产生一个 authentik 身份。仅靠当前观察到的 OIDC 集成，没有证据表明存在实时、双向的用户同步：

- authentik 不会因为用户完成注册，就主动在 Discourse 数据库里创建同样的用户。
- Discourse 不会把帖子、等级、阅读记录同步回 authentik。
- 两边不是同一个用户数据库。

### 6.2 第一次登录论坛时才可能建立本地账号

Discourse 的常见模式是 **JIT provisioning（即时开户）**：

1. user 在 authentik 已有身份。
2. user 第一次通过论坛的 OIDC 登录入口认证。
3. Discourse 读取 OIDC claims。
4. 如果已有可关联用户，就绑定。
5. 如果没有，就按配置创建论坛本地用户。

因此，更准确的说法是：

> **注册发生在 authentik，论坛本地用户通常在第一次 OIDC 登录时创建或关联。**

### 6.3 注册了 authentik 账号也不一定自动拥有论坛访问权

authentik 还可能配置 Application Policy、Group Binding 或授权策略。一个用户虽然能登录 authentik，也未必自动获准进入论坛应用。是否拥有应用访问权，要以 authentik 中论坛 Application 的访问策略为准。

### 6.4 资料和分组是否同步

- 每次 OIDC 登录时，Discourse 可以读取新的邮箱、姓名和资料声明。
- 是否覆盖本地邮箱、用户名、姓名，取决于覆盖设置。
- 如果配置了 groups claim，authentik 可以返回分组，Discourse 再按设置同步关联分组。
- 即使配置了分组同步，论坛帖子、等级、阅读记录也不会“同步到 authentik”。

## 7. 两边分别保存什么

| 数据或能力 | authentik/auth | Discourse/bbs |
|---|---|---|
| 登录身份和密码 | 主要身份源 | 不直接保存 OIDC 密码 |
| MFA、安全密钥 | 负责 | 通常不负责 |
| OIDC Provider 和应用授权 | 负责 | 请求和消费 |
| 论坛帖子、回复、私信 | 不负责 | 负责 |
| 论坛用户等级、徽章、阅读状态 | 不负责 | 负责 |
| 论坛分组和分类权限 | 可提供组声明或访问策略 | 负责论坛内部生效 |
| 本地 OIDC 关联记录 | 维护用户和 Provider | 维护 `user_associated_accounts` 关联 |

## 8. 旧 Discourse 账号为什么可能看起来“被覆盖”

### 8.1 正常情况下是关联，不是摧毁旧用户

Discourse 的 managed authenticator 会按以下顺序处理 OIDC 登录：

1. 按 OIDC 的稳定用户 ID 查找已有外部关联。
2. 没有关联时，如果开启了按邮箱匹配，则查找同邮箱的 Discourse 用户。
3. 只有邮箱被 Provider 标记为已验证时，邮箱匹配才会被信任。
4. 找到旧用户后，把当前 OIDC 身份绑定到旧用户。

关联成功后，旧用户仍然是同一个 Discourse 用户记录，原有帖子、私信、等级和历史内容不会因为建立了 OIDC 关联而消失。

### 8.2 哪些字段可能变化

用户的帖子内容不会因 OIDC 登录被覆盖，但以下资料可能按配置更新：

- 邮箱：取决于 OIDC 专用邮箱覆盖设置和全局认证覆盖设置。
- 用户名：取决于全局用户名覆盖设置。
- 姓名：取决于全局姓名覆盖设置。
- 头像：可能从身份源资料中选择或更新。
- 关联分组：配置 groups claim 时可能变化。

所以“账号被覆盖”需要拆成三种情况：

| 现象 | 实际含义 | 数据是否通常还在 |
|---|---|---|
| 登录后进入旧用户名，帖子还在 | OIDC 已成功关联旧账号 | 是 |
| 登录后进入一个新用户名，旧帖子不在该用户下 | 创建了重复或新账号 | 是，旧账号通常仍在 |
| 邮箱、姓名或头像变了 | 资料字段被覆盖设置更新 | 帖子等历史通常仍在 |

### 8.3 为什么会出现“邮箱已注册”而无法继续

如果：

- 论坛开启了按邮箱匹配；
- 但 authentik 没有提供可信的 `email_verified=true`；

Discourse 会拒绝用该邮箱关联已有账号。用户可能被当成新注册者，最终看到：

```text
Primary email has already been taken
```

安全逻辑是正确的：不能仅凭一个未经证明的邮箱字符串接管旧账号。

### 8.4 当前 Discourse OIDC 上游默认值

当前 Discourse 核心内置的 OIDC 配置默认包括：

| 设置 | 默认值 | 含义 |
|---|---:|---|
| `openid_connect_match_by_email` | 开启 | 允许用可信邮箱匹配旧用户 |
| `openid_connect_overrides_email` | 关闭 | 默认不持续覆盖论坛邮箱 |
| `openid_connect_allow_association_change` | 关闭 | 默认不允许用户自行连接/解除连接 |
| `openid_connect_email_verified_claim_fallback` | 关闭 | Provider 未返回邮箱验证状态时不默认视为已验证 |

必须注意：这是上游默认值，**不代表 SCU Maker 当前后台一定采用这些值**。

## 9. 推荐方案：自动“招安”旧账号

对于“旧论坛账号已有，现在开始使用 authentik”的场景，最合理的目标是：

> 用已验证邮箱把 authentik 身份绑定到原 Discourse 用户，不创建重复账号。

### 9.1 Discourse 后台建议

迁移期间建议核对以下设置：

| 配置 | 建议 | 原因 |
|---|---|---|
| 按邮箱匹配现有用户 | 开启 | 让旧账号被自动识别 |
| OIDC 覆盖邮箱 | 关闭 | 避免登录时改掉原论坛邮箱 |
| 允许账号关联变更 | 迁移期间开启 | 给无法自动匹配的用户提供自助关联入口 |
| 本地密码登录 | 迁移期间保留 | 作为旧账号认领和故障回退通道 |
| 邮箱验证 fallback | 谨慎开启 | 只有 authentik 的邮箱可信时才可视为已验证 |

还要检查全局认证覆盖设置，因为即使 OIDC 专用邮箱覆盖关闭，全局的认证邮箱/用户名/姓名覆盖也可能生效。

### 9.2 authentik 侧必须保证

1. 旧论坛账号和 authentik 用户使用同一个可信邮箱。
2. 邮箱确实经过验证。
3. OIDC 返回稳定的 `sub`（Discourse 中对应 provider UID）。
4. 论坛 Application 的策略允许正确用户进入。
5. 如果同步分组，确认 claims 名称和值格式正确。

authentik 自 2025.10 起，在没有明确可信验证依据时，`email_verified` 的默认行为更严格。不能仅因为填写了邮箱，就假定它一定为真。

### 9.3 不要只按用户名匹配

不建议增加以下逻辑：

```text
authentik 用户名 == 旧 Discourse 用户名
    => 自动绑定旧账号
```

用户名是可变、可抢注的显示标识，不是可靠身份。攻击者可能把自己的用户名改成某个旧用户名，从而尝试接管旧账号。

应优先使用：

1. 已有 OIDC `sub` 关联。
2. 唯一且已验证的邮箱。
3. 经过管理员确认的旧用户与 authentik `sub` 映射表。
4. 要求用户证明旧账号所有权的认领流程。

### 9.4 两个邮箱都属于同一人时怎么处理

实际场景：

```text
旧 Discourse 账号：邮箱 A
新 authentik 账号：邮箱 B
A 和 B 都属于同一个用户
```

OIDC 登录时，Discourse 通常只拿到一个邮箱声明。即使 A、B 都属于本人，Discourse 也无法只靠邮箱字符串证明“两个不同邮箱对应同一个人”。因此，默认的按邮箱匹配不会自动完成关联。

可选方案如下：

| 方案 | 做法 | 适用情况 | 风险 |
|---|---|---|---|
| 手动关联旧账号 | 先登录旧 Discourse 账号，证明所有权，再连接 authentik 身份 | 单个或少量用户，推荐 | 需要临时开启关联变更和本地登录 |
| 临时统一邮箱 | 暂时把 authentik 用户邮箱改成 A 并验证，自动匹配后按需要改回 | 用户明确同意修改身份主邮箱 | 会影响该用户在 authentik 其他应用中的邮箱 |
| 管理员审核映射 | 核验 A 用户与 B 身份属于本人后，建立 `Discourse user_id <-> authentik sub` 映射 | 批量迁移、两个邮箱都必须保留 | 需要受控脚本、审计和冲突检查 |

对于单个用户，推荐“手动关联旧账号”：

1. 在 Discourse 后台临时开启账号关联变更。
2. 迁移期间保持本地密码登录可用。
3. 用户先通过 B 邮箱对应的 authentik 身份认证。
4. 在论坛出现关联提示时选择登录已有账号。
5. 使用旧账号 A 的密码登录；忘记时向 A 邮箱发送重置邮件。
6. 确认 OIDC 身份已绑定到旧 Discourse `user_id`。

关联建立后，Discourse 继续使用 authentik 的稳定 `sub` 识别该用户，后续不一定要求邮箱再次相同。是否把论坛邮箱改成 B，应另行操作，并确认 B 没有被另一个重复账号占用。

如果此前已经通过邮箱 B 创建了一个新的 Discourse 用户：

1. 不要立即删除旧账号或新账号。
2. 确认哪个 user ID 拥有历史帖子。
3. 解除新账号上的错误 OIDC 关联。
4. 把该 OIDC `sub` 绑定到旧账号。
5. 仅在确有内容需要保留时，再评估管理员账号合并。

## 10. 如果已经出现不正确关联

### 10.1 先判断旧账号是否真的丢失

不要立即删除任何账号。先在论坛管理端检查：

- 原用户名是否还能被搜索到。
- 旧用户名下是否仍有历史帖子。
- 当前 OIDC 登录进入的是哪个用户 ID。
- `user_associated_accounts` 中 OIDC provider UID 指向哪个用户。

官方文档提供的关联检查查询：

```sql
SELECT user_id, provider_name, provider_uid
FROM user_associated_accounts
WHERE provider_name = 'oidc';
```

### 10.2 分情况处理

| 情况 | 处理原则 |
|---|---|
| OIDC 已正确关联旧用户 | 无需恢复，检查资料覆盖是否符合预期 |
| OIDC 创建了新用户，旧用户仍在 | 先解除错误关联，再把正确 OIDC 身份绑定到旧用户 |
| OIDC 关联了错误旧用户 | 暂停该用户登录，管理员解除错误关联，核实所有权后重绑 |
| 邮箱字段被覆盖 | 从备份或历史记录恢复邮箱，并关闭不期望的覆盖设置 |
| 出现两个都有内容的账号 | 先在管理端确认主账号，再评估是否使用官方 Merge Users |

Merge Users 属于高风险管理操作。执行前必须：

- 备份数据库。
- 确认保留哪个 user ID。
- 记录两个用户的帖子、私信和关联账号。
- 先验证合并后的内容归属和登录方式。

## 11. 推荐迁移流程

### 阶段 0：备份和盘点

1. 备份 Discourse 数据库和上传文件。
2. 备份 authentik 数据库和配置。
3. 导出旧论坛用户、用户名、邮箱、user ID 和发帖数。
4. 确认 authentik 当前用户和论坛 Application 的授权范围。

### 阶段 1：统一身份键

1. 以已经验证的邮箱作为首轮旧账号匹配依据。
2. 记录 authentik `sub` 作为之后永久稳定的 OIDC 身份键。
3. 对确实需要变更邮箱的历史用户建立人工审核映射。

### 阶段 2：配置论坛

1. 开启按邮箱匹配。
2. 关闭 OIDC 邮箱覆盖。
3. 迁移窗口内开启账号关联变更。
4. 保留本地密码登录作为过渡。
5. 确认 authentik 邮箱验证状态和 claims。

### 阶段 3：灰度验证

选一个没有管理员权限的普通旧账号，记录：

- 原 user ID。
- 原用户名。
- 历史帖子数量。
- 原邮箱。

然后使用无痕窗口完整走一次 OIDC 登录：

1. 确认进入原 user ID。
2. 确认帖子仍在。
3. 确认邮箱没有被意外改写。
4. 退出后重新登录，确认仍进入同一个用户。
5. 检查没有生成重复用户。

### 阶段 4：批量迁移和人工处理

1. 让普通用户先通过 OIDC 登录。
2. 对无法自动匹配的用户保留旧账号认领流程。
3. 对邮箱变更或错误关联用户进行人工审核。
4. 记录每一次人工关联、解绑和合并操作。

### 阶段 5：关闭过渡入口

当所有目标用户都完成关联并经过观察期后，再决定是否：

- 关闭本地密码登录。
- 关闭账号自助关联变更。
- 要求所有登录统一走 authentik。
- 启用更严格的应用访问策略和分组同步。

关闭前必须确保管理员自己的账号也已有可用的 OIDC 关联和紧急恢复手段。

## 12. 更安全的自定义“招安”逻辑

如果现有功能无法覆盖特殊迁移场景，可以增加一层迁移协调逻辑，但应遵守以下原则：

```text
收到 OIDC 回调：
  1. 用 authentik sub 查找已有论坛关联。
     找到 => 登录该用户。

  2. 没有关联，但存在唯一、已验证、非冲突的邮箱匹配。
     没有其他 OIDC 关联 => 自动关联旧用户。
     已有冲突关联 => 停止自动处理并告警。

  3. 没有邮箱匹配，但存在管理员审核过的 user_id <-> sub 映射。
     校验迁移批次、签名或审核记录 => 关联旧用户。

  4. 仅有用户名相似。
     不自动关联。
     要求证明旧账号所有权。

  5. 用户证明所有权后。
     绑定 sub 到旧用户，保留审计日志，不删除其他历史。
```

### 12.1 证明旧账号所有权的方式

可以使用：

- 使用旧论坛密码登录一次。
- 向旧邮箱发送一次性确认链接。
- 由管理员线下核验身份。
- 通过已有的其他可信身份源证明。

### 12.2 批量映射表建议

如果旧的 Discourse 邮箱和 authentik 邮箱不同，可以准备经管理员确认的映射：

```csv
legacy_discourse_user_id,legacy_username,authentik_sub,verified_by,verified_at
123,alice,<authentik-sub>,admin-a,2026-12-09T16:00:00+08:00
```

执行时应保证：

- 先 dry-run。
- 每条映射只能执行一次。
- 目标用户和 OIDC 身份都没有冲突关联。
- 保留审计日志。
- 不直接手改业务表来绕过关联模型。

## 13. 安全注意事项

1. **邮箱验证是旧账号接管的安全边界。** 未验证邮箱不能用于自动关联。
2. **不要长期开启不必要的关联变更。** 完成迁移后再收紧。
3. **不要手工导入 Discourse 密码哈希到 authentik。** 两边密码格式和认证模型不同，应该通过密码重置或旧账号认领过渡。
4. **不要按用户名自动认领。** 用户名不能证明身份。
5. **保留紧急管理员访问。** 在所有管理员都能通过 authentik 登录前，不要关闭本地登录。
6. **覆盖设置要逐项确认。** OIDC 专用设置和全局认证覆盖设置都可能影响资料。
7. **把 `sub` 当作永久身份键。** 邮箱和用户名可以变化，`sub` 应保持稳定。
8. **合并账号前必须备份。** 账号合并和管理端修复通常比解绑后重新关联更难恢复。

## 14. 常见问题

### 在 authentik 注册后，bbs 会马上多一个同名用户吗？

通常不会。一般要等该用户第一次通过论坛 OIDC 登录时才创建或关联论坛用户。

### 旧账号一定会消失吗？

通常不会。更常见的是“关联失败”或“创建了一个新账号”。旧用户的帖子和历史往往仍在旧 user ID 下。

### 旧账号和新 authentik 账号邮箱相同，就一定能自动合并吗？

不一定。还要求：

- 邮箱被标记为已验证；
- 论坛开启了按邮箱匹配；
- 旧用户不存在冲突的 OIDC 关联；
- 没有其他策略阻止关联。

### 用户名相同、邮箱不同，会自动识别吗？

当前场景不应依赖这种行为。用户名不能作为可信身份依据。

### 帖子会不会同步到 authentik？

不会。论坛帖子只保存在 Discourse；authentik 只处理身份和访问控制。

### 是否能实现“旧号存在就自动招安”？

可以。最安全的实现是“唯一已验证邮箱匹配后自动关联”。邮箱无法匹配时，应进入经过身份证明的人工认领流程，而不是按用户名自动接管。

## 15. 最终判断

| 问题 | 结论 |
|---|---|
| `bbs` 与 `auth` 是什么关系？ | 业务论坛与身份认证服务 |
| Discourse 与 authentik 是什么关系？ | OIDC 客户端与 OIDC Provider |
| 在 auth 注册会立即同步到 bbs 吗？ | 通常不会，首次登录时才即时开户或关联 |
| 旧 bbs 账号会被直接覆盖吗？ | 正常情况下不会，应通过外部身份关联旧 user ID |
| 如何自动招安旧号？ | 唯一已验证邮箱匹配是首选方案 |
| 邮箱无法匹配怎么办？ | 旧账号认领、管理员审核或受控的 `user_id <-> sub` 映射 |
| 能不能只按用户名匹配？ | 不建议，存在账号接管风险 |

## 16. 参考资料

- [Discourse OpenID Connect 官方说明](https://meta.discourse.org/t/openid-connect-authentication-plugin/103632)
- [Discourse OpenID Connect 源代码](https://github.com/discourse/discourse-openid-connect)
- [Discourse managed authenticator 实现](https://github.com/discourse/discourse/blob/main/lib/auth/managed_authenticator.rb)
- [authentik OAuth 2.0 / OIDC Provider 文档](https://docs.goauthentik.io/add-secure-apps/providers/oauth2/)
- [authentik 邮箱验证声明配置](https://docs.goauthentik.io/add-secure-apps/providers/oauth2/verify-email-address/)
- [Discourse OIDC 现有用户关联问题讨论](https://meta.discourse.org/t/oidc-users-not-associating-with-existing-discourse-users/383894)
