#!/usr/bin/env python3
"""补查：三个已装的去 AI 味脚本都不查的固定写法。

用法：
  python3 scan.py 稿件.md                 # 读文件
  cat 稿件.md | python3 scan.py -         # 读标准输入
  python3 scan.py 稿件.md --max 6         # 每类最多列 6 条
  python3 scan.py 稿件.md --json          # 机器可读（含全部命中，不截断）

只读：只解析文本，不执行任何代码，也不改任何文件。
代码块、行内代码、front matter、链接目标、引用块和小标题里的文字不查；小标题里只有网址参数那一条会查。
输出是待回答的问题，不是定论：每条命中都要回到上下文判断，说得出为什么不是才算过。
这里的规则只收 lieflat 的 detect.py、write 的 check.py 和 oil-tone 的 tone_lint.py 都不报的写法；
哪天上游补上了同类检查，就删掉这里重叠的那条（tests/upstream_coverage.py 用来核对）。
"""
from __future__ import annotations

import argparse
import json
import re
import sys

# 分组和顺序：前三组是去 AI 味的主战场，最后一组是去过之后常冒出来的新写法。
GROUPS = [
    ("residue", "残留", "对话、工具和草稿留在成稿里的东西。独立成文的稿子里，删掉包装，留下里面包着的正文。"),
    ("staging", "铺垫", "先替读者搭台，再说话的句子。删掉之后读者没少知道任何事，就删。"),
    ("inflation", "拔高", "把普通的事说成大事，把没出处的话说成有出处。留下事实，去掉包装。"),
    ("syntax", "句法", "欧化和名词化的结构。读着费劲才改，术语和正式文体里的不算。"),
    ("layout", "版式", "排版上的惯性。看体裁：文档和说明可以用，叙事和评论少用。"),
    ("overdone", "改过头的痕迹", "去过一遍 AI 味之后常冒出来的新写法。改完的稿子重点查这一组。"),
]

RULES = []


def rule(rid, label, group, question, patterns, langs=None, where="body", min_count=1,
         flags=0, para_end=False, counter=None):
    """登记一条规则。

    langs      None 表示中英文都查，["zh"] 只查含汉字的行，["en"] 只查纯拉丁字母的行。
    where      body 查正文、列表和表格以外的行；wide 连表格也查；raw 查原始行（含小标题），用于网址参数。
    min_count  全文命中的行数不到这个数就不报：单个出现是正常写法，成片出现才是信号。
    para_end   模式锚定在段落末尾才命中。
    counter    不用正则、要数行数的规则，传一个函数 (visible_lines) -> [(行号, 摘要)]。
    """
    RULES.append({
        "id": rid, "label": label, "group": group, "question": question,
        "patterns": [re.compile(p, flags) for p in patterns],
        "langs": frozenset(langs) if langs else None, "where": where,
        "min_count": min_count, "para_end": para_end, "counter": counter,
    })


# ---------------- 残留 ----------------

rule("chat-wrapper", "对话残留", "residue",
     "这句话是对话里交接用的，不是给读者看的。删掉包装，留下里面包着的正文；邮件和客服回复里的礼貌用语不算。",
     [r"^(?:以下|下面|这)是(?:我(?:已经?)?)?(?:修改|改写|润色|清理|优化|调整|翻译|校对|整理)(?:后|过|好的?|完的?|之后的?|好的)?(?:的)?(?:版本|稿|文稿|稿件|内容|全文|译文)[，。：:]\s*",
      r"请(?:直接)?(?:复制|粘贴)(?:使用|到|进|过去)",
      r"^(?:根据|按照|遵照)(?:你|您)的(?:要求|需求|意见|指示|需要)[，,]",
      r"(?:如果|若)(?:你|您)?(?:还)?(?:有(?:任何)?(?:问题|疑问|需要)|需要(?:我)?(?:进一步|再|继续)?(?:修改|调整|补充|完善|说明|解释|优化))[，,。]?(?:请|可以|随时|欢迎)?(?:告诉我|说一声|联系我|问我)",
      r"(?:需要|要不要|想不想)我(?:再|也|帮您?|继续)?(?:进一步|再|帮你?)?(?:修改|调整|补充|完善|展开|说明|解释|润色|优化)[^。！？\n]{0,8}(?:吗|么)？?$",
      r"希望(?:这篇|这段|这|以上|内容|信息)[^，。\n]{0,10}(?:帮到|有所帮助|有所启发|对你(?:很)?有用|对您(?:很)?有用)",
      r"^(?:以上|上述)(?:就是|为|是)[^。\n]{0,16}(?:修改|调整|润色|优化|改写|校对)(?:后|过的?)(?:的)?(?:内容|版本|稿件|全文|稿子)[。！]?$"],
     langs=["zh"])

