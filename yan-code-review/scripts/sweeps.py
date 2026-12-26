#!/usr/bin/env python3
"""机械扫描：在 Git 改动的新增行里，找通读代码时容易漏的固定模式。

用法：
  git diff HEAD | python3 sweeps.py                        # 读标准输入里的 unified diff
  python3 sweeps.py changes.diff --max 20                  # 读文件；普通类每类最多列 20 条
  git diff HEAD | python3 sweeps.py - --repo . --untracked # 未跟踪的新文件也按整文件新增扫一遍
  python3 sweeps.py changes.diff --json                    # 机器可读（含全部命中，不截断）

只读：只解析 diff 文本（--untracked 时另外读未跟踪的文件），不执行被审仓库的任何代码。
输出是待回答的问题，不是定论：每条命中都要评审者回读代码确认，说得出为什么不是才算过。
带【优先】的类不会被条数上限截断，它们指向的后果（被吞的错误、泄露的密钥、没停掉的后台任务）不该被截掉。
"""
from __future__ import annotations

import argparse
import codecs
import json
import re
import subprocess
import sys
from pathlib import Path

HUNK_RE = re.compile(r"^@@ -\d+(?:,\d+)? \+(\d+)(?:,(\d+))? @@")
BOUNDARY = (None, "", False)  # hunk 之间的分界：预读不越过它。

LOCAL_ONLY = re.compile(
    r"(^|/)(\.env(?:\..*)?|\.netrc|\.npmrc|\.pypirc|id_(?:rsa|dsa|ed25519|ecdsa)|"
    r"credentials(?:\.json)?|.*\.(?:key|pem|p12|pfx))$", re.I
)

LANG_BY_EXT = {
    ".py": "python", ".pyi": "python",
    ".js": "js", ".jsx": "js", ".mjs": "js", ".cjs": "js",
    ".ts": "ts", ".tsx": "ts", ".mts": "ts", ".cts": "ts", ".vue": "ts", ".svelte": "ts", ".astro": "ts",
    ".java": "jvm", ".kt": "jvm", ".kts": "jvm", ".scala": "jvm", ".groovy": "jvm",
    ".cs": "cs", ".go": "go", ".rs": "rust", ".rb": "ruby", ".php": "php", ".swift": "swift", ".dart": "dart",
    ".c": "clike", ".h": "clike", ".cc": "clike", ".cpp": "clike", ".hpp": "clike", ".hh": "clike", ".m": "clike", ".mm": "clike",
    ".sh": "shell", ".bash": "shell", ".zsh": "shell", ".ps1": "shell",
    ".html": "web", ".htm": "web", ".jsp": "web", ".tpl": "web", ".jinja": "web", ".j2": "web", ".erb": "web",
    ".sql": "sql",
}
BRACE = frozenset(["js", "ts", "jvm", "cs", "swift", "dart", "clike", "php", "go", "web"])
TEST_RE = re.compile(
    r"(^|/)(tests?|specs?|__tests__|__mocks__|e2e|integration|fixtures)/"
    r"|(_test\.go|_test\.py|_test\.rs|_test\.dart|_spec\.rb|_test\.rb|\.test\.[cm]?[jt]sx?|\.spec\.[cm]?[jt]sx?"
    r"|Test\.java|Tests\.java|Test\.kt|Tests\.kt|IT\.java|Tests?\.swift|Tests?\.cs|/test_[^/]*\.py|conftest\.py)$"
)
# 生成文件、第三方目录、锁文件和二进制：通读时略过，扫描也略过。
SKIP_RE = re.compile(
    r"(^|/)(node_modules|vendor|vendors|third[_-]party|dist|build|out|target|\.next|coverage|__snapshots__|\.venv|venv|\.terraform)/"
    r"|\.(min\.js|min\.css|map|lock|sum|snap|png|jpe?g|gif|webp|ico|pdf|woff2?|ttf|otf|eot|zip|gz|tgz|tar|xz|7z|mp[34]|wav|wasm|class|jar|pyc|so|dylib|dll|exe|bin|dat|parquet)$"
    r"|(^|/)(package-lock\.json|pnpm-lock\.yaml|yarn\.lock|bun\.lockb?|npm-shrinkwrap\.json|Cargo\.lock|poetry\.lock|uv\.lock|pdm\.lock|Pipfile\.lock|Gemfile\.lock|composer\.lock|Package\.resolved|pubspec\.lock|go\.sum)$"
    r"|\.(?:pb\.go|pb\.cc|pb\.h)$|_(?:gen\.go|pb2\.py|pb2_grpc\.py)$|\.(?:g\.dart|designer\.cs|Designer\.cs|generated\.ts|d\.ts)$"
)
# 自己就是入口的脚本：print 是它的正常输出，不按“调试残留”报。
CLI_PATH_RE = re.compile(r"(^|/)(scripts?|bin|tools?|cli|examples?)/|(^|/)(cli|__main__|manage|console|__console|setup)\.py$")

