# World Extend v4 单曲下载修复与验收

更新日期：2026-12-14  
状态：**已构建 v4 ARM64 单曲下载修复，服务端仍为 v3。两首单曲下载、重启保留和进入谱面已通过真机验收。**

## v4 客户端

- `output/Arcaea-Local-WorldExtend-v4-Final.apk`，2,602,195,168 字节。SHA256 为 `22EC09B23627D3AB845EFFFB83C78484A91135A31EDDFCB5EF43AA1E66AE21BD`。
- v3 真机在 19:34:45 记录到选中 eligos、难度 2、单曲判定为 0，随后展开 extend 并提交 18 首。v4 在歌曲卡片处理函数的 0x145e79c 处保留选中歌曲，走原生单曲确认流程。独立整包入口保持原样。
- 在单曲元数据 URL 构造循环的 0x1275c30 处复用客户端已有的 UTF-8 百分号编码函数，原始歌曲 ID 和文件名不变。
- 仅更改 ARM64 的 libcocos2dcpp.so。与 v3 对照，8,417 项中其余条目 CRC 一致。4 字节对齐、ZIP 全检、v2/v3 签名和同证书检查通过。32 位客户端仍保留 v3 行为。
- `build-worldextend-v4.py` 以原版 v3 正式 APK 和不存在的输出路径为参数，生成未签名 APK。签名后运行 `python check-worldextend-v4.py <v4.apk>`。离线 Unicorn 测试通过，覆盖两种原分组判定、127 个真实歌曲 ID 和 3 个边界用例。模拟了分配、格式化和流写入，不覆盖实际网络。
- 真机验收通过。安装后设备端哈希与 v4 一致，调试已关闭。19:39:14 和 19:39:20 分别确认 eligos 和 Eternity%20Break 的请求各带一个 sid 且 url=true，两首曲的音频、谱面共四次 Cocos2dxDownloader.onSuccess 均为 HTTP 200。重启后用户确认仍为已下载且可进入谱面，日志未出现两首曲的重复下载。无需改动服务端、登录聚合、购买逻辑、全局 remote_dl 或 Java 下载收尾。

## v3 故障记录

### 故障摘要

- 四个曲包已位于 `Arcaea` 分类，包内歌曲及下载标记正确。
- 服务端已在真实容器中验证能为 `eligos` 生成单曲 URL：

```text
download_prefix https://arcaea.bantmetor.com/download/
url_origins [('https', 'arcaea.bantmetor.com', None)]
url_paths ['/download/eligos/2.aff', '/download/eligos/base.ogg']
```

- 客户端点击 `eligos` 的单曲下载图标后，会弹出“无法连接至服务器”。
- 点击后客户端日志没有出现 `/download/eligos`，也没有
  `Cocos2dxDownloader`、`FileTaskHandler` 成功/失败记录。
- 真机确认，点 `eligos` 后客户端构造的是 World Extend 1 全部 18 首远程曲的元数据请求。其中 `Eternity Break` 的空格未编码，客户端解析 URL 失败，未进入域名改写或文件下载阶段。

## 2026-12-14 v3 真机原生诊断

使用 v3 副本，仅 AndroidManifest.xml 开启调试。8,417 个条目中其余条目 CRC 均未变，ZIP 全检通过，v2/v3 签名通过，证书与原版一致。通过 Android NDK LLDB 观察 ARM64 客户端，未修改服务端。诊断后已覆盖恢复正式 v3，设备端 APK 的 SHA256 与基准一致，已关闭调试。以下为设备本地时间，仅保留分类结果。

| 时间 | 操作及观测 |
|---|---|
| 19:21:43、19:21:46、19:21:58 | 三次均传入 18 个 ID，元数据请求带多个 sid 和 url=true，URL 解析返回 3，未取得主机名，提前退出。 |
| 19:23:38–39 | 对照组成绩请求正常到达 CURLOPT_URL，设置返回 0。 |
| 19:23:42–43 | 用户单点 eligos。解析前为官方域名，参数中 18 个 sid 排序后与 v3 清单中 extend 全部远程曲完全一致，包含 eligos 和原始字面量 `sid=Eternity Break`。空格检查命中，随后提前退出。 |

代码位置为该 v3 的 `libcocos2dcpp.so` ELF 虚拟地址。

1. `0x1275bf0` 处的 ID 列表长度为 18。构造器按元素重复追加 sid，元素之间用 & 连接。
2. `0x1206878` 处的请求对象已有完整元数据 URL。这里的官方域名与正常成绩请求一样，位于运行时域名改写之前。
3. `0x7d1d90` 调用 strchr 查找 ASCII 0x20。真机在 `0x7d1d94` 观察到非空结果，随后 `0x7d1d98` 设置错误码 3。`0x120698c` 检查解析返回值，`0x12069e8` 提前退出。故障发生在 `0x1206d38` 设置 CURLOPT_URL 之前。
4. 尚未取得文件下载 URL。18 个 sid 说明客户端请求了整包的下载元数据，不能据此断言会下载 18 首文件。修复后需单独验证文件队列。