rule("en-residue", "对话残留", "residue",
     "This is a hand-off line from a chat, not part of the piece. Cut the wrapper and keep the content inside it.",
     [r"\b(?:would you like me to|want me to (?:continue|refine|adjust|expand|shorten|rewrite)|shall i (?:continue|refine|adjust|proceed)|let me know if you(?:'d| would) (?:like|prefer|want)|here(?:'s| is) (?:the |a |your )?(?:revised|updated|rewritten|cleaned|polished|final|improved) (?:version|copy|draft|text|pass)|as an ai\b|happy to (?:help|adjust|refine|revise|tweak)|feel free to (?:let me know|ask|adjust)|is there anything else)\b"],
     langs=["en"], flags=re.I)

rule("ai-tracking", "工具留下的网址参数", "residue",
     "网址里带着生成工具的来源参数，说明这段是从对话框里复制出来的。去掉这几个参数，链接本身和作者自己设的推广参数留着。",
     [r"utm_source=(?:chatgpt(?:\.com)?|openai|claude(?:\.ai)?|anthropic|perplexity|gemini(?:\.google)?|copilot|grok|kimi|deepseek|doubao|yuanbao|metaso|tiangong)"
      r"|referrer=grok\.com|utm_medium=(?:chatgpt|openai|claude|perplexity|ai_chat)",
      r"utm_campaign=(?:chatgpt|openai|claude|perplexity|gemini_cpc|aichat)"],
     where="raw", flags=re.I)

rule("placeholder", "没填的空", "residue",
     "这是没填的空，还是模板里故意留的变量？没填的空标给作者，不替他编内容；模板变量原样留着。",
     [r"\[(?:请|待|此处|TODO|TBD|XX|xx|姓名|公司|产品|链接|日期|数字|标题|填|插入)[^\]\n]{0,24}\](?!\()",
      r"【(?:待|请|此处|填)[^】\n]{0,24}】",
      r"(?<![A-Za-z])[XxＸ]{2,}(?:公司|元|万|亿|%|人|天|年|月|日|个|家|倍|字|名|次|条|款|种|台|位|块|行|页)",
      r"\[(?:insert|your|name|company|date|link|placeholder|topic|keyword)[^\]\n]{0,40}\](?!\()"],
     flags=re.I)

# ---------------- 铺垫 ----------------

rule("strawman", "假想敌", "staging",
     "先立了一个没人提出过的看法，再反驳它。读者确实会这么想、作者也真被这么问过的，留；只是垫脚用的，删。",
     [r"(?:很多|不少|大多数|一些|总有)?(?:人|读者|用户|朋友|客户)(?:都|可能|也许|或许|往往|会|常常|大概)?(?:以为|误以为|误认为)",
      r"有人(?:会|可能|也许|或许|要)?(?:说|问|质疑|反驳|反对|觉得|认为|担心)",
      r"(?:也许|或许|可能|估计)(?:你|您)(?:会|要)?(?:问|想|说|觉得|疑惑|纳闷)",
      r"(?:你|您)(?:可能|也许|或许|大概)(?:会|要)?(?:想|问|说|觉得|疑惑|纳闷|认为|以为)",
      r"听起来(?:可能|也许|或许|有点|有些|很)?(?:反直觉|反常识|矛盾|荒谬|武断)",
      r"(?:我)?(?:并)?不是(?:在)?(?:说|否定|反对)[^，。\n]{0,12}[，,：:]",
      r"(?:别|不要)误会(?:我)?[，,：:]"],
     langs=["zh"])

rule("en-strawman", "假想敌", "staging",
     "An objection is raised only to be dismissed. Keep it when a reader really holds it; cut it when it is a foil.",
     [r"\b(?:some (?:might|may|would) (?:say|argue|object|contend)|one might (?:be )?(?:argue|tempted to|say|wonder)|a (?:tempting|obvious|natural) (?:approach|choice|solution|instinct) (?:would be|is)|you might (?:think|say|argue|expect|be tempted)|critics (?:might|may|would) (?:say|argue|contend)|(?:i'm|i am) not saying|don't get me wrong|this is(?:n't| not) to say|it would be easy to just)\b"],
     langs=["en"], flags=re.I)

rule("preemptive-clarify", "预防性澄清", "staging",
     "这句只说了结论不能证明什么，没说材料能证明什么。前文真有人提出过那种理解吗？没有就不必先堵这个口；对得上真实争议的限定要留。",
     [r"(?:但|不过)?(?:这)?并不(?:意味着?|等于|说明|表明|排除|否定|否认)",
      r"(?:这|那)?不(?:等同|等价|等值)于",
      r"不能(?:仅|只|单)(?:凭|因|据此|因此)",
      r"(?:仍|还|尚)(?:须|需|需要|应|应当)(?:谨慎|审慎|进一步|更多)",
      r"不应?(?:当)?(?:将|把)其?理解?为?",
      r"这(?:并)?不(?:排除|否认|抵消|掩盖)"],
     langs=["zh"])

