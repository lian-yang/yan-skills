Generate <N> image(s) with your built-in image generation tool and save them to:
<输出目录的绝对路径>/

Shared style: <画风、光线、镜头；调色板用 hex 写死：#______ 主色、#______ 点睛色、#______ 底色>.
No text, no letters, no logos, no watermarks anywhere.

1. `<文件名>.png` — <宽×高，比例>，<透明底写 “transparent background PNG (true alpha, not a white/dark square)”，满幅底色写 “full-bleed solid #______ background”>.
   <这一张画什么：主体、动作、和什么形成什么关系；构图：主体占多大、视觉重心在哪、小尺寸下必须认得出的部分>.
2. <同上；只写和上一张的差别>

Rules: if you genuinely cannot generate images, say so plainly — no placeholders, ASCII art, solid rectangles, or web downloads.
If the exact size is unsupported, generate the nearest aspect and resize locally (sips / magick); keep alpha for transparent items.
Report per file: absolute path, actual pixels, bytes, alpha yes/no, method used.

---

用法（写提示词时把这一段删掉）：

- 第一行是输出目录的绝对路径，先 `mkdir -p`。每张编号：文件名、像素、画什么。这六样缺一样就出一类问题，见 `<imagegen>/SKILL.md` 的「提示词怎么写」。
- 槽位的顺序照 simple0926 的合约：用途 → 第一判断与情绪 → 主体与关系 → 视觉语言 → 配色角色 → 构图 → 文字 → 约束。每一格都解析成具体的选择，不留“平涂或 3D 任选”这种没定的菜单。
- 不要给所有任务加同一串前缀（“极简”“vector-style”“no text”“纯白底”）。按这一轮的画法决定要约束什么。
- 用户给的是一张具体的画面时，先写“不可变的关系”：谁、在哪、在做什么、看向哪里；精修时可以减细节，不能把这些关系删掉。
- IP 吉祥物不用这份骨架，用 `<ip-as-logo>/SKILL.md` 里的提示词全文，只把输出目录、文件名、尺寸、回报要求这四样按上面的写法补进去。
- `codex exec` 里的 agent 会自己再抽或者改图。不想要这样，在 `If you genuinely cannot generate images` 那一行前面加一句 `Generate each image exactly once. Do not regenerate, edit, crop, recolour or otherwise post-process it; resizing to the requested pixel size is the only local change allowed.` 2026-12-21 拿单数的写法（`the image`）在一张吉祥物上试过一次，管用；出图以后数一下 `~/.codex/generated_images/<会话 id>/` 里的张数。
