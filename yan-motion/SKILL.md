---
name: yan-motion
description: "要做带声音的视频时使用：产品演示、案例短片、发布片、讲解片、宣传片，用户说做视频、出片子、生成影片、做个 demo 视频、motion video，或给成片审片、查音画同步、重出配乐时。从选题、取证、截图、方向文档，到用 MotionScript 写画面、用 om 写配乐、渲染和审片，是一套完整流程，自带审片脚本、总谱检查脚本和一份能渲染的技术样片。不做真人出镜，不做素材拼接剪辑，不做 3D。"
metadata:
  version: "0.1.0"
---

# yan-motion

做一支带声音的视频，从“做给谁看”到“交出成片和证据”。它是一套完整的流程，不依附哪一个技能。画面用代码写（MotionScript，`mos`），声音也用代码写（huashu-motion 的 `om sound`），所以画面和音乐共用一个网格，每一帧、每一拍都量得出来。

占位写法：`<skill>` 是本技能的目录，`<huashu-motion>` 是 `~/.zcode/skills/huashu-motion`，`<om>` 是 `<huashu-motion>/bin/om`（不在 PATH 里），`<guizang>` 是 `~/.zcode/skills/guizang-product-video-skill`。别的已装技能的文件按路径读，不复制内容，出处见 [来源](references/sources.md)。归藏的技能是 AGPL-3.0：本技能只读它的方法；要把它自带的起步工程、样式或音频素材直接放进片子，先看来源里“许可”一节。

## 什么时候用

- 产品演示、案例短片、发布片、讲解片、宣传片、社媒短片。用户说做视频、出片子、生成影片、做个 demo 视频。
- 给已有的片子审片、查音画同步、换数据重渲、重出配乐。
- 用户给一个链接、一份记录或一个产品，要“做成一个视频”。

不从这里进：真人出镜和口播配音；素材拼接剪辑；3D；AI 生成实拍镜头。做成并交给人就是完成任务，发帖、外联、投放由用户决定，不替他们做。

## 八条原则

1. **先定给谁看、要他做什么，再谈画面。** 写不出“要观众做的动作”，先别开机。
2. **上屏的每个数字都有出处。** 出处表先于脚本。缺的标缺口，不用假界面补；自有项目可以当样本，但不写成客户案例。
3. **画面和音乐共用一个网格。** 先定 BPM 和小节数；切点在小节线上，重音在拍上；要逐帧准的落点，给总谱一个 mark。
4. **第 0 帧是海报，硬切落在完整的画面上。**
5. **时间从切口倒推。** 冲镜的长度由切口决定。匹配剪辑两边是同一段绘制代码、同样的总缩放，量过才算接上。
6. **能量是设计出来的。** 一级级上去，停顿处掉下来，drop 最响。不为数字加没意义的晃动。
7. **能被质疑的东西都是 prop。** 换一个数、换一句文案，重渲，不改代码。
8. **没量过的不算做过。** 成片用脚本量，总谱用脚本数，交付时写清哪些没验证。

## 按任务选择入口

仅看成片或解释内容时，用可用的视频理解工具和音频输入，不要求建立制作工程。精确时间码、响度、帧位置、音画同步或正式交付验收按 [审片](references/review.md) 实测。仅重配乐时核对现有画面节奏、总谱与音轨。制作或重渲时按下文检查所需环境。

## 制作与重渲前

```sh
MOS_NO_UPDATE_CHECK=1 mos version     # 0.1.2
<om> doctor                           # Node、FFmpeg、浏览器，四行都打勾
ffmpeg -version | head -1             # 5.1 以上
```

先解决阻塞本次制作的环境问题，未授权时不安装或升级工具。要截登录后才看得到的页面，ego-browser 得装着；没装也能做，换别的截图办法。

## 流程

1. **定选题。** 沿用户的业务路线列出能做的片子，每支问三句：拿不拿得出真实证据；观众看完会不会做一个动作；能不能反复用（提案、落地页、社媒）。选一支，写一句话主旨，定片长和用在哪。写方向之前先读 `<huashu-motion>/references/director.md` 和 `<guizang>/references/direction.md`。
2. **取证，建出处表。** 每句要上屏的话对应表里一行，写明来源、日期和状态。规矩和表的格式见 [出处表与截图](references/evidence-and-captures.md)。
3. **截真实页面。** 用 ego-browser，登录态的页面只读，账号信息不进输出也不进成片。截完用 `review.py colorbbox` 量色块的位置。
4. **先探引擎，再写画面。** `MOS_NO_UPDATE_CHECK=1 mos skill` 打印 API 参考，拿不准的 prop 在里面搜。坑都在 [引擎笔记](references/engine-notes.md)，读过再动手。
5. **写 `DIRECTION.md`。** 从 [templates/DIRECTION.md](templates/DIRECTION.md) 起笔：观众、一句话、方向、专属手法、出处表、画面规范、节奏表、镜头表。节奏表的写法见 `<huashu-motion>/references/rhythm.md`。
6. **搭工程，出画面。** 技术样片是一份能渲染的起点，不是要照搬的样子：

   ```sh
   cd <工程> && MOS_NO_UPDATE_CHECK=1 mos init film && mkdir -p film/assets
   cp <skill>/templates/video.tsx film/video.tsx
   MOS_NO_UPDATE_CHECK=1 mos still film/video.tsx --frame 0 -o /tmp/f0.png
   ```

   时间写在一张 `T` 表里，数据写在 `DEFAULTS` 里。每一页停留时都有慢推。手艺规则和每条的量法见 [画面与节奏](references/craft.md)。