rule("tour-guide", "导览句", "staging",
     "预告下文、替读者指路的句子。删掉之后读者不会少知道任何事；教程里每节留一句指路就够了，口播稿里指路是节奏，不算。",
     [r"接下来(?:我们|我|就|将|会|再|继续|让|来|看|进入|聊聊|谈谈|说说|讲讲|讨论|拆|分析)",
      r"(?:下面|底下)(?:我们|我)?(?:就|来|将|会|再)?(?:一起)?(?:看|说|讲|聊聊|谈谈|说说|讲讲|介绍|讨论|拆解|分析|逐一|具体|详细)",
      r"让我们(?:一起|来|再|继续|先)?(?:看|说|聊|谈|进入|回到|把|从|想象|回顾|了解|认识|走进)",
      r"(?:事不宜迟|废话不多说|不多废话|直接上干货|上干货|划重点|敲黑板|干货满满|直接上|进入正题)[，,。！!]",
      r"(?:拆一拆|捋一捋|盘一盘|聊一聊|唠一唠|扒一扒|盘点一下|拆解一下|捋清楚)[，,。]?$"],
     langs=["zh"], min_count=2)

rule("en-run-up", "导览句", "staging",
     "The sentence announces what comes next instead of saying it. Drop it; one signpost per section is enough.",
     [r"\b(?:let(?:'s| us) (?:break (?:this|it|them) down|take a (?:closer|deep|quick|step-back) look|explore|dive (?:in|into|deeper)|jump in|get started|begin|walk through)|without further ado|here(?:'s| is) what you need to know|now let(?:'s| us) (?:look|turn|see|dive|explore|examine)|the (?:best|worst|surprising|interesting) part\?)"],
     langs=["en"], flags=re.I)

rule("essence-claim", "本质断言", "staging",
     "把一句普通判断包装成了「根本道理」。直接说出那个判断和它的依据；「本质安全」这类术语不算。",
     [r"真正(?:核心|可怕|麻烦|稀缺|值钱|难得|致命|要命)的(?:是|在于|地方在于)",
      r"真正(?:重要|关键)的地方在于",
      r"真正(?:决定|影响|拉开|拉开差距|推动|改变)[^，。\n]{1,14}的(?:是|在于)",
      r"(?:问题|事情|关键|重点|区别|差异|难点|门槛)(?:的)?(?:核心|关键|本质|底层)(?:在于|是)[^，。\n]",
      r"(?:其|这|那|问题|事情|矛盾)的本质(?:是|在于|其实是)",
      r"(?:归根结底|归根到底|追根究底|从根本上(?:说|讲|看|来讲|而言)|本质上(?:来说|来讲|讲)?)[，,：:]"],
     langs=["zh"])

rule("lesson-closer", "段尾点破", "staging",
     "例子已经把话说清了，这一句又替读者总结了一遍。整篇最多留一句真正承重的；其余删掉，让读者自己得出结论。",
     [r"(?:这|那)(?:才)?(?:就)?是(?:真正)?(?:的)?(?:关键|重点|核心|意义|价值|答案|区别|真谛|全部)(?:所在)?[。！!]?$",
      r"(?:这|那)(?:也)?(?:正是|就是)[^，。\n]{0,8}的(?:意义|价值|力量|魅力)(?:所在|之所在)?[。！!]?$",
      r"(?:记住|请记住|要记住|别忘了)[：:，,][^。\n]{1,30}[。！!]?$",
      r"(?:值得|令人)(?:我们|你|您|每个人|所有人)?(?:深思|反思|回味|细品)[。！!]?$",
      r"(?:与君共勉|共勉之|共勉)[。！]?$",
      r"(?:愿|希望|祝愿)(?:我们|你|您|每个人|大家)(?:都|也能|都能)[^。\n]{1,24}[。！!]?$",
      r"(?:这就是|这便是|这正是)(?:生活|成长|人生|技术|编程|写作|创作|创业|学习)(?:的(?:意义|本质|魅力|真谛|全部)|的真谛)[。！!]?$"],
     langs=["zh"], para_end=True)

rule("en-closer", "段尾点破", "staging",
     "The example already made the point and this line explains it again. Keep at most one per piece that carries real weight.",
     [r"\b(?:that(?: i|’|')?s the (?:real |whole |entire |main |actual )?(?:point|win|takeaway|lesson|message|answer|magic|beauty|power)\b|that (?:distinction|difference|insight|simplicity) matters|and that(?: i|’|')?s (?:the (?:power|beauty|genius|point|lesson)|why it matters)|read that again|let that sink in|(?:it(?: i|’|')?s|this is) a (?:stark|gentle|sobering) (?:reminder|lesson)[^.\n]{0,30}[.!]$)"],
      langs=["en"], flags=re.I)

