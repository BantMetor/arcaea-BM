# Arcaea Local 客户端打包与加谱交接

更新时间：2026-12-12（Asia/Shanghai）

删除服务器下载歌曲的独立详细交接见：

```text
DELETE-DOWNLOADED-SONGS-HANDOFF.md
```

项目目标：让合法持有的 Arcaea 7.1.0c Android 客户端连接
`https://arcaea.bantmetor.com` 上的 Lost-MSth Arcaea-server。

本目录不包含游戏 APK、歌曲、谱面、音频或其他游戏资源。不要公开传播修改后的
APK、游戏资源或账号凭据。

## 当前可用成果

最终 APK：

```text
C:\Users\Admin\Desktop\Bantmetor-server-backup-20261208-101747
  \arcaea-client-work\output\Arcaea-Local-Final.apk
```

校验：

```text
size:   2,146,708,035 bytes
SHA256: 947A7A33D5486EE7F497666A85675EEB63216D8D48E994812B9E6B9A2ED76ACB
```

输入原件：

```text
C:\Users\Admin\Desktop\arcaea_7.1.0c.apk
size:   2,145,803,149 bytes
SHA256: B169C695634229E20792630558F705E576AA07C1ACDC1A5B19F8051651950C09
```

客户端信息：

```text
versionName: 7.1.0c
versionCode: 1209904
original package: moe.low.arc
patched package:  moe.ext.arc
application label: Arcaea Local
minimum SDK: 24
target SDK: 36
ABIs: arm64-v8a, armeabi-v7a
```

手机实测结论：

- Android 16 / Redmi Turbo 3（arm64）可正常启动。
- 登录请求成功到达服务端，登录接口返回 200。
- 客户端随后访问 `/concentrateavailable/43/compose/aggregate`。
- 最终服务端必须同时支持 `/concentrateavailable/43` 和无前缀 `/`。
- 注册入口仍是官方/OAuth 流程，不适合私服。玩家账号应提前在服务端创建，
  游戏内只使用普通登录。

## 仅保留随包歌曲的精简版

完整版之后的精简客户端：

```text
arcaea-client-work\output\Arcaea-Local-NoDownloads-Final.apk
size:   1,868,375,571 bytes
SHA256: B3C509B684FCDB27179DDBDA266A8982263E9519B191F8CAA7589340423EE287
```

保留规则来自 APK 内实际存在 `base.ogg` 和谱面的目录，而不是服务器当前是否有
歌曲。精简版保留 31 首玩家歌曲、`tutorial` 特殊教学资源，以及 `base`、
`vs` 两个曲包。

清理内容：

- 删除下载曲在 `assets/songs/dl_*` 中的完整谱面、音频和试听，共 553 个文件。
- 保留 1,158 个下载曲封面文件，作为客户端内部固定 ID 和 UI 的兼容缓存；
  对应歌曲已从 `songlist` 移除，不会显示在曲目页。
- 将 `assets/songs/songlist` 从 561 条裁剪为 31 条。
- 将 `packlist` 从 63 个曲包裁剪为 `base` 和 `vs`。
- 将 `unlocks` 从 483 条裁剪为 47 条。
- 保留原有包名 `moe.ext.arc`、原生网络补丁、域名配置和所有随包音频/谱面。

构建脚本为 `prune-server-songs.py` 和 `patch-manifest-check.py`。前者重写
ZIP、排除旧签名，后者修改 arm64 原生库的清单摘要守门与空对象守卫；最后由
`zipalign` 和 `apksigner` 完成对齐与签名。当前精简版已通过：

- ZIP 全量 `testzip`
- `zipalign -c -v 4`
- APK Signature Scheme v2、v3
- `aapt dump badging` 包名和版本检查
- Android 16 / Redmi Turbo 3 真机启动
- 真机曲目页显示 Arcaea `30/30`、总曲包 `1/2`，无下载歌曲
- 真机进入 `Dement ~after legend~ / Future 7+`，音频、谱面与渲染正常

## 重要目录

```text
C:\Users\Admin\Desktop\Bantmetor-server-backup-20261208-101747
  \arcaea-client-work
```

关键文件：

