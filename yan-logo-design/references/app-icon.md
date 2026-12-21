# App 图标与吉祥物

返回 [入口](../SKILL.md)。这一份讲两条靠位图的路线：App 图标，和当标志用的角色形象。主稿是生成的图，或者由符号渲染出来的 PNG；交付的是开发能接进工程的文件。做法取自 `app-logo-design` 和已装的 `ip-as-logo`，提示词和验收取自本机的 `imagegen`，出处见 [来源](sources.md)。

这两条路线都要生图。本机生图暂时用不了时（订阅到期、没登录、模型不可用），停在相应的那一步，把简报、四行判断、选定的画法和写好的提示词交给用户，说明哪一步没做。不要拿 SVG 去凑一张吉祥物，也不要自己换一个收费的生图服务。

## 1. 先分清三样东西

| | 品牌标 | App 图标 | 界面里的操作图标 |
| --- | --- | --- | --- |
| 用在哪 | 页眉、名片、文档、包装 | 桌面、启动器、商店、装到主屏幕 | 按钮上、列表里 |
| 可以有什么 | 一个记号 | 一块底板上的主体，可以是物件、字、人物或场景 | 一个动作 |
| 谁来做 | 矢量路线，见 [矢量构建](build-vector.md) | 这一份 | `oil-icon` |

用户说“做个 logo”，要的其实是带人物的 App 图标时，从这一份走，不要收窄成一个抽象的矢量符号。新设计、保留母题换画法、在现稿上精修，是三种任务，按用户最新的一句话定。

## 2. App 图标的两种来路

| 情况 | 主稿从哪来 | 例 |
| --- | --- | --- |
| 已经有矢量符号 | 渲染成 1024 px 的 PNG，交给 `appicons.py` 铺底板 | `examples/faro/kit/app-icon/` |
| 图标要有材质、光感、人物、场景 | 生图，定稿后交给 `appicons.py` | `examples/faro/app-icon-gen/`，两种画法各两轮 |

第一种见 [矢量构建](build-vector.md) 和下面的“打包”。要注意一件事：放在带色底板上的符号，要和底板有对比。样例里品牌青的环放在同色的底板上，环不见了，只剩一束光，所以另做了一份白环的符号。

## 3. 产品判断与视觉命题

四行判断必填，写法见 [简报与概念](brief-and-concepts.md) 第 3 节。图标上没有名字帮忙（或者只有名字），第一眼的理解全靠这四行。写完先给用户看一眼。对话里确认过的不再要第二次同意；新出现的、会改结果的假设，单独问一个最要紧的问题。

然后用一句话写下视觉命题：产品的结果加感受，各张图共用。母题在选定画法以后再找，用“谁或者什么，在怎样做，和什么形成什么关系”来写，不要只列“掌控、成长、归属”这种抽象词。

用户已经有一个具体的画面时，先写下不可变的关系：谁、在哪、在做什么、看向哪里。精修时可以减细节，不能把这些关系删掉。

## 4. 画法：看真实的小图再选

六类是方便说话的入口，不是官方分类，也不互斥：

| | 视觉方向 | 靠什么认 |
| --- | --- | --- |
| S1 | 拟物材质 | 熟悉的实物、材质、体积、光影 |
| S2 | 扁平极简 | 色块、轮廓、线条、负空间 |
| S3 | 文字字标 | 名称、汉字、字母、定制的字形 |
| S4 | 渐变光感 | 连续的色阶、光感 |
| S5 | 立体空间 | 体块、透视、层叠 |
| S6 | 插画叙事 | 人物、角色、动作、简化的场景 |

不能只给用户六个词。给真实的小图：每一类挑一个用户认识的 App，取它的商店图标，拼成一排：

```bash
curl -s "https://itunes.apple.com/lookup?id=<App 的数字 ID>&country=us" | python3 -c "import json,sys; print(json.load(sys.stdin)['results'][0]['artworkUrl512'])"
```

下载后缩到 128 px 拼起来看。中国区的 App 把 `country=us` 换成 `country=cn`。每一类配一句特征，再推荐最适合当前命题的一到两类，让用户选 1–3 种。用户已经点了画法，或者明确委托代选，就直接用。

用户授权生图又没定数量时，**每种选中的画法先出一张**。默认是“同一个品牌主张、多种画法各自构思内容”：每张按自己的视觉语言独立想画面，不把第一张的物件和构图套到其余几张上，也不把几种画法混进一张图。只有用户明确要“同一个内容换画法”时，才固定主体和关系。

## 5. 提示词

