# 引擎笔记：MotionScript 0.1.2 与 om 0.1.1

主入口：[SKILL.md](../SKILL.md)。这里的每一条都是 2026-12-10 在本机试出来的。引擎升级以后，先重跑这里的命令，再信这里的结论。

## 工具在哪

| 工具 | 位置 | 说明 |
| --- | --- | --- |
| `mos` | `~/.local/bin/mos`，在 PATH 里 | 写画面。每次都带 `MOS_NO_UPDATE_CHECK=1`，否则它会在后台查更新 |
| `om` | `<huashu-motion>/bin/om`，本机是 `~/.zcode/skills/huashu-motion/bin/om`，不在 PATH 里 | 出音轨、质检 |
| `ffmpeg`、`ffprobe` | `/opt/homebrew/bin` | 审片脚本要用，版本要在 5.1 以上 |
| `node` | `~/.local/bin/node` | `scorecheck.py --engine` 要用 |

开工前跑一次 `om doctor`，它查 Node、FFmpeg 和渲染用的浏览器，四行都打勾再往下走。

## MotionScript

### 命令

```sh
MOS_NO_UPDATE_CHECK=1 mos init film                    # 生成 video.tsx、tsconfig.json 和 .motionscript/ 里的类型
MOS_NO_UPDATE_CHECK=1 mos skill                        # 打印给编码代理看的 API 参考，255 行
MOS_NO_UPDATE_CHECK=1 mos inspect film/video.tsx       # 分辨率、DIP、帧率、总帧数
MOS_NO_UPDATE_CHECK=1 mos fonts                        # 列出系统字体，本机 178 个
MOS_NO_UPDATE_CHECK=1 mos still video.tsx --frame 239 -o still.png
MOS_NO_UPDATE_CHECK=1 mos render video.tsx -cfr -bitrate 12M -audio-bitrate 192k -o out/film.mp4
MOS_NO_UPDATE_CHECK=1 mos render video.tsx --props '{"cta":"your-link"}' -cfr -o out/v2.mp4
```

拿不准一个 prop 叫什么，先在 `mos skill` 的输出里搜，不要猜。`mos inspect` 会把「1920×1080（scale 2 → 960×540 DIPs）」这一行打出来，布局按后面那组数写。

### 合成的骨架

```tsx
import { Audio, Box, Path, Row, Stack, Text, clamp, defineVideo, ease, loadSound } from "motionscript"

export default defineVideo({
  width: 1920, height: 1080, fps: 60, duration: "16s", scale: 2, background: "#F1F3F4",
  render(frame, raw) {
    const t = frame.exact / 60          // 秒
    return <Stack width="100%" height="100%" justify="start" align="start">…</Stack>
  },
})
```

- 时间写在一张表里：`const T = { dive: 3.5, zero: 4, push: 6 }`，画面和总谱页的标签都对着它。
- 坐标是 DIP，等于像素除以 `scale`。1920×1080、`scale: 2` 时按 960×540 排版。
- 动效是时间的函数：`prog(t, start, dur)` 把进度夹在 0 和 1 之间再过一条曲线，不写补间状态。
- 曲线用 `ease.cubicBezier(0.22, 1, 0.36, 1)`（入场，减速）和 `ease.cubicBezier(0.6, 0, 0.9, 0.4)`（退场和冲镜，加速）。
- 声音用 `loadSound("assets/sound.wav")`，路径相对于 `video.tsx`。没有这个文件时片子是无声的，排画面阶段可以这样先渲。

试过能用的 prop：`position`、`left`、`top`、`right`、`width`、`height`、`x`、`y`、`scale`、`origin`、`opacity`、`radius`、`shadow`、`border`、`padding`、`paddingX`、`gap`、`align`、`justify`、`overflow="clip"`、`fontFamily`、`fontSize`、`fontWeight`、`color`、`letterSpacing`、`lineHeight`、`noWrap`、`textAlign`、`fontFeatures="tnum"`、`trim`、`stroke`、`strokeWidth`、`strokeCap`、`strokeJoin`、`d`、`src`、`fit`、`objectPosition`。