```text
patch-runtime.ps1          最终客户端构建入口
patch-libext-permissions.py arm64 libext 的 Android 16 权限修复
patch-manifest-check.py     清单摘要守门和空对象守卫
prune-server-songs.py       删除下载歌曲资源并裁剪客户端清单
output\Arcaea-Local-Final.apk
output\Arcaea-Local-Final.apk.sha256
output\Arcaea-Local-NoDownloads-Final.apk
patcher\arcaea-private-server-patcher-inspect
toolchain\jdk-17.0.13+11
toolchain\build-tools\android-15
toolchain\platform-tools\platform-tools
toolchain\apktool.jar
.venv
```

补丁器仓库固定提交：

```text
Nekitori17/Arcaea-Private-Server-Patcher
2521f09bdffbb0bd07d99e3cdc7a2535a27fb805
```

便携工具版本：

```text
OpenJDK                  17.0.13
Android build-tools      35.0.0（解压目录名 android-15）
Android platform-tools   37.0.3
Apktool                  3.0.3
Python                   3.14
PyYAML                   6.0.4
```

## 运行时域名重写架构

最终版本不在 `libcocos2dcpp.so` 中静态修改官方域名字符串。静态字符串确实会被
替换，但 7.1.0c 实际 URL 构造逻辑并未使用这些字符串，结果仍会请求官方服务器。

最终方案使用 `libext.so` 的运行时 libcurl 钩子：

```text
arcapi-v4.lowiro.com -> arcaea.bantmetor.com
arcapi-v3.lowiro.com -> arcaea.bantmetor.com
auth-v2.lowiro.com   -> arcaea.bantmetor.com
auth.lowiro.com      -> arcaea.bantmetor.com
arcaea.lowiro.com    -> arcaea.bantmetor.com
```

`libext.so` 还会：

- 抑制 `CURLOPT_PINNEDPUBLICKEY`。
- 将 `CURLOPT_SSL_VERIFYPEER` 和 `CURLOPT_SSL_VERIFYHOST` 设为 0。
- 改写 Cocos Java HTTP 和下载 URL。
- 通过 `low.moe.AppActivity` 在启动时加载。

客户端重写后的实际路径示例：

```text
POST https://arcaea.bantmetor.com/auth/login
GET  https://arcaea.bantmetor.com/concentrateavailable/43/compose/aggregate
```

因此服务端 `GAME_API_PREFIX` 必须包含：

```python
GAME_API_PREFIX = [
    "/concentrateavailable/43",
    "/brieflywingtip/41",
    "/steeptennis/40",
    "/join/21",
    "/",
]
```

## Android 16 致命闪退与修复

原始 `libext` 会把 libcurl 函数页面改成 `PROT_READ | PROT_WRITE`，但随后立即
跳到该页面执行，导致：

```text
Fatal signal 11 (SIGSEGV), code 2 (SEGV_ACCERR)
Cause: trying to execute non-executable memory
```

arm64 预编译 `libext.so` 的修复：

```text
offset:  0x3628
old:     0x52800062  mov w2, #3
new:     0x528000E2  mov w2, #7
```

对应源码：

```text
native/src/utils/MemoryUtils.cpp
```

已将第一次 `mprotect` 从只读+写改成读+写+执行。修复脚本：

```powershell
python .\patch-libext-permissions.py
```

当前风险：最终 APK 的 arm64 版本已修复并真机验证；armeabi-v7a 预编译
`libext.so` 尚未做同样修复。现代 arm64 手机不受影响。若未来要支持 32 位
Android 设备，必须先用 Android NDK 重新编译 armeabi-v7a 版本，并做启动测试。

## 正确打包流程

前提：

- 输入是完整、合法持有的 `arcaea_7.1.0c.apk`。
- 原 APK 必须具有完整 ZIP 中央目录和 `AndroidManifest.xml`。
- 手机使用 arm64 ABI。

执行：

```powershell
cd "C:\Users\Admin\Desktop\Bantmetor-server-backup-20261208-101747"

pwsh -NoProfile -File ".\arcaea-client-work\patch-runtime.ps1" `
  -InputApk "C:\Users\Admin\Desktop\arcaea_7.1.0c.apk" `
  -OutputApk ".\arcaea-client-work\output\Arcaea-Local-Final.apk"
```

脚本执行：

1. 使用 apktool 完整解包。
2. 合并预编译 `libext.so` 和 Smali 模板。
3. 将包名改为 `moe.ext.arc`，应用名改为 `Arcaea Local`。
4. 写入 `assets/domain.cfg`。
5. 向 `low.moe.AppActivity` 注入 `ExtEntry.init`。
6. 改写 Cocos 下载器和 Java HTTP URL。
7. 应用 Java SSL/Pinning 补丁。
8. apktool 重打包。
9. zipalign 4 字节对齐。
10. 使用 `debug.keystore` 签名。
11. 输出 SHA256。

