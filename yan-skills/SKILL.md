---
name: yan-skills
description: "管理本机 yan- 前缀的技能：新建对上游技能的扩展、在上游更新后核对扩展有没有失效、把技能链接到各宿主并刷新全局指令里的扩展清单。用户想扩展某个上游 Skill 又不想改动它或影响它的上游更新、要新建 yan- 技能、要检查 yan- 技能还跟不跟得上上游、或要把 yan- 技能同步到 ZCode / Codex / Claude Code 时使用。不用于执行某个 yan- 技能自己的业务任务。"
metadata:
  version: "0.1.0"
---

# yan-skills

`~/skills` 放本机全部 `yan-` 前缀的技能，分两种：

- **扩展技能**：对一个由安装器维护、会自动更新的上游技能写个人增量。上游目录一个字不改，更新上游不会冲掉它。
- **独立技能**：不从属于任何上游的个人技能。

脚本在本目录的 `scripts/yan.py`，只依赖 Python 3.9 及以上的标准库：`python3 <skill>/scripts/yan.py <命令>`。

## 约定

| 项 | 规定 |
| --- | --- |
| 名字 | `yan-` 开头，小写字母、数字和单个连字符，和目录名一致；不用 `ext` 后缀。扩展名把上游的品牌前缀换成 `yan-`：`oil-ui` 的扩展叫 `yan-ui`，没有品牌前缀的 `rankup` 叫 `yan-rankup` |
| 位置 | `~/skills/<名字>/`，`SKILL.md` 在根；扩展技能旁边再放一份 `upstream.json` |
| 上游位置 | 默认 `~/.agents/skills/<上游名>`，不在这里就在 `upstream.json` 的 `upstream_dir` 写明，`~` 开头 |
| 不碰的东西 | 上游技能目录、`~/.agents/.skill-lock.json`、任何安装器的文件 |

扩展技能的 `SKILL.md` 头部多两项：

```yaml
metadata:
  extends: <上游技能名>
  upstream-tested: "<写扩展时核对过的上游版本>"
```

`upstream.json` 登记扩展依赖上游的哪些东西，脚本据此核对：

```json
{
  "extends": "oil-ui",
  "upstream_dir": "~/.agents/skills/oil-ui",
  "tested_version": "0.34.11",
  "files": ["references/light-path.md", "scripts/shoot.mjs"],
  "anchors": [
    {"file": "SKILL.md", "text": "## 选择范围", "note": "路由表的条目挂在这一节"}
  ],
  "exports": [{"file": "scripts/chrome.mjs", "name": "createChrome"}],
  "copies": [],
  "uses": [{"name": "imagegen", "files": ["SKILL.md"]}]
}
```

| 字段 | 什么时候登记 | 上游变了以后 `check` 报什么 |
| --- | --- | --- |
| `files` | 条目让 Agent 去读、去运行的上游文件 | 文件不在了：失败 |
| `anchors` | 条目引用、替换或跳过的那段上游原文，取一句独一无二的短句 | 原文找不到了：失败 |
| `exports` | 自己的脚本 `import` 了上游模块里的哪个导出 | 不再导出：失败 |
| `copies` | 由 `copy` 命令自动登记 | 上游原件在复制之后改过：提醒 |
| `tested_version` | 写扩展和每次复核时的上游版本 | 和上游现在的版本不一样：提醒 |
| `uses` | 条目让 Agent 去读的其他技能（默认也在 `~/.agents/skills`，可写 `dir`），同样可登记它的 `files` 和 `anchors` | 技能没装、文件或原文不在了：失败 |

## 新建一个扩展

1. `yan.py new <上游名> --name yan-<去掉品牌前缀的名字>` 按模板建好技能目录和 `upstream.json`。上游名不带品牌前缀时可以省略 `--name`。
2. 读完上游的 `SKILL.md`，再读它为这类任务点名的那几份参考文件。要替换上游某一步的，先弄清这一步在上游正文里一共出现在哪几处。
3. 判断该不该做成扩展：上游有官方配置口（项目里的 `DESIGN.md`、用户约束、配置文件）就直接用；是不依赖上游流程的独立能力，就做独立技能；只是某个项目的约定，写进那个项目。
4. 写 `SKILL.md`，只写增量，每条标明是追加、替换还是跳过。
5. 把条目依赖的上游文件和锚点登记进 `upstream.json`。确实要改上游脚本的，用 `yan.py copy <扩展名> <上游相对路径>` 复制一份并自动登记；能从扩展里调用上游脚本就不复制。
6. `yan.py check <扩展名>` 清掉失败项，再 `yan.py sync`。

