# 下载型歌曲卡在下载按钮：故障定位与续作说明

## 当前状态

服务端下载库、checksum、URL 和文件内容都已验证正常，不需要重新上传或重建
服务端歌曲库。

当前可覆盖安装的本地 APK：

```text
arcaea-client-work/output/Arcaea-Local-DownloadLibrary-Final.apk
size:   2,549,958,598 bytes
sha256: 1919196FA572307DAD158BE669A227F9EB8B936B53DD0D2E8BEA184F7C4CB3DB
```

本轮只完成了故障定位和客户端补丁验证构建。未签名与对齐中间包已经清理，
没有安装到手机，避免覆盖当前可运行版本。

## 复现结果

选择下载型歌曲 `II` 后，服务端请求正常：

```text
GET /concentrateavailable/43/serve/download/me/song?sid=II&url=true
```

两个文件均返回 HTTP 200：

```text
Cocos2dxDownloader: onSuccess(i:200 ... file:/data/user/0/moe.ext.arc/files/dl/II_2.tmp)
Cocos2dxDownloader: onSuccess(i:200 ... file:/data/user/0/moe.ext.arc/files/dl/II.tmp)
```

## 根因

问题位于 APK 自带的 Cocos2d-x Java 下载器，而不是服务端或音乐文件：

```text
smali_classes2/org/cocos2dx/lib/FileTaskHandler.smali
```

原始 `FileTaskHandler.onSuccess()` 会在 HTTP 下载完成后执行：

```java
getTargetFile().renameTo(_finalFile);
onFinish(_id, 0, null, null);
```

它没有检查 `renameTo()` 的返回值，随后无条件向原生层报告成功。只要重命名
失败，`.tmp` 文件仍在，正式缓存文件不存在，所以原生层不会把歌曲标记为已
下载，界面也继续显示下载按钮。

## 已验证的修复方案

增加 `org.cocos2dx.lib.DownloadFileFinalizer`，由它完成下载文件提交：

1. 如果目标路径是旧文件，删除旧文件。
2. 如果目标路径是异常目录，递归删除冲突目录。
3. 优先执行 `renameTo(finalFile)`。
4. 重命名失败时，用文件流复制 `.tmp` 到正式目标。
5. 比较源文件和目标文件长度。
6. 仅在正式文件完整可用后返回 `null`；任何失败都返回错误字符串。

`FileTaskHandler.onSuccess()` 改为：

```java
String error = DownloadFileFinalizer.finalizeDownload(
        getTargetFile(), _finalFile);
_downloader.onFinish(_id, 0, error, null);
```

该补丁的 DEX 已成功组装一次，并成功完成 APK 资源原样复制、4 字节对齐和
大包 ZIP32 修复。由于用户要求暂停，最终签名和真机覆盖安装尚未执行。

## 续作步骤

1. 重新下载 Baksmali/Smali 2.5.2、JDK 17、Android build-tools 和
   `heisai/zipalign`。本轮临时工具已按空间要求删除。
2. 只反编译当前最终 APK 的 `classes2.dex`；不要使用旧 APK 的 DEX 覆盖。
3. 修改 `FileTaskHandler.onSuccess()` 并加入 `DownloadFileFinalizer`。
4. 用 Smali 重新组装 `classes2.dex`。
5. 以原始压缩数据复制当前 APK 的其余所有条目，仅替换 `classes2.dex`。
6. 运行 `zipalign.py -f -v 4`，随后执行
   `repair-large-apk-zip32.py`。
7. 使用 `Arcaea-Local-Static-Library.keystore` 签 v2/v3。
8. 覆盖安装后先测试 `II`，再测试 `bangingstrike`：
   - 下载按钮消失；
   - 可以进入谱面；
   - 重启客户端后仍保持已下载状态。
9. 真机验证成功后，再替换最终 APK 并更新哈希。

## 清理结果

已删除：