构建耗时约 5–10 分钟，峰值临时空间约 5–7 GiB。

## 签名与安装

签名证书：

```text
CN=Android Debug, O=Android, C=US
证书 SHA256:
B4:E0:74:2B:3B:BB:92:E7:99:69:9F:93:88:E7:C3:08:
10:D5:7B:24:4F:A4:A8:F0:D2:CB:5B:D0:F0:10:45:F5
```

APK Signature Scheme v2、v3 已验证通过。

建议安装：

```powershell
adb install -r --no-incremental ".\arcaea-client-work\output\Arcaea-Local-Final.apk"
```

小米/HyperOS 需要：

- 打开“USB 安装”。
- 打开“USB 调试（安全设置）”。
- 关闭“通过 USB 验证应用”。
- 安装时在手机端确认“更新/允许”。

无线调试曾是另一条不稳定点。配对码与连接端口不是同一个值：

```text
adb pair  <mDNS_IP>:<pairing_port> <6位配对码>
adb connect <mDNS_IP>:<connect_port>
```

端口变化后必须重新读取手机“无线调试”页面，旧 mDNS 端口可能仍被缓存。

## 账号策略

官方注册页会调用 `account/oauth`，而当前 Lost-MSth 服务端的正常注册实现是
`/account` 或 `/user`。不要继续依赖游戏内注册入口。

推荐流程：

1. 玩家把想要的用户名和密码单独交给管理员。
2. 管理员在服务端创建独立账号。
3. 玩家安装同一个最终 APK。
4. 玩家在游戏中走普通登录，不走“创建账号”。

直接 API 创建账号的等价请求：

```text
POST https://arcaea.bantmetor.com/concentrateavailable/43/account
Headers:
  AppVersion: 7.1.0c
  DeviceId: bootstrap
Form:
  name=<3-16 chars>
  password=<8-32 chars>
  email=<unique email>
  device_id=bootstrap
```

客户端规则：

```text
用户名 3–16 字符
密码 8–32 字符
邮箱唯一
默认单设备登录
```

通过 API 创建账号会自动产生一个 `bootstrap` 登录设备记录。玩家第一次在手机
登录前应清除该账号的预创建登录记录，否则可能触发多设备限制：

```bash
cd /srv/arcaea-public
sudo docker compose exec -T arcaea python -c \
"import sqlite3; db=sqlite3.connect('/data/arcaea_database.db'); db.execute('DELETE FROM login WHERE user_id=?', (USER_ID,)); db.commit()"
```

账号密码不要写进 APK、交接文档或公开仓库。

## 已经踩过的坑

### 1. 被截断的 APK

第一次拿到的 APK 约 902 MB，没有 ZIP EOCD 和中央目录，`aapt` 报
`Invalid file`。完整 APK 约 2.14 GB。打包前必须检查：

```python
zipfile.is_zipfile(path)
"AndroidManifest.xml" in zipfile.ZipFile(path).namelist()
```

损坏归档不能可靠恢复。

### 2. 静态域名替换不够

静态修改 arm64 中的官方字符串后，App 可以启动，但仍连接官方服务器。不要
再次浪费时间修改字符串或假定 `domain.cfg` 已经被原生网络层读取。

### 3. 动态 Hook 导致 SIGSEGV

原因不是服务器，也不是 SSL 回调，而是 `libext` 把目标代码页改成不可执行。
修复指令见上文。

### 4. Warpgate

Warpgate HTTP Target 仍要求 Warpgate 认证或 Ticket，不能作为游戏客户端的匿名
公开入口。公网入口继续使用现有 `43.128.47.72` Caddy 和反向 SSH 隧道。

### 5. 认证域名与路径

- DNSPod 需要 `arcaea` 和 `auth` 两条 A 记录指向 `43.128.47.72`。
- 两个域名均由公网 Caddy 自动签发 Let's Encrypt 证书。
- 客户端登录实际会重写到 `arcaea.bantmetor.com/auth/login`。
- 登录后的游戏初始化使用 `/concentrateavailable/43/compose/aggregate`。
- 缺少对应 `GAME_API_PREFIX` 时，服务端日志显示 404，客户端只显示“未知错误”。
- Caddy 对 `/brieflywingtip/41/account/oauth` 做了 `strip_suffix /oauth`，
  使 OAuth 注册 URL 至少映射到 `/account`；长期方案仍是管理员建号。

