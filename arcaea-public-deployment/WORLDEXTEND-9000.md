# World Extend 与 9000 源点方案

四个 World Extend 曲包留在客户端 `Arcaea` 分类。服务端不再自动拥有曲包，
曲包仍通过源点购买。每个既有账号一次性增加 9000 记忆源点，新注册账号初始
也有 9000 记忆源点。

远程歌曲继续通过 `FREE_PACK_NAMES` 获得下载授权。曲包是否已购买由正常的
`user_item` 购买记录控制。

## 部署

在服务器仓库根目录执行：

```bash
bash scripts/prepare-source.sh
docker compose up -d --build arcaea
bash scripts/grant-9000-memories-once.sh
```

第三条命令会先备份数据库，再给每个既有账号增加 9000 源点。迁移名称写入
`bantmetor_migration` 表，因此重复执行不会再次发放。

## 验证

```bash
grep -n "DEFAULT_MEMORIES = 9000" \
  "app/latest version/core/config_manager.py"

grep -n "FREE_PACK_NAMES" \
  "app/latest version/core/constant.py"

docker compose logs --tail=100 arcaea
```

手机上彻底退出并重新登录后：

- 既有账号的“记忆源点”应增加 9000
- 四个曲包仍位于 `Arcaea` 分类
- 曲包仍显示源点购买价格
- 购买任意曲包后，本地曲和单独下载曲都应正常进入

不要再次运行自动免费拥有补丁。当前源码准备脚本会自动撤销那部分旧修改。