MANIFESTS = {
    "package.json": ["package-lock.json", "pnpm-lock.yaml", "yarn.lock", "bun.lock", "bun.lockb", "npm-shrinkwrap.json"],
    "pyproject.toml": ["poetry.lock", "uv.lock", "pdm.lock"],
    "Pipfile": ["Pipfile.lock"],
    "Cargo.toml": ["Cargo.lock"],
    "go.mod": ["go.sum"],
    "Gemfile": ["Gemfile.lock"],
    "composer.json": ["composer.lock"],
    "Package.swift": ["Package.resolved"],
    "pubspec.yaml": ["pubspec.lock"],
}

RULES = []


def rule(rid, label, question, patterns, langs=None, where="any", priority=False, exclude=None, exclude_path=None, flags=0):
    """登记一条规则。同一条规则可以按语言分几段登记，输出时按 id 合并。

    langs   None 表示不限语言；语言认不出的文件只查这类规则。
    where   code 只查非测试文件，test 只查测试文件，any 都查。
    """
    RULES.append({
        "id": rid, "label": label, "question": question, "priority": priority,
        "langs": frozenset(langs) if langs else None, "where": where,
        "patterns": [re.compile(p, flags) for p in patterns],
        "exclude": re.compile(exclude, flags) if exclude else None,
        "exclude_path": re.compile(exclude_path) if exclude_path else None,
    })


# ---------- 优先：指向的后果不该被截掉 ----------

_SHELL_Q = "命令串里拼了变量吗？拼了就是命令注入。改参数数组（shell=False、execFile、列表参数），必须用 shell 时先校验。"
rule("shell-true", "命令经过 shell 执行", _SHELL_Q,
     [r"\bshell\s*=\s*True\b", r"\bos\.(?:system|popen)\(", r"\bcreate_subprocess_shell\("], langs=["python"], priority=True)
rule("shell-true", "命令经过 shell 执行", _SHELL_Q,
     [r"(?<![\w$.:\->])exec(?:Sync)?\s*\("], langs=["js", "ts", "php"], priority=True)
rule("shell-true", "命令经过 shell 执行", _SHELL_Q,
     [r"\bexec\.Command(?:Context)?\([^)]*[\"'](?:sh|bash|zsh|dash|cmd|powershell|pwsh)[\"']\s*,\s*[\"']-c"], langs=["go"], priority=True)
rule("shell-true", "命令经过 shell 执行", _SHELL_Q,
     [r"\b(?:system|IO\.popen|Open3\.\w+)\s*\(?\s*[\"'](?:[^\"'\\]|\\.)*#\{"], langs=["ruby"], priority=True)
rule("shell-true", "命令经过 shell 执行", _SHELL_Q,
     [r"Runtime\.getRuntime\(\)\.exec\(\s*(?:[\"'][^\"']*[\"']|\w+)\s*\+", r"new\s+ProcessBuilder\([^)]*\+"], langs=["jvm"], priority=True)

rule("empty-catch", "空的 catch 或 except",
     "出错以后谁来知道？至少记一条带上下文的日志，或者把错误往上抛；静默吞掉会把故障变成更难查的错数据。",
     [], langs=list(BRACE | {"python"}), priority=True)

_DROP_Q = "这个调用的结果被扔了：失败时谁来知道？要处理的接住并处理，确实不需要的写明理由。"
rule("dropped-result", "被丢掉的返回值或错误", _DROP_Q, [r"^\s*_\s*=\s*[\w.\"'/]+\s*\("], langs=["go"], where="code", priority=True)
rule("dropped-result", "被丢掉的返回值或错误", _DROP_Q, [r"\.ok\(\)\s*;"], langs=["rust"], where="code", priority=True)
rule("dropped-result", "被丢掉的返回值或错误", _DROP_Q, [r",\s*_\s*(?::?=)"], langs=["go"], where="code")
rule("dropped-result", "被丢掉的返回值或错误", _DROP_Q, [r"^\s*let\s+_\s*="], langs=["rust"], where="code")
rule("dropped-result", "被丢掉的返回值或错误", _DROP_Q, [r"\btry\?"], langs=["swift"], where="code")
rule("dropped-result", "被丢掉的返回值或错误", _DROP_Q, [r"\brunCatching\b", r"\.getOrNull\(\)"], langs=["jvm"], where="code")
rule("dropped-result", "被丢掉的返回值或错误", _DROP_Q, [r"\bvoid\s+[A-Za-z_$][\w$.]*\(", r"\.forEach\(\s*async\b"], langs=["js", "ts"], where="code")
rule("dropped-result", "被丢掉的返回值或错误", _DROP_Q, [r"\bcontextlib\.suppress\(", r"^\s*with\s+suppress\("], langs=["python"], where="code")

