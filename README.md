# Arcaea BM

Arcaea 7.1.0c Android 私服客户端和 Lost-MSth Arcaea-server 公网部署资料。

本仓库只包含客户端补丁脚本、服务端部署配置和交接文档，不包含 APK、
游戏歌曲、谱面、音频或账号凭据。

## 主要成果

### 客户端

当前客户端保留：

- 31 首随 APK 完整携带的歌曲
- `tutorial` 特殊教学资源
- `Arcaea` 与 `Black Fate` 两个曲包
- 原有域名重写、SSL Pinning 绕过和 Android 16 arm64 修复

服务器下载型歌曲已从客户端目录和曲目列表中移除。

### 服务端

- 部署目标：`https://arcaea.bantmetor.com`
- Lost-MSth/Arcaea-server 固定提交：
  `c751b283bc4f4c02e0d99bcedb596a3599888128`
- 当前服务端只有约 16 KB 的 `dement` 示例歌曲目录

## 文档

- [客户端打包与加谱交接](arcaea-client-work/CLIENT-PACKAGING.md)
- [删除服务器下载歌曲详细交接](arcaea-client-work/DELETE-DOWNLOADED-SONGS-HANDOFF.md)
- [客户端日常构建说明](arcaea-client-work/README.md)
- [服务端部署交接](arcaea-public-deployment/HANDOFF.md)

## 客户端构建

构建需要用户自行合法持有的 Arcaea 7.1.0c APK，以及 README 和交接文档中
说明的 JDK、Android build-tools、Apktool 和 Python 依赖。

```powershell
pwsh -NoProfile -File .\arcaea-client-work\patch-runtime.ps1 `
  -InputApk "C:\path\to\arcaea_7.1.0c.apk" `
  -OutputApk ".\arcaea-client-work\output\Arcaea-Local-Final.apk"
```

生成仅保留随包歌曲的客户端：

```powershell
python .\arcaea-client-work\prune-server-songs.py `
  --replace-libcocos=<patched-libcocos2dcpp.so> `
  --replace-classes3=<patched-classes3.dex> `
  .\arcaea-client-work\output\Arcaea-Local-Final.apk `
  .\arcaea-client-work\output\Arcaea-Local-NoDownloads-Final-unsigned.apk `
  .\arcaea-client-work\output\Arcaea-Local-NoDownloads-Final.report.json
```

最终 APK 需要通过 `zipalign` 和 `apksigner` 处理，详见客户端交接文档。

## 安全与版权

- 不在 Git 仓库中提交 APK、歌曲、谱面、音频、签名私钥或运行凭据。
- 发布 Release 前确认 Arcaea 客户端和游戏资源的版权及服务条款。
- 不要公开 `.env`、`secrets/`、API Token、Session Secret 或账号密码。
- 服务端更新前先备份 `/srv/arcaea-public/data`。

