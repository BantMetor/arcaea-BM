# World Extend 单曲下载故障交接

更新日期：2026-12-14  
状态：**登录与服务端已恢复；包内单曲下载仍未解决**

## 结论摘要

- 四个曲包已位于 `Arcaea` 分类，包内歌曲及下载标记正确。
- 账号源点发放完成。4 个既有账号共增加 36000，当前用户余额为 6200。
- 服务端已在真实容器中验证能为 `eligos` 生成单曲 URL：

```text
download_prefix https://arcaea.bantmetor.com/download/
url_origins [('https', 'arcaea.bantmetor.com', None)]
url_paths ['/download/eligos/2.aff', '/download/eligos/base.ogg']
```

- 客户端点击 `eligos` 的单曲下载图标后，会弹出“无法连接至服务器”。
- 点击后客户端日志没有出现 `/download/eligos`，也没有
  `Cocos2dxDownloader`、`FileTaskHandler` 成功/失败记录。
- 日志只出现 curl SSL 选项设置，没有随即设置有效的 `CURLOPT_URL`。
- 因此问题已收敛在客户端下载入口：客户端没有把有效 URL 传给下载器。

服务端不再作为首要修改目标。

## 当前版本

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

诊断账号：

```text
user: BantMetor
user_id: 2000002
ticket: 6200
ban_flag: None
packs: ['extend', 'extend_2', 'extend_3', 'extend_4']
```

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
4. 客户端没有生成有效 `CURLOPT_URL`。

因此不能继续归因于：

- 服务端未生成 URL；
- 账号未购买曲包；
- 音乐文件缺失；
- HTTP 证书或域名错误；
- 歌曲 ID 中的空格。`eligos` 不含空格，同样失败。

## 高概率根因

启动聚合请求包含：

```text
/serve/download/me/song?url=false
```

该响应只包含文件校验值，不包含实际下载 URL。客户端点击单曲后没有再次请求
`url=true`，而是直接进入下载流程，最终得到空 URL。

需要验证并修复的客户端路径：

```text
歌曲卡片下载按钮
  -> 当前 selected Song
  -> 查询或请求单曲 URL
  -> curl_easy_setopt(CURLOPT_URL, ...)
  -> Cocos2dxDownloader
```

断点就在第二步与第三步之间。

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

### 7. 空格的 URL 编码仍应保留

虽然 `eligos` 证明空格不是主因，但以下歌曲 ID 确实含空格：

```text
Eternity Break
MALKUTH -The Last Ruler of Terrestrials
```

服务端已使用 `urllib.parse.quote` 编码歌曲 ID 和文件名，应保留。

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

## 下一步建议

### 第一优先：客户端原生诊断

不要继续修改服务端。对正式 APK 的副本做临时诊断构建：

1. 注入 Frida Gadget。
2. Hook `libcocos2dcpp.so` 导出的 `curl_easy_setopt`。
3. 重点记录：

```text
CURLOPT_URL 参数
当前 Song ID
当前曲包 ID
selected difficulty
调用栈
```

目标是确认是 NULL，还是错误地传入了曲包 ID/官网域名。

### 第二优先：补上单曲 URL 请求

如果确认拿到 NULL，客户端需要在点击下载时发起：

```text
/serve/download/me/song?sid=<song_id>&url=true
```

使用响应中的 `audio.url` 和 `chart.url` 启动下载，不要走整包下载入口。

### 第三优先：只在需要时调整服务端

只有在客户端确实设计为直接使用聚合 URL 时，才考虑让服务端在**单独下载响应**
中返回 URL。不要再扩大登录聚合响应。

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