骨架在 [templates/prompt.md](../templates/prompt.md)。它把两套规矩合在一起：`imagegen` 要求的六样（输出目录的绝对路径、逐张编号、共享风格块、No text 那一句、逃生口、回报要求），和 `app-logo-design` 的八个槽位。一张图的描述按这个顺序写：

1. 用途
2. 第一判断与情绪
3. 主体与关系
4. 视觉语言
5. 配色角色
6. 构图
7. 文字
8. 约束

每一格都解析成具体的选择，不留“平涂或 3D 任选”这种没定的菜单。调色板用 hex 写死。不要给所有任务加同一串前缀，按这一轮的画法决定要约束什么。多张图分开存提示词时，每一条都把品牌主张和要保留的关系写全，不写“同上”。

下面是给 Faro 写的一张扁平画法的提示词，照骨架填的。它在 2026-12-21 实跑过，就是样例里的扁平第一轮：58 秒出图，第一眼读成了一根表针，又改了一轮。两轮的经过和第二轮的提示词见 [样例](../examples/faro/app-icon-gen/README.md)：

```markdown
Generate 1 image with your built-in image generation tool and save it to:
<输出目录的绝对路径>/

Shared style: flat graphic artwork, matte, crisp edges, no outlines, no gradients. Palette fixed: #0F7C80 (background), #FFFFFF (main shape), #F2B544 (accent).
No text, no letters, no logos, no watermarks anywhere.

1. `app-flat-1.png` — 1024x1024, 1:1, full-bleed solid #0F7C80 background covering the whole square, normal square outer corners.
   What it must say at first glance: calm and clear — one ring of light in quiet water. Subject and relation: a single thick white
   ring, open at the upper right, with a short beam of warm-yellow light fanning out of the opening toward the top-right corner,
   like the sweep of a lighthouse seen from above. Composition: ring centred, its outer width about 62% of the square; the beam
   ends inside an invisible circle of 80% of the width, so nothing important sits near the edges. A hint of depth from one soft
   inner shadow inside the ring, nothing else. It must still read as "a ring with a beam of light" at 32 px.

Rules: if you genuinely cannot generate images, say so plainly — no placeholders, ASCII art, solid rectangles, or web downloads.
If the exact size is unsupported, generate the nearest aspect and resize locally (sips / magick); this image is opaque.
Report per file: absolute path, actual pixels, bytes, alpha yes/no, method used.
```

## 6. 怎么跑

按 `~/skills/yan-ui/references/imagegen.md` 里本机验证过的跑法。从主线程后台跑，等完成通知，不在子代理里后台跑：

```bash
mkdir -p <outdir>
codex exec --skip-git-repo-check \
  --config model_reasoning_effort="low" \
  --sandbox workspace-write \
  -C <outdir> -o <outdir>/final.md \
  < <outdir>/prompt.md 2>/dev/null
```

- 不传 `-m`，用 `~/.codex/config.toml` 里的默认模型，用户点名才换。
- 启动那一行说明用了 `workspace-write` 沙箱。
- `final.md` 和退出码出来以前不看图，中间态会误判。结果从 `final.md` 读：每个文件的绝对路径、像素、字节数、有没有 alpha、用的方法。
- 原图在 `~/.codex/generated_images/<会话 id>/`，输出目录里的是处理过的版本。方图的原图一律是 1254 × 1254，提示词要 1024 或 1536 都一样，`final.md` 里写着 Codex 有没有缩放、改图。
- `codex exec` 里的 agent 会自己再抽一次，或者用 ImageMagick 改图。想要纯粹的抽签结果，看 `final.md` 的 Method 一栏，再对一下会话目录里有几张原图。
- 退出码不是 0：去掉 `2>/dev/null` 重跑一次看报错。报 `The '<模型>' model is not supported when using Codex with a ChatGPT account`，是订阅或模型在命令行下用不了，不是不会生图；告诉用户，不自己换模型，最多重试一次。

出图以后先 `Read` 逐张看过，再谈别的。要透明底的按 `imagegen` 的办法验：合成到白底和深底上各看一次，`alpha_min` 等于 0 才算真透明。生图不保证精确的像素，给不了就生成最近的比例，再本地缩放。

## 7. 第一判断测试与迭代纪律

先看图，再解释设计，不要只回头检查提示词。

- **自己先看**：主体和动作对不对、第一眼落在哪里、像哪一类产品、什么感受、和四行判断哪里不一致、哪里可能被误读。对着用户最近一次的纠正，主动找一个能推翻自己推荐的反例。
- **有别人在场时做真的第一判断测试**：先遮住说明，短暂给人看，问“像什么、可能做什么、什么感觉”，再加上名字问配不配。记原话。没有人可问时，只能叫设计自检，不写“用户测试”“记忆率”“点击提升”这类没发生过的数字。
- **尺寸和环境**：在目标桌面或商店的常见显示尺寸看轮廓和负空间。平台未知时看 64 px 和 32 px，并写明这不是平台合规验证。16 px 只在 favicon 真有这个尺寸时才看。

