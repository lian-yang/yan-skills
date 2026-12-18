# 审片：先量，再看图，最后写清没验证的

主入口：[SKILL.md](../SKILL.md)。审片是从成片文件本身出发的，不靠回忆自己写过什么。顺序固定：先量文件，再看图，再对配乐，最后把没验证的写下来。下面的输出都是 16 秒技术样片的真实结果。

## 一、量文件

```sh
python3 <skill>/scripts/review.py probe out/sample.mp4
```

```
video       h264 1920x1080 yuv420p  60 fps  960 frames  16.000 s
frame 0     has content (std 35.8)
last frame  has content (std 32.5)
audio       aac 48000 Hz 2 ch  16.000 s
size        4.1 MB  16.000 s  2.0 Mbps
checks      nothing to flag
```

它只在有问题时打 `!` 开头的行：帧率不恒定、帧数和时长对不上、第 0 帧是单一底色、没有音轨、音画长度不等。

## 二、看图

联系表，整片每秒两帧，一格标一个时间：

```sh
python3 <skill>/scripts/review.py sheet out/sample.mp4 evidence/sheet.png
python3 <skill>/scripts/review.py sheet out/sample.mp4 evidence/sheet.png --from 0 --to 16 --fps 4 --cols 6 --rows 4
```

```
evidence/sheet-01.png  4 rows x 6, 0.00–11.50 s
evidence/sheet-02.png  2 rows x 6, 12.00–15.50 s
```

先用 Read 工具把图打开看一遍。看的是四件事：有没有空白的格子、元素有没有压在一起、每一页停留时画面是不是还在动、信息密集的格子要不要出全尺寸帧。样片里标题压到卡片上，就是在这里看出来的。

切点条带，每个切点前后各半秒、每秒十帧，切口那一帧描黑边：

```sh
python3 <skill>/scripts/review.py strips out/sample.mp4 evidence/strip.png 4 6 12 14
```

```
evidence/strip-01.png
     4.000 s  frames 210–264  outlined tile: frame 240 (tile 6 of 10)
     6.000 s  frames 330–384  outlined tile: frame 360 (tile 6 of 10)
```

每个切点看三样：切口前有没有闪帧或残留元素，切口那一帧是不是完整的画面，推页过来的中间几帧是不是空白。

时间不知道给哪些，先让它把硬切列出来：

```sh
python3 <skill>/scripts/review.py sync out/sample.mp4
```

## 三、对位置和声音

```sh
python3 <skill>/scripts/review.py sync out/sample.mp4 4 6 12 14
```

```
 12.000 s  picture: cuts at frame 720 = 12.000 s (+0 ms from the asked time, within one frame)
           and keeps moving a little after it, until frame 723 = 12.050 s
          sound: jumps 7.3 dB at 11.995 s (-5 ms from the asked time, within one frame)
 14.000 s  picture: cuts at frame 840 = 14.000 s (+0 ms from the asked time, within one frame)
          sound: jumps 14.7 dB at 13.999 s (-1 ms from the asked time, within one frame)
```

每个时间报三样：画面在这里是切、是动还是不动，从第几帧到第几帧；声音在这里有没有跳起来，跳在第几毫秒。一帧以内算对齐。推页和冲镜会报成 “no cut here. It changes from frame … to frame …”，并给出变化持续的帧数，退场比入场短多少就从这里读。

匹配切口要另外量。`sync` 看的是相邻两帧的差，匹配剪辑两边的画面几乎一样，它会把切口前一帧当成最后一步：

```sh
MOS_NO_UPDATE_CHECK=1 mos still video.tsx --frame 239 -o f239.png
MOS_NO_UPDATE_CHECK=1 mos still video.tsx --frame 240 -o f240.png
python3 <skill>/scripts/review.py bbox f239.png 100 0 0 1920 1080 --scale 2
python3 <skill>/scripts/review.py bbox f240.png 100 0 0 1920 1080 --scale 2
```