- 本轮 2.55 GB 未签名 APK；
- 本轮 2.55 GB 对齐 APK；
- Rated、初版 DownloadLibrary、Covers 三个旧 APK；
- 旧 `.idsig` 和旧 APK 哈希文件；
- 反编译目录、Smali 工具、JDK、build-tools、zipalign 和 ADB 临时目录；
- 服务端下载库的重复临时传输目录。

保留：

- 当前可运行最终 APK 及其 SHA256；
- `arcaea-download-library-11plus.zip`；
- 签名 keystore；
- 构建报告与本文档。

---

# 2026-12-13 续作状态与最新崩溃日志

## 当前设备状态

设备当前安装的是本轮实验包：

```text
arcaea-client-work/output/Arcaea-Local-Final-ButtonFix2-aligned.apk
size:   2,550,118,342 bytes
sha256: 3FF0BDBE338BBC2C0DD757E0E5407E8540E79EEBEB442BADAE2680807C384DA5
package: moe.ext.arc
version: 7.1.0c
```

该包可以启动主界面，但进入曲库时会原生崩溃。回滚到上一稳定包可执行：

```powershell
adb install -r -d `
  arcaea-client-work/output/Arcaea-Local-DownloadLibrary-Final.apk
```

上一稳定包：

```text
arcaea-client-work/output/Arcaea-Local-DownloadLibrary-Final.apk
size:   2,549,958,598 bytes
sha256: 1919196FA572307DAD158BE669A227F9EB8B936B53DD0D2E8BEA184F7C4CB3DB
```

## 已确认的完整链路

### 1. Java 下载落盘问题

原版 `FileTaskHandler.onSuccess()` 调用 `renameTo()` 后不检查返回值，仍向原生层
报告成功。Java 补丁后，内部下载文件已经正确落盘且 MD5 与服务端完全一致：

```text
II
  II     15,040,899  b6babccf09c632337788c68056fbeace
  II_2      195,678  be4595c14b15493bae4e6c76ccf6bd13

igallta
  igallta     3,379,358  0a3cc179903517bbc1085ac7d2d625c0
  igallta_2      35,697  08f5b9a3b5327ab2ab0f0fa0cde16049

bangingstrike
  bangingstrike     2,506,606  e25f164566e992a766c16d650b71951f
  bangingstrike_2      71,582  1a7ee482edce90b871a8d3b0227703d5
```

因此服务端、下载 URL、文件内容和 Java 下载完成逻辑都不是当前问题。

内部缓存路径：

```text
/data/user/0/moe.ext.arc/files/dl/
```

### 2. 曲目卡片下载按钮真实逻辑

关键调用位置：

```text
0x19d5f60  卡片更新路径
0x123d8e8  卡片下载状态判定
0xedf0f0  查询 DownloadManager 文件状态
0xc497a4  单曲/文件组状态底层实现
```

`0x19d5f60` 读取：

```text
x0 = Song*
w1 = difficulty
```

随后读取 `Song + 0x1c0` 的 `remote_dl`，根据 `0x123d8e8` 的返回值在：

```text
0x19d5f8c  清除/已下载图
0x19d5fd8  img/download.png
```

之间切换。已确认只改 `0x123d8e8` 或直接改 `remote_dl` 读取会影响其他状态机逻辑，
不能全局强制为 0。

## 静态补丁方案

使用的代码洞：

```text
.text cave: 0xa46a2c
cave size:  1492 bytes
target:     0x123d8e8
```

目标函数入口写入：

```text
0x123d8e8: b #0xa46a2c
```

代码洞逻辑：

1. `Song* == null` 时返回 1。
2. `remote_dl == false` 时返回 0，本地歌曲不受影响。
3. 从 `Song*` 的 libc++ `std::string` ID 读取歌曲 ID。
4. 检查 `/data/user/0/moe.ext.arc/files/dl/<song_id>`。
5. 检查 `/data/user/0/moe.ext.arc/files/dl/<song_id>_<difficulty>`。
6. 两个文件都存在返回 0，否则返回 1。
7. 文件检查使用 ARM64 `faccessat` 系统调用 48。

带问题的最新原生文件：

```text
C:\Users\Admin\AppData\Local\Temp\arcaea-build-resume-20261213\
  libcocos-710c-filecheck-v2.so
