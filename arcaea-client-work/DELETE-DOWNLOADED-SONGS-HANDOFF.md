# Arcaea 客户端删除服务器下载歌曲交接

更新时间：2026-12-12（Asia/Shanghai）

## 目标与结果

从 Arcaea 7.1.0c Android 客户端中移除所有依赖服务器下载的歌曲，只保留
APK 自身已经携带完整音频和谱面的曲目。

最终产物：

```text
arcaea-client-work\output\Arcaea-Local-NoDownloads-Final.apk
size:   1,868,375,571 bytes
SHA256: B3C509B684FCDB27179DDBDA266A8982263E9519B191F8CAA7589340423EE287
```

最终结果：

- `songlist`：561 条裁剪为 31 条。
- `packlist`：63 个曲包裁剪为 `base`、`vs` 两个曲包。
- `unlocks`：483 条裁剪为 47 条，保留下来的解锁条件均只引用白名单歌曲。
- 下载曲的谱面、完整音频、试听和视频共删除 553 个 ZIP 文件。
- 下载曲封面保留 1,158 个文件，仅作为客户端内部固定 ID 和 UI 缓存；
  对应歌曲不在曲目列表中显示。
- 真机曲目页显示 Arcaea 曲包 `30/30`、总曲包 `1/2`。
- 已实际进入本地曲 `Dement ~after legend~ / Future 7+` 游玩。

## 31 首保留白名单

```text
arcahv
brandnewworld
caramelpop
chronostasis
clotho
dandelion
dematerialized
dement
dialnote
epicurus
fairytale
grimheart
infinityheaven
inkarusi
jingle
lostcivilization
oblivia
onelastdrive
purgatorium
reinvent
remindthesouls
rise
sakurafubuki
satisfaction
sayonarahatsukoi
senkyou
shadesoflight
snowwhite
theformula
vexaria
worldexecuteme
```

`tutorial` 特殊教学资源也保留，但它不在玩家曲目列表中，不计入 31 首。

## 输入与输出

输入：

```text
arcaea-client-work\output\Arcaea-Local-Final.apk
size:   2,146,708,035 bytes
SHA256: 947A7A33D5486EE7F497666A85675EEB63216D8D48E994812B9E6B9A2ED76ACB
```

输出：

```text
arcaea-client-work\output\Arcaea-Local-NoDownloads-Final.apk
```

原 APK 不覆盖、不修改。

## 客户端资源删除流程

资源处理脚本：

```text
arcaea-client-work\prune-server-songs.py
```

脚本采用 ZIP 原记录复制，不先完整解包 2 GB APK：

1. 打开原 APK，读取 `songlist`、`packlist`、`unlocks`。
2. 从 `songlist` 中只保留白名单 31 首。
3. 重新编号保留歌曲的 `idx`。
4. 计算保留歌曲所属曲包，只保留 `base` 和 `vs`。
5. 只保留 `songId` 在白名单内的解锁项。
6. 检查保留解锁项的条件，不允许继续引用已删除歌曲。
7. 复制原 APK 中不需要修改的文件，保持原始压缩数据和处理方式。
8. 删除旧 APK 签名文件，重新写入三份裁剪后的 JSON。
9. 对 `assets/songs/dl_*`：
   - 保留 `.jpg`、`.jpeg`、`.png` 封面缓存。
   - 删除 `.aff`、`.ogg`、`.wav`、`.mp4` 等谱面、音频和视频文件。

使用方式：

```powershell
python .\arcaea-client-work\prune-server-songs.py `
  --replace-libcocos=<patched-libcocos2dcpp.so> `
  --replace-classes3=<patched-classes3.dex> `
  .\arcaea-client-work\output\Arcaea-Local-Final.apk `
  .\arcaea-client-work\output\Arcaea-Local-NoDownloads-Final-unsigned.apk `
  .\arcaea-client-work\output\Arcaea-Local-NoDownloads-Final.report.json
