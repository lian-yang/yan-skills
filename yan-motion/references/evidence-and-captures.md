# 出处表与截图

主入口：[SKILL.md](../SKILL.md)。片子上屏的每一句话、每一个数字都要能指回一张截图、一页记录或一次实测。做法取自 huashu-motion 的 `director.md`、`craft.md`、`verification.md`，格式照 56 秒成片的 `DIRECTION.md`。

## 出处表

写在 `DIRECTION.md` 的一张表里，上屏一行对应表里一行：

| 上屏内容 | 事实 | 来源 | 日期 | 状态 |
| --- | --- | --- | --- | --- |
| Three months. Zero impressions. | Search Console 三个月视图 0 点击、0 曝光 | 案例笔记 | 11-17 | 历史记录 |
| 968 impressions · 31 clicks | Search Console 网域资源的表现报告 | 线上截图 `assets/gsc-perf-card.png` | 12-10 | 已复验 |
| in 22 days | 11-15 到 12-06 含首尾 22 天 | — | — | 计算 |
| To Google: a thousand URLs, one page. | 对软 404 后果的通俗概括，不是读数 | — | — | 解释 |

状态只有这几种，写的时候选一个：

- **已复验**：做片子那天我在线上重新查过，有截图或命令输出。
- **历史记录**：来自用户的笔记或仓库，我回不到当天重查。
- **解释**：通俗概括，不是读数。
- **结论**：从前面几行推出来的判断。
- **计算**：由两个数算出来的，写明怎么算。
- **方法**：通用做法，不针对某一个站。

六条规矩：

1. **缺的就标缺口。** 没有真实材料的地方留空、告诉用户，不用假界面补出没发生过的操作。
2. **截图和重画的要分开说。** 片子里哪些是真截图、哪些是照着记录重画的界面，在 `DIRECTION.md` 里列清楚；重画的那场在画面上加一行小字注明。
3. **自有项目不是客户案例。** 自己的站、自己的产品可以当样本，片中和文档里都要标明是自有项目。
4. **两个来源对不上时，写明用了哪个、为什么。** 成片里仓库记的是 938、截图当天是 968，片中用 968，和画面里的截图一致，原因没查证就写没查证。
5. **要用户定稿的文案单独列。** 联系方式、报价句、范围描述是拟稿，放进 `DIRECTION.md` 的“留给你确认的”，不当成用户说过的话。
6. **只核到哪儿就写到哪儿。** 只看了查询报表的前 25 行，片中就写 top 25，不写“全部”。

没有出处表，审片的人会把官网原句误判成自拟文案。

## 截图

需要真实页面时先用 ego-browser（没装就换别的截图办法）。`ego-browser skill` 打印它的用法，脚本交给 `ego-browser nodejs`。路径都写绝对路径：

```sh
ego-browser nodejs <<'EOF'
const task = await taskSpace("capture the report page");
const page = task.page("p1");
await page.goto("https://example.com");
const path = await page.screenshot({ path: "/absolute/path/report.png" });
console.log({ taskSpaceId: task.spaceId, screenshot: path });
EOF
```

只截页面上的一个元素，先量它的位置再截：

```js
const box = await page.evaluate(() => {
  const r = document.querySelector("h1").getBoundingClientRect();
  return { x: r.x, y: r.y, width: r.width, height: r.height };
});
const path = await page.screenshot({ path: "/absolute/path/title.png", clip: box });
```

截完在单独的最后一个脚本里收尾，数字是上面打印的 `taskSpaceId`：

```sh
ego-browser nodejs <<'EOF'
const task = await taskSpace(7);
console.log(await task.finish({ keep: [] }));
EOF
```

### 登录态的页面

它开的是用户自己的浏览器，所以能截到登录以后才看得到的页面。四条底线：

- **只读。** 只导航、只看、只截，不点任何会改东西的按钮。
- **不替用户登录。** 要登录、要验证码、要人工确认时，用 `task.handOff()` 把浏览器交还给用户，说清楚要做什么，等用户确认后再接着来。
- **账号信息不进输出，也不进成片。** 账号名、邮箱、头像都不行。打印页面结构之前先把账号那一行滤掉；截图时用 `clip` 只截需要的元素，顶栏和头像不进画面。
- **带头像的整屏原图不放进交付物。** 要展示的卡片单独截，`DIRECTION.md` 和 `evidence/` 里只放裁好的。

### 截完以后

- 用 `review.py colorbbox` 量出色块在截图里的位置，写进 `video.tsx`，推镜和描边都对得上。
- 截图放进取景框的那一帧出一张全尺寸图，100% 下看文字清不清楚。截图小、放得大会糊，要就截大一点，或者只截要放大的那一块。