不记录完整 URL、原始查询串、响应正文、设备连接信息或账号信息。

## 2026-12-14 v3 离线复核

- APK、曲库 ZIP、独立 songlist 的 SHA256 均与构建报告和校验文件一致。三处 songlist 解析结果一致，127 首远程曲对应的 297 个预期音频和谱面条目齐全，曲库 ZIP 的 CRC 检查通过。以上只验证本地文件。
- APK 内 arm64 的 libext.so 与本地 patcher 模板逐字节一致。对应源码 `native/src/hooks/NetworkRedirectHook.cpp` 第 87–98 行仅在 rewrite_url 成功时打印 CURLOPT_URL。NULL、空串、裸 ID 和无需改写的合法 URL 均可能没有这条日志。
- 对 v3 的 arm64 libcocos2dcpp.so 做内存副本静态检查。地址均为该版本 ELF 虚拟地址。0x1275bf0 比较 ID 序列首尾，非空路径在 0x1275c08、0x1275cbc、0x1275d14 分别引用 sid=、serve/download/me/song? 和 &url=true。空序列路径在 0x1275db8 引用 serve/download/me/song?url=true。空序列仍有请求路径，不能推断为空 URL。
- 真机已确认构造和解析分支，详见上节。

## v3 基准版本（构建输入）

### 客户端

```text
arcaea-client-work/output/Arcaea-Local-WorldExtend-v3-Final.apk
size:   2,602,178,514 bytes
sha256: 4C68BDEFE0C454B1F5E3A98277AEA28D068049ED2202C6B6A7CE590996C88C7D
```

曲包分配：

| 曲包 | 内部 ID | 歌曲 | 无需下载 | 单曲下载 |
|---|---|---:|---:|---:|
| World Extend 1 | `extend` | 48 | 30 | 18 |
| World Extend 2 | `extend_2` | 48 | 17 | 31 |
| World Extend 3 | `extend_3` | 48 | 13 | 35 |
| World Extend 4 | `extend_4` | 49 | 6 | 43 |

新增 193 首均使用：

```text
set = 所属曲包 ID
purchase = 所属曲包 ID
```

下载型歌曲继续使用歌曲级 `remote_dl=true`。原有 31 首保持不变。

### 服务端

```text
arcaea-client-work/output/arcaea-download-library-worldextend-v3.zip
sha256: B31FD88929DFA8EA9F3DD11B10C932A89D6B70F1C765A5041F38A75C63DDDA58
```

单独的服务端曲目清单：

```text
arcaea-client-work/output/Arcaea-Local-WorldExtend-v3.songlist.json
sha256: 2D9E4F80EF55557A82F687F9E4E346B918A9B5FBAC6E86A9002C5A3498D4FDCF
```

当前快速部署方案使用只读源码挂载：

```yaml
services:
  arcaea:
    volumes:
      - "./app/latest version:/app:ro"
```

不要再用 `docker cp` 写入运行容器，容器 rootfs 标记为只读。

## 已确认正常的链路

真机测试账号已拥有四个曲包。

诊断歌曲：

```json
{
  "id": "eligos",
  "set": "extend",
  "purchase": "extend",
  "remote_dl": true,
  "world_unlock": false
}
```

服务端生成结果：

```text
result_keys ['audio', 'chart']
chart_keys ['2']
audio_url_count 1
chart_url_count 1
```

这说明：

- 账号拥有曲包。
- 下载授权正常。
- 谱面和音频文件都能被服务端定位。
- 公网 HTTPS 下载前缀正确。

## 客户端具体现象

点击 `eligos` 右侧圆形下载图标后：

1. 游戏弹出错误框“无法连接至服务器”。
2. 并未进入正常的下载进度。
3. 客户端日志没有请求 `/download/eligos/...`。
4. 原生解析在设置 `CURLOPT_URL` 之前失败。

因此不能继续归因于：

- 服务端未生成 URL；
- 账号未购买曲包；
- 音乐文件缺失；
- HTTP 证书或域名错误。

## 登录和下载是两次独立操作

登录聚合的 `/serve/download/me/song?url=false` 保持不变。点击后客户端已经构造 `url=true` 请求，但在本地解析阶段失败。没有证据支持登录聚合需要返回全部 URL。

## 已经踩过的坑

### 1. `purchase=""` 不是正确包曲模型

最初把新增歌曲的 `purchase` 设成空字符串。后来对照可正常工作的包曲模型，
确认应当：

```text
purchase = 所属曲包 ID
```

当前 v3 已修正，但客户端下载仍然失败，因此这不是唯一根因。

### 2. 自动免费与 9000 源点是两套方案