_UNWRAP_Q = "这里是空值或错误时会直接崩：生产路径上先判断再取，或者把错误往上传。"
rule("unchecked-unwrap", "没检查就解包", _UNWRAP_Q, [r"\.(?:unwrap|expect)\("], langs=["rust"], where="code", priority=True)
rule("unchecked-unwrap", "没检查就解包", _UNWRAP_Q, [r"\btry!"], langs=["swift"], where="code", priority=True)
rule("unchecked-unwrap", "没检查就解包", _UNWRAP_Q, [r"[\w\)\]]!!"], langs=["jvm"], where="code", priority=True)
rule("unchecked-unwrap", "没检查就解包", _UNWRAP_Q, [r"[\w\)\]]!(?![=])(?=\s*[.\[(;,:)]|$)"], langs=["ts"], where="code", priority=True)

rule("weak-tls", "关闭了证书校验",
     "关掉证书校验后，任何能插到链路中间的人都能冒充对端。修好证书链，不要关校验。",
     [r"\bverify(?:_signature)?\s*=\s*False\b", r"\bInsecureSkipVerify\s*:\s*true", r"\brejectUnauthorized\s*:\s*false",
      r"\bcheckServerIdentity\s*:\s*\(\s*\)\s*=>\s*(?:undefined|null|\{\s*\})",
      r"\bcurl\b[^|;&\n]*\s(?:-k|--insecure)\b", r"\bwget\b[^|;&\n]*--no-check-certificate",
      r"CURLOPT_SSL_VERIFYPEER\s*,\s*(?:false|0\b)"], priority=True)

_SECRET_Q = "这是真的凭据吗？确认后提示负责人轮换并改用密钥管理，未经授权不操作。"
rule("hardcoded-secret", "硬编码的密钥或口令", _SECRET_Q,
     [r"-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----",
      r"\bsk-(?:ant-|proj-)?[A-Za-z0-9_\-]{20,}", r"\bAKIA[0-9A-Z]{16}\b", r"\bgh[pousr]_[A-Za-z0-9]{30,}\b",
      r"\bxox[baprs]-[A-Za-z0-9\-]{10,}", r"\bAIza[0-9A-Za-z_\-]{35}",
      r"\beyJ[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{10,}\.[A-Za-z0-9_\-]{5,}",
      r"[a-z][a-z0-9+.\-]*://[^/\s:@\"'$]+:[^/\s@\"'$]+@"], priority=True)
_SECRET_KEY = (r"[a-z0-9_]*(?:secret|password|passwd|pwd|api_?key|access_key|auth_token|access_token|private_key|client_key|token)"
               r"(?![a-z0-9_]*(?:name|_id|type|url|uri|path|field|header|env|hint|label|placeholder|prompt|length|count|ttl|expiry|age|file)\b)")
rule("hardcoded-secret", "硬编码的密钥或口令", _SECRET_Q,
     [_SECRET_KEY + r"[\"']?\s*(?::|=>|=|:=)\s*[\"'][^\"'\s$\{<%*]{8,}[\"']",
      _SECRET_KEY + r"[\"']?\s*:\s*[A-Za-z_\[\], .]+\s*=\s*[\"'][^\"'\s$\{<%*]{8,}[\"']"],
     where="code", priority=True, flags=re.I,
     exclude=r"os\.environ|process\.env|getenv|ENV\[|ENV\.fetch|dotenv|keyring|\{\{|\$\{|%\(|example|placeholder|dummy|sample|your[-_ ]|<>|changeme")

_EVAL_Q = "这段数据的来源可信吗？来自请求、文件、缓存、模型输出的，不能直接 eval 或反序列化：用安全的解析方式，或白名单分发。"
rule("dangerous-eval", "执行或反序列化不可信的数据", _EVAL_Q,
     [r"(?<![\w.])(?:eval|exec)\s*\(", r"\bpickle\.(?:loads?|load)\(", r"\bmarshal\.loads?\(", r"\bjoblib\.load\("], langs=["python"], priority=True)
rule("dangerous-eval", "执行或反序列化不可信的数据", _EVAL_Q,
     [r"\byaml\.(?:load|full_load|unsafe_load|load_all)\("], langs=["python"], priority=True,
     exclude=r"SafeLoader|CSafeLoader|BaseLoader|CBaseLoader")
rule("dangerous-eval", "执行或反序列化不可信的数据", _EVAL_Q,
     [r"(?<![\w$.])eval\s*\(", r"\bnew\s+Function\s*\("], langs=["js", "ts"], priority=True)
rule("dangerous-eval", "执行或反序列化不可信的数据", _EVAL_Q,
     [r"(?<![\w$:])unserialize\s*\("], langs=["php"], priority=True, exclude=r"allowed_classes")
rule("dangerous-eval", "执行或反序列化不可信的数据", _EVAL_Q,
     [r"(?<![\w.@$:])(?:instance_eval|class_eval|module_eval|eval)\s*\(", r"\bMarshal\.load\(", r"\bYAML\.(?:load|load_file|unsafe_load)\("], langs=["ruby"], priority=True)
rule("dangerous-eval", "执行或反序列化不可信的数据", _EVAL_Q,
     [r"\.readObject\(\)", r"\bScriptEngine\b", r"\bSpelExpressionParser\b", r"\bMVEL\."], langs=["jvm"], priority=True)