每一轮指出**一个**主要问题、要保留的特征、要改的变量。先修最影响理解的那一个，不随机抽卡。用户说“都不行”，先判断问题出在产品理解、母题、画法还是制作，改对应的那一层，不要自动怪颜色或精致度。用户说太抽象，加熟悉的物件、动作或情境，保留可辨认的关系，不是换几个几何形状再配一段更长的解释。

概念稿可以展示圆角效果；生产主稿不带系统圆角、不带外部投影，遮罩和图层在打包时处理。

## 8. 定稿与打包

用户明确选定最终稿以后才做发布资源。“有进步”“再看看这种画法”都不是定稿，不要提前给所有候选批量导出。定稿以后直接打包，不再问一遍“要不要文件包”。

### 主稿的要求

正方形 PNG，不小于 1024 × 1024，不带系统圆角，不带外部投影。两种形态：

- **图标主体**：主体悬在透明底上，四角透明。必须给 `--background`，底板由脚本铺。
- **满幅画面**：整张是画，四角不透明。底色省略时取左上角的像素。

### 命令

```bash
python3 <logo-design>/scripts/render_png.py kit/faro-app-symbol-color.svg --size 1024 -o app-symbol-1024.png
python3 scripts/appicons.py kit/app-icon --master app-symbol-1024.png --background "#0F7C80" \\
    --monochrome mono-1024.png --title Faro
```

- 输出目录必须是空的或不存在。
- `--monochrome` 是 Android 13 主题图标用的单色层：透明底、单色剪影、和主稿同一构图。矢量符号直接渲染它的 black 版就行。没有它，报告里记一条缺失。
- `--fit symbol|full` 指定分层方式，省略时按四角判断。真有分层源文件（设计工具里导出的前景层、背景层）时用 `--foreground`、`--background-layer` 传，不用 `--fit`。
- `--only android ios web` 只做其中几样；`--name` 改 Android 资源名；`--coverage` 调主体在图标里占的比例（默认 0.64），看了预览觉得空或挤再动。
- 吉祥物图底色是纯色时，先抠掉底再按图标主体打包：

```bash
magick mascot-1024.png -fuzz 8% -transparent '#E9DBC0' mascot-cut.png
python3 scripts/appicons.py app-icon --master mascot-cut.png --background "#E9DBC0"
```

### 出来的东西

| 目录 | 内容 |
| --- | --- |
| `source/` | 主稿原样一份，加铺好底色的 1024 整图 |
| `android/res/mipmap-*/` | 五档密度的 `ic_launcher`、`_round`、`_foreground`、`_background`、`_monochrome` |
| `android/res/mipmap-anydpi-v26/`、`values/` | 自适应图标的 XML 和颜色 |
| `android/store/` | Play 商店的 512 图，不带透明 |
| `ios/AppIcon.appiconset/` | iPhone、iPad 各档和 1024 商店图，`Contents.json` 18 条 |
| `web/` | 16 / 32 / 48 的 favicon、`favicon.ico`、180 的 Apple Touch Icon、192 和 512 的 PWA 图标、清单和 `<head>` 片段 |
| `previews/` | 四种遮罩下的预览和拼图 |
| `FILES.json`、`VALIDATION.md`、`INTEGRATION.md` | 文件清单带 sha256、核对记录、接入步骤 |

安全区按 Android 的规矩：108 dp 画布，72 dp 可见，66 dp 安全区。`symbol` 模式下主体缩进安全区，安全区外的墨迹超过 0.5% 报没通过；`full` 模式下整张图缩到可见区，报出百分比提醒。

### 核对与状态

退出码：0 全部核对通过；1 有没通过项，文件照常生成，报告里写明是哪几条；3 没法开始（缺 ImageMagick、主稿不合格、主体型主稿没给底色、输出目录不空）。

再用 `measure.py --tile` 看主体在底板上占多大：

```bash
python3 scripts/measure.py kit/app-icon/web/icon-512.png --tile
```

交付时分清五个状态，到了哪一步说哪一步：文件已生成、已接进工程、构建通过、商店通过、已发布。本机没有 Xcode 和 Android SDK 时，`Contents.json` 和自适应图标只是按通用格式写的，`VALIDATION.md` 里会写“没有验证”。接法和上传步骤在 `INTEGRATION.md` 里。