曾尝试服务端自动拥有四个包，但用户最终选择“每账号 9000 源点、用源点购买”。

不要重新启用自动免费拥有逻辑。9000 源点发放已经执行，迁移标记会阻止重复
发放，不要再次执行迁移脚本。

### 3. 分区必须是 `arcaea`

`section: "collab"` 会把包放进联动栏。当前正确值为：

```text
section = "arcaea"
```

### 4. 空 `songlist` 会让容器启动失败

服务端曾因空的 `database/songs/songlist` 出现：

```text
json.decoder.JSONDecodeError: Expecting value: line 1 column 1 (char 0)
```

必须通过：

```bash
python3 -m json.tool "app/latest version/database/songs/songlist" >/dev/null
```

### 5. 容器 rootfs 只读

`docker cp` 会失败：

```text
container rootfs is marked read-only
```

当前使用源码只读 bind mount，不构建镜像、不写容器。

### 6. 登录聚合不能强制塞入全部下载 URL

曾把聚合接口的 `url=false` 强制改成 `url=true`。该尝试导致重新登录失败，
已经回滚。当前登录链路保持 `url=false`。

如果要再次测试该方向，必须放在独立的下载请求里，不能影响登录聚合。

### 7. 对每个查询参数值进行编码

`eligos` 自身不含空格，但同一请求还包含其他歌曲。v3 清单中各包远程曲含空格的 ID 如下。仅第一包已真机复现。

- extend — `Eternity Break`
- extend_2 — `PRAGMATISM -RESURRECTION-`
- extend_3 — `Stardust Ray`
- extend_4 — `MALKUTH -The Last Ruler of Terrestrials`、`the prophet's gear`

服务端对文件路径的编码发生在后续阶段，应保留。客户端构造元数据查询时也要对 sid 值进行一次 UTF-8 百分号编码。

### 8. 无线 ADB 不允许注入触摸

设备返回：

```text
INJECT_EVENTS permission denied
```

无法自动点击游戏界面，只能让用户在手机上手动操作，再读取 logcat。

### 9. GitHub Raw 在服务器上常超时

服务器下载文件请使用 jsDelivr：

```text
https://cdn.jsdelivr.net/gh/BantMetor/arcaea-BM@<commit>/...
```

### 10. 不要修改 `remote_dl` 全局读取

历史补丁已验证：直接影响 `remote_dl` 读取会破坏其他状态机。保留现有
歌曲级 `remote_dl` 和卡片状态判断。

### 11. 旧的重命名补丁不要重试

先前下载按钮不消失的问题已通过 `DownloadFileFinalizer` 修复。当前故障发生在
进入下载器之前，与旧 `renameTo()` 问题不同。

## v4 修复目标与回归范围

1. 单曲按钮只传当前歌曲 ID。先核对按钮与元数据构造器之间传入列表的来源，保留其他入口的整包语义。不要硬编码 eligos。
2. 对每个 sid 的原始值单独做一次百分号编码，空格转为 `%20`，保留查询分隔符。不要改歌曲 ID、资源目录名或客户端缓存键。
3. 真机分别验证 `eligos` 和 `Eternity Break`，核对元数据请求只有当前曲的 sid、文件下载任务仅对应当前曲。再回归其余三个包及正常登录。不要修改服务端或登录聚合。

## 验收标准

使用 `eligos` 验证：

```text
1. 点击单曲下载图标后不出现“无法连接至服务器”
2. 客户端出现 /download/eligos/base.ogg 或 /download/eligos/2.aff
3. 服务端对两个文件返回 200
4. 客户端出现 FileTaskHandler.onSuccess
5. 只下载该曲，不下载整个 World Extend 1
6. 下载完成后按钮消失
7. 重启客户端后仍显示已下载
```

## 保留文件

- `Arcaea-Local-WorldExtend-v4-Final.apk`（仅本地）
- [v4 SHA256](output/Arcaea-Local-WorldExtend-v4-Final.apk.sha256)
- [v4 构建及真机验收报告](output/Arcaea-Local-WorldExtend-v4-Final.report.json)
- [v4 构建脚本](build-worldextend-v4.py)
- [ARM64 离线回归测试](check-worldextend-v4.py)
- `Arcaea-Local-WorldExtend-v3-Final.apk`
- `arcaea-download-library-worldextend-v3.zip`
- `Arcaea-Local-WorldExtend-v3.songlist.json`
- 上述文件的 SHA256
- `WorldExtend-Pack-Plan.json`
- `WorldExtend-Pack-Plan.md`
- `plan-worldextend-packs.py`
- `apply-worldextend-packs.py`
- `patch-worldextend-memory-grant.py`
- `grant-9000-memories-once.sh`
- `deploy-worldextend-fix-fast.sh`
- `compose.fast.override.yaml`

签名 keystore 必须私下保留，不能提交到公开仓库。
