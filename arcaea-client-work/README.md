# Arcaea 7.1.0c 本地客户端补丁

这个目录包含连接 `https://arcaea.bantmetor.com` 所需的便携工具链和补丁配置。
不包含游戏 APK、歌曲、谱面、音频或其他游戏资源。

完整打包记录、踩坑和后续加谱说明见
[CLIENT-PACKAGING.md](CLIENT-PACKAGING.md)。

大 APK 构建、定数修改和下载型曲库拆分步骤见
[BUILD-AND-DOWNLOAD-LIBRARY.md](BUILD-AND-DOWNLOAD-LIBRARY.md)。

删除服务器下载歌曲的完整实现、原生补丁偏移和真机验证记录见
[DELETE-DOWNLOADED-SONGS-HANDOFF.md](DELETE-DOWNLOADED-SONGS-HANDOFF.md)。

## 输入要求

- 用户自行合法持有的完整 Arcaea 7.1.0c Android APK。
- 默认输入路径：

```text
C:\Users\Admin\Desktop\arcaea_7.1.0c.apk
```

- 文件必须具有完整的 ZIP 中央目录和 `AndroidManifest.xml`。不完整的下载不能
  补丁或恢复。

## 已配置内容

```text
api host:  arcaea.bantmetor.com
auth host: arcaea.bantmetor.com
package:   moe.ext.arc
app name:  Arcaea Local
```

应用使用有效 HTTPS 证书；最终版本通过修正后的 `libext.so` 在运行时改写
libcurl URL，并处理客户端 SSL certificate pinning。修改包名后可以与官方游戏
并存。

## 运行

完整 APK 放到默认路径后执行：

```powershell
pwsh -NoProfile -File "C:\Users\Admin\Desktop\Bantmetor-server-backup-20261208-101747\arcaea-client-work\patch-runtime.ps1"
```

默认输出：

```text
C:\Users\Admin\Desktop\Bantmetor-server-backup-20261208-101747
  \arcaea-client-work\output\Arcaea-Local-Final.apk
```

也可以显式指定输入输出：

```powershell
pwsh -NoProfile -File "...\patch-runtime.ps1" `
  -InputApk "C:\path\to\arcaea_7.1.0c.apk" `
  -OutputApk "...\arcaea-client-work\output\Arcaea-Local-Final.apk"
```

脚本会执行解包、动态域名与 SSL 补丁、重打包、zipalign 和签名。原 APK 不会被
修改。打包前请确认 arm64 `libext.so` 已应用
`patch-libext-permissions.py` 中的 Android 16 修复。

## 已准备的便携工具

- Microsoft OpenJDK 17.0.13
- Android build-tools 35.0.0
- Android platform-tools
- Apktool 3.0.3
- Arcaea Private Server Patcher
  `2521f09bdffbb0bd07d99e3cdc7a2535a27fb805`
- Python 虚拟环境与 PyYAML
- 已修复的 arm64 `libext.so`

## 最近一次成功输出

```text
Input:
C:\Users\Admin\Desktop\arcaea_7.1.0c.apk
  versionName: 7.1.0c
  versionCode: 1209904
  original package: moe.low.arc

Output:
C:\Users\Admin\Desktop\Bantmetor-server-backup-20261208-101747
  \arcaea-client-work\output\Arcaea-Local-Final.apk
  package: moe.ext.arc
  label: Arcaea Local
  ABIs: arm64-v8a, armeabi-v7a
  size: 2,146,708,035 bytes
  SHA256: 947A7A33D5486EE7F497666A85675EEB63216D8D48E994812B9E6B9A2ED76ACB
```

输出 APK 已在 Android 16 / arm64 真机验证，并通过 ZIP 完整性和
APK Signature Scheme v2/v3 检查。armeabi-v7a 的 Android 16 修复尚未验证。

## 仅保留随包歌曲的精简版

精简版只保留 APK 本身已经携带完整音频和谱面的 31 首歌曲：

```text
output\Arcaea-Local-NoDownloads-Final.apk
```

资源构建脚本：

```powershell
python .\prune-server-songs.py --replace-libcocos=<patched-libcocos2dcpp.so>
```

`prune-server-songs.py` 将 `songlist` 从 561 条裁剪到 31 条，将 `packlist`
从 63 个曲包裁剪到 `base`、`vs`，将 `unlocks` 从 483 条裁剪到 47 条。
下载曲的谱面、音频和试听已删除；静态封面保留作客户端内部 UI 缓存。

`patch-manifest-check.py` 对 7.1.0c arm64 `libcocos2dcpp.so` 应用以下补丁：

- NOP 三份静态清单的长度与摘要比较分支
- 删除歌曲被内部固定 ID 查找时返回不可用，而不是解引用空指针
- 解锁状态缺失时返回空集合，而不是继续解引用空对象

精简版沿用原 `moe.ext.arc` 包名和 debug 证书，可以覆盖安装。

当前精简版信息：

```text
size:   1,868,375,571 bytes
SHA256: B3C509B684FCDB27179DDBDA266A8982263E9519B191F8CAA7589340423EE287
```

已在 Android 16 / Redmi Turbo 3 真机进入曲目界面，Arcaea 曲包显示
`30/30`，曲包总数为 `1/2`，下载歌曲不再出现，并已实际进入本地曲
`Dement ~after legend~ / Future 7+` 游玩。
