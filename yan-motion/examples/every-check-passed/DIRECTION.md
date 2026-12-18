# DIRECTION ·《Every check passed》

成片：`out/every-check-passed.mp4`（1920×1080，60 fps，56 秒，带声音）。封面：`out/cover-16x9.png`。
画面在 `video.tsx`，用 MotionScript（`mos` 0.1.2）渲染；声音在 `../sound-score/index.html`，用 huashu-motion 的 `om sound` 渲染。
方法来自三处：huashu-motion 的导演、节奏、声音方法，归藏 product video skill 的流程与硬约束，oil-motion-effect 的曲线与逐帧核对纪律。这套流程、审片脚本和总谱检查脚本已经沉淀成技能 `~/skills/yan-motion`，再做片子从它开始。

> **2026-12-10 换过一次成片。** 首版的配乐有错：流行鼓组从 5.5 秒起到片尾晚半拍，贝斯从 32 秒起越走越早，到片尾早 1.25 秒。总谱改正后重出了音轨、重渲了成片，画面没有变。首版的成片、音轨和总谱留在 `out/superseded/`，不要再分发。经过见第 9 节最后一条。

## 0. 这支片是给谁看的、要他们做什么

- **观众**：已有产品和网站、没有专职网站工程师的小型 B2B SaaS 团队负责人（创始人、市场负责人）。
- **用在哪**：附在提案或定向沟通后面；嵌在一页服务范围里；发 LinkedIn / X。观众是带着意图点开的，所以片长压在 1 分钟内。
- **要留下的一件事**：这个人的诊断是**可复现的**。每个发现都有命令、有真实输出、有日期；修完有 Search Console 的读数作证。
- **要观众做的动作**：把「四项自查」跑在自己的站上；有一项不过，来找片子里的人做固定范围的诊断。
- **为什么是这支片**：出海组合里最缺的是可核实的案例材料。这支片本身就是一个可交付的诊断样本，同时是销售素材；数据全部来自自有站的真实记录，片中标明 `MY OWN SITE`，不作为客户案例。

## 1. 一句话

一个站三个月零曝光，服务器侧每项检查都通过；证据在 Search Console 和一个「不存在的地址返回 200」里；修完 22 天 968 次展示。

## 2. 方向

**事故报告**：片子就是一份诊断报告。浅灰纸面、白色卡片、发丝线；DIN Alternate 的 Bold 做结论与数字，PT Mono 放命令和状态码；红和绿只表示「失败 / 通过」，蓝色只表示数据。
气质一句话：精确、冷静、证据先行。它是一份诊断报告，不是一支发布预告。

和「通用 AI 片」的区别：不用黑底加暖色强调，不用米白加衬线，不用 Geist / Inter，不用弹簧回弹，不用发光和渐变。

## 3. 本片专属手法

1. 证据是「同一个地址，两边两个事实」，所以每一行发现分两栏：**你的检查 / Search Console 记下的**。
2. 修复就是把红色状态翻成绿色，所以同一组状态片在深色终端段逐个翻转。
3. 开头那张图是 0，结尾是 968，所以开头卡片里的「0」被镜头直接穿过去，接到下一页的大「0」，没有切口。
4. 「笔圈出重点」出现两次：切进软 404 特写之前圈出那条返回 200 的请求；结果段圈出 968。
5. 968 那一下是真正的推近：整张 Search Console 卡片放大 4.15 倍冲进那个数字块，切到它的高清截图，再硬切回放大状态拉回全景。
6. 修完还要复核，所以结果之后加一拍：十一天后，又查出一份重复的站。

## 4. 证据台账（上屏的每一句）

全部是自有站 aigamepicks.dev 的记录。「已复验」指 2026-12-10 我在线上重新查过；「历史记录」指来自你的案例笔记或仓库 README，我没有办法回到当天重查。「案例 Z1」是你 2026-11-17 的案例笔记 `2026-11-17T02-31-08`，「案例 Z2」是同日稍后的 `2026-11-17T07-31-04`，都在 `~/.codex/memories/extensions/ad_hoc/notes/`。

