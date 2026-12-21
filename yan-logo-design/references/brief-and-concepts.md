# 简报与概念

返回 [入口](../SKILL.md)。这一份讲选定方向以前的事：问什么、怎么写简报、怎么查品类、出几个概念、怎么排成一页、停下来时说什么。选定以后的事见 [矢量构建](build-vector.md) 和 [App 图标与吉祥物](app-icon.md)。写法取自 `logo-design` 的发现与概念两步，四行判断和第一判断测试取自 `app-logo-design`，出处见 [来源](sources.md)。

## 1. 先把手头的材料读完

用户给了一个仓库或网址，先自己读：README、`package.json`、官网首页、已有的图标文件，把名字的确切拼法、做什么、给谁、已有的颜色找出来。能从材料里读到的，不再问用户。

## 2. 问，或者不问

用户赶时间，或者只给了一句话：一次最多问五个问题，或者干脆不问，把假设写进简报直接往下走，用户看了概念自然会纠正。要问的话，问的是这些东西：

| 要知道的 | 为什么 |
| --- | --- |
| 名字的确切拼法、大小写 | 字标和横版都靠它 |
| 做什么，给谁用 | 决定品类和套路 |
| 3–5 个形容词，2–3 个不要的感觉 | 形容词是最有用的输入，后面每一步都拿它对 |
| 同行是谁，喜欢和不喜欢哪些标志 | 货架测试要和谁比 |
| 必须在哪里成立 | 标签页、App 图标、头像、刺绣、招牌、深色模式 |
| 硬约束 | 必须保留的颜色或元素、法务上的顾虑 |
| 谁说了算，要交什么 | 定稿人和交付物 |

问题清单和词图的做法在 `<logo-design>/references/discovery-brief.md`。

## 3. 四行判断

用用户自己的话写，不用“高级、简约、温暖、可信”这类泛词：

- **第一理解**：完全不了解它的人，第一眼该把它当成哪一类东西？
- **第一感受**：靠近它的时候希望感到怎样？一个主感受，至多带一个辅助的。
- **品牌主张**：它帮人实现什么结果？手段和最终收益分开写。
- **误读边界**：最不能被当成什么，最不能让人产生什么感受？

品牌标至少写形容词。App 图标和 IP 吉祥物四行必填，因为一张图上没有名字帮忙，第一眼的理解全靠它。四行里最要紧的是第一行：一个完全不了解它的人，第一眼应该把它理解成怎样的产品、产生什么感觉。写完先给用户看一眼再往下走；对话里已经确认过的，简短回述就行，不要再要一次同意。

写不进四行，或者只能用泛词，说明材料还不够，回到第 2 步。

## 4. 品类长什么样

```bash
python3 <logo-design>/scripts/search_library.py --industry productivity --summary
python3 <logo-design>/scripts/search_library.py --subject lighthouse
python3 <logo-design>/scripts/search_library.py --list-values
```

第一条看一个品类里标志类型的分布和主色；第二条找同一个题材的已有标志；第三行列出所有能用的筛选取值（`--industry` 只认那二十几个值，写 `productivity` 会被归到 `productivity-collaboration`，写一个表里没有的就查不到东西）。库偏科技类，别的行业靠自己对该行业的了解。

把品类里的**套路**一条条列出来，当成禁用项，除非能给出真正新鲜的形式：金融是蓝色、向上的箭头、盾牌、地球；笔记工具是首字母、圆点、渐变的 App 图标。哪里还空着，写进简报。

做 App 图标时还要看真实的图标。知道同行 App 的 ID，可以取它的商店图标当参考：

```bash
curl -s "https://itunes.apple.com/lookup?id=<App 的数字 ID>&country=us" | python3 -c "import json,sys; print(json.load(sys.stdin)['results'][0]['artworkUrl512'])"
```

拿到地址后下载看图。只拿来比“第一眼读成什么”和画法，不描、不拼进自己的稿子。库里的标志和商店图标都是别人的商标，只学不抄。

## 5. 视觉命题

一句话把产品的结果和感受连起来，之后各个方向共用它。用户还没指定画面时，先不锁定母题；选定画法以后，再给各方向找合适的字、物件、动作、角色或场景。

用户给的是一个具体的画面时，先写下**不可变的关系**：谁、在哪、在做什么、看向哪里。精修时可以减细节，不能把这些关系删掉。

每个母题做一次替换检查：换成别的品类是不是照样成立？是，说明它不专属于这个产品。向用户说明这个取舍，不要拿设计故事冒充用户已经理解了。

