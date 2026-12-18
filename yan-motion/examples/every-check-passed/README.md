# 《Every check passed》· 56 秒成片的工程

一部 56 秒的诊断案例片，1920×1080、60 fps、带声音。它用自有站的真实记录讲一件事：服务器侧每项检查都通过，问题在 Search Console 和一个“不存在的地址返回 200”里。yan-motion 的流程是在这支片子上走通的，放在这里当样例读。

| 文件 | 内容 |
| --- | --- |
| [DIRECTION.md](DIRECTION.md) | 方向文档：观众、方向、专属手法、证据台账、画面规范、节奏表、镜头表、声音、审片记录、重渲命令、引擎上的坑 |
| [video.tsx](video.tsx) | 画面，1150 行。数据和文案在顶部的 `DEFAULTS` 里 |
| [sound-score/index.html](sound-score/index.html) | 总谱页：28 小节、120 BPM、7 个声部、5 个同步点 |

## 没有放进来的

`assets/` 不在内，所以这份工程不能直接渲染，用来读代码和文档。缺的是：

- 三张截图：自有站的首页、Search Console 的表现卡片和数字块。都是真实画面，只放在原工程里。
- `sound.wav`，10 MB，由总谱页重新生成。

原工程在本机 `~/.zcode/workspace/draft-e13f2550-e696-485a-8ef6-f70d8039fa30/site-diagnostic-film/`，总谱页在旁边的 `sound-score/`。

## 这支片子留下的教训

首版交出去以后，配乐被查出有错：流行鼓组从 5.5 秒的过门起晚了半拍，贝斯从 32 秒起越走越早，到片尾早 1.25 秒。原因是总谱里有六个小节的拍数没凑满，而 `om sound` 不检查这件事；当时的审片只核了响度、频谱和几个同步点。经过写在 [DIRECTION.md](DIRECTION.md) 第 9 节最后一条。`scripts/scorecheck.py` 就是那以后写的，它现在能报出首版的错：

```sh
python3 ../../scripts/scorecheck.py --engine sound-score/index.html
```

放进来的是改正后的总谱，这一行报 `om 0.1.1 reads 693 notes as this checker does and puts every bar within 17 ms of its bar line`。

## 想重做一遍

```sh
cd <新工程>
MOS_NO_UPDATE_CHECK=1 mos init film
mkdir -p film/assets && cp <原工程>/site-diagnostic-film/assets/*.png film/assets/
cp <本目录>/video.tsx film/video.tsx
<om> new sound-score && cp <本目录>/sound-score/index.html sound-score/index.html
python3 <skill>/scripts/scorecheck.py sound-score/index.html
(cd sound-score && <om> sound --fresh)
cp sound-score/assets/sound.wav film/assets/sound.wav
(cd film && MOS_NO_UPDATE_CHECK=1 mos render video.tsx -cfr -bitrate 12M -audio-bitrate 192k -o out/every-check-passed.mp4)
```
