# 生图走 Codex imagegen

返回 [入口](../SKILL.md)。本文件替换上游的生图路由：设计稿、独立素材、带参考图的改图，一律用 Codex CLI 内置的 `image_gen` 出图，不走 Oil 积分。上游关于“生不生图、画什么、提示词怎么写、出图后怎么检查和还原”的规则不变。下面写 `<上游>/…` 的路径都指上游技能目录。

## 上游的哪些地方换掉

| 上游位置 | 上游做法 | 换成 |
| --- | --- | --- |
| `<上游>/SKILL.md`“选择范围”里“新建界面、多方向探索或存量重塑时，先静默读 `oiloil-image.mjs pref`”那一条 | 读偏好、查余额、探测宿主生图，没有偏好时让用户选一次工具 | 整条跳过：不读偏好、不查余额、不问工具 |
| `<上游>/references/image-ideation.md`“何时探测生图能力并让用户选择” | 把工具选择和三选一合并成唯一一次确认 | 只保留三选一（先出设计稿再实现、跳过生图直接实现、只出设计稿），不提工具；代价写“每套约两分钟，耗 Codex 额度” |
| 同一节末尾“CLI 登录、回退策略、6 并发上限、单引号 `--prompt` 与 `--ref` 用法统一见素材” | Oil 脚本的用法 | 用本文件的“怎么跑”和“参数对照” |
| 同一文件的槽位说明、多屏落地页、净板重绘里的 `--ref` 和 `--size` | Oil 脚本的参数 | 用“参数对照” |
| `<上游>/references/media.md`“没有就做出来”里的工具路由和登录提示 | 读偏好、查余额，登录失效时提示去登录 | 同第一行；登录和余额那几句不适用 |
| `<上游>/SKILL.md`“接下来可以做”里的“要不要用生图积分” | 按 Oil 积分说代价 | 改说耗时和 Codex 额度 |

其余提到生图的地方照旧，只是出图工具换成这里的做法：`<上游>/references/task-explore.md` 里主视觉靠图的方向生成一张，`<上游>/references/workdir.md` 里生图输出的位置，`<上游>/references/media.md` 里的提示词写法和 `prep-image.mjs` 图片处理。

## 怎么跑

```bash
mkdir -p <outdir>                # 任务工作区的 assets/；要直接成为页面资产的，用正式资产目录
codex exec --skip-git-repo-check \
  --config model_reasoning_effort="low" \
  --sandbox workspace-write \
  -C <outdir> -o <outdir>/final.md \
  < <outdir>/prompt.md 2>/dev/null
```

- 从主线程后台运行，等完成通知，不轮询，不在子 Agent 里后台跑。实测两张 1536×1024 共 117 秒。
- 结果读 `<outdir>/final.md`：每个文件的绝对路径、像素、字节数、有无 alpha、用的方法。`final.md` 和退出码出来之前不看图，中间态会误判。
- 退出码不是 0：去掉 `2>/dev/null` 重跑一次看报错。`codex --version` 失败先运行 `codex doctor`，最多重试一次，仍不行按“Codex 不可用时”处理。
- 原图在 `~/.codex/generated_images/<会话 id>/`，`<outdir>` 里是处理过的版本。
- 启动那一行说明用了 `workspace-write` 沙箱，不需要 `danger-full-access`。不传 `-m`，用 Codex 自己的默认模型。
- 宿主本身就是 Codex、手里有 `image_gen` 工具时直接调用，不用再起 `codex exec`；提示词写法不变。

## prompt.md 怎么写

**设计稿**：第一行写输出目录的绝对路径。每张图编号，写出文件名和像素尺寸。正文按 `<上游>/references/image-ideation.md` 的规则（五槽位母模板、45–65 词、85 : 10 : 5、逐屏分段）。结尾加三句：

```text
If you genuinely cannot generate images, say so plainly. Do not substitute placeholders, ASCII art, solid rectangles, or images downloaded from the web.
If the exact size is unsupported, generate the nearest aspect ratio and say so.
Report per file: absolute path, actual pixels, bytes, alpha yes/no, and the method used.
```

设计稿里允许出现界面文字：按上游做法只声明界面语言，不塞具体文案，写上 `clean abstract icons, no third-party brand logos`。生成的小字一律当占位，实现时用真实文案重写。

**带参考图**（多屏的星型参考、存量截图、净板重绘、前景遮挡层）：把参考图复制进 `<outdir>`，在 prompt.md 里写出它的绝对路径，并写明 `Use it as an input image`。净板重绘和前景遮挡层用上游的指令原文；要透明就写 `true alpha, not a white/dark square`。