rule("generic-uplift", "升华收尾", "staging",
     "内容说完了，又补一段展望和祝愿。停在最后一个有内容的句子上；稿子里本来就有下一步、有时间点的，写那个。",
     [r"(?:必将|终将|势必|定将|一定会|终有一天会?)[^，。\n]{0,10}(?:改变|重塑|颠覆|改写|重新定义|推动|开启|带来|创造)",
      r"(?:让|请)(?:我们|大家)(?:一起)?(?:拭目以待|共同期待|拥抱(?:未来|变革|变化|新技术|新时代)|迎接(?:未来|挑战|新时代))",
      r"(?:未来|前路|明天|前景)(?:可待|更加(?:美好|精彩|光明)|一片光明|值得期待)",
      r"(?:揭开|翻开|谱写|掀开)(?:了)?(?:一?个)?(?:崭新?的?|全新的?|新的?)?(?:篇章|序幕|纪元|一页|华章|新篇)",
      r"(?:拥有|具有|蕴藏|蕴含)(?:着)?(?:无限|不可估量|无穷|巨大)的?(?:可能|潜力|想象空间|机遇)",
      r"(?:值得|让我们)(?:一起)?(?:持续)?(?:期待|关注|拭目以待)",
      r"(?:这是)?(?:一个)?(?:属于我们(?:的)?)?(?:的)?(?:AI|人工智能|大模型)(?:时代|的开端|的起点|的黎明)[。！]?$"],
     langs=["zh"])

rule("fake-candor", "表演式坦白", "staging",
     "成片出现时，是在演「我跟你说实话」。作者本来就爱这么说的，是他的口头禅，不动。",
     [r"(?:说实话|坦白讲|坦率地说|坦率地讲|老实说|说真的|讲真|真要说|不夸张地说|毫不夸张地说|说句实话|说句实在话)[，,：:]",
      r"(?:有趣|有意思|神奇|吊诡|微妙|讽刺|巧妙)的是[，,：:]",
      r"(?:不得不|必须)(?:承认|指出|说)[，,：:]",
      r"(?:你|您)(?:可以)?(?:细想|细品|想想|想一想|琢磨一下|品品)[，,。：:]?$",
      r"这背后(?:其实|实际上|藏着|隐藏着|是)"],
     langs=["zh"], min_count=3)

rule("en-fake-candor", "表演式坦白", "staging",
     "In a cluster these perform honesty instead of adding a fact. A phrase the writer actually uses stays.",
     [r"\b(?:let(?:'s| us) be honest|if i(?:'m| am) being honest|real talk|to be (?:fair|candid)|in the interest of (?:full )?disclosure|the secret sauce is|i(?:'ll| will) admit)\b",
      r"(?:full disclosure|honestly|spoiler(?: alert)?)[,:：?]\s*\S"],
     langs=["en"], flags=re.I, min_count=3)

rule("fake-reveal", "假揭示", "staging",
     "先说表面怎样，再翻出「其实」。两半都是作者自己的判断、各带信息的，留；翻出来只是为了加戏剧性的，删掉前一半。",
     [r"(?:看似|表面上?)[^，。！？\n]{1,16}[，,]\s*(?:其实|真正的?)",
      r"(?:乍看之下|乍看|乍一听|看上去|听起来|貌似|号称|名义上)[^，。！？\n]{1,16}[，,]\s*(?:其实|实际上|实为|背地里|骨子里|真正的?)",
      r"[^，。！？\n]{2,16}的背后(?:其实|实际上|却)(?:是|藏着)",
      r"(?:揭开|掀开)[^，。\n]{1,10}(?:的面纱|的遮羞布)"],
     langs=["zh"])

rule("contrast-split", "拆成两句的翻案", "staging",
     "「不是 A。是 B。」和「A 不重要，重要的是 B」是翻案腔换了件衣服。两半都带信息就留，A 只是垫脚的就删掉 A。",
     [r"(?:这|那)?(?:并)?不是[^。！？\n]{1,24}[。！？]\s*(?:这|那|而是|真正(?:的)?(?:问题|关键|重点|难点)|(?:重点|关键|难点|问题)(?:是|在于))[^\n]{0,4}(?:是|在于|只是)",
      r"(?:这|那)?(?:并)?不是[^。！？\n]{1,30}[。！？]\s*问题(?:其实|也|则)?(?:是|在于)",
      r"[^，。\n]{1,12}不重要[，,]\s*(?:真正的?|最)?重要的是"],
     langs=["zh"])

# ---------------- 拔高 ----------------