rule("dangerous-eval", "执行或反序列化不可信的数据", _EVAL_Q,
     [r"\bCSharpScript\.", r"\bMVEL\.", r"new\s+XmlSerializer\(typeof\(object\)\)"], langs=["cs"], priority=True)

rule("focused-test", "只跑被聚焦的测试",
     "`.only`、`fdescribe`、`fit` 会让其余测试全都不跑。合并前删掉。",
     [r"\b(?:describe|it|test|suite)\.only\s*\(", r"^\s*(?:fdescribe|fit|fxit)\s*\(", r"\btest\.focus\s*\("], where="test", priority=True)

rule("lockfile-out-of-sync", "改了依赖清单，没看到锁文件",
     "锁文件同步了吗？新增的依赖必要吗（标准库或已有依赖能不能做）、许可证合适吗、版本锁住了吗？", [], priority=True)

# ---------- 普通：设计通读容易漏的 ----------

_DEBUG_Q = "交付前删掉，或者换成有级别的日志。"
rule("debug-leftover", "调试输出或断点留在了代码里", _DEBUG_Q,
     [r"\bconsole\.(?:log|debug)\(", r"\bdebugger\b"], langs=["js", "ts"])
rule("debug-leftover", "调试输出或断点留在了代码里", _DEBUG_Q,
     [r"^\s*print\(", r"\bbreakpoint\(\)", r"\bpdb\.set_trace\(", r"\bpdb\.post_mortem\("], langs=["python"],
     exclude_path=CLI_PATH_RE.pattern)
rule("debug-leftover", "调试输出或断点留在了代码里", _DEBUG_Q,
     [r"\bSystem\.(?:out|err)\.print", r"^\s*(?:println|print|dbg)!\s*\(", r"\bfmt\.Print(?:ln|f)?\(", r"\bConsole\.Write(?:Line)?\(",
      r"(?<![\w$.])println\(", r"(?<![\w$.])print\(", r"\b(?:var_dump|print_r|dd)\("],
     langs=["jvm", "rust", "go", "cs", "swift", "dart", "php"])
rule("debug-leftover", "调试输出或断点留在了代码里", _DEBUG_Q,
     [r"^\s*(?:puts|p|pp)\b", r"binding\.(?:pry|irb)", r"\bbyebug\b"], langs=["ruby"])

_DOM_Q = "这段 HTML 里有用户或外部数据吗？有就是 XSS：改用 textContent 或框架的默认转义，确需富文本就先净化。"
rule("dom-injection", "把外部内容直接写进页面", _DOM_Q,
     [r"\.(?:innerHTML|outerHTML)\s*=", r"\bdocument\.write(?:ln)?\(", r"\binsertAdjacentHTML\(", r"\bdangerouslySetInnerHTML",
      r"\.html\(\s*[^)\s]"], langs=["js", "ts", "web"])
rule("dom-injection", "把外部内容直接写进页面", _DOM_Q, [r"\|\s*safe\b", r"\{!!", r"<%==", r"mark_safe\(|(?<![\w.])Markup\("], langs=["web", "python"])

_SQL = r"\b(?:SELECT\s+.+\s+FROM|INSERT\s+INTO|UPDATE\s+[\w.]+\s+SET|DELETE\s+FROM|ALTER\s+TABLE|DROP\s+(?:TABLE|INDEX))\b"
rule("raw-sql", "拼接出来的 SQL",
     "语句里拼了变量吗？拼了就是 SQL 注入：改参数化查询或 ORM；表名列名确需动态的，用白名单。",
     [_SQL + r".*(?:\+|\{\w*\}|\$\{|\#\{|\bformat\()", _SQL + r".*[\"']\s*%"], langs=["python", "js", "ts", "jvm", "go", "ruby", "php", "cs", "swift", "dart", "clike"], flags=re.I)

_TIMER_Q = "每一个启动了的，在哪一条退出路径上停掉、移除或取消？出错、取消、页面销毁的时候也停吗？"
rule("timer-listener", "启动了定时器、监听器或后台任务", _TIMER_Q,
     [r"\bset(?:Interval|Timeout)\(", r"\baddEventListener\(", r"\.observe\(",
      r"\bnew\s+(?:EventSource|WebSocket|MutationObserver|ResizeObserver|IntersectionObserver|Worker|BroadcastChannel)\b"], langs=["js", "ts"], where="code")
rule("timer-listener", "启动了定时器、监听器或后台任务", _TIMER_Q,
     [r"\bthreading\.(?:Timer|Thread)\(", r"\basyncio\.(?:create_task|ensure_future|call_later|call_at)\(", r"\bsignal\.signal\("], langs=["python"], where="code")
rule("timer-listener", "启动了定时器、监听器或后台任务", _TIMER_Q,
     [r"\bgo\s+func\b|\btime\.(?:NewTicker|AfterFunc|NewTimer)\(", r"\bthread::spawn|\btokio::spawn|\bspawn_blocking|\bsleep\("], langs=["go", "rust"], where="code")