| 上屏内容 | 事实 | 来源 | 日期 | 状态 |
|---|---|---|---|---|
| Three months. Zero impressions.（卡片：LAST 3 MONTHS，0 impressions，0 clicks，read 17 Nov 2026） | Search Console 三个月视图 0 点击 / 0 曝光（当时的 pages.dev 资源） | 案例 Z1 | 11-17 | 历史记录 |
| Every check passed.（GET / 200，/sitemap.xml 200，/robots.txt allow，Googlebot UA 200） | 服务器侧检查全部通过 | 案例 Z1 | 11-17 | 历史记录 |
| 01 Not indexed：Couldn't fetch（SITEMAPS） | 站点地图「无法读取此站点地图」 | 案例 Z1 | 11-17 | 历史记录 |
| Crawled – currently not indexed（PAGES），8 days | 卡在该状态 8 天 | 案例 Z2 | 11-18 | 历史记录 |
| 02 Soft 404：不存在的地址返回 200，内容是首页 | 静态资源的回退规则把首页发给所有路径 | 案例 Z1 | 11-17 | 历史记录；片中是重演 |
| A URL that never existed answered 200 — with the homepage. | 同上一行 | 案例 Z1 | 11-17 | 历史记录 |
| To Google: a thousand URLs, one page. | 对软 404 后果的通俗概括，不是读数 | — | — | 解释 |
| Two findings. Neither visible from the outside. | 两项都只在 Search Console 里可见 | — | — | 结论 |
| 17 Nov — moved to its own domain | 域名于 11-17 绑定 | 案例 Z2 | 11-18 | 历史记录 |
| Search Console homepage Indexed | 「已收录网页」列表里有 `https://aigamepicks.dev/` | Search Console 网页索引报告 | 12-10 | 已复验 |
| Search Console sitemap Success | 站点地图状态「成功」 | Search Console | 12-10 | 已复验 |
| 27 Nov — a real 404, checked on every deploy；`curl -sI …/a-page-that-does-not-exist` → `HTTP/2 404` | 实测 404；部署脚本 = 自检 → 部署 → 线上复核 | 线上实测；仓库 README、提交 `c745c32` | 12-10 | 已复验 |
| 21 Nov: a deploy dropped the 404 page. Six days, nobody noticed. | 11-21 的部署丢了 404 页，全站软 404，六天没人发现 | 仓库 README | 11-27 | 历史记录 |
| 31 clicks，968 impressions，3.2%，18.9，日曲线 11/15–12/6 | Search Console 网域资源的表现报告 | 线上截图（`assets/gsc-perf-card.png`） | 12-10 | 已复验 |
| Three weeks earlier: zero. | 11-17 的读数是 0，截图日 12-10，相隔 23 天 | — | — | 概括 |
| in 22 days | 11-15 到 12-06 含首尾 22 天 | — | — | 计算 |
| top 25 queries: none branded | 查询报表前 25 行没有品牌词 | Search Console | 12-10 | 已复验（只看了前 25 行） |
| Eleven days later, a second copy of the site was in Google's index.（8 DEC，`GET https://www.aigamepicks.dev/`，200 · duplicate） | 11-27 到 12-08 相隔 11 天；主机归一之前 `www` 和主域两份都被收录 | 仓库 README 12-08 状态、提交 `9fe81c0` | 12-08 | 历史记录 |
| Now www and pages.dev answer 301.（301 → one host） | `www` 和 `pages.dev` 都带路径和查询串跳转到主域 | 线上实测 | 12-10 | 已复验 |
| Four checks for your own site. | 前两项是本站当天的状态，后两项是通用做法 | — | — | 方法 |

两处口径要说明：

- **938 和 968**：仓库 README 12-08 记的是同一个窗口 938 次展示；12-10 截图当天 Search Console 显示 968。两次读数为什么不同我没有查证，可能是数据回溯更新。片中用截图当天的 968，和画面里的数字一致。
- **「查询全部非品牌」**：README 12-08 的说法是全部非品牌。我只核到了前 25 行，所以片中写的是 top 25。

软 404 那一场是用今天的首页截图重演 11 月 17 日的情况，画面上方有一行小字注明。

**哪些是截图、哪些是重画的**：片子里真正的截图只有三处，结果段的 Search Console 卡片、推近的数字块、软 404 场景里的首页。开头写着 0 的卡片、发现板、终端窗口都是按记录重画的界面，数据来自台账，但画面不是截图。开头卡片上只有一行小字 `read 17 Nov 2026`。要不要像软 404 那场一样，再加一行「按记录重画」的注明，由你定。

## 5. 留给你确认的

都在 `video.tsx` 顶部的 `DEFAULTS` 里，改一行重渲即可：

- `cta`：默认 `github.com/lian-yang`（链接存在）。提案里用的话，换成你的 Upwork 主页、日程链接或邮箱。
- 报价句 `I run this diagnostic for B2B SaaS sites.`、`pillars`（固定范围、可复现发现、不承诺排名）、按钮下的小字 `technical discovery diagnostic`：取自 12-03 方向文档里的拟议范围，是我的写法，不是你定稿的文案。**片中没有价格。**
- `queriesNote`、`redirectNote`：按上面台账的口径写的，换一个站复用时这两句要重写。