## 写扩展的规则

- **不复制上游内容。** 开头写清加载顺序：先完整读上游 `SKILL.md` 并遵守，再按条目调整；没提到的按上游，冲突时以扩展为准。上游正文里的 `<skill>` 这类相对路径仍指上游目录，写明这一点。
- **只写增量，三种条目。** 追加：上游流程里多出的一步。替换：上游某个做法换成另一种，写出“上游做法”和“改为”。跳过：上游某一步在本机不做。
- **用上游自己的说法定位。** 步骤名、章节名、脚本名或一句原文，不用行号，一更新就错。
- **一个挂钩点写全。** 上游常把同一件事写在入口、参考文件和工具说明三处。替换时把每处都列出来，或者写一句“凡上游要求……的地方，一律换成……”。
- **脚本只包装，不修改。** 从扩展里调用上游脚本；要用上游模块就 `import`，并登记到 `exports`。
- **引用上游文件用占位写法。** 扩展是通过符号链接被各宿主读取的，指向上游的相对链接会断。在入口里约定 `<上游>` 指上游目录，正文写 `<上游>/references/xxx.md`；指向扩展自己文件的链接照常用相对路径。
- **写进文档的命令先跑一遍。** 自带脚本的用法、上游脚本的参数，都实际执行过再写，不凭印象写。
- **description 写给路由看，触发条件放最前面。** 宿主把技能清单呈现给模型时，描述只保留开头大约 250 个字符。先写“谁的扩展、什么时候加载”，再写多了什么。扩展平时由全局指令里的清单带着加载，用户也可能直接点名。

## 命令

```bash
python3 <skill>/scripts/yan.py list                        # 有哪些 yan- 技能、扩展了谁、版本对不对得上
python3 <skill>/scripts/yan.py new <上游名> [--name yan-xxx]
python3 <skill>/scripts/yan.py check [技能名...] [--json]    # 不写技能名就查全部
python3 <skill>/scripts/yan.py sync [技能名...] [--dry-run] [--force]
python3 <skill>/scripts/yan.py copy <扩展名> <上游相对路径> [--to <扩展内相对路径>]
```

`--root`（或环境变量 `YAN_SKILLS_ROOT`）改技能目录，`--home` 改家目录，默认都是当前用户的。

## check 的结果怎么处理

- **失败**：扩展依赖的上游文件、锚点或导出没了。按提示找到对应条目，对照新版上游重写，修完再查。
- **提醒**：上游版本和核对时不一样，逐条过一遍“替换”“跳过”还成立吗，确认后把 `tested_version` 改成新版本；链接或清单缺了就 `sync`。
- 上游更新之后、每次改完扩展之后都跑一次。失败项没清掉之前，不说这个扩展还能用。

## sync 做了什么

- 在 `~/.agents/skills/` 和 `~/.claude/skills/` 各建一个指向 `~/skills/<名字>` 的相对符号链接。ZCode 和 Codex 直接读 `~/.agents/skills`，Claude Code 读 `~/.claude/skills`。同名位置已经有实体目录，或链接指向别处时不覆盖，确认可以再加 `--force`。
- 在 `~/.zcode/AGENTS.md` 和 `~/.codex/AGENTS.md` 里，维护 `<!-- yan-skills-recall:start -->` 到 `<!-- yan-skills-recall:end -->` 之间的一段，告诉 Agent 用到某个上游技能时一并读取它的扩展。只替换标记之间的内容，没有标记就追加到文件末尾；不存在的指令文件不新建。
- 不用 hook，扩展能不能被带上靠这一段指令，所以新增扩展以后必须 `sync`。

## 什么时候不做成扩展

上游有官方配置口、功能不依赖上游流程、只是单个项目的约定，这三种情况见“新建一个扩展”第 3 步。功能对别人也有用时，回馈上游是维护成本最低的做法。