rule("timer-listener", "启动了定时器、监听器或后台任务", _TIMER_Q,
     [r"\bnew\s+(?:Thread|Timer|TimerTask|ScheduledThreadPoolExecutor|ThreadPoolExecutor)\b", r"\.schedule(?:AtFixedRate|WithFixedDelay)?\(", r"\.submit\("],
     langs=["jvm"], where="code")
rule("timer-listener", "启动了定时器、监听器或后台任务", _TIMER_Q,
     [r"\bTimer\.scheduledTimer\(|\bDispatchQueue\.(?:main\.)?async(?:After)?\(|\bNotificationCenter\.default\.addObserver|\bNSTimer\b|dispatch_async"],
     langs=["swift", "clike"], where="code")
rule("timer-listener", "启动了定时器、监听器或后台任务", _TIMER_Q,
     [r"\bTask\.(?:Run|Delay)\(", r"\bnew\s+(?:Timer|Thread|CancellationTokenSource)\b", r"\.ContinueWith\("], langs=["cs"], where="code")
rule("timer-listener", "启动了定时器、监听器或后台任务", _TIMER_Q,
     [r"\bTimer(?:\.periodic)?\(", r"\.listen\(", r"\bStreamController\b", r"\bIsolate\.spawn"], langs=["dart"], where="code")

_RAND_Q = "如果它用来生成令牌、验证码、ID、文件名或密钥，换成密码学安全的随机源；只是洗牌或采样就没事。"
rule("random-for-security", "非密码学安全的随机数", _RAND_Q, [r"\bMath\.random\("], langs=["js", "ts"])
rule("random-for-security", "非密码学安全的随机数", _RAND_Q,
     [r"(?<![\w.])random\.(?:random|randint|choice|choices|randrange|uniform|getrandbits|sample|shuffle|seed)\("], langs=["python"])
rule("random-for-security", "非密码学安全的随机数", _RAND_Q,
     [r"\bnew\s+Random\(\)|(?<![\w.])rand\.(?:Int|Intn|Int31|Int63n|Float64|Read)\(|\bMath\.random\(|\bRandom\.Shared\b",
      r"(?<![\w.])mt_rand\(|(?<![\w.])rand\(\)"], langs=["jvm", "go", "cs", "php"])

rule("weak-hash", "MD5 或 SHA-1",
     "用来存密码或做签名了吗？存密码换 bcrypt、scrypt、argon2；做签名或完整性换 SHA-256 以上。",
     [r"\bhashlib\.(?:md5|sha1)\(", r"(?<![\w.])(?:md5|sha1)\s*\(", r"\bDigest::MD5\b|\bDigest::SHA1\b",
      r"MessageDigest\.getInstance\(\s*[\"'](?:MD5|SHA-?1)[\"']", r"\bMD5\.Create\(|\bSHA1\.Create\(|\bMD5CryptoServiceProvider\b",
      r"\bcrypto/md5\b|\bcrypto/sha1\b|\bsha1\.New\(|\bmd5\.New\("], flags=re.I,
     exclude=r"usedforsecurity\s*=\s*false|checksum|fingerprint|etag|cache[_ ]?key|content[_ ]?hash|dedup|\bgit\b|\bgravatar\b")

rule("path-from-input", "用外部输入拼出文件路径",
     "路径来自外部时，解析成绝对路径后确认它还落在预期目录里，再打开（防目录穿越）。",
     [r"\b(?:os\.path\.join|open|\.joinpath)\([^\n]*(?:\bf[\"']|\+|%s|\{\w|\$\{|\bformat\()",
      r"\bPath\([^\n]*\)\s*/\s*[A-Za-z_]",
      r"(?<![\w.])(?:path\.join|filepath\.join|os\.open|os\.readFile)\([^\n]*(?:\+|\$\{|\{\w)",
      r"(?<![\w.])(?:new\s+File|FileInputStream|Files\.paths|Paths\.get)\([^\n]*\+",
      r"\bfs\.(?:readFileSync|readFile|createReadStream|writeFileSync|unlinkSync|existsSync)\([^\n]*(?:\+|\$\{|\{\w)",
      r"\b(?:URL\(fileURLWithPath|FileManager\.default\.(?:fileExists|contentsAtPath))\b[^\n]*\+",
      r"\bPath\.Combine\([^\n]*\+", r"\bFile::open\([^\n]*\+|\bstd::fs::read\(_to_string\)?\([^\n]*\+"],
     langs=["python", "go", "jvm", "js", "ts", "cs", "swift", "rust", "clike", "php"],
     exclude=r"__dirname|__filename|BASE_DIR|base_dir|pkgDir|moduleDir")