## 6. 画面规范

- 画幅 16:9，1920×1080，60 fps，56 秒。120 BPM，一小节 2 秒，共 28 小节；所有切点都在小节线上。
- 布局单位 DIP：960×540。左右边距 64；顶部 44 是报告栏；底部约 70 不放关键内容。
- 字体：DIN Alternate（只有 Regular 和 Bold）做结论与数字；PT Mono 做命令、状态码、标签。✓ 用 PT Mono，DIN Alternate 没有这个字形。
- 字号：主数字 330；结论句 46–56；小节标题 26–32；正文 20–24；命令 13–15；标签 9–11。
- 色板：纸面 `#F1F3F4`，卡片 `#FFFFFF`，墨 `#202124`，弱墨 `#5F6368`，发丝线 `#DADCE0`，数据蓝 `#1A73E8`，失败 `#D93025`，通过 `#1E8E3E`；深色终端 `#202124` / `#2B2C2F`，其上文字 `#E8EAED`、通过 `#34A853`、失败 `#F28B82`；数字块 `#5837AB`。
- 动效：入场用减速曲线 `cubic-bezier(0.22, 1, 0.36, 1)`，0.3–0.5 秒；退场用加速曲线，更短。以切口结尾的推镜用加速曲线，并且在切口前一帧走完。命令逐字打出。不用弹簧、发光、旋转装饰。
- 镜头：每一页停留时都有 4–6% 的慢推。

## 7. 节奏表

| 段 | 小节 | 时间 | 能量 | 每小节事件数 | 画面 | 音乐 |
|---|---|---|---|---|---|---|
| hook | 0–1 | 0–4 | 7 | 3 | 第 0 帧即海报；平线画出；四个检查片逐拍落位；3.5 秒冲进卡片 | 第 1 拍起鼓点与动机；3.5–4.0 秒卡带式重复 |
| turn | 2 | 4–6 | 6 | 2 | 大 0 落定，平线画出，结论句；推页 | 音乐干净落回；通鼓翻页 |
| build | 3–9 | 6–20 | 5→7 | 2–3 | 发现板；红色状态片盖下；16 秒切软 404 特写、盖章 | 半拍律动，垫底进入；16 秒起渐强 |
| stop | 10 | 20–22 | 1 | 1 | 硬切回发现板，结论句落在一记重音上，之后静默 | 一记，然后静默 |
| drop | 11–13 | 22–28 | 9 | 4–6 | 深色终端，命令打字、输出落拍、状态片翻绿 | 全乐队 |
| resolve | 14–17 | 28–36 | 6 | 2 | 回到浅色；笔圈住 968；32 秒推近 | 转到 C 大调，垫底换成暖色 |
| thin | 18–23 | 36–48 | 4 | 1–2 | 第二处泄漏；四条自查逐条打出 | 变薄，只留反拍 |
| mark | 24–27 | 48–56 | 3→1 | 1–2 | 报价句、三根支柱、52 秒落版 | 动机再现；一记合奏后只剩动机 |

## 8. 镜头表

| 时间 | 画面与动作 | 上屏 |
|---|---|---|
| 0–3.8 | 第 0 帧是海报；0–0.5 秒平线画出；1.5 秒起每半拍一个检查片；3.5–3.8 秒镜头穿过卡片里的 0 | `Three months.` / `Zero impressions.` / `Every check passed.` |
| 3.8–6.0 | 大 0 落定；平线向右画出；结论句；5.55 秒推页 | `The evidence was somewhere else.` |
| 6–16 | 发现板。6.5 `Couldn't fetch`；7.5 `Crawled – currently not indexed`；7.85 八个方块填满；10.0 `8 days`；11.5 `Soft 404`；14.0 笔圈出请求 | `Google fetched the page. Never indexed it.` / `A wrong URL answered 200 — with the homepage.` |
| 16–20 | 重演：地址逐字打出，200，首页回来，盖章；右侧两条同样的地址 | `SOFT 404` / `To Google: a thousand URLs, one page.` |
| 20–22 | 硬切回发现板，行变暗，结论句落下 | `Two findings. Neither visible from the outside.` |
| 22–28 | 深色终端：23.0 首页 Indexed；23.5 站点地图 Success；24.2 打出 curl；25.5 `HTTP/2 404`；右侧三枚状态片随之翻绿 | `17 Nov — moved to its own domain` / `27 Nov — a real 404, checked on every deploy` |
| 28–36 | 真实的 Search Console 卡片；29.0 笔圈住 968；32.0–32.3 推近；34.0 拉回 | `Three weeks earlier: zero.` / `968 impressions · 31 clicks` / `top 25 queries: none branded` |
| 36–40 | 一行记录：200 · duplicate 翻成 301 → one host | `Eleven days later, a second copy of the site was in Google's index.` |
| 40–48 | 四条自查，每三拍打出一条，期望值随后弹出 | `Four checks for your own site.` |
| 48–56 | 报价句；49–50 三根支柱；52 联系方式，停到片尾 | `I run this diagnostic for B2B SaaS sites.` |