rule("inflated-significance", "意义拔高", "inflation",
     "一件普通的事被说成了里程碑。留下发生的事、数字和时间，去掉「标志着」「迈出重要一步」这类定性的话。",
     [r"(?:标志着|意味着|预示着)[^，。\n]{0,10}(?:新(?:的)?(?:时代|纪元|篇章|(?:发展)?阶段|起点|里程碑|高度)|里程碑|转折点|重大(?:的)?(?:突破|意义|进展|变革|跨越)|重要(?:的)?一步)",
      r"(?:具有|有着|拥有)(?:着)?(?:重大|重要|深远|划时代|里程碑式|开创性)(?:的)?(?:意义|影响|价值|地位)",
      r"(?:迈出|迈开了|走出了)(?:了)?(?:坚实|重要|关键|坚定|扎实|稳健)(?:的)?(?:一)?步",
      r"(?:夯实了|打下了|筑牢了|铺平了)[^，。\n]{0,10}(?:坚实|牢固|良好|稳固|扎实)?(?:的)?(?:基础|道路|根基)",
      r"(?:不可磨灭|不可替代|无可替代)(?:的)?(?:贡献|地位|作用|影响|一笔)",
      r"(?:开创|树立|引领)(?:了)?(?:一?个)?(?:新(?:的)?(?:标杆|风尚|风气|范式|标准|模式|高度)|行业(?:新)?(?:标杆|标准|先河))|开创(?:了)?[^，。\n]{0,6}先河",
      r"(?:进入|步入|开启|迎来)(?:了)?(?:一?个)?(?:全?新的?)?(?:发展阶段|时代|纪元|拐点|元年)"],
     langs=["zh"])

rule("en-inflated", "意义拔高", "inflation",
     "An ordinary fact is dressed as a milestone or an advertisement. Keep the fact, the number and the date; drop the dressing.",
     [r"\b(?:a testament to|stands? as a testament|pivotal (?:moment|era|point|chapter)|reshaping the (?:industry|landscape|future|way we)|paving the way for|set(?:s|ting)? the stage for|the future looks bright|exciting times (?:lie|are) ahead|marking a (?:new|significant|major) (?:era|chapter|milestone|turning point)|despite (?:these|the) challenges[^.\n]{0,40}(?:continues? to|remains?|thrives?)|an (?:indelible|enduring) (?:mark|legacy)|plays? a (?:key|vital|crucial|central|pivotal|critical) role|nestled|in the heart of|breathtaking|must-visit|groundbreaking|world-class|best-in-class|unparalleled|unrivaled|serves as|stands as|boasts)\b"],
     langs=["en"], flags=re.I)

rule("vague-authority", "借权威", "inflation",
     "「研究表明」「专家认为」后面没有出处。有出处就写出是谁、说了什么；没有就保留原来的归因、别改成自己的断言，并在正文之外提醒作者补来源。",
     [r"(?:科学|众多|最新|国外|多国|无数|国内外|许多)(?:的)?研究(?:均|都|也|普遍|一致)?(?:表明|显示|发现|证明|证实|指出)",
      r"(?:大量|多项)研究(?:均|都|也|普遍|一致)?(?:发现|证明|证实)",
      r"(?:据|根据|按照)(?:专家|学者|业内人士|媒体报道|调查|研究|统计|知情人士|消息人士)(?:介绍|表示|说|指出|透露)?[，,：:]",
      r"(?:分析|观察|业内|知情|消息)人士(?:称|指出|表示|认为|透露)",
      r"(?:心理学家|经济学家|科学家|研究者|研究人员|神经科学家|社会学家|营养师)(?:们)?(?:普遍|都|也|则|纷纷|曾|最近)?(?:认为|指出|表示|发现|建议|提醒|强调|证实)"],
     langs=["zh"])

rule("en-vague-authority", "借权威", "inflation",
     "A claim is propped up by unnamed experts or studies. Name the source and what it said; without one, keep the attribution and do not turn it into a bare fact.",
     [r"\b(?:experts? (?:say|argue|agree|believe|suggest|warn)|studies (?:show|suggest|indicate|have shown|have found)|research(?:ers)? (?:suggests?|shows?|indicates?|has shown|have found|found)|observers (?:note|have cited|say)|industry reports? (?:suggest|indicate|show)|critics (?:argue|say|contend)|analysts (?:say|expect|believe)|scientists (?:say|believe|have found)|it(?: i|’|')?s (?:widely |generally |commonly )?(?:believed|accepted|known|acknowledged|understood) that|widely (?:regarded|seen|viewed) as)\b"],
     langs=["en"], flags=re.I)