rule("archive-extract", "解压外部来的压缩包",
     "压缩包里的条目名可以写着 `../../etc/passwd`：逐条解析成绝对路径并确认在目标目录内，拒绝符号链接和绝对路径。",
     [r"\.extractall\(", r"\bzipfile\.ZipFile\(", r"\btarfile\.open\(", r"\.(?:extractall|extract_all)\(",
      r"\b(?:unzip|yauzl|decompress|extract-zip)\s*\(", r"\barchive/zip\b", r"\barchive/tar\b",
      r"\bZipFile\.ExtractToDirectory", r"\bArchive::extract\(|\bZipArchive::extractTo"],
     langs=["python", "go", "js", "ts", "cs", "php"])

rule("todo", "新加的待办",
     "是这次该做完的，还是要写进交付说明的已知缺口？没有归属的 TODO 等于没有。",
     [r"\b(?:TODO|FIXME|XXX|HACK)\b"])

rule("lint-suppression", "新加的检查豁免",
     "这次新增的豁免挡住的是什么？理由写了吗？只压这一处，不要整文件关掉。",
     [r"(?:eslint-disable|@ts-ignore|@ts-expect-error|@ts-nocheck|biome-ignore)\b", r"\bnosec\b", r"\btype:\s*ignore\b",
      r"(?<![\w#])noqa\b", r"pylint:\s*disable", r"#pragma:\s*no\s*cover", r"#\[allow\(", r"@SuppressWarnings|noinspection",
      r"\bx:\s*ignore\b|\bistanbul\s+ignore\b"])

rule("explicit-any", "TypeScript 里的显式 any",
     "这个值的类型真的未知吗？any 会让它后面的类型检查全部失效：写出实际类型，用 unknown 配合收窄，或者用泛型把类型传下去。",
     [r"\bas\s+any\b", r"[:<,]\s*any\b", r"<[^<>\n]*=\s*any\b"], langs=["ts"], where="code")

rule("broad-except", "过宽的 except",
     "连编程错误和退出信号（KeyboardInterrupt、SystemExit）也一起吞了？缩到真正要处理的那几种异常。",
     [r"^\s*except\s*(?:Exception|BaseException)?\s*(?:as\s+\w+\s*)?:"], langs=["python"], where="code")

rule("sleep-in-test", "测试里的固定等待",
     "固定等待让回归变慢，在慢机器上还不稳定。换成等条件成立（wait_for、轮询到断言通过）。",
     [r"\btime\.sleep\(", r"\bthread\.sleep|\bstd::thread::sleep", r"\bThread\.Sleep\(", r"\bTask\.Delay\(", r"(?<![\w.])sleep\s+\d",
      r"\bsetTimeout\([^,]*,\s*\d{3,}\)", r"\busleep\(", r"Thread\.sleep\(forDuration"], where="test")

rule("skipped-test", "新跳过的测试",
     "为什么跳过？因为缺环境就跳过的话，等于这段代码从没被测过：补环境，或者把跳过的条件写进交付说明。",
     [r"\b(?:it|test|describe)\.skip\(", r"^\s*(?:xit|xdescribe|xtest)\(", r"@pytest\.mark\.skip", r"@unittest\.skip",
      r"^\s*@skip\b|^\s*@Ignore\b", r"\bt\.Skip\(", r"#\[ignore\]", r"^\s*func\s+Test\w*\([^)]*\)\s*\{\s*t\.Skip",
      r"\btest\.skip\(", r"^\s*(?:pending|pend)\b"], where="test")


# ---------- 解析 diff ----------

def _unquote(raw):
    raw = raw.removesuffix("\t")
    if len(raw) >= 2 and raw[0] == raw[-1] == '"':
        return codecs.escape_decode(raw[1:-1].encode())[0].decode("utf-8", "surrogateescape")
    return raw


def parse_diff(text):
    """把 unified diff 拆成 {路径: [(新文件行号, 文本, 是否新增)]}。

    上下文行也留着，判断空块时要往后看；hunk 之间插一条分界，预读不越过它。
    """
    files, cur, lineno = {}, None, 0
    remaining = 0
    for raw in text.removesuffix("\n").split("\n"):
        if not remaining and raw.startswith("+++ "):
            target = _unquote(raw[4:])
            cur, lineno = None, 0
            if target != "/dev/null":
                path = target[2:] if target.startswith("b/") else target
                cur = files.setdefault(path, [])
            continue
        if raw.startswith("diff --git "):
            cur, lineno, remaining = None, 0, 0
            continue
        if cur is None:
            continue
        m = HUNK_RE.match(raw)
        if m:
            if cur:
                cur.append(BOUNDARY)
            lineno = int(m.group(1))
            remaining = int(m.group(2) or 1)
            continue
        if not remaining:
            continue
        if raw.startswith("+"):
            cur.append((lineno, raw[1:], True))
        elif raw.startswith("-") or raw.startswith("\\"):
            continue
        else:
            cur.append((lineno, raw[1:] if raw[:1] == " " else raw, False))
        lineno += 1
        remaining -= 1
    return files


