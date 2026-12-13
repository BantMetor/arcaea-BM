# World Extend 1-4 分曲包方案

本文件由 `plan-worldextend-packs.py` 生成，仅用于确认最终曲包分配；尚未修改 APK 或服务端曲库。

- 候选新增歌曲：193
- 原有歌曲保持不变：31
- 下载规则：歌曲级 `remote_dl`，不会按曲包整包下载
- 曲包规则：`purchase` 为空、`world_unlock=false`，目标为自动免费显示

## 汇总

| 曲包 | 数量 | 免下载 | 需下载 | 最低 | Q1 | 中位数 | Q3 | 最高 | 均值 |
|---|---:|---:|---:|---:|---:|---:|---:|---:|---:|
| World Extend 1 | 48 | 30 | 18 | 8.7 | 9.7 | 10.0 | 11.0 | 11.0 | 10.110 |
| World Extend 2 | 48 | 17 | 31 | 10.0 | 10.0 | 11.0 | 11.7 | 12.0 | 10.956 |
| World Extend 3 | 48 | 13 | 35 | 10.7 | 10.7 | 12.0 | 12.0 | 12.7 | 11.585 |
| World Extend 4 | 49 | 6 | 43 | 10.7 | 11.0 | 13.0 | 13.7 | 15.0 | 12.476 |

## 固定分配规则

- 免下载歌曲池拆分数量：`[30, 17, 13, 6]`
- 需下载歌曲池拆分数量：`[18, 31, 35, 43]`
- 免下载池按最高定数、平均定数、高难谱数量、曲目 ID 排序后连续切片。
- 需下载池按定数档配额分配；11.0 主要进入 WE1-WE3，11.7、12.0 和 12.7 以上的重心逐步后移。
- 最先的低难曲和高难曲进入 WE1，最后的进入 WE4。
- 全局最难曲强制位于 WE4。

## 验收结果

- 通过：`候选歌曲全部且仅分配一次`
- 通过：`曲包数量差不超过1`
- 通过：`每包同时包含免下载和需下载歌曲`
- 通过：`曲包均难度严格递增`
- 通过：`曲包Q1严格递增`
- 通过：`曲包中位难度严格递增`
- 通过：`曲包Q3严格递增`
- 通过：`曲包最高定数严格递增`
- 通过：`全局最难曲位于extend_4`

## World Extend 1

`extend` · 48 首 · 免下载 30 首 · 需下载 18 首