### 踩到的坑

- **`Canvas` 在带变换的父节点下一片空白。** 父节点缩放或位移过就不画了。只用 `Box`、`Path`、`Text`、`Image`。
- **`duration` 必须带单位。** 写 `"16s"`；光写数字会被当成帧数。
- **`Stack` 默认把子节点居中。** 根节点要写 `justify="start" align="start"`。
- **`draw` 这类函数当 prop 传**，不能写成 JSX 子节点。
- **默认渲染会合并重复帧。** 审片脚本按帧数对时间，所以要加 `-cfr`，`probe` 也会提示。
- **`--props` 和 `defaultProps` 不能同时用。** 传进来的键如果也在 `defaultProps` 里，引擎不会替换，而是两个值并存，读到哪个不确定。办法是不声明 `defaultProps`，在 `render` 开头写 `{ ...DEFAULTS, ...raw }`。
- **`map()` 返回的两个相邻 JSX 元素要包一层。** 直接返回两个兄弟元素会报 “unterminated regular expression literal”，外面套一个 `Stack` 就好。
- **`mos still --frame N` 会从头算到第 N 帧。** 看靠后的帧要等，调试日志也会打印 N 次。
- **同一份源码渲两次，解码后的帧会有正负 1 的差异。** 这是 GPU 编码器的量化，不是内容变了。两版比画面，用 ffmpeg 的 `psnr` 滤镜看亮度：这次只换音轨重渲，亮度平均 78 dB、最小 58 dB，就是同一份画面。

## om

### 命令

```sh
<om> doctor                                  # 查 Node、FFmpeg 和浏览器
<om> new sound-score                         # 建 index.html、assets/fonts、vendor/
<om> sound --list                            # 列出全部音效，23 个
<om> sound --fresh                           # 在总谱页的目录里跑，出 assets/sound.wav
<om> qa out/film.mp4                         # 查单帧跳变、死时间、硬切、每秒运动量
```

`om sound` 只认当前目录下的 `index.html`，先 `cd` 进去。它发现什么都没变时会沿用上一次的 wav，拿不准就加 `--fresh`。跑完它会把 `<audio id="om-sound" …>` 写回 `index.html`。

### 总谱页

`om new` 建的页面是空的。把 [templates/sound-score.html](../templates/sound-score.html) 拷过去改名，里面有整页的结构。三样东西各管一件事：

- `<script type="text/vnd.abc" id="om-score">` 里是 ABC 记谱的总谱：每个声部一行 `V:名字 inst=乐器 gain=…`，下面一行一个小节。
- `tl.addLabel('scene:名字', B(拍数))` 是画面的切点。总谱里的 `!mark:名字!` 会被拉到同名标签上。
- `OM.sfx(名字, 秒, { gain, pan, note, dur, pitch })` 是音效，落在元素到位的那一帧。`riser` 和 `reverse` 的 `dur` 是它的长度，结尾落在 `at` 上。

鼓按 General MIDI 的音高写：`C,,` 底鼓，`^C,,` 边击，`D,,` 军鼓，`^D,,` 拍手，`^F,,` 踩镲，`^A,,` 开镲，`A,,` 通鼓，`^C,` 吊镲。`kit=` 可选 `pop`、`acoustic`、`808`、`cinematic`。

### 每一小节都要自己凑满

**小节线只清临时记号，不重置拍子。** 一个小节多写或少写一个音，这一声部后面所有的音都跟着挪。`om sound` 不报错，听上去只是鼓有点散。

写完先跑检查，退出码不是 0 就不要出音轨：

```sh
python3 <skill>/scripts/scorecheck.py sound-score/index.html
```