def untracked_files(repo):
    """未跟踪的新文件：整份都算新增代码，行号就是文件里的真实行号。"""
    out = subprocess.run(["git", "-C", repo, "ls-files", "-z", "--others", "--exclude-standard"],
                         capture_output=True, check=False)
    if out.returncode != 0:
        raise SystemExit("sweeps 错误：在 {} 里执行 git ls-files 失败：{}".format(repo, out.stderr.decode("utf-8", "replace").strip()))
    files = {}
    base = repo.rstrip("/")
    for path in out.stdout.decode("utf-8", "replace").split("\0"):
        if not path:
            continue
        file = Path(base) / path
        if file.is_symlink() or not file.is_file():
            continue
        blob = file.read_bytes()
        if b"\0" in blob[:8000]:
            continue
        files[path] = [(i + 1, line, True) for i, line in enumerate(blob.decode("utf-8", "replace").splitlines())]
    return files


def lang_of(path):
    name = path.rsplit("/", 1)[-1]
    if name.startswith(".env") or name in ("Dockerfile", "Makefile", "Justfile", "Rakefile", "Gemfile", "Procfile", "Brewfile", ".npmrc"):
        return "config"
    _, _, ext = name.rpartition(".")
    return LANG_BY_EXT.get("." + ext.lower())


def line_rules(language, is_test, path):
    """挑出对这个文件、这条路径适用的逐行规则。"""
    for r in RULES:
        if not r["patterns"]:
            continue
        if (r["where"] == "test") != is_test and r["where"] != "any":
            continue
        if r["langs"] is not None and language not in r["langs"]:
            continue
        if r["exclude_path"] and r["exclude_path"].search(path):
            continue
        yield r


_BRACE_OPENER = re.compile(r"\bcatch\b[^{;]*\{")
_PY_OPENER = re.compile(r"^\s*except\b[^#]*:\s*(#.*)?$")
_PY_ONE_LINE = re.compile(r"^\s*except\b[^#]*:\s*(?:pass|\.\.\.)\b")
_PY_PASS = re.compile(r"^\s*(?:pass\b|\.\.\.)")


def _next_significant(stream, start, comment, state):
    """从 start 之后找第一条有意义的内容：跳过空白和注释。块注释可能跨行，状态记在 state 里。"""
    j = start
    while j + 1 < len(stream):
        j += 1
        lineno, text = stream[j]
        if lineno is None:  # hunk 分界
            return None
        text = text.strip()
        if state.get("block"):
            if "*/" in text:
                state["block"] = False
                text = text.split("*/", 1)[1].strip()
            else:
                continue
        if not text:
            continue
        if comment == "#":
            if text.startswith("#"):
                continue
            return text
        if text.startswith("//"):
            continue
        if text.startswith("/*"):
            if "*/" in text:
                text = text.split("*/", 1)[1].strip()
                if text:
                    return text
            else:
                state["block"] = True
            continue
        return text
    return None


def empty_catch_hits(language, entries):
    """空的 catch、except，以及 `.catch(() => {})`：从开括号往后，跳过空白和注释，第一个有意义的内容就是闭括号。"""
    out = []
    for i, (lineno, text, added) in enumerate(entries):
        if not added:
            continue
        if language == "python":
            if _PY_ONE_LINE.search(text):
                out.append(lineno)
            elif _PY_OPENER.match(text):
                nxt = _next_significant([(e[0], e[1]) for e in entries[i + 1:]], -1, "#", {})
                if nxt is not None and _PY_PASS.match(nxt):
                    out.append(lineno)
            continue
        if language not in BRACE:
            continue
        m = _BRACE_OPENER.search(text)
        if not m:
            continue
        # 开括号之后先看本行剩下的部分，再往后看各个 entry。
        stream = [(lineno, text[m.end():])] + [(e[0], e[1]) for e in entries[i + 1:]]
        nxt = _next_significant(stream, -1, "//", {})
        if nxt is not None and nxt.startswith("}"):
            out.append(lineno)
    return out


def lockfile_hits(changed):
    """改了依赖清单却没改对应的锁文件。"""
    names = {c.rsplit("/", 1)[-1] for c in changed}
    return sorted(p for p in changed if MANIFESTS.get(p.rsplit("/", 1)[-1]) and not names & set(MANIFESTS[p.rsplit("/", 1)[-1]]))


def scan(files):
    skipped, hits, seen = [], [], set()
    added_lines = 0
    empty_catch = next(r for r in RULES if r["id"] == "empty-catch")
    for path, entries in files.items():
        if SKIP_RE.search(path):
            skipped.append(path)
            continue
        added_lines += sum(1 for e in entries if e[2])
        language, is_test = lang_of(path), bool(TEST_RE.search(path))
        applicable = list(line_rules(language, is_test, path))
        for lineno, text, added in entries:
            if not added:
                continue
            for r in applicable:
                key = (r["id"], path, lineno)
                if key in seen or not any(p.search(text) for p in r["patterns"]):
                    continue
                if r["exclude"] and r["exclude"].search(text):
                    continue
                seen.add(key)
                hits.append({"id": r["id"], "label": r["label"], "priority": r["priority"], "path": path, "line": lineno,
                             "code": "[省略原文]"})
        for lineno in empty_catch_hits(language, entries):
            if ("empty-catch", path, lineno) not in seen:
                seen.add(("empty-catch", path, lineno))
                hits.append({"id": "empty-catch", "label": empty_catch["label"], "priority": True, "path": path,
                             "line": lineno, "code": "[省略原文]"})
    for path in lockfile_hits(list(files)):
        hits.append({"id": "lockfile-out-of-sync", "label": next(r for r in RULES if r["id"] == "lockfile-out-of-sync")["label"],
                     "priority": True, "path": path, "line": 1, "code": "（整份文件）"})
    return skipped, added_lines, hits