| # | 歌曲 | ID | 下载 | 最高 | 平均 | 谱面定数 |
|---:|---|---|:---:|---:|---:|---|
| 1 | Absolute Disorder | `atrr` | 下载 | 11.0 | 11.000 | 11.0 |
| 2 | Banging Strike | `bangingstrike` | 下载 | 11.0 | 11.000 | 11.0 |
| 3 | Cross Soul | `crosssoul` | 下载 | 11.0 | 11.000 | 11.0 |
| 4 | DA'AT-first seeker | `daat` | 下载 | 11.0 | 11.000 | 11.0 |
| 5 | Distorted Fate（Cut Phase） | `distortedfate` | 下载 | 11.0 | 11.000 | 11.0 |
| 6 | Dream Away | `dreamaway` | 下载 | 11.0 | 11.000 | 11.0 |
| 7 | eligos | `eligos` | 下载 | 11.0 | 11.000 | 11.0 |
| 8 | endtime | `endtime` | 下载 | 11.0 | 11.000 | 11.0 |
| 9 | Essence of Twilight | `eot` | 下载 | 11.0 | 11.000 | 11.0 |
| 10 | Eternity Break | `Eternity Break` | 下载 | 11.0 | 11.000 | 11.0 |
| 11 | Invisible Frenzy | `invisiblefrenzy` | 下载 | 11.0 | 10.850 | 11.0, 10.7 |
| 12 | QZKago Requiem | `qzkagorequiem` | 下载 | 11.0 | 9.925 | 11.0, 11.0, 9.0, 8.7 |
| 13 | Astaroth | `astaroth` | 下载 | 11.0 | 9.850 | 11.0, 8.7 |
| 14 | CHAOS | `CHAOS` | 下载 | 11.0 | 8.567 | 11.0, 8.7, 6.0 |
| 15 | WorldEndLoneliness Rebirth | `worldend` | 下载 | 11.0 | 8.500 | 11.0, 6.0 |
| 16 | ad2112112 | `ad2112112` | 下载 | 11.0 | 7.667 | 11.0, 6.0, 6.0 |
| 17 | Latent Kingdom | `latentkingdom` | 下载 | 11.0 | 7.667 | 11.0, 6.0, 6.0 |
| 18 | Symbol I : FIRE△ | `symbol1` | 下载 | 11.0 | 7.667 | 11.0, 6.0, 6.0 |
| 19 | Awakening | `awake` | 本地 | 10.0 | 10.000 | 10.0 |
| 20 | Black Knife | `blackknife` | 本地 | 10.0 | 10.000 | 10.0 |
| 21 | Der Richter | `derrichter` | 本地 | 10.0 | 10.000 | 10.0 |
| 22 | felys final remix | `felys` | 本地 | 10.0 | 10.000 | 10.0 |
| 23 | Fuliautobuster | `fuliautobuster` | 本地 | 10.0 | 10.000 | 10.0 |
| 24 | Girls Band Cry Short Version | `GBCop2` | 本地 | 10.0 | 10.000 | 10.0 |
| 25 | 混乱~confusion | `confusion` | 本地 | 10.0 | 10.000 | 10.0 |
| 26 | 重生 | `chongsheng` | 本地 | 10.0 | 10.000 | 10.0 |
| 27 | C.S.Q.N. | `csqn` | 本地 | 9.7 | 9.700 | 9.7 |
| 28 | Concvssion | `concvssion` | 本地 | 9.7 | 9.700 | 9.7 |
| 29 | Fallensquare | `fallensquare` | 本地 | 9.7 | 9.700 | 9.7 |
| 30 | Halls of mirrors | `hom` | 本地 | 9.7 | 9.700 | 9.7 |
| 31 | Hyalouyne | `hyalouyne` | 本地 | 9.7 | 9.700 | 9.7 |
| 32 | Imprisoned XII | `prison` | 本地 | 9.7 | 9.700 | 9.7 |
| 33 | Kronos | `kronos` | 本地 | 9.7 | 9.700 | 9.7 |
| 34 | Prologue | `prologue` | 本地 | 9.7 | 9.700 | 9.7 |
| 35 | Realms | `realms` | 本地 | 9.7 | 9.700 | 9.7 |
| 36 | Spring Sun Shadow Guitar ver | `cry` | 本地 | 9.7 | 9.700 | 9.7 |
| 37 | Wake in Hour | `wakeinhour` | 本地 | 9.7 | 9.700 | 9.7 |
| 38 | Walls | `walls` | 本地 | 9.7 | 9.700 | 9.7 |
| 39 | 迷星叫 | `mxj` | 本地 | 9.7 | 9.700 | 9.7 |
| 40 | 青丘 | `qingqiu` | 本地 | 9.7 | 9.700 | 9.7 |
| 41 | Fuliautoshooter | `fuliauto` | 本地 | 9.7 | 9.350 | 9.7, 9.0 |
| 42 | Body Talk | `bodytalk` | 本地 | 9.0 | 9.000 | 9.0 |
| 43 | Georgette Me,Georgette You | `gmgy` | 本地 | 9.0 | 9.000 | 9.0 |
| 44 | 雨霖铃 | `yulinling` | 本地 | 9.0 | 9.000 | 9.0 |
| 45 | automatic | `automatic` | 本地 | 8.7 | 8.700 | 8.7 |
| 46 | Demiurge | `demiurge` | 本地 | 8.7 | 8.700 | 8.7 |
| 47 | Faded | `faded` | 本地 | 8.7 | 8.700 | 8.7 |
| 48 | Spring Sun Shadow Piano ver | `cryc` | 本地 | 8.7 | 8.700 | 8.7 |

## World Extend 2

`extend_2` · 48 首 · 免下载 17 首 · 需下载 31 首