```
px   x 1029-1561 y 96-893  533x798
/2   x 514.5-780.5 y 48.0-446.5  266.5x399.0  centre (647.8, 247.5)
```

两边一样才叫接上。`bbox` 量的是区域里比阈值暗的像素，`colorbbox` 量的是接近某个颜色的像素，用来找截图里某个色块的位置：

```sh
python3 <skill>/scripts/review.py colorbbox f300.png 26 115 232 12
```

```
px   x 1616-1849 y 489-496  234x8
```

## 四、量响度

```sh
python3 <skill>/scripts/review.py loudness out/sample.mp4 "hook:0-4" "zero:4-6" "rows:6-12" "stop:12-14" "drop:14-16"
```

```
16.00 s   integrated -14.3 LUFS   true peak -0.8 dBFS
section          time           RMS dBFS  peak dBFS
hook               0.0-4.0         -16.7       -2.0
zero               4.0-6.0         -17.5       -2.6
rows               6.0-12.0        -16.4       -1.3
stop              12.0-14.0        -22.4       -3.5
drop              14.0-16.0        -14.8       -1.8
```

平台按 −14 LUFS 归一，整体在这个数附近就好。看的是形状：drop 最响，停顿明显掉下来，落版收回去。56 秒成片的形状是开头 −15.8、停顿 −25.9、drop −13.5、落版 −20.4。

频谱和波形各出一张，留作证据：

```sh
ffmpeg -y -i assets/sound.wav -lavfi "showspectrumpic=s=2024x608:legend=1:scale=log:fscale=log" evidence/sound/spectrum.png
ffmpeg -y -i assets/sound.wav -lavfi "showwavespic=s=1740x300:colors=#4A90E2" evidence/sound/wave.png
```

## 五、引擎自己的质检

```sh
<om> qa out/sample.mp4
```

```
✓ no single-frame pops
✗ still for ≥1 s: 0.32–1.32s, 1.33–3.5s, 4.38–6s, 8.62–11.98s, 12.05–13.98s
· 2 hard cut(s): 12, 14s  (average shot 5.3 s)
· motion per second: 0.1 0.1 0.1 1.1 0.3 0.1 4.3 0.1 0.1 0 0 3.5 0 3.4 0.1 0.1
```

单帧跳变必须是零。“静止超过 1 秒”要逐段对照：它按像素变化量，停留时只有慢推和小元素在动，就会报出来。每一段都回到联系表上看一眼，是阅读停留就放过，是真空档就回去加东西。它列的硬切也要对着条带核：样片报的 2 个都是真硬切；56 秒的成片报 6 个，其中 3 个是同一处推页，被它当成了硬切。

## 六、对配乐

成片里的同步点被音效盖住，`sync` 量不出某一个声部是不是在格子上的。各声部的位置用总谱检查：

```sh
python3 <skill>/scripts/scorecheck.py --engine sound-score/index.html
```

这一步不能省。2026-12-10 那支片子的首版，`sync` 在 22 秒量到起音落在 21.999 秒，响度、频谱都正常，但鼓组从 5.5 秒的过门起晚了半拍、贝斯到片尾早了 1.25 秒：同步点上响的是音效，不是鼓。

不要试图从混音里听出声部的位置。试过三种办法，都不可靠：频谱流量在低音上自己会抖；按频带的包络在连续踩镲上分不出晚半拍，因为晚一个八分音符的踩镲还是落在同一串位置上；短的窗口跟不上低音的周期。

## 七、写审片记录

写进 `DIRECTION.md`，每条带数字：切点、匹配切口两边的尺寸、同步点的时间、分段响度、`om qa` 的结论、引擎排程的结果。然后单列一段“没能验证的”，照实写：

- 听感。我只能量响度、频谱和落点，听不出好不好听。
- 以正常速度观看的整体感受。我只能逐帧和按联系表看。
- 小字在手机小屏上够不够清楚。我只能在全尺寸帧上看。

上游的说法是同一回事：自动检查只证明结构和文件一致，视觉、语义和听感靠实际审阅，没有试听就如实说明。