```

## 为什么不能只删除资源文件

只删除 `assets/songs/dl_*` 而不修改 `songlist` 时：

- 曲目页仍显示下载歌曲。
- 封面退化为默认图片。
- 点击歌曲会触发 `FMOD error 18: File not found` 并闪退。

只修改 `songlist` 而不绕过完整性校验时：

- 应用加载清单后直接 `exit(0)`。
- Android `dumpsys activity exit-info` 表现为
  `EXIT_SELF / status=0`，没有 Java 堆栈。

## 7.1.0c 清单完整性绕过

脚本：

```text
arcaea-client-work\patch-manifest-check.py
```

目标文件：

```text
lib/arm64-v8a/libcocos2dcpp.so
ELF Build ID: 72fb1d586052ef9aac3ddc605fc6aec9adc08dac
```

资源完整性函数起点：

```text
0xA406EC
```

六个需要 NOP 的守门指令：

```text
0xA40B18  0x540013A1  songlist 长度失败分支
0xA40B34  0x350012C0  songlist 摘要失败分支
0xA40B60  0x54001161  packlist 长度失败分支
0xA40B7C  0x35001080  packlist 摘要失败分支
0xA40BA8  0x54000F21  unlocks 长度失败分支
0xA40BC4  0x35000E40  unlocks 摘要失败分支
```

全部替换为 ARM64 NOP：

```text
0xD503201F
```

### 仅修改前两处的错误

最初只发现 `songlist` 的长度和摘要分支，修改后可进入更后面的启动阶段，但
`packlist` 或 `unlocks` 仍会触发静默退出。最终确认三份清单各有一对分支，
必须六处全部处理。

## 空歌曲守卫

客户端内部会按固定 ID 查询歌曲。删除歌曲后，查询可能返回 `null`，调用方
随后访问 `song+0x250`，造成 `SIGSEGV`。

崩溃示例：

```text
pc   0x17C6718
ldrb w8, [x0, #0x250]
x0 = 0
```

修复：

- 原函数入口：`0x17C670C`
- 代码洞：`0x14EF128`
- 若 `x0 == 0`，直接返回 `false`。
- 非空时执行原函数序言并跳回 `0x17C6718`。

这保证客户端按已删除歌曲 ID 做内部探测时，只会得到“不可用”，不会崩溃。

## 空解锁状态守卫

点击本地歌曲时，客户端还会按谱面复合键查询用户解锁状态。已删除歌曲可能
返回空对象，调用方直接计算 `null+0x28`，造成另一处 `SIGSEGV`。

崩溃示例：

```text
pc   0xB11778
add  x1, x19, #0x28
x19 = 0
```

修复：

- 原调用点：`0xB11778`
- 原指令：`0x9100A261`
- 代码洞：`0xDE8C34`
- 空对象时在栈上构造空 vector，然后跳到 `0xB11784`。
- 非空时执行原 `+0x28` 和 vector 拷贝流程。

## 选曲状态迁移

客户端把上次选中的曲包和歌曲保存在：

```text
SharedPreferences: Cocos2dxPrefsFile
songSelectPackId
base_selectedId
vs_selectedId
```

如果历史选择指向已删除歌曲，启动后的曲目页可能仍去加载对应封面或谱面。
最终版只在状态失效时迁移：

- 当前曲包为 `base` 且 `base_selectedId` 不在 31 首白名单中：
  改为 `satisfaction`。
- 当前曲包为 `vs` 且歌曲不是 `arcahv`：改为 `arcahv`。
- 当前曲包既不是 `base` 也不是 `vs`：切回 `base` 和 `satisfaction`。
- 已选本地白名单歌曲不会被覆盖。

该逻辑位于 `classes3.dex` 的 `moe.ext.arc.ExtEntry`。

## ZIP 签名与对齐

最终流程：

1. `zipalign -f 4`
2. `apksigner` 使用原 debug keystore
3. `apksigner verify`

证书与原客户端一致：

```text
CN=Android Debug, O=Android, C=US
SHA256:
B4:E0:74:2B:3B:BB:92:E7:99:69:9F:93:88:E7:C3:08:
10:D5:7B:24:4F:A4:A8:F0:D2:CB:5B:D0:F0:10:45:F5
```

签名结果：

- APK Signature Scheme v2：通过
- APK Signature Scheme v3：通过
- v1：未使用

## 验证结果

最终 APK 已通过：

- ZIP `testzip`
- 4 字节 zipalign 检查
- v2/v3 签名验证
- `aapt dump badging`
- Android 16 / Redmi Turbo 3 / arm64 真机启动
- 曲目页 Arcaea `30/30`
- 总曲包 `1/2`
- 下载歌曲不再显示
- 进入 `Dement ~after legend~ / Future 7+`，音频与谱面正常

## 服务端状态

当前服务器 `/srv/arcaea-public/app/latest version/database/songs` 只有一个
约 16 KB 的 `dement` 示例目录，没有需要删除的下载歌曲集合。

因此本次服务端无需做破坏性删除。保留 `dement` 与客户端随包数据一致。

## 社区参考

优先级：新增功能或兼容修改前，先搜索同版本或邻近版本的 Arcaea 客户端社区
仓库，再自行逆向。

本次使用的关键参考：

- `TIPB5/arcaea-shell`
  - `docs/patches.md`
  - 清单校验、静默 `exit(0)`、资源外置和真机验证记录
- `RinOfficial0615/ArcHelperModule`
  - `src/features/AssetVirtualizer.cpp`
  - `scripts/port_match_70260c_spec.json`
  - 六处摘要守门编码、跨版本函数迁移方法
- `Lost-MSth/Arcaea-server`
  - `latest version/core/download.py`
  - `remote_dl`、下载白名单和服务端歌曲数据规则

## 注意事项

- 不要把“删除下载歌曲”误解为删除所有 `dl_*` 目录。部分封面是客户端内部
  固定访问的 UI 缓存，全部删除会造成空指针崩溃。
- 不要只 NOP 两处摘要守门；三份清单共有六处。
- 不要在服务端数据库或容器内执行清空操作。当前服务端没有 530 首下载曲。
- 原 APK、最终 APK 和调试签名材料不应公开分发，需确认版权、服务条款和
  账号凭据边界。