```

## 两次崩溃及修复状态

### 崩溃 1：写指针未重置

第一次补丁在 `0xa46a8c` 崩溃：

```text
Fatal signal 11 (SIGSEGV), code 2 (SEGV_ACCERR)
fault addr: 0x6f1e647b32
PC: 0xa46a8c
```

原因：复制路径前缀后，`x2` 仍指向代码洞中的只读前缀，没有移动到栈上的
写入位置。已通过增加：

```asm
mov x2, x3
```

修复。

### 崩溃 2：系统调用前覆盖写指针

最新安装包在 `0xa46ac0` 崩溃：

```text
19:56:47.506
Fatal signal 11 (SIGSEGV), code 1 (SEGV_MAPERR)
fault addr: 0x0000000000000000
pid: 3514
tid: 12661
PC: 0xa46ac0
LR: 0x19d5f64

x2 = 0x0
x5 = 0x5f
x8 = 0x30
sp = 0x6f1a0daf60
```

对应指令：

```asm
0xa46abc  mov w5, #'_'
0xa46ac0  strb w5, [x2], #1
```

原因：调用 `faccessat` 前把 `x2` 设成参数 `mode=0`，系统调用返回后又把 `x2`
当作路径尾指针写 `_`。指针已经变成 0，因此发生空指针写。

## 下一次只需修改这一处

在第一次 `faccessat` 前保存路径尾指针，系统调用返回后恢复：

```asm
mov x9, x2
mov x0, #-100
mov x1, sp
mov w2, #0
mov w3, #0
mov x8, #48
svc #0
mov x2, x9
```

第二次 `faccessat` 前也可以保存 `x9`，但之后不再写路径，因此不是必需的。

## 建议续作步骤

1. 重新生成 `libcocos-710c-filecheck-v3.so`，加入上述 `mov x9, x2` /
   `mov x2, x9`。
2. 用 `faccessat` 检查：
   - `II` 和 `II_2` 存在时返回 0；
   - 只有 `II` 或只有 `II_2` 时返回 1。
3. 只替换当前实验 APK 中的 `lib/arm64-v8a/libcocos2dcpp.so`。
4. 重新 zipalign、修复 ZIP32、签 v2/v3。
5. 覆盖安装后测试：
   - `II` 显示为已下载并可以进入；
   - 未下载的 11+ 曲继续显示下载按钮；
   - 完成一首新下载后按钮消失。

## 本轮保留工具

继续工作可直接复用：

```text
C:\Users\Admin\AppData\Local\Temp\arcaea-build-resume-20261213\
```

其中仍保留：

- JRE 17；
- Android build-tools 36；
- zipalign；
- Smali/Baksmali；
- Frida Gadget 与诊断 APK；
- 已解包的 `classes2.dex` / `smali2`；
- 原生补丁文件和反汇编辅助脚本。

构建工具和中间试听目录清理后，当前 C 盘剩余约 19 GB。

---

# 2026-12-13 v3 补丁完成状态

## v3 修复

已在第一次 `faccessat` 前保存路径尾指针：

```asm
mov x9, x2
...
svc #0
mov x2, x9
```

并生成：

```text
C:\Users\Admin\AppData\Local\Temp\arcaea-build-resume-20261213\
  libcocos-710c-filecheck-v3.so