## 9. 声音

手写总谱，没有用自动配乐。120 BPM、28 小节，和画面共用一个网格；五个同步点（0、4、22、28、52 秒）全部落位，音乐为迁就画面拉伸不超过 0.3%。

- 动机是 E A B C（5-1-2-3）。a 小调起，结果段升到关系大调 C，动机变成 G C D E，结尾单独出现一次作为标识。
- 分段响度（成片，RMS dBFS）：开头 −15.8，结论页 −16.1，证据段 −18.0，渐强段 −16.1，停顿处 −25.9，终端段 −13.5（全片最响），结果段 −16.1，复查段 −17.9，自查段 −18.8，报价段 −17.4，落版 −20.4。音轨整体 −14.2 LUFS；成片 −14.3 LUFS，真峰值 −0.8 dBFS。分段表在 `evidence/sound/loudness.txt`。
- 音效 55 个，都落在元素到位的那一帧。全片只用了一次 impact、一次 chime。
- 乐器是合成的。`om samples build` 可以装真实乐器采样包，装完重跑 `om sound` 音色会更好。
- **2026-12-10 改过一次配乐。** 首版总谱里，流行鼓组第 3 小节多写了一个八分音符，从这个小节的过门起到片尾，军鼓和踩镲都晚半拍；贝斯有 5 个小节各少一个八分音符，从 32 秒起每个错的小节再早半拍，到片尾早 1.25 秒。`om sound` 不检查每小节是否凑满拍数，当时的审片只核了响度、频谱和几个同步点，那几个点又被音效盖住，所以没发现。从 6 秒起，首版和现版音轨的差和音乐本身一样响。现在每次出音轨前先跑 `scorecheck.py`，出完再用 `om` 自己的解析器核对一遍排程。

## 10. 审片记录

证据在 `evidence/`：`final/sheet-*.png` 是整片每秒两帧的联系表，`final/strip-*.png` 是十三个切点前后的每秒十帧条带，`final/full/` 是全尺寸帧和 100% 裁切，`sound/` 是频谱、波形和分段响度。

- 切点：十三个条带里没有闪帧、黑帧或残留元素。
- 连续推镜：开头切口前后「0」是 138.0×248.0 和 138.5×248.0 DIP，中心相差 1.6；968 推近切口前后数字块是 1164×706 和 1164×707 像素；拉回切口是 1120×681 和 1119×679 像素。
- `om qa`：没有单帧跳变。它把大多数停留标成「静止超过 1 秒」，逐段对照后，这些区间里都有小元素在落位（打字、状态片、说明句），只是面积小，工具按像素变化量测不出来；停顿（20.5–22 秒）和落版是有意为之。
- 音画同步：成片里 22 秒的音频起音落在 21.999 秒，画面切到深色正好是第 1320 帧；16、20、28、32、52 秒的起音都在 2 毫秒内，36、40、48 秒在 20 毫秒内（约一帧）。
- 配乐排程：让 `om` 自己的解析器读修正后的总谱（`scorecheck.py --engine`）：693 个音和检查脚本的读法一致，每一小节的落点都在小节线 17 毫秒以内。同一方法读首版总谱：鼓组第 4–27 小节晚 250 毫秒，贝斯第 18 小节早 250 毫秒，之后每错一小节再早半拍，到第 26–27 小节早 1250 毫秒。
- 换版前后画面一致：两次渲染逐帧比，亮度平均 PSNR 78 dB，只差编码量化。
- 编码：成片约 4.4 Mbps，100% 放大下文字清晰。

我没能验证的：听感（我只能核对响度、频谱和落点）；以正常速度观看的整体感受（我只能逐帧看）；9–11 号小字在手机小屏上是否够清楚。

## 11. 怎么改、怎么重渲