它按引擎的方式把总谱数一遍，报出哪个声部第几小节差了几个音、后面挪了多少毫秒，另外查同步点、长度和速度。

出完音轨、渲成片之前，再让引擎自己读一遍：

```sh
python3 <skill>/scripts/scorecheck.py --engine sound-score/index.html
```

`--engine` 调引擎自己的解析器，把每个音的实际时间和它所在小节的小节线比。干净的输出是 `om 0.1.1 reads 693 notes as this checker does and puts every bar within 17 ms of its bar line`。2026-12-10 那支 56 秒片子的首版，这一行报的是 `DR (drums): om plays bars 4–27 +250 ms (an eighth note late)`，鼓组整整晚了半拍。

### 把总谱钉在画面上的三条规则

- **第一小节要有 `!mark:hook!`，页面上要有 `scene:hook`。** 总谱里没有一个 mark 对得上标签时，引擎把整份音乐从 0.05 秒开始，所有音比画面晚 50 毫秒。
- **只有 mark 被钉死。** 别的小节线由拍子推出来，引擎每四小节的最后一拍会放慢一点，120 BPM 下这些小节线偏十几毫秒，一帧上下。要逐帧准的落点，给它一个 mark 和同名标签。
- **排程里有故意的不齐。** 每个音有 ±6 毫秒的随机，军鼓晚 6 毫秒，踩镲 ±4 毫秒，主旋律早 8 毫秒，三个音以上的和弦从低到高每个隔 12–18 毫秒。这是人性化，不用修。

### 会改写声音的标记

- `!stutter(…!stutter)!` 把这一段换成这段第一个十六分音符的循环。
- `!stop(…!stop)!` 是磁带停转，之后乐队保持停下，直到下一个音。
- `!filter(…!filter)!` 从闷到亮打开。
- `!hit!` 在那一拍加 impact 和 subdrop。一支片用一两次。

这几段里的音就不在谱面写的位置上，编排时心里有数。

### 读 `om sound` 的输出

```
sound    …/assets/sound.wav  56.00s  -14.2 LUFS, peak -1.5 dBFS
music    om-score "…" · 777 notes · PLK:synpluck LED:sqlead SAW:supersaw WAR:warmpad BAS:synbass DK:drums DR:drums · ends 56.01s
fit      marks on the picture: hook 0.00s · turn 4.00s · drop 22.00s · result 28.00s · end 52.00s
tempo    hook→turn 120.0 bpm (-0.0%) · turn→drop 120.2 bpm (+0.2%) · drop→result 120.3 bpm (+0.3%) · result→end 120.2 bpm (+0.2%)
energy   hook -15.7 · turn -17.1 · drop -13.3 · result -17.2 · end -20.2 dB RMS
```

逐行看：`ends` 比片长长，或者后面跟着超长警告，就是有小节没凑满；`tempo` 一行是音乐为了对上标记被拉伸了多少，超过 8% 说明有一句的长度写错了，不是速度的问题；`energy` 一行要一级级上去、在 drop 最响、落版收回来。

响度由引擎定：音乐单独压到 −18 LUFS，音效叠上去，总线归到 −14 LUFS，峰值 −1.5 dBFS。

### 别照抄的两处

上游自带的三个示范总谱里，`first-light.abc` 的鼓组第 8 小节多一拍，`four-rooms.abc` 的鼓组第 14 小节多一个十六分音符，`scorecheck.py` 都会报出来。`signal.abc` 是干净的。

## 两个引擎怎么接

```
工程/
  film/                  mos init 建的：video.tsx、assets/（截图和 sound.wav）、out/
  sound-score/           om new 建的：index.html、assets/sound.wav
```

改了时间轴或落点，按这个顺序：改 `sound-score/index.html`，跑 `scorecheck.py`，`om sound --fresh`，把 `sound-score/assets/sound.wav` 拷到 `film/assets/`，再 `mos render`。`video.tsx` 里的 `T` 表和总谱页里的标签要一起改。