## 9. IP 吉祥物路线

做法用 `<ip-as-logo>/SKILL.md` 的，下面只写本技能定的顺序和它与本机规矩的衔接。

### 流程

1. 从对话和产品材料里读出：做什么、给谁、什么性格。读不出来就一次问完，不开第二轮问卷。
2. 先用文字提三个方向，每个一行：`<主体> — <产品关联> — <轮廓>`。用户没指定主体，就提三个真正不同的主体或隐喻，各自连到产品的一个特点或一句承诺，不是三只随便的动物。用户指定了主体，就保持主体，提三种不同的处理。
3. 明确提议“一批出六张”，等用户同意。用户已经说了要六张或者让直接做，就不用再问。
4. 用户要三个方向：每个方向两张，标 `A1`、`A2`、`B1`、`B2`、`C1`、`C2`。用户只选了一个方向：这个方向六张，`A1` 到 `A6`。用户另定了数量和分法，照用户的。
5. 六张一次抽签式地出完，每一张是独立的全尺寸方图，不让模型拼图，也不拿前一张当参考。然后全部交给用户。

### 复杂度预算

- 一个连着的、圆浑的外轮廓，由 4–7 个大的基本形组成。不带识别、表情或认知的形，合并或删掉。
- 至多一个物种特征：一张大的喙、一对卷角、一条宽的面罩。
- 至多两大块内部色，对应两个角色色。脸是两只眼，必要时一张很小的嘴。眉毛、高光、鼻孔、纹理、描边、装饰性的记号都不要。
- 羽毛、鳞片、绒毛、铠甲片、纽扣、螺丝、数字、标签这一类重复的细节不要。
- 简化、可爱、讨人喜欢是决定性的品质：大脑袋、紧凑的比例、软脸颊、分得开的简单的眼。
- 32 × 32 下认得出，剪影是可读的。某个特征在这个尺寸下消失或变成噪点，就放大、合并或删掉。
- 不出现尖角、尖耳、尖喙、针一样的尾巴、细触角、细笑、窄缝、尖锐的羽尖。必须有的尖端换成明显钝圆的端头。

### 颜色与画布

- 整张图正好三种语义颜色：两个角色色，一个底色。角色色从产品和主体里选，组织成大块的色域，脸部记号复用它们。底色独立选，用户给了调色板就留给底色。
- 底色直接写出名字，铺满所有空处和角色没占的角。提示词里不用“不透明”“alpha”“透明”这类图像模式的词。
- 直接出 1:1 的方图，约 1536 × 1536。服务只给 1254 × 1254 就留着，不为了凑数重采样。

### 构图

角色直立，从左下角探出来，占满画布的 85–95%。底部或左侧裁掉可以，那会加强“从角落探出来”的感觉。不居中。六张都从左边来，不换边。

### 提示词

用 `<ip-as-logo>/SKILL.md` 里“Prompt skeleton”的全文，把 `<background>`、`<subject>` 换成这一轮的选择，再把 `imagegen` 要的四样补在后面：输出目录的绝对路径、文件名、尺寸、回报要求。两处规矩要顾到：

- 提示词里只描述画面，**不告诉模型这是 logo、品牌标或 App 图标**。
- 排除项写在正文最后的 `Constraints:` 那一行，不另起一份负向提示词。

下面是给 Faro 写的一张，是样例六张里的 A1，实跑过。六张的原文在 `examples/faro/mascot/prompts/`，各差在哪见[样例](../examples/faro/mascot/README.md)：