rule("slogan-phrase", "口号", "inflation",
     "一句能贴到任何公司身上的话。换成这家、这次具体做了什么；没有具体内容可换的，整句删。",
     [r"(?:重新定义|颠覆|革新)(?:了)?[^，。\n]{0,6}(?:行业|体验|玩法|规则|游戏规则|认知|标准|格局|范式)",
      r"(?:为|给)[^，。\n]{1,12}(?:插上|装上|安上)(?:了)?(?:腾飞|起飞|强劲)的?翅膀",
      r"(?:开启|释放)(?:了)?(?:无限|更多)(?:的)?(?:可能|潜力|想象空间)",
      r"(?:让|使)[^，。\n]{1,10}(?:变得)?(?:更简单|更轻松|更高效|更智能|更安全|更便捷)[。！]?$"],
     langs=["zh"])

ADJ = (r"(?:更|更加|极为|非常|十分|越来越)?"
       r"(?:强大|高效|便捷|灵活|安全|稳定|可靠|智能|优质|专业|快速|简单|易用|精准|丰富|出色|卓越|领先|完善|自然|流畅|省心|轻松|直观|透明|持久|强劲|灵敏|美观|简洁|清爽|好用|省时|省力|安心)")
SEP = r"\s*(?:而且?|并且|和|与|及|又|同时也?|以及)\s*"  # 顿号分隔的三项 lieflat 已经在查，这里只查用连词串起来的

rule("adj-stack", "形容词排比", "inflation",
     "三个夸的词排在一起，哪一个都没说出具体是什么。写出对应的数字、功能或场景；写不出的那个词删。",
     [ADJ + SEP + ADJ + SEP + ADJ], langs=["zh"])

# ---------------- 句法 ----------------

rule("nominalize", "名词化", "syntax",
     "动词被包进了名词，句子变长、谁做什么变模糊。「对配置进行了修改」写成「修改了配置」。术语和公文的固定说法不动。",
     [r"(?:对|将|把)[^，。；、\n]{1,20}(?:进行|开展|实施)(?:了|一次|一项|一番)?[^，。；、\n]{1,8}",
      r"进行(?:了|一次|一项|一番)?(?:全面|深入|系统|详细|充分|仔细|严格|初步)?(?:评估|验证|测试|调研|复盘|梳理|排查|总结|说明|阐述|确认|检视|审视|界定|厘清|对比|比较|调优|加固|收敛)"],
     langs=["zh"], where="wide")

rule("de-chain", "层叠的「的」", "syntax",
     "一个分句里连着三个「的」，中心词被压到最后。拆成两句，或者把修饰提前；专有名称和并列的「巴西的 A、印度的 B」不算。",
     [r"的[^，。；、！？\n]{1,10}的[^，。；、！？\n]{1,10}的[^，。；、！？\n]{1,6}"],
     langs=["zh"], min_count=1)

# ---------------- 版式 ----------------


def labeled_list(lines):
    """三条以上「粗体标签：说明」样式的列表项。"""
    pat = re.compile(r"^\s*(?:[-*+]|\d+[.、)])\s+\*\*[^*\n]{1,14}\*\*")
    found = [(no, text.strip()) for no, _raw, text, kind in lines if kind == "list" and pat.match(text)]
    return [(no, t[:40]) for no, t in found] if len(found) >= 3 else []


def list_wall(lines):
    """列表行占了正文行数的七成以上，且不少于八行。"""
    items = [no for no, _r, _t, kind in lines if kind == "list"]
    prose = [no for no, _r, _t, kind in lines if kind == "prose"]
    if len(items) >= 8 and len(items) / (len(items) + len(prose)) >= 0.7:
        return [(items[0], "列表行 {0} 行，成段正文 {1} 行".format(len(items), len(prose)))]
    return []


def rule_before_heading(lines):
    """小标题前后紧贴着的分隔线，两处以上。"""
    kinds = [(no, kind) for no, _r, _t, kind in lines if kind not in ("blank", "code", "front")]
    found = []
    for i, (no, kind) in enumerate(kinds):
        if kind == "rule" and ((i > 0 and kinds[i - 1][1] == "heading") or (i + 1 < len(kinds) and kinds[i + 1][1] == "heading")):
            found.append((no, next(t for n, _r, t, _k in lines if n == no).strip()))
    return found if len(found) >= 2 else []


rule("labeled-list", "带标签的列表", "layout",
     "每一条都是「粗体小标题：一句说明」，读起来像幻灯片。标签本身不带信息的，把几条并成一段话；读者要回头查的说明文档可以留。",
     [], counter=labeled_list)

rule("list-wall", "满屏列表", "layout",
     "整篇都是列表，没有成段的话。有先后或并列关系的用列表，讲道理和讲过程的写成段落。",
     [], counter=list_wall)

rule("rule-before-heading", "小标题旁的分隔线", "layout",
     "每个小标题前后都画一条线，是从聊天窗口排版带出来的习惯。删掉，靠小标题本身分段。",
     [], counter=rule_before_heading)

