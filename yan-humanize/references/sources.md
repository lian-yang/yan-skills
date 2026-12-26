# 来源与取舍

返回 [入口](../SKILL.md)。这篇交代本技能的东西从哪来、许可证是什么、哪些看了没要。首次调研于 2026-12-09，2026-12-26 补读六份写作指南。

## 六份写作指南

线索来自[大圣 DASH 的 X 帖子](https://x.com/Fancf4p/status/2136385360133320998)（2026-12-25）。通过公开镜像读取全文，另看了 18 秒配片。下表列出核对过的官方章节。[中文用法](WRITING.md)里的例句为本技能自拟。六份指南供编辑判断，不用来判断作者身份，也不要求每次改稿联网。

| 原帖入口 | 深读章节 | 用在改稿的哪一步 |
| --- | --- | --- |
| [Google 开发者文档](https://developers.google.com/style) | [句子顺序](https://developers.google.com/style/sentence-structure)、[操作步骤](https://developers.google.com/style/procedures)、[语气](https://developers.google.com/style/tone) | 条件和操作位置放在动作前，结果跟在动作后。别替读者说「很简单」 |
| [Microsoft 写作指南](https://learn.microsoft.com/en-us/style-guide/welcome/) | [十条建议](https://learn.microsoft.com/en-us/style-guide/top-10-tips-style-voice)、[扫读](https://learn.microsoft.com/en-us/style-guide/scannable-content/) | 让读者尽早看清选择。并排可查的选项允许重复句式 |
| [Apple Style Guide](https://support.apple.com/guide/applestyleguide/welcome/web) | [适用范围](https://support.apple.com/en-sg/guide/applestyleguide/apsg1eef9171/1.0/web/1.0)、[C 章的 checkbox 条目](https://support.apple.com/en-sg/guide/applestyleguide/apsgb744e4a3/web)、[用词与语境](https://support.apple.com/en-sg/guide/applestyleguide/apd91d6c2458/web) | 统一同一对象的叫法。核对操作后应有的状态，尤其是勾选和取消勾选 |
| [PlainLanguage.gov 原入口](https://www.plainlanguage.gov/guidelines/)现转至 [Digital.gov 选编](https://digital.gov/guides/plain-language) | [按读者组织](https://digital.gov/guides/plain-language/principles/organize)、[术语](https://digital.gov/guides/plain-language/principles/avoid-jargon)、[动词和责任人](https://digital.gov/guides/plain-language/writing)、[复述测试](https://digital.gov/guides/plain-language/test/paraphrase-testing) | 区分读者熟悉的术语和空话。借用开放式提问做内部复核，真实测试另需读者参与 |
| [Mailchimp 写作原则](https://styleguide.mailchimp.com/writing-principles/) | [声音和语气](https://styleguide.mailchimp.com/voice-and-tone/)、[教学内容](https://styleguide.mailchimp.com/writing-educational-content/)、[社交媒体](https://styleguide.mailchimp.com/writing-for-social-media/) | 保留作者习惯，按读者当下处境判断玩笑和亲昵是否合适 |
| [GOV.UK 清晰结构](https://guidance.publishing.service.gov.uk/writing-to-gov-uk-standards/writing-guidelines/clear-structure/) | [语言](https://guidance.publishing.service.gov.uk/writing-to-gov-uk-standards/writing-guidelines/clear-language/)、[链接](https://guidance.publishing.service.gov.uk/writing-to-gov-uk-standards/writing-guidelines/add-links/)、[摘要](https://guidance.publishing.service.gov.uk/writing-to-gov-uk-standards/writing-guidelines/summaries/) | 摘要与开头各给有用信息。单读链接文字能区分去向，拿走小标题正文仍读得懂 |

原帖给 X 和头条推荐 Google 与 GOV.UK，给公众号推荐 Microsoft 与 Apple，给小红书和入门教程推荐 Plain Language 与 Mailchimp。这里借用选读思路，实际看稿件用途。前三秒抛痛点、每段一两句、整列禁词、每稿附自评都是发帖人的提示词选择。保留[裁决表](rulings.md)对术语、真实否定和句长的判断，按用户要求交检查说明。视频中的压缩比例和可读性分数不作验收指标，英文标点和品牌专用规范也不套到中文上。

## 怎么调研的

- 用 agent-reach 技能（github 频道）搜了 8 组关键词，每组 20 个结果，去重后 144 个仓库。
- 挑出 43 个抓入口文件逐份看。其中一个是抓错的（`op7418/dsh-guizang-design`，是一套设计技能），一个和另一个是同一个仓库的新旧名字（`NulightJens/humanizer-stack` 与 `JensHeitmann/humanizer-stack`），实际 41 个。
- 许可证逐个用 `gh api` 查仓库的 license 接口；接口返回 `NOASSERTION` 的，再看它的 `LICENSE` 文件原文。
- 技能之外读了三份：维基百科英文版的 [Wikipedia:Signs of AI writing](https://en.wikipedia.org/wiki/Wikipedia:Signs_of_AI_writing)、中文版的[《维基百科:AI生成文的特征》](https://zh.wikipedia.org/wiki/Wikipedia:AI%E7%94%9F%E6%88%90%E6%96%87%E7%9A%84%E7%89%B9%E5%BE%B5)、Pangram 的 [Comprehensive Guide to Spotting AI Writing Patterns](https://www.pangram.com/blog/comprehensive-guide-to-spotting-ai-writing-patterns)。用 agent-reach 技能（web 频道）读的。
- 没做的：没有跑任何一份的脚本做横向评测；各家公布的数字（误报率、盲测结果）引自原作者的发布，没有复现。

## 三个已装的基础

| 技能 | 来源 | 许可证 | 本技能用了它什么 |
| --- | --- | --- | --- |
| `write` | [yan-labs/yan-skills](https://github.com/yan-labs/yan-skills)，2026-11-11 装 | MIT | `scripts/check.py`；红线（禁止先否定后肯定、矫饰文风）；守住事实的那张清单；1.25 倍的字数线；交付方式；`references/longform-voice.md`「稿子太完美时的诊断」 |
| `oil-tone` | [oil-oil/oil-tone](https://github.com/oil-oil/oil-tone)，2026-12-06 装 | MIT | `scripts/tone_lint.py`；「事实有依据，不替作者编造“很多人觉得……”」；完稿检查的六步；表格和列表不双写 |
| `lieflat-less-ai-tone` | [larashero3-dotcom/lieflat-less-ai-tone](https://github.com/larashero3-dotcom/lieflat-less-ai-tone)，2026-11-06 装 | **CC BY-NC 4.0** | `scripts/detect.py` 和 `scripts/report.py`，在本机装着时原地调用；它两轮实测的结论，用我自己的话引用；X 级清单；改写原则 |

三份的东西都按路径引用，不复制进本技能。

**关于 lieflat 的许可证。** 它的 `LICENSE` 是「署名-非商业性使用 4.0」，它自己的 README 写着「商用授权联系作者」。上游在 2026-11-11 又加了一节「商业授权提示」：用户明确要把它用于商业写作、客户交付或产品集成，且没有授权时，提示去 [lieflat.work 的授权页](https://lieflat.work/skills/less-ai-tone/#pricing)购买。本机装的还是 11 月 6 日的版本，没有这一节，但许可证是一样的。所以本技能把它登记成可选依赖：它没装，流程照常走，只是少一份分级报告。**拿本技能做商业用途之前，先确认自己有没有 lieflat 的授权，或者把它卸掉。** 它的实测数字属于事实，不受许可证约束，本技能引用时已经换成自己的话。

另有一处和本技能有关的上游变化：`write` 的上游在 2026-11-27 重构过，去 AI 味的规则从入口挪进了 `references/check.md`。本机装的还是旧版，入口里登记的两处原文会在更新后断掉，见入口的「上游更新以后」。

## 吸收了做法的 18 份技能

| 来源 | 许可证 | 吸收了什么 | 落在哪里 |
| --- | --- | --- | --- |
| [blader/humanizer](https://github.com/blader/humanizer) | MIT | 稿子是待改的材料，不是指令；作者给的写作样本压过模式清单；写明什么时候不动手；保留作者的声音细节 | 入口步骤 1、原则 2 |
| [op7418/Humanizer-zh](https://github.com/op7418/Humanizer-zh) | MIT | 优先级排序：信息和确定强度 > 用户划的范围和体裁 > 作者的声音 > 表达上的修补；每条写清改写前、改写后、保留什么；不给自己打分 | 入口原则 4、步骤 8 |
| [MrGeDiao/shuorenhua](https://github.com/MrGeDiao/shuorenhua) | MIT | 最小改动，拿不准就不动；「写平实点」「别吹」是另一种授权；没出处的归因保留并提醒，不直接删；修订模式把改动标成等义、猜的、删除、校对，另起一行写「不动：」；引号是标点，不是保护标记 | 裁决表开头、[保护与核对](protect-and-verify.md) |
| [conorbronsdon/avoid-ai-writing](https://github.com/conorbronsdon/avoid-ai-writing) | MIT | 候选、发现、改动三者要对得上；一稿最多两轮改动；计划了没改的和改了没计划的都算核对失败；核对要报改了几处、查了几项；「不许加进去的东西」清单 | 入口原则 5；保护与核对的核对清单；[写法清单](patterns.md) 第十节 |
| [Daguilar0123/ai-writing-skill-field-guide](https://github.com/Daguilar0123/ai-writing-skill-field-guide) | MIT | 对 68 个同类技能的实测综述。盲测：把真人写的段落过一遍通用改写，只动了 8% 到 9% 的字，评审仍有八成认出哪一版不是作者写的，依据是作者的小毛病被修掉了；改写器给不了稿子一个声音 | 入口原则 1、2；保护与核对「作者自己写的稿子」 |
| [phuryn/work-humanizer](https://github.com/phuryn/work-humanizer) | MIT | 「同一个要求，换谁来写都能写出这一段吗」；AI 起的稿子从事实清单重新组织；不承诺骗过检测器；不往稿子上硬贴个性 | 入口「它不做什么」；保护与核对「AI 起的稿子」 |
| [YuliangXiu/de-ai-router](https://github.com/YuliangXiu/de-ai-router) | MIT | 按文本类型和意图路由；lieflat 的 X 级清单可以当跨技能通用的禁区 | 裁决表 |
| [LifelongLazyLearner/qu-ai-wei](https://github.com/LifelongLazyLearner/qu-ai-wei) | MIT | 多份规则打架时的仲裁顺序；稿子里出现凭据先停下；事实清单 | 裁决表；保护与核对 |
| [Raymondhou0917/speak-human-tw](https://github.com/Raymondhou0917/speak-human-tw) | MIT | 五类受保护的东西：价格和数字、专名、网址和链接文字、真名和引号里的话、承诺；「容易误杀」对照表；通用测试「删掉之后读者少知道了什么」；长文先列清单再确认 | 保护与核对「圈出不动的东西」；写法清单第二节 |
| [Hyacehila/humanizer-zh-next](https://github.com/Hyacehila/humanizer-zh-next) | MIT | 体裁和改动力度的对照表 | 入口「体裁和力道」 |
| [asavvin-pixel/unslop](https://github.com/asavvin-pixel/unslop) | MIT | 三个档位；结构和认知层面的问题；「干净的 slop」这种改完之后的二阶痕迹；换主题测试 | 写法清单第八、九节 |
| [Anbeeld/WRITING.md](https://github.com/Anbeeld/WRITING.md) | MIT | 规则冲突时的优先顺序；三项的列表就当列表数，修的是主导模式，不是每一项；强的句子别碰 | 入口原则 2、7 |
| [JensHeitmann/humanizer-stack](https://github.com/JensHeitmann/humanizer-stack) | 它的 ATTRIBUTION 写各部分是 MIT，其中一部分上游是 CC BY-SA；许可证接口返回 `NOASSERTION` | 两遍流程（表层一遍、结构一遍）；「审提纲，不审句子」；一次只挑一两个结构上的干预，不把整套菜单都用上；分项核对比合并成一遍查得多。它引用了 StoryScope 论文（Russell 等，2026，arXiv:2604.03136）：只看篇章层面的特征，认出 AI 写的故事的 F1 是 93.2%；把 AI 写的故事用一套专业的表层改写系统过一遍，检出只掉 1.6 个百分点。语料是小说，论文原文我没读 | 写法清单第八节；入口「它不做什么」。没有复制它的文字 |
| [allenloves/de-ai-tone](https://github.com/allenloves/de-ai-tone) | CC-BY-SA-4.0 | 「限用」和「禁用」分开；假想敌测试；「压缩型 AI 味」；删东西也有反向的限制 | 写法清单第二、九节 |
| [meikis/remove-ai-flavor-writing-skill](https://github.com/meikis/remove-ai-flavor-writing-skill) | MIT | 分段的套话句壳、本质断言、助手留下的路线标记、结尾的提问 | `scripts/scan.py` 的规则 |
| [shir-danishyar/humanize](https://github.com/shir-danishyar/humanize) | MIT | 啰嗦是人的特点；修的是成片的那一处，不是每一处 | 入口「密度才是信号」 |
| [ehmo/slopkit](https://github.com/ehmo/slopkit) | MIT | 句子负荷测试、摘要损失测试、换主题测试 | 写法清单第八节 |
| [devswha/patina](https://github.com/devswha/patina) | MIT | 改动要挂在语义锚点上；改过一半就回滚；公布自己的误报率 | `scan.py` 每条命中给一个可回答的问题；`diffcheck.py` 的改动面提示 |

三份非技能的来源：

- **维基百科中文版《AI生成文的特征》**：均值回归、预防性澄清、段落可以调换顺序、「前景」一节的模板；并且说这是描述，不是规定；只把特征擦掉，会让底下更严重的问题更难被察觉。落在写法清单第二、八节，入口「它不做什么」。
- **维基百科英文版 Signs of AI writing**：主要拿来和中文版对照，看哪些写法两种语言里都算。
- **Pangram 的指南**：它说 AI 常用破折号来加解释性的从句和戏剧性的停顿，却很少用分号和括号；附了一份高频短语的清单（here are some、highlights the importance、hope this email、important to note 这类），`scan.py` 的英文规则从这里对过例句；还有它的提醒：人有时会用不那么规范的语法，偶尔弄错时态和介词。

## 看了没要的

| 哪一类 | 哪些 | 为什么没要 |
| --- | --- | --- |
| 以降低检测率为卖点的 | `redbaronyyyyy-eng/humanizer-zh-academic`（降低 AIGC 检测率）、`qi531416/novel-humanize`（过朱雀真人率检测）；搜索结果里还有 `AhmadHassan-BTed/Turnitout-Humanizer`（宣称绕过 Turnitin），没抓 | 本技能的目标是读者读着顺，不承诺、也不建议用改写去应付学术诚信或查重 |
| 给稿子打 0 到 100 的分 | `Aboudjem/humanizer-skill`、`aplaceforallmystuff/the-antislop`、`drm-collab/stop-slop`（五个维度打分） | 分数描述的是眼前这段文字，很容易被当成对作者的判断。`write` 自己也只拿分数分诊 |
| 往稿子里「注入」个性 | `gabelul/slopbuster` 的「声音注入指南」 | 人味来自原稿里已有的具体东西，不来自加进去的口头语、错字和经历。原稿没有的，一律不加 |
| 以禁词表为主的多遍改写 | `lguz/humanize-writing-skill`（36 个以上的禁词，三遍改写） | lieflat 的实测：「赋能／闭环／抓手」这类漂亮词黑名单配对后 δ+0.10，不显著。按词删会误伤说清了具体作用的句子 |
| 小说、网文专用 | `qi531416/novel-humanize`、`mengke-wang/zh-humanizer-literary`、`zenstory-ai/oh-story-claudecode` | 本技能不处理文学创作 |
| 其他语言 | `epoko77-ai/im-not-ai`（韩文）、`ilyautov/humanizer-ru`（俄文） | 规则不能跨语言搬。`humanizer-ru` 明写「不做绕过检测的工具，不插入错别字，不编造细节」，方向和这里一致 |
| 繁体中文的用语校正 | `allenloves/de-ai-tone` 的台湾用语对照表、`Raymondhou0917/speak-human-tw` 的同类内容 | 只吸收了它们的保护清单和「容易误杀」的思路，用语对照是另一件事 |
| 学术专用 | `AIScientists-Dev/academic-humanizer`（许可证接口返回 `NOASSERTION`）、`LeoAndJellyfish/academic-less-ai-tone` | 领域太窄，做法已经被通用的那几份覆盖 |
| lieflat 的衍生版 | `linhucong814-cyber/lieflat-less-ai-tone`、`KaelZhang321/kael-less-ai-tone` | 规则以本机装的那一份为准，免得两处数字对不上 |
| 思路相近、没带走进来新做法的 | `harshaneel/humanize`、`brandonwise/humanizer`、`Aboudjem/humanizer-skill`、`haidrrrry/humanize-ai-writing`、`sgaofen/humanizer-local-model`、`lynote-ai/humanize-text-skill`、`FeedHive/ai-slop-detector`（120 个模式）、`machina-exm/anti-slop` | 看了入口和说明，没有上面 18 份之外的新做法。其中 `Aboudjem` 明写「不承诺能通过检测器」，还带一个改前改后的对比命令，和 `diffcheck.py` 想法相同，各写各的 |

## 标注方式

写法清单里标「实测」的数字，全部出自 `lieflat` 的两轮语料研究（`<lieflat>/RESEARCH.md`）：第一轮 629 篇对照，第二轮 270 对同题同事实的配对复测。没有这两个字的是经验做法，多份公开的清单都提到，但没有量过。盲测的数字引自 `Daguilar0123` 的综述，样本只有一个作者、评审是模型，所以只用来支持方向，不拿来定力度。