```text
Create one complete full-bleed 1:1 square image.
Background: fill the entire square with solid #E9DBC0. Keep #E9DBC0 visible in every open area and in the corners not occupied by the character; the assigned emergence corner must be occupied by the character.
Subject: place one extremely simplified, cute, endearing round seabird chick (a puffin chick) hugging a small lit lantern with both wings IP character on the background, reduced to one soft rounded continuous silhouette and one defining feature: the large blunt triangular beak.
Complexity: use only 4–7 large basic shapes and at most two broad internal color regions. Use two simple eyes and add one tiny mouth only when it helps the expression. Remove every nonessential line, outline, anatomical detail, texture, and decoration. Keep the character readable at 32 × 32.
Color behavior: use exactly three semantic colors in the complete image: exactly two IP base colors plus the background color. The two IP colors are deep teal #0F7C80 for the chick's body and wings, and warm amber #F2B544 for the beak, the feet, and the lantern's light; organize both into broad purposeful masses, and reuse them for facial marks. Keep the IP, facial marks, and background clearly separated. Treat any example palette as optional inspiration, never an allowlist.
Composition: keep the character upright and emerging from the lower-left corner, filling about 85–95% of the square so it remains visually dominant. Cropping at the bottom or left side is welcome when it strengthens the corner emergence. Preserve both paired identifying features. Never center or bottom-center the character.
Style: make simplification, cuteness, and lovable baby-like appeal the strongest qualities. Use large soft forms, compact proportions, thick rounded contours, and an ultra-clean graphic treatment. Prefer one clear shape over several explanatory details. Add an extremely, extremely subtle, almost imperceptible sense of depth through a barely-there neo-skeuomorphic treatment.
Finish: show only the character on the full-canvas background, with clean surfaces and normal square outer corners.
Constraints: Use no text or watermark. Add no borders, frames, cards, or presentation masks. Include one character only, with no extra subjects or scenery. Use no fragile lines, sharp tips, unnecessary outlines, tiny details, or decorative marks. Add no photorealistic material, dramatic bevel, glossy hotspot, deep occlusion, extrusion, strong three-dimensional rendering, or external cast shadow. Keep the background solid and uniform, with no texture, vignette, or lighting variation.

Save the image as `mascot-a1.png` (about 1536 × 1536; keep the native size if the service returns 1254 × 1254, do not resample) in <输出目录的绝对路径>/ and report: absolute path, actual pixels, bytes, and the image model or provider used.
If you genuinely cannot generate images, say so plainly — no placeholders, ASCII art, solid rectangles, or web downloads.
```

末尾还要加一句，别让 agent 自己再抽或者改图。加在 `If you genuinely cannot generate images` 那一行前面：

```
Generate the image exactly once. Do not regenerate, edit, crop, recolour or otherwise post-process it;
resizing to the requested pixel size is the only local change allowed.
```

不加的时候 `codex exec` 里的 agent 会自己再抽或者改图，样例那一批里六张有两张各抽了两次。加了以后试了一次（`examples/faro/mascot/` 第 6 节）：会话目录里只有一张原图，交出来的和它逐字节相同。只试了一次，出图以后数一下 `~/.codex/generated_images/<会话 id>/` 里的张数。

### 交付

生图是一次抽签，不是合格测试。出的六张全部给用户，每张标上是哪个方向、哪个变体、路径和尺寸：

- 不按背景、颜色、细节、构图、渐变、明暗给候选分合格不合格，不标推荐或不推荐。
- 不因为其中某张“不合规”自动重抽，不用后处理把它修得像合规。
- 用户要换或者要补，是新一轮抽签，照用户的明确要求出。
- 模型顺手加的一点渐变、明暗、轻微立体感是可以的，不算违规。

本机另有一条规矩：没亲眼看过的图不能交。两条不冲突。每一张都要 `Read` 过，然后**照实说**看到了什么：文件在不在、多大、能不能打开、画的是什么。看是为了不交坏文件，不是为了筛。六张都交，哪张合适由用户定。

### 吉祥物当 App 图标

左下探出的构图是吉祥物的默认样子，和图标的规矩是顶着的：Android 自适应图标只保证中间直径 66/108 的圆不被遮罩切，而角色偏偏贴着左边缘和底边缘。样例拿一张试了两种打包，都不理想，见[样例](../examples/faro/mascot/README.md)第 4 节：

| 做法 | 结果 |
| --- | --- |
| 原图不抠，整张当自适应图标的背景层（`--background-layer`），前景层给一张全透明的 | 各种遮罩都切掉角色的一部分，比如左耳和身子的左边。读得出是个角色，不再是设计时的样子 |
| 按 `imagegen` 的抠底命令去掉纯色底，`appicons.py --fit symbol --background <同一个底色>` | 安全区外 0.00%，遮罩切不到；但原来被画布裁掉的左边和底边成了两条直线，角色像从纸上剪下来的。深色底上还有一圈浅色的毛边 |

- 用户要的是“这张图当图标”，用第一种，并且告诉他遮罩会切掉哪些。
- 用户要的是图标里角色完整居中，那是新一轮抽签：角色居中、四边留空，由用户明确提出。
- 两种都先用 `measure.py --tile` 看主体占多大，`measure.py <前景层> --safe 0.611` 看安全区外有多少。

## 10. 没有生图的时候

1. 简报、四行判断、视觉命题、画法选择照做，提示词照写，交给用户。
2. 明说图没有出，原因是什么，哪一天可以接着做。
3. App 图标如果有现成的矢量符号，走第 2 节的第一种来路；吉祥物没有替代做法，不做。

返回 [入口](../SKILL.md)。