# ---------------- 改过头的痕迹 ----------------

rule("telegraphic", "电报体", "overdone",
     "为了显得干脆，把句子砍成了三个字以内的碎片。补回主语和虚词，写成一句完整的话；口号、标题和作者有意的短句不算。",
     [r"(?:^|[，。！？；：、,.!?:;\s（(“「『])(?:[一-鿿]{1,3}[，,。][ \t]*){2}[一-鿿]{1,3}(?:[。！？!?]|$)"],
     langs=["zh"])

rule("en-fragment-run", "电报体", "overdone",
     "Three clipped two-word sentences in a row manufacture rhythm. Merge them into one sentence that carries a subject and a verb.",
     [r"\b[A-Z][a-z]{1,12} [a-z]{1,12}\. [A-Z][a-z]{1,12} [a-z]{1,12}\. [A-Z][a-z]{1,12} [a-z]{1,12}\."])

rule("en-ing-rider", "句尾的分词尾巴", "overdone",
     "An -ing clause is bolted onto a fact to tell the reader what it meant. Keep the fact; keep the clause only when the source supports it.",
     [r",\s+(?:highlighting|underscoring|emphasizing|ensuring|reflecting|symbolizing|demonstrating|showcasing|illustrating|signaling|revealing|cementing)\b"],
     langs=["en"], flags=re.I)

# ---------------- 切分 ----------------

FENCE = re.compile(r"^\s{0,3}(```|~~~)")
HEADING = re.compile(r"^\s{0,3}#{1,6}\s")
LIST_LINE = re.compile(r"^\s{0,3}(?:[-*+]|\d+[.、)])\s")
TABLE_LINE = re.compile(r"^\|")
RULE_LINE = re.compile(r"^\s{0,3}(?:-{3,}|\*{3,}|_{3,})\s*$")
QUOTE_LINE = re.compile(r"^\s{0,3}>")
INLINE_CODE = re.compile(r"`[^`\n]+`")
LINK_TARGET = re.compile(r"(!?\[[^\]\n]*\]\()[^\s)]+(\))")
URL = re.compile(r"https?://\S+|www\.\S+|[\w.+-]+@[\w-]+(?:\.[\w-]+)+")
HAN = re.compile(r"[一-鿿㐀-䶿]")
LATIN = re.compile(r"[A-Za-z]")


def spaces(s):
    """换成等长的空格，列号不变。"""
    return re.sub(r"[^\n]", " ", s)


def blank(m):
    return spaces(m.group(0))


def visible_lines(text):
    """返回 [(行号, 原始行, 可查的文本, 类型)]。类型：code、front、heading、list、table、rule、quote、prose。

    代码围栏、front matter、引用块整行保留在结果里（类型不同），但不会被查；
    行内代码、网址和链接目标在「可查的文本」里换成空格。
    """
    out, in_fence, in_front = [], False, False
    lines = text.splitlines()
    for no, raw in enumerate(lines, 1):
        s = raw.strip()
        if no == 1 and s == "---":
            in_front = True
        if in_front:
            out.append((no, raw, "", "front"))
            if no > 1 and s == "---":
                in_front = False
            continue
        if FENCE.match(s):
            in_fence = not in_fence
            out.append((no, raw, "", "code"))
            continue
        if in_fence:
            out.append((no, raw, "", "code"))
            continue
        if not s:
            out.append((no, raw, "", "blank"))
            continue
        # 网址整条抹掉；链接目标抹掉、链接文字留着。
        masked = URL.sub(blank, LINK_TARGET.sub(lambda m: m.group(1) + spaces(m.group(2)) + ")", raw))
        masked = INLINE_CODE.sub(blank, masked)
        if HEADING.match(s):
            kind = "heading"
        elif QUOTE_LINE.match(s):
            kind = "quote"
        elif TABLE_LINE.match(s):
            kind = "table"
        elif RULE_LINE.match(s):
            kind = "rule"
        elif LIST_LINE.match(s):
            kind = "list"
        else:
            kind = "prose"
        out.append((no, raw, masked, kind))
    return out


def line_lang(text):
    """含汉字的行按中文查，只有拉丁字母的行按英文查，其余不查。"""
    if HAN.search(text):
        return "zh"
    if LATIN.search(text):
        return "en"
    return None


def context(text, start, end, pad=10):
    a, b = max(0, start - pad), min(len(text), end + pad)
    return re.sub(r"\s+", " ", text[a:b]).strip()[:70]