def summarize(hits, max_per_rule):
    """按规则归组；普通类超过上限时截断并记下被截掉的条数，优先类不截。"""
    order = {}
    for r in RULES:
        order.setdefault(r["id"], len(order))
    by_rule = {}
    for h in hits:
        by_rule.setdefault(h["id"], []).append(h)
    groups = []
    for rid, items in by_rule.items():
        r = next(x for x in RULES if x["id"] == rid)
        shown, truncated = items, 0
        if not r["priority"] and max_per_rule and len(items) > max_per_rule:
            shown, truncated = items[:max_per_rule], len(items) - max_per_rule
        groups.append({"id": rid, "label": r["label"], "priority": r["priority"], "question": r["question"],
                       "count": len(items), "shown": shown, "truncated": truncated})
    groups.sort(key=lambda g: (not g["priority"], -g["count"], order.get(g["id"], 99)))
    return groups


def print_human(files, skipped, added_lines, groups, max_per_rule):
    total = sum(g["count"] for g in groups)
    print("机械扫描：{} 个文件、{} 行新增，命中 {} 处，分 {} 类；跳过 {} 个生成文件、锁文件或第三方目录。".format(
        len(files) - len(skipped), added_lines, total, len(groups), len(skipped)))
    if skipped:
        shown = "、".join("`" + p + "`" for p in skipped[:8])
        print("  跳过：" + shown + (" 等" if len(skipped) > 8 else ""))
    if not groups:
        print("没有命中任何固定模式。设计上的问题它查不出来，通读那几遍不能省。")
    for g in groups:
        head = "【优先·{} 处】{}".format(g["count"], g["label"]) if g["priority"] else "{}（{} 处）".format(g["label"], g["count"])
        print("\n" + head)
        for h in g["shown"]:
            print("  {:<44} {}".format("{}:{}".format(h["path"], h["line"])[:44], h["code"][:96]))
        if g["truncated"]:
            print("  ……另有 {} 处同类命中没有列出，要全部列出用 --max 0。".format(g["truncated"]))
        print("  问：" + g["question"])
    if groups:
        print("\n每一条命中都是一个待回答的问题，不是定论：确认是问题的，写明触发条件后记进评审清单；不是的，说得出为什么不是才算过。")


def main(argv=None):
    p = argparse.ArgumentParser(description="在 Git 改动的新增行里找通读代码时容易漏的固定模式。")
    p.add_argument("diff", nargs="?", default="-", help="unified diff 文件；- 或不写表示标准输入")
    p.add_argument("--repo", help="配合 --untracked：被审仓库的目录")
    p.add_argument("--untracked", action="store_true", help="把未跟踪的新文件也按整文件新增扫一遍（需要 --repo）")
    p.add_argument("--max", type=int, default=12, help="普通类每类最多列出的条数，默认 12；0 表示全部", metavar="N")
    p.add_argument("--json", action="store_true", help="输出 JSON")
    args = p.parse_args(argv)
    if args.untracked and not args.repo:
        p.error("--untracked 需要同时给 --repo <被审仓库目录>")
    if args.max < 0:
        p.error("--max 不能是负数")
    if args.diff == "-":
        text = sys.stdin.read()
    else:
        try:
            with open(args.diff, encoding="utf-8", errors="replace") as fh:
                text = fh.read()
        except OSError as e:
            print("sweeps 错误：读不了 {}：{}".format(args.diff, e), file=sys.stderr)
            return 1
    # 加了 --untracked 时空的 diff 也正常：工作区只有未跟踪的新文件时，git diff 本来就是空的。
    if not text.strip() and not args.untracked:
        print("sweeps：没有读到 diff 内容。用法示例：git diff HEAD | python3 sweeps.py", file=sys.stderr)
        return 1
    files = parse_diff(text)
    if args.untracked:
        files.update(untracked_files(args.repo))
    skipped, added_lines, hits = scan(files)
    groups = summarize(hits, args.max)
    if args.json:
        print(json.dumps({"tool": "yan-code-review/sweeps", "files_scanned": len(files) - len(skipped), "added_lines": added_lines,
                          "skipped_files": skipped, "hits": hits,
                          "by_rule": [{k: g[k] for k in ("id", "label", "priority", "count", "truncated", "question")} for g in groups]},
                         ensure_ascii=False, indent=2))
    else:
        print_human(files, skipped, added_lines, groups, args.max)
    return 0


if __name__ == "__main__":
    sys.exit(main())