```sh
cd site-diagnostic-film

# 改数据或文案：编辑 video.tsx 顶部的 DEFAULTS，或者渲染时用 --props 覆盖（只写要改的字段）
MOS_NO_UPDATE_CHECK=1 mos render video.tsx -cfr -bitrate 12M -audio-bitrate 192k -o out/every-check-passed.mp4
MOS_NO_UPDATE_CHECK=1 mos render video.tsx --props '{"cta":"your-link"}' -cfr -o out/v2.mp4

# 改了总谱、时间轴或落点：先查总谱，再重出音轨，再渲画面
cd ../sound-score
python3 ~/skills/yan-motion/scripts/scorecheck.py index.html    # 每小节的拍数、同步点、长度；退出码不是 0 就不要往下走
om sound --fresh && cp assets/sound.wav ../site-diagnostic-film/assets/sound.wav

# 封面（第 200 帧，海报完整的一帧）
MOS_NO_UPDATE_CHECK=1 mos still video.tsx --frame 200 -o out/cover-16x9.png

# 出某一帧看效果
MOS_NO_UPDATE_CHECK=1 mos still video.tsx --frame 1980 -o /tmp/check.png
```

`om` 在 `~/.zcode/cli/repos/huashu-motion/skills/huashu-motion/bin/om`。

三条使用上的约束：

- **`--props` 只改文字，不改截图。** 把 `impressions` 改成别的数字，说明句会跟着变，但卡片是真实截图，上面还是 968。换数字必须同时换 `assets/gsc-perf-card.png` 和 `assets/gsc-tile-968.png`，并重量卡片截图里数字块的位置（`video.tsx` 里的 `TILE`）。
- 换一个站复用时，替换 `assets/` 里的三张截图，并重写第 5 节列出的几句。
- 用 `--props` 时合成文件里不声明 `defaultProps`，默认值在 `render` 开头用代码合并。这是绕开引擎缺陷的写法，见第 12 节，不要改回去。

## 12. 引擎上踩到的坑（MotionScript 0.1.2，om 0.1.1）

- `Canvas` 在带变换的父节点下（缩放、位移过的页面）不画任何东西。这部片全部改用 `Box`、`Path`、`Text`、`Image`。
- `duration` 写数字会被当成帧数，要写带单位的字符串，如 `"56s"`。
- `Stack` 默认把子节点居中，根节点要写 `justify="start" align="start"`。
- `draw` 这类函数要作为 prop 传，不能当 JSX 子节点。
- 默认渲染会合并重复帧；要恒定帧率加 `-cfr`。
- `--props` 传进来的键如果同时出现在 `defaultProps` 里，引擎不会替换默认值，而是把两个值并存在同一个对象里，读到哪个不确定（实测同一个合成里读到了默认值）。办法是不声明 `defaultProps`，在 `render` 里写 `{ ...DEFAULTS, ...raw }`。这部片就是这样写的，`--props` 已实测生效。
- 同一份源码渲染两次，解码后的帧会有正负 1 的量化差异（GPU 编码器多线程），不是内容变化。

`om sound` 的总谱这边：

- **每小节必须自己凑满拍数。** 小节线只清 accidentals，不重置拍子；一个小节多写或少写一个音，这一声部后面所有音都跟着挪，`om sound` 不报错，听起来只是「鼓有点散」。这个片子的首版就栽在这里。`scorecheck.py` 按引擎的方式数一遍，报出哪一小节差几个音、后面挪了多少毫秒。
- **第一小节要有 `!mark:hook!`，页面上要有同名的 `scene:hook` 标签。** 总谱里没有一个 mark 能对上标签时，引擎把整份音乐从 0.05 秒开始，所有音比画面晚 50 毫秒。
- **只有 mark 被钉在画面上。** 没有 mark 的小节线，位置由拍子推出来；引擎每四小节的最后一拍会放慢一点，120 BPM 下这些小节线最多偏十几毫秒，一帧上下。要逐帧准确的落点，给它一个 mark 和同名标签。
- **排程里有故意的不齐。** 每个音有 ±6 毫秒的随机，军鼓晚 6 毫秒，踩镲 ±4 毫秒，主旋律早 8 毫秒，三个音以上的和弦从低到高每个隔 12–18 毫秒。这是人性化，不用修。
- **`!stutter(…)!` 会改写那一段的声音**，换成这段第一个十六分音符的循环。这段里的音就不在谱面写的位置上。
- 上游自带的三个示范总谱里，`first-light.abc` 和 `four-rooms.abc` 的鼓组也各有一小节拍数不对；`signal.abc` 是干净的。照着它们写的时候别照抄这两处。
