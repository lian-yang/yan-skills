# ~/skills

本机全部 `yan-` 前缀的 Agent 技能，一个子目录一个技能。它和 `yan-labs/yan-skills` 是两个东西：那个仓库放对外发布的 SEO 与建站技能，这里放 `yan-` 前缀的扩展和个人技能。

| 技能 | 是什么 |
| --- | --- |
| `yan-ui` | [oil-ui](https://github.com/oil-oil/oil-ui) 的个人扩展。生图走 Codex imagegen；补上 Oil UI Pro 才有的那批能力，做法是自己写的，不含 Pro 的付费内容 |
| `yan-skills` | 管理这里的技能：新建扩展，上游更新后核对，链接到各宿主，刷新全局指令里的清单 |

## 约定

- 名字以 `yan-` 开头，不带上游的品牌前缀，不用 `ext` 后缀。`oil-ui` 的扩展叫 `yan-ui`，`rankup` 的扩展叫 `yan-rankup`。
- 扩展不改上游技能的目录。上游怎么更新都不影响这里；上游改了扩展依赖的文件或原文时，`check` 会报出来。
- 各宿主通过符号链接看到这些技能：`~/.agents/skills/<名字>`（ZCode 和 Codex 直接读）和 `~/.claude/skills/<名字>`（Claude Code 读）。
- “用到上游技能时一并读取它的扩展”写在 `~/.zcode/AGENTS.md` 和 `~/.codex/AGENTS.md` 里带标记的那一段，由 `sync` 维护，不用 hook。

## 常用命令

```bash
python3 ~/skills/yan-skills/scripts/yan.py list                              # 有哪些技能
python3 ~/skills/yan-skills/scripts/yan.py check                             # 上游更新以后跑
python3 ~/skills/yan-skills/scripts/yan.py sync                              # 新增技能以后跑
python3 ~/skills/yan-skills/scripts/yan.py new <上游名> --name yan-<名字>     # 新建一个扩展
```

写扩展的规则见 [yan-skills/SKILL.md](yan-skills/SKILL.md)。