sha256: 6A474FA4125765157408F93CDAD17FDA533060C51C652B8A627322AF98C72BC1
```

## 离线 ARM64 模拟结果

用 Unicorn 执行补丁代码，模拟 `faccessat`：

```text
II + II_2 都存在 -> 返回 0
只有 II          -> 返回 1
remote_dl=false  -> 返回 0
三条路径均正确恢复 SP
```

v3 不再包含前两次补丁的写指针错误。

## v3 安装包

```text
arcaea-client-work/output/Arcaea-Local-Final-ButtonFix3-aligned.apk
size:   2,550,118,342 bytes
sha256: 1FF838BC05C05297DD8A353C08B82B54C4E275CEB4859446F27CFA55D2B77A18
```

签名状态：

```text
APK Signature Scheme v2: true
APK Signature Scheme v3: true
```

该包尚未安装。连接时用户提供的无线调试地址被目标设备拒绝：

```text
<WIRELESS_DEBUG_ADDRESS> -> connection refused
```

`adb mdns services` 发现过旧地址 `<WIRELESS_DEBUG_ADDRESS>`，但同样已经失效。
下次继续时应重新打开手机的无线调试，并提供当前端口。

## 下次安装与验证

```powershell
adb install -r -d `
  arcaea-client-work/output/Arcaea-Local-Final-ButtonFix3-aligned.apk
```

随后验证：

1. 启动后进入 Arcaea 曲包不闪退。
2. `II` 和 `II_2` 已存在，`II` 不应再显示下载按钮。
3. 任意尚未下载的 11+ 曲仍显示下载按钮。
4. 下载一首新曲后，无需重启，按钮应在返回曲目列表后消失。

---

# 2026-12-13 真实下载曲试听完成

## 最终安装包

```text
arcaea-client-work/output/Arcaea-Local-Final-ButtonFix3-Previews-aligned.apk
size:   2,602,178,502 bytes
sha256: 68C6A953F260CD9788664AB16C746383FA0ACC250FE3C1CA31DCEE5244E7D9AB
```

签名状态：

```text
APK Signature Scheme v2: true
APK Signature Scheme v3: true
```

该包已覆盖安装并验证：

- 能进入 Arcaea 曲包，无此前的原生闪退；
- `II` 不再显示下载按钮；
- `II` 进入曲目页后播放真实试听，Android 音频流
  `maxAmplitude` 非零；
- 下载文件存在性检查保留按歌曲 ID + 难度判断，不会全局隐藏下载按钮。

## 试听生成规则

对 127 首 `remote_dl=true` 曲目，从服务端下载库中的
`<song_id>/base.ogg` 截取：

```text
起始时间 = songlist.audioPreview / 1000
结束时间 = songlist.audioPreviewEnd / 1000
```

输出到：

```text
assets/songs/dl_<song_id>/preview.ogg
```

参数：

```text
OGG Vorbis
44.1 kHz
stereo
quality q:a=3
```

结果：

```text
preview entries:  127
total bytes:      53,021,234
elapsed:          ~180 seconds
```

三首源音频短于 songlist 标称终点，按实际文件末尾结束：

```text
noir     11.935 s
ramen    11.633 s
qlifact  11.192 s
```

`60s/base.ogg` 实际是带 ID3/封面的 MP3，自动探测失败，生成时强制使用
`-f mp3` 解码，最终试听正常。

完整试听清单：

```text
C:\Users\Admin\AppData\Local\Temp\arcaea-build-resume-20261213\
  previews-real-manifest.json
```

APK 构建报告：

```text
arcaea-client-work/output/Arcaea-Local-Final-ButtonFix3-Previews.report.json
```

## 可复现脚本

`add-download-cover-cache.py` 已增加 `--preview-dir`：

```powershell
python .\arcaea-client-work\add-download-cover-cache.py `
  --input-apk <input.apk> `
  --output-apk <output-unsigned.apk> `
  --report <report.json> `
  --preview-dir <directory-containing-song-id.ogg>
```

脚本会：

1. 跳过输入 APK 中将被替换的 `preview.ogg`；
2. 按歌曲 ID 使用 `<song_id>.ogg`；
3. 以 `ZIP_STORED` 写入真实试听文件；
4. 保持封面别名和原有其他资源不变。