def scan(text):
    """返回 (统计, 命中)。同一条规则在同一行的多处合成一条（n 是这一行的处数），整体按组、规则、行号排。"""
    lines = visible_lines(text)
    kinds = {no: kind for no, _r, _t, kind in lines}
    raw_by_no = {no: raw for no, raw, _t, _k in lines}

    def para_end(no):
        """这一行是不是它所在段落的最后一行。"""
        return kinds.get(no + 1) in (None, "blank", "heading", "code", "front", "rule")

    hits = []
    for r in RULES:
        found = {}
        if r["counter"]:
            found = {no: (ex, None, 1, None) for no, ex in r["counter"](lines)}
        else:
            for no, raw, body, kind in lines:
                if r["where"] == "raw":
                    if kind in ("code", "front"):
                        continue
                    subject = raw
                else:
                    if kind == "table":
                        if r["where"] != "wide":
                            continue
                    elif kind not in ("prose", "list"):
                        continue
                    subject = body
                lang = line_lang(subject)
                if r["langs"] and lang not in r["langs"]:
                    continue
                target = subject.rstrip()
                for pat in r["patterns"]:
                    for m in pat.finditer(target):
                        if r["para_end"] and m.end() != len(target):
                            continue
                        f = found.setdefault(no, [m.start(), m.end(), 0, subject])
                        f[0], f[1], f[2] = min(f[0], m.start()), max(f[1], m.end()), f[2] + 1
        if len(found) >= r["min_count"]:
            for no, (start, end, n, subject) in sorted(found.items()):
                ex = context(subject, start, end) if isinstance(start, int) else start
                hits.append({"id": r["id"], "group": r["group"], "label": r["label"], "line": no, "excerpt": ex, "n": n})
    han = len(HAN.findall(re.sub(r"```.*?```", "", text, flags=re.S)))
    meta = {"lines": len(lines), "hanzi": han,
            "prose_lines": sum(1 for k in kinds.values() if k in ("prose", "list", "table"))}
    hits.sort(key=lambda h: (GROUPS.index(next(g for g in GROUPS if g[0] == h["group"])), h["id"], h["line"]))
    return meta, hits


def summarize(hits, max_per_rule):
    """按规则合并：[{id, group, label, count, shown:[{line, excerpt}]}]。"""
    order, by_id = [], {}
    for h in hits:
        if h["id"] not in by_id:
            by_id[h["id"]] = {"id": h["id"], "group": h["group"], "label": h["label"], "count": 0, "shown": []}
            order.append(h["id"])
        g = by_id[h["id"]]
        g["count"] += 1
        if len(g["shown"]) < max_per_rule:
            g["shown"].append({"line": h["line"], "excerpt": h["excerpt"]})
    return [by_id[i] for i in order]


QUESTIONS = {r["id"]: r["question"] for r in RULES}


def print_human(name, meta, groups):
    out = ["补查报告（只列三个已装脚本都不查的写法；每条是待回答的问题，不是定论）", ""]
    out.append("语料：{0} / {1} 行，其中正文、列表和表格 {2} 行".format(name, meta["lines"], meta["prose_lines"]))
    out.append("")
    total = sum(g["count"] for g in groups)
    if not groups:
        out.append("没有命中。")
        print("\n".join(out))
        return
    last = None
    for g in groups:
        if g["group"] != last:
            title = next(t for key, t, _d in GROUPS if key == g["group"])
            out.append("[{0}] {1}".format(title, next(d for key, _t, d in GROUPS if key == g["group"])))
            last = g["group"]
        out.append("  {0} {1} 处 → {2}".format(g["label"], g["count"], QUESTIONS[g["id"]]))
        for s in g["shown"]:
            out.append("      L{0}  {1}".format(s["line"], s["excerpt"]))
        if g["count"] > len(g["shown"]):
            out.append("      …另有 {0} 处，--json 看全部".format(g["count"] - len(g["shown"])))
    out.append("")
    out.append("共 {0} 处，{1} 类。先看「铺垫」和「拔高」，再处理其余；逐条回到上下文判断，保留的要说出理由。".format(total, len(groups)))
    print("\n".join(out))


def main(argv=None):
    ap = argparse.ArgumentParser(description="补查三个已装脚本都不查的固定写法。")
    ap.add_argument("target", help="文件路径，- 表示标准输入")
    ap.add_argument("--json", action="store_true", help="输出 JSON")
    ap.add_argument("--max", type=int, default=6, help="每类最多列出的命中数")
    args = ap.parse_args(argv)
    text = sys.stdin.read() if args.target == "-" else open(args.target, encoding="utf-8").read()
    meta, hits = scan(text)
    if args.json:
        print(json.dumps({"file": args.target, "meta": meta,
                          "hits": [dict(h, question=QUESTIONS[h["id"]]) for h in hits]}, ensure_ascii=False, indent=1))
    else:
        print_human(args.target, meta, summarize(hits, args.max))


if __name__ == "__main__":
    main()
