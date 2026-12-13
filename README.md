# Arcaea BM

Arcaea 7.1.0c Android 私服客户端和 Lost-MSth Arcaea-server 公网部署资料。

本仓库包含客户端补丁脚本、服务端部署配置、交接文档，以及经过脱敏的
Bantmetor 站点源码备份。APK、游戏歌曲、谱面、音频、运行数据库、签名私钥
和账号凭据不进入公开 Git 历史。

## 主要成果

### 客户端

最终交付包为 `Arcaea-Local-Final-ButtonFix3-Previews-aligned.apk`，已经：

- 修复下载完成后曲目按钮不消失的问题；
- 为 127 首服务端下载型歌曲加入真实试听；
- 保留域名重写、SSL Pinning 绕过和 Android 16 arm64 修复；
- 完成 4 字节对齐、ZIP32 大包修复和 APK Signature Scheme v2/v3 签名。

完整 APK 和下载曲库的体积超过 GitHub 普通仓库限制，因此只在本地或私密
文件存储中交付。仓库保留校验和、构建报告、试听清单及全部生成脚本。

### 服务端

- 部署目标：`https://arcaea.bantmetor.com`
- Lost-MSth/Arcaea-server 固定提交：
  `c751b283bc4f4c02e0d99bcedb596a3599888128`
- 下载型曲库拆分为 127 首歌曲，并向客户端提供真实试听
- Bantmetor 站点源码、部署配置和非敏感运行配置已纳入备份

## 交付文档阅读顺序

1. [下载收尾、按钮修复与试听交接](arcaea-client-work/DOWNLOAD-FINALIZER-HANDOFF.md)
2. [大 APK、签名与下载曲库构建](arcaea-client-work/BUILD-AND-DOWNLOAD-LIBRARY.md)
3. [客户端基础打包与社区仓库参考](arcaea-client-work/CLIENT-PACKAGING.md)
4. [删除下载歌曲与原生守卫补丁](arcaea-client-work/DELETE-DOWNLOADED-SONGS-HANDOFF.md)
5. [客户端目录结构与工具说明](arcaea-client-work/README.md)

服务端恢复范围和被排除的敏感文件见
[服务器备份说明](SERVER-BACKUP.md)，公网部署步骤见
[服务端部署交接](arcaea-public-deployment/HANDOFF.md)。

## 最终构建元数据

- [APK SHA256](arcaea-client-work/output/Arcaea-Local-Final-ButtonFix3-Previews-aligned.apk.sha256)
- [试听生成清单](arcaea-client-work/output/Arcaea-Local-Final-ButtonFix3-Previews.manifest.json)
- [APK 构建报告](arcaea-client-work/output/Arcaea-Local-Final-ButtonFix3-Previews.report.json)
- [试听处理脚本](arcaea-client-work/add-download-cover-cache.py)

最终 APK 的 SHA256 为：

```text
68C6A953F260CD9788664AB16C746383FA0ACC250FE3C1CA31DCEE5244E7D9AB
```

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

- 不在 Git 仓库中提交 APK、歌曲、谱面、音频、运行数据库、签名私钥或运行凭据。
- 不提交 `system/pm2-dump.json`，该文件包含 SSH 连接信息和进程环境。
- 无线调试地址、端口、配对码、keystore 密码和服务器账号只通过私密渠道传递。
- 发布 Release 前确认 Arcaea 客户端和游戏资源的版权及服务条款。
- 不要公开 `.env`、`secrets/`、API Token、Session Secret 或账号密码。
- 服务端更新前先备份 `/srv/arcaea-public/data`。