7. **写配乐，先查再出。**

   ```sh
   <om> new sound-score
   cp <skill>/templates/sound-score.html sound-score/index.html
   python3 <skill>/scripts/scorecheck.py sound-score/index.html        # 退出码不是 0 就别往下走
   (cd sound-score && <om> sound --fresh)
   cp sound-score/assets/sound.wav film/assets/sound.wav
   python3 <skill>/scripts/scorecheck.py --engine sound-score/index.html
   ```

   `om sound` 不检查每小节是否凑满拍数，这一步不能省。第一小节要有 `!mark:hook!`，页面上要有 `scene:hook`。`--engine` 那一行要落在小节线几十毫秒以内。总谱怎么写见 `<huashu-motion>/references/sound.md`；它自带的示范总谱在 `<huashu-motion>/references/scores/`，其中两份鼓组有一小节拍数不对，别照抄。
8. **渲染。**

   ```sh
   (cd film && MOS_NO_UPDATE_CHECK=1 mos render video.tsx -cfr -bitrate 12M -audio-bitrate 192k -o out/film.mp4)
   ```

   `-cfr` 必须带。Apple M3 上 16 秒约 5 秒渲完，56 秒约 23 秒。
9. **审片。** 顺序固定：`review.py probe` 量文件，`sheet` 和 `strips` 出图并亲眼看，`sync` 对切点，`bbox` 量匹配切口，`loudness` 量响度，`om qa` 查跳变，`scorecheck.py --engine` 对配乐。命令和真实输出见 [审片](references/review.md)。
10. **收尾交付。** 把审片记录写进 `DIRECTION.md`，单列“没能验证的”。清掉临时文件。交付时给：成片、`DIRECTION.md`、`evidence/`、没验证的清单。

## 交付时说什么

先说成片在哪、是什么规格。再说三件事：片子里哪些是复验过的、哪些是历史记录、哪些是拟稿等用户定。最后说没验证的，照实写。换过成片的，把原因和旧版位置写出来。

## 自带的文件

| 文件 | 用途 |
| --- | --- |
| [templates/video.tsx](templates/video.tsx) | 16 秒技术样片的画面：海报、匹配冲镜、推页、硬切、落版 |
| [templates/sound-score.html](templates/sound-score.html) | 它的配乐：8 小节、120 BPM，4 个同步点、19 个音效 |
| [templates/DIRECTION.md](templates/DIRECTION.md) | 方向文档的骨架 |
| `scripts/review.py` | 审片：`probe`、`sheet`、`strips`、`sync`、`loudness`、`bbox`、`colorbbox` |
| `scripts/scorecheck.py`、`scripts/engine-plan.mjs` | 总谱检查；`--engine` 让引擎自己读一遍 |
| [references/engine-notes.md](references/engine-notes.md) | 两个引擎的命令和坑。写画面、写配乐之前读 |
| [references/craft.md](references/craft.md) | 十三条画面与节奏规则，每条配一种量法。排镜头时读 |
| [references/review.md](references/review.md) | 审片的步骤、命令和盲区。审片时读 |
| [references/evidence-and-captures.md](references/evidence-and-captures.md) | 出处表的格式和规矩，截图的办法和底线。取证时读 |
| [references/sources.md](references/sources.md) | 每条做法取自哪里 |
| [examples/every-check-passed/](examples/every-check-passed/README.md) | 56 秒成片的 `DIRECTION.md`、画面和总谱，`assets/` 不在内 |
| `tests/` | 两套回归测试，共 34 条。在技能目录下跑 `python3 -m unittest discover -s tests` |

## 已知的局限

- **听不了。** 我只能量响度、频谱和落点，听不出好不好听。交付时照实说。
- **不能以正常速度看。** 只能逐帧、按联系表看。
- **两个工具有盲区。** `om qa` 把阅读停留报成静止；`sync` 看不出匹配切口，在同步点上量到的也是音效而不是某一个声部。所以匹配切口要 `bbox` 量，声部要用 `scorecheck.py --engine` 对。
- **只走过一条路。** 16:9、1920×1080、60 fps、英文文案、没有旁白。竖屏、中文字体、口播都没有做过。
- **引擎在变。** 这里的结论对着 MotionScript 0.1.2 和 om 0.1.1；升级以后先重跑 `tests/` 和 [引擎笔记](references/engine-notes.md) 里的命令。