**独立素材**（照片、插画、材质、物件）：画什么、选哪种媒介、背景怎么写，按上游 `<上游>/references/media.md` 的“写提示词”六项来。实景摄影保留真实的环境和光影，不硬写页面的色值当底；只有要融底或者抠图的物件，才写页面色值或者要透明底。写成 image_gen 的提示词、验收和压缩，按 `~/.agents/skills/imagegen/SKILL.md` 的“提示词怎么写”“验收”“压缩与落盘”走。共享风格块用 hex 写死调色板，背景那一项仍按上游；加 `No text, no letters, no logos, no watermarks.`，放进页面前用 `Read` 逐张看过，三道验收都做。

**多屏**：先出第一屏并验收，后面的每一屏各写一份 prompt.md，参考图都指向第一屏。同一目录里顺序跑；要并行就每屏一个目录。

## 参数对照

| 上游写法（Oil 脚本） | 这里换成 |
| --- | --- |
| `node <skill>/scripts/oiloil-image.mjs pref`、`balance` | 不运行 |
| `--prompt '…'` | 写进 `<outdir>/prompt.md` |
| `--size 1536x1024` | prompt.md 里写每张的像素尺寸；模型给不了精确尺寸时生成最近的比例再本地缩放 |
| `--size 2K`、`--size 4K` | image_gen 没有这几档，给出的也未必是精确像素。主视觉按容器的真实比例选最接近的尺寸（横幅 1536×1024、竖幅 1024×1536）；页面上的显示尺寸大于出图尺寸时，先限制它的显示宽度，确实要更大的再本地放大，并在交付时写明 |
| `--ref <参考图>` | 参考图复制进 `<outdir>`，在 prompt.md 里写绝对路径并声明作为输入图 |
| `--background transparent` | prompt.md 里写 `transparent background PNG (true alpha, not a white/dark square)`，并写明不要地面投影。验收见下面的“透明图怎么验” |
| `--out <文件>` | `-C <outdir>`，prompt.md 第一行写输出目录的绝对路径 |
| 并发不超过 6 个进程 | 一个 `codex exec` 对应一份 prompt.md、出一套图 |
| 耗 Oil 积分 | 不耗 Oil 积分，耗 Codex 额度 |

素材记录写“Codex 内置 `image_gen`（具体模型未公开），耗 Codex 额度”，不估算费用；提示词随 `prompt.md` 留在任务工作区。

## 透明图怎么验

看图工具的预览不显示透明通道，全透明区域会显示出残留的杂色，不能据此判断。先合成到两种底上，再看 alpha（需要本机的 ImageMagick 7，命令是 `magick`）：

```bash
magick <图> -background white -flatten <outdir>/on-white.png
magick <图> -background '#1c2540' -flatten <outdir>/on-dark.png
magick <图> -format 'alpha_min=%[fx:minima.a]\n' info:
```

两张合成图里背景干净、边缘没有白边，`alpha_min` 等于 0，才算真透明。不达标时按 `~/.agents/skills/imagegen/SKILL.md` “压缩与落盘”的抠底命令处理。

## Codex 不可用时

1. 没登录、版本不够，或重试后仍失败：停下生图这一步，其余流程照常。
2. 这个方向必须有图才成立时，问用户一次：改用 `oiloil-image.mjs`（耗 Oil 积分，要已登录且有余额，用法按 `<上游>/references/media.md`），还是跳过生图。无人值守时跳过，按上游“没有生成能力时才用替代”的做法用手头素材、多层矢量，或交素材需求加能用的占位版本，并在交付时写明。
3. 用户点名用 Oil 生图时才直接用 Oil 脚本；不自己切到别的收费服务。

## 本机验证记录

2026-12-08，codex-cli 0.171.0，effort low，`workspace-write`：按上游五槽位模板出一张 1536×1024 的后台设计稿，中文小字清晰可读；再以它为参考图做净板重绘，文字和控件全部清除、纸纹保留。两张共 117 秒。

2026-12-09，同一环境：按“参数对照”里透明底的写法出一张 1024×1024 的前景草叶抠图，71 秒。Codex 的做法是让 `image_gen` 直接出透明底，再用 ImageMagick 缩放对齐。量出来三分之二的像素完全透明，`alpha_min` 为 0；合成到白色和深色底上边缘都干净。GIF 这次没有测，第一次用到时先验一个。