| # | 歌曲 | ID | 下载 | 最高 | 平均 | 谱面定数 |
|---:|---|---|:---:|---:|---:|---|
| 1 | Ark | `ark` | 下载 | 12.0 | 11.000 | 12.0, 10.0 |
| 2 | endtime rebirth | `endtime3` | 下载 | 12.0 | 11.000 | 12.0, 10.0 |
| 3 | WorldEndLoneliness | `worldsendloneliness` | 下载 | 12.0 | 8.000 | 12.0, 6.0, 6.0 |
| 4 | 666 | `666` | 下载 | 11.7 | 11.700 | 11.7 |
| 5 | code：oblivion | `ob` | 下载 | 11.7 | 11.700 | 11.7 |
| 6 | fly like you | `flylikeyou` | 下载 | 11.7 | 11.700 | 11.7 |
| 7 | MOBIUS | `mobius` | 下载 | 11.7 | 11.700 | 11.7 |
| 8 | PRAGMATISM -RESURRECTION- | `PRAGMATISM -RESURRECTION-` | 下载 | 11.7 | 11.700 | 11.7 |
| 9 | Reverenced Flower | `lst` | 下载 | 11.7 | 11.700 | 11.7 |
| 10 | speculation | `speculation` | 下载 | 11.7 | 11.700 | 11.7 |
| 11 | Speculation Normal ver | `speculation2` | 下载 | 11.7 | 11.700 | 11.7 |
| 12 | Valhalla：0 | `valhallazero` | 下载 | 11.7 | 11.700 | 11.7 |
| 13 | 国士无双 | `国士无双` | 下载 | 11.7 | 11.700 | 11.7 |
| 14 | power of courage | `poc` | 下载 | 11.7 | 11.350 | 11.7, 11.0 |
| 15 | designant | `designant` | 下载 | 11.7 | 10.025 | 11.7, 10.7, 9.0, 8.7 |
| 16 | 天球のMusica | `skymusic` | 下载 | 11.7 | 8.850 | 11.7, 6.0 |
| 17 | Arcaea Mashup | `mashup` | 下载 | 11.0 | 11.000 | 11.0 |
| 18 | EverLastingRain | `everlastingrain` | 下载 | 11.0 | 11.000 | 11.0 |
| 19 | Final Dancer | `final` | 下载 | 11.0 | 11.000 | 11.0 |
| 20 | FREEDOM DiVE | `freedom` | 下载 | 11.0 | 11.000 | 11.0 |
| 21 | Girls Band Cry | `GBCop` | 下载 | 11.0 | 11.000 | 11.0 |
| 22 | Hailstone | `hailstone` | 下载 | 11.0 | 11.000 | 11.0 |
| 23 | Hydra | `hydra` | 下载 | 11.0 | 11.000 | 11.0 |
| 24 | i | `i` | 下载 | 11.0 | 11.000 | 11.0 |
| 25 | igallta | `igallta` | 下载 | 11.0 | 11.000 | 11.0 |
| 26 | II | `II` | 下载 | 11.0 | 11.000 | 11.0 |
| 27 | KillKiSS | `killkiss` | 下载 | 11.0 | 11.000 | 11.0 |
| 28 | KillKiSS special ver | `kkss` | 下载 | 11.0 | 11.000 | 11.0 |
| 29 | KZUNE solution | `ksolution` | 下载 | 11.0 | 11.000 | 11.0 |
| 30 | lyriths puzzle | `lyrith` | 下载 | 11.0 | 11.000 | 11.0 |
| 31 | Noir | `noir` | 下载 | 11.0 | 11.000 | 11.0 |
| 32 | Galactic Warzone | `galacticwarzone` | 本地 | 10.7 | 10.350 | 10.7, 10.0 |
| 33 | Nameless Passion（Extend） | `nameless` | 本地 | 10.7 | 10.350 | 10.7, 10.0 |
| 34 | Tojika Sekai | `ts` | 本地 | 10.7 | 10.350 | 10.7, 10.0 |
| 35 | RAIN | `rain150` | 本地 | 10.7 | 8.775 | 10.7, 9.7, 8.7, 6.0 |
| 36 | il-artificial | `il` | 本地 | 10.0 | 10.000 | 10.0 |
| 37 | Incomplete the one | `incompleteone` | 本地 | 10.0 | 10.000 | 10.0 |
| 38 | Lost Desire | `lostdesire` | 本地 | 10.0 | 10.000 | 10.0 |
| 39 | Ourai | `ourai` | 本地 | 10.0 | 10.000 | 10.0 |
| 40 | Ouverture | `ouverture` | 本地 | 10.0 | 10.000 | 10.0 |
| 41 | R.I.P. | `rip` | 本地 | 10.0 | 10.000 | 10.0 |
| 42 | silhouettedance | `silhouettedance` | 本地 | 10.0 | 10.000 | 10.0 |
| 43 | Surrender | `surrender` | 本地 | 10.0 | 10.000 | 10.0 |
| 44 | swan song | `swansong` | 本地 | 10.0 | 10.000 | 10.0 |
| 45 | Valsqotch | `valsqotch` | 本地 | 10.0 | 10.000 | 10.0 |
| 46 | Yukari_Wilddances | `Yukari_Wilddances` | 本地 | 10.0 | 10.000 | 10.0 |
| 47 | 壱雫空 | `yinakong` | 本地 | 10.0 | 10.000 | 10.0 |
| 48 | 無人区 | `无人区` | 本地 | 10.0 | 10.000 | 10.0 |