### 6. 用户误判

- 客户端在请求官方服务器时显示“用户名或密码错误”，并不证明本地账号错误。
- 应以服务端 Caddy 访问日志和手机 `Arcaea::NetRedirect` 日志为准。
- 登录成功后再出现“未知错误”，应检查后续 `compose/aggregate` 请求，而不是
  继续修改登录逻辑。

## 后续增加谱面

先区分两种情况。

### A. 客户端歌词/歌曲清单里已经存在的歌曲

如果只是给现有歌曲补谱面、音频、定数或服务端下载数据，通常不需要重新打包
客户端。

服务端：

```text
/srv/arcaea-public/app/latest version/database/songs/<song_id>/
```

放入：

```text
0.aff / 1.aff / 2.aff / 3.aff / 4.aff
base.ogg
3.ogg                可选
video.mp4            可选
video_audio.ogg      可选
video_720.mp4        可选
video_1080.mp4       可选
```

同时：

- 更新服务端 `database/songs/songlist`。
- 更新主数据库 `chart` 表中的谱面定数；数据库存的是真实定数×10。
- 如有购买限制，更新 `packs`、`singles` 和对应 item 数据。
- 修改歌曲文件后必须重启 Arcaea 或刷新歌曲缓存，否则旧 MD5 缓存继续生效。
- 当前歌曲目录在 Docker 构建时复制进镜像，没有独立 volume。修改后执行：

```bash
cd /srv/arcaea-public
sudo docker compose up -d --build arcaea
```

若未来长期频繁加歌，建议把歌曲和 bundle 目录改为只读 bind mount，避免每次
构建 2 GB 客户端镜像。

### B. 新歌曲 ID、新难度或客户端清单中没有的内容

需要重新打包客户端，而且不只是重新运行当前脚本：

- 修改客户端 `assets/songs/songlist`、`packlist`、`unlocks`。
- 使用 `patch-manifest-check.py` 处理三份清单的长度与摘要守门。
- 通过 `/sdcard/ArcaeaData` 或 APK 内资源提供新增谱面/音频。
- 重新打包、签名和真机验证。

7.1.0c arm64 的资源完整性函数位于 `0xA406EC`，六个守门指令为：

```text
0xA40B18  0x540013A1  songlist 长度
0xA40B34  0x350012C0  songlist 摘要
0xA40B60  0x54001161  packlist 长度
0xA40B7C  0x35001080  packlist 摘要
0xA40BA8  0x54000F21  unlocks 长度
0xA40BC4  0x35000E40  unlocks 摘要
```

六处均改为 NOP `0xD503201F`。此外，客户端内部会按固定歌曲 ID 查询部分歌曲，
解锁状态也可能返回空值；`patch-manifest-check.py` 对这两个空指针路径增加了
守卫。

### 社区仓库优先原则

新增客户端功能、修改静态资源或处理兼容问题时，先检查同版本或相邻版本的
Arcaea 客户端社区仓库，再决定是否自行逆向。已经验证有价值的参考：

- `TIPB5/arcaea-shell`：`docs/patches.md` 记录了清单摘要守门、静默
  `exit(0)`、ArcaeaData 外置资源和真机验证过程。
- `RinOfficial0615/ArcHelperModule`：`AssetVirtualizer.cpp` 和
  `port_match_70260c_spec.json` 记录了六个摘要分支的固定指令编码与
  跨版本函数匹配方法。
- `Lost-MSth/Arcaea-server`：`core/download.py` 解释 `remote_dl`、下载
  白名单和客户端静态清单之间的关系。

先寻找相近版本的偏移、补丁语义和踩坑记录，可以显著减少无效试包。

不要把“新谱面”直接理解为只需重建 Docker 镜像。只有客户端已经认识的
song_id 和难度才属于情况 A。

## 安全与数据

- 不要删除 `/srv/arcaea-public/data`。
- 更新客户端不影响服务器数据库。
- 更新服务端前先运行 `bash scripts/backup.sh`。
- 不要执行 `docker compose down -v`。
- 不要公开 `secrets/`、账号密码、API Token 或 Session Secret。
- 新玩家账号应独立创建，不要把同一个账号写死在多个 APK 里。