## 6. 出几个概念

| 路线 | 第一轮出什么 | 停在哪 |
| --- | --- | --- |
| 矢量品牌标 | 先写 8–12 个一句话的概念，挑三个最强、彼此最不同的，各做出符号和横版 | 给用户看概念图 |
| App 图标 | 用户选 1–3 种画法，每种生一张 | 给用户看图和第一判断 |
| IP 吉祥物 | 三个方向，各一行文字 | 用户同意后再生六张 |

一句话写不清的概念，一眼也读不出来。一句能拿来描述同行标志的话，不是概念。三个方向尽量跨两种标志类型（`<logo-design>/references/mark-types.md`）。

动手以前查一遍库里同题材、同手法的标志，确认不是在重做一个已有的，再读三五个用同样手法的文件看它们的几何是怎么搭的：

```bash
python3 <logo-design>/scripts/search_library.py --subject "bird" --format paths
```

### 概念稿的规矩

- 灰度。颜色会先把讨论带偏，选定形以后再配色。
- 符号用 `viewBox="0 0 256 256"`，横版高 256。
- 概念稿允许 transform，也允许 `<text>`，但要知道它们是概念稿的省事之处，定稿时不许有。
- 每一次有意义的修改另存一份（`-v1`、`-v2`），不要覆盖，回头要比较。
- 只做那三个，不 polish 要丢掉的方向。

### 每个概念都要过的检查

```bash
python3 <logo-design>/scripts/svg_audit.py concepts/a.svg concepts/b.svg concepts/c.svg
python3 scripts/measure.py concepts/a.svg concepts/b.svg concepts/c.svg --sizes 16 32 --ref 128
python3 <logo-design>/scripts/render_png.py concepts/a.svg concepts/b.svg concepts/c.svg --out-dir renders --size 512
```

前两条量工艺：差一点的角、太小的细节、小尺寸下丢的块和洞。第三条出图，出完必须自己看。审计满分不等于好：一个读成“加载中”的雷达图形，审计查不出来。

## 7. 排成一页

```bash
python3 <logo-design>/scripts/concept_sheet.py concepts/a.svg concepts/b.svg concepts/c.svg \\
    --lockups concepts/a-h.svg concepts/b-h.svg concepts/c-h.svg \\
    --names "光束" "信号" "灯眼" --notes "一句话 A" "一句话 B" "一句话 C" \\
    --title "Faro — 第一轮概念（灰度）" --recommend 3 --greyscale -o concepts.png
```

- `--lockups` 是**每个概念各一张**，按顺序对应。只给一张，它会接到第一个概念上。
- `--names` 不要带字母，工具自己会加成“A · 名字”。
- `--recommend` 从 1 数起。
- 它会在 PNG 旁边再写一份同名 SVG，不要就删掉。

上游还会顺手做一张 HTML 测试单，能截图就不用开浏览器：

```bash
python3 <logo-design>/scripts/preview_sheet.py kit/faro-symbol-color.svg --brand-color "#0F7C80" \\
    --refs-industry productivity-collaboration --refs-count 6 -o preview.html
python3 <logo-design>/scripts/render_png.py preview.html --width 1400 --height 9000 -o preview.png
```

里面有尺寸梯子、16 / 32 / 48 px 的像素测试、各种底色、单色、反白、镜像、转 180°、浏览器标签页和名片等场景，最后是货架测试：自己的稿子描红框，和参照并排。第二行的高度按页面长度给，给大了会多出空白。

## 8. 停在确认点

每一轮概念做完都要停下来。给用户看概念图，每个方向一句话、一句风险，给自己的推荐，然后等回答。用户选定以前不出彩色稿、不出交付包，因为交付包是大头，方向错了全白做。

消息这样写：

> 第一轮概念：三个方向，灰度，只比形不比颜色。图在 `<路径>`
>
> **A 名字**：一句话。风险：一句。
> **B 名字**：一句话。风险：一句。
> **C 名字**：一句话。风险：一句。
>
> 我推荐 C：一两句理由。
>
> 你定一个方向，或者说哪个哪里不对。定了以后我再配色、做套件。

图能贴就贴，贴不了给路径。这时不要附变体、演示板和图标包。

可以不停的情况只有两种：用户明说了“不用问，直接给”；用户根本没法回复，那也停在这里，把套件里会有什么写清楚。

用户要改，就回到第 6 步改概念，再出一次图。用户否定的是图形，不等于否定四行判断；只有用户改了品牌主张，才回去改判断。

返回 [入口](../SKILL.md)。