## World Extend 3

`extend_3` · 48 首 · 免下载 13 首 · 需下载 35 首

| # | 歌曲 | ID | 下载 | 最高 | 平均 | 谱面定数 |
|---:|---|---|:---:|---:|---:|---|
| 1 | 60s | `60s` | 下载 | 12.7 | 12.700 | 12.7 |
| 2 | Abysschaos | `abysschaos` | 下载 | 12.7 | 12.700 | 12.7 |
| 3 | elis | `elis` | 下载 | 12.7 | 12.700 | 12.7 |
| 4 | Grabinschrift der Gotter | `grabinschriftdergotter` | 下载 | 12.7 | 12.700 | 12.7 |
| 5 | hypnotize | `hypnotize` | 下载 | 12.7 | 12.700 | 12.7 |
| 6 | LittleMan | `littleman` | 下载 | 12.7 | 12.700 | 12.7 |
| 7 | Lost Requiem | `lostrequiem` | 下载 | 12.7 | 12.700 | 12.7 |
| 8 | Amnehilesie | `amn` | 下载 | 12.7 | 12.200 | 12.7, 11.7 |
| 9 | calamity fortune | `calamity` | 下载 | 12.7 | 11.567 | 12.7, 12.0, 10.0 |
| 10 | Qlifact | `qlifact` | 下载 | 12.7 | 11.200 | 12.7, 9.7 |
| 11 | #confl1ef | `ifishit` | 下载 | 12.0 | 12.000 | 12.0 |
| 12 | Aether Crest：Celestial | `aca` | 下载 | 12.0 | 12.000 | 12.0 |
| 13 | Alter//Strife | `AlterStrife` | 下载 | 12.0 | 12.000 | 12.0 |
| 14 | Bismuth | `bismuth` | 下载 | 12.0 | 12.000 | 12.0 |
| 15 | Breach of Faith | `breachoffaith` | 下载 | 12.0 | 12.000 | 12.0 |
| 16 | Dear father | `sun` | 下载 | 12.0 | 12.000 | 12.0 |
| 17 | Deicide | `deicide` | 下载 | 12.0 | 12.000 | 12.0 |
| 18 | Dyscontrolled Galaxy | `Dys` | 下载 | 12.0 | 12.000 | 12.0 |
| 19 | Einherjar Jooooker | `ejjjjj` | 下载 | 12.0 | 12.000 | 12.0 |
| 20 | Grey Heaven | `ghv` | 下载 | 12.0 | 12.000 | 12.0 |
| 21 | MAKEAR | `makear` | 下载 | 12.0 | 12.000 | 12.0 |
| 22 | Melodiniq | `melodiniq` | 下载 | 12.0 | 12.000 | 12.0 |
| 23 | tempestissimo | `tempest` | 下载 | 12.0 | 12.000 | 12.0 |
| 24 | ttf24 | `ttf24` | 下载 | 12.0 | 12.000 | 12.0 |
| 25 | Angel Dust | `adust` | 下载 | 12.0 | 11.500 | 12.0, 11.0 |
| 26 | Paradise | `paradise` | 下载 | 11.0 | 11.000 | 11.0 |
| 27 | Picasso | `picasso` | 下载 | 11.0 | 11.000 | 11.0 |
| 28 | Rain Shower | `rain` | 下载 | 11.0 | 11.000 | 11.0 |
| 29 | Ramen is GOD | `ramen` | 下载 | 11.0 | 11.000 | 11.0 |
| 30 | Rising in the Horizon | `rising` | 下载 | 11.0 | 11.000 | 11.0 |
| 31 | Rrhar'il | `rr` | 下载 | 11.0 | 11.000 | 11.0 |
| 32 | SATELLITE | `sat` | 下载 | 11.0 | 11.000 | 11.0 |
| 33 | self-dissociation | `self` | 下载 | 11.0 | 11.000 | 11.0 |
| 34 | Stardust Ray | `Stardust Ray` | 下载 | 11.0 | 11.000 | 11.0 |
| 35 | 诗超绊 | `scb` | 下载 | 11.0 | 11.000 | 11.0 |
| 36 | Acheron | `acheron` | 本地 | 10.7 | 10.700 | 10.7 |
| 37 | alea jacta est! | `alea jacta est!` | 本地 | 10.7 | 10.700 | 10.7 |
| 38 | Antagonism | `antagonism` | 本地 | 10.7 | 10.700 | 10.7 |
| 39 | Ave Mujica | `avmjc` | 本地 | 10.7 | 10.700 | 10.7 |
| 40 | Catastrophe | `catastrophe` | 本地 | 10.7 | 10.700 | 10.7 |
| 41 | Destruction 321 | `321` | 本地 | 10.7 | 10.700 | 10.7 |
| 42 | Disorder | `disorder` | 本地 | 10.7 | 10.700 | 10.7 |
| 43 | field of hope and dream | `hope` | 本地 | 10.7 | 10.700 | 10.7 |
| 44 | lilly | `lilly` | 本地 | 10.7 | 10.700 | 10.7 |
| 45 | N00 | `n00` | 本地 | 10.7 | 10.700 | 10.7 |
| 46 | Nonbreath | `nonbreath` | 本地 | 10.7 | 10.700 | 10.7 |
| 47 | Protoflicker | `protoflicker` | 本地 | 10.7 | 10.700 | 10.7 |
| 48 | raputa | `raputa` | 本地 | 10.7 | 10.700 | 10.7 |

## World Extend 4

`extend_4` · 49 首 · 免下载 6 首 · 需下载 43 首

| # | 歌曲 | ID | 下载 | 最高 | 平均 | 谱面定数 |
|---:|---|---|:---:|---:|---:|---|
| 1 | DREAMLAND | `dreamland` | 下载 | 15.0 | 15.000 | 15.0 |
| 2 | endtime techno break | `endtimetb` | 下载 | 14.7 | 14.700 | 14.7 |
| 3 | UKvirbro | `ukvibro` | 下载 | 14.7 | 14.700 | 14.7 |
| 4 | Lycoris | `lycoris` | 下载 | 14.0 | 14.000 | 14.0 |
| 5 | ten dan test | `10dan` | 下载 | 14.0 | 14.000 | 14.0 |
| 6 | Forsaken Tale | `forsakentale` | 下载 | 14.0 | 13.850 | 14.0, 13.7 |
| 7 | MALKUTH -The Last Ruler of Terrestrials | `MALKUTH -The Last Ruler of Terrestrials` | 下载 | 14.0 | 13.850 | 14.0, 13.7 |
| 8 | Distorted Fate(Full Phase) | `DF` | 下载 | 14.0 | 12.850 | 14.0, 11.7 |
| 9 | Echoes of Memoria | `eom` | 下载 | 14.0 | 12.850 | 14.0, 11.7 |
| 10 | Xaleid◆scopiX | `xx` | 下载 | 14.0 | 10.000 | 14.0, 6.0 |
| 11 | Blastic Roixtc | `br` | 下载 | 13.7 | 13.700 | 13.7 |
| 12 | Discordia | `discordia` | 下载 | 13.7 | 13.700 | 13.7 |
| 13 | Duplicity Shade | `ds` | 下载 | 13.7 | 13.700 | 13.7 |
| 14 | Rite of Ascendancy | `roa` | 下载 | 13.7 | 13.700 | 13.7 |
| 15 | Snow Down | `snowdown` | 下载 | 13.7 | 13.700 | 13.7 |
| 16 | The Prophet's Gear | `the prophet's gear` | 下载 | 13.7 | 13.700 | 13.7 |
| 17 | Untrodden Retribution | `untrodden` | 下载 | 13.7 | 13.700 | 13.7 |
| 18 | Fallen Symphony（cut ver） | `fallencut` | 下载 | 13.0 | 13.000 | 13.0 |
| 19 | Jungfaud | `jf` | 下载 | 13.0 | 13.000 | 13.0 |
| 20 | RoquiRa Between Life and Death | `roquira` | 下载 | 13.0 | 13.000 | 13.0 |
| 21 | The Devil Incarnate | `devil` | 下载 | 13.0 | 13.000 | 13.0 |
| 22 | WorldVanquisher | `wv` | 下载 | 13.0 | 13.000 | 13.0 |
| 23 | signal | `signal` | 下载 | 13.0 | 12.850 | 13.0, 12.7 |
| 24 | SUPERNOVA | `supernova` | 下载 | 13.0 | 10.775 | 13.0, 11.7, 9.7, 8.7 |
| 25 | Stasis | `stasis` | 下载 | 13.0 | 9.500 | 13.0, 6.0 |
| 26 | REFLECTION | `reflection` | 下载 | 12.7 | 12.700 | 12.7 |
| 27 | Solitary Dream | `solitarydream` | 下载 | 12.7 | 12.700 | 12.7 |
| 28 | Void Shader | `vs` | 下载 | 12.7 | 12.700 | 12.7 |
| 29 | WI'SH-upward with God | `qi` | 下载 | 12.7 | 12.700 | 12.7 |
| 30 | Fire 135s | `135s` | 下载 | 11.0 | 11.000 | 11.0, 11.0 |
| 31 | Immaculate | `immaculate` | 下载 | 11.0 | 11.000 | 11.0, 11.0, 11.0 |
| 32 | KillKiSS op ver | `kks` | 下载 | 11.0 | 11.000 | 11.0, 11.0 |
| 33 | Le Porteur d’Ombre | `LePorteur` | 下载 | 11.0 | 11.000 | 11.0, 11.0 |
| 34 | Testify story ver | `testifystory` | 下载 | 11.0 | 11.000 | 11.0 |
| 35 | TiamaT F minor | `tymt` | 下载 | 11.0 | 11.000 | 11.0 |
| 36 | Vindication | `Vindication` | 下载 | 11.0 | 11.000 | 11.0 |
| 37 | ViRTUS | `virtus` | 下载 | 11.0 | 11.000 | 11.0 |
| 38 | Viyella's Melancholy | `viyellasmelancholy` | 下载 | 11.0 | 11.000 | 11.0 |
| 39 | WorldEndBlackbox | `worldsendblackbox` | 下载 | 11.0 | 11.000 | 11.0 |
| 40 | Xterfusion | `x` | 下载 | 11.0 | 11.000 | 11.0 |
| 41 | zijie+++ | `zijie` | 下载 | 11.0 | 11.000 | 11.0 |
| 42 | 玩具协奏曲 | `toy` | 下载 | 11.0 | 11.000 | 11.0 |
| 43 | 系 | `xi` | 下载 | 11.0 | 11.000 | 11.0 |
| 44 | sigma | `sigma` | 本地 | 10.7 | 10.700 | 10.7 |
| 45 | solips | `solips` | 本地 | 10.7 | 10.700 | 10.7 |
| 46 | Stardust Ray Rebirth | `stardustray` | 本地 | 10.7 | 10.700 | 10.7 |
| 47 | Timelimit | `timelimit` | 本地 | 10.7 | 10.700 | 10.7 |
| 48 | XL-more dance | `XL` | 本地 | 10.7 | 10.700 | 10.7 |
| 49 | XL-most dance | `XL2` | 本地 | 10.7 | 10.700 | 10.7 |
