#!/usr/bin/env python3
"""往飞书群发消息，用的是群自定义机器人的 webhook。只依赖 Python 3.9 及以上的标准库。

    python3 feishu.py add <通道名> [--webhook-file <文件>] [--note <说明>]      登记一个机器人，只做一次
    python3 feishu.py secret <通道名> [--secret-file <文件>]                    机器人开了签名校验时补密钥
    python3 feishu.py send "一句话" [--tag <来源标签>] [--channel <通道名>]       发纯文本
    python3 feishu.py send --title <标题> --line "……" --level now --link <地址>|<按钮字>
    python3 feishu.py send …… --once <键> [--within 24h]                      时间窗内同一个键只发一次
    python3 feishu.py check [--channel <通道名>]                                发一条测试消息，验证链路
    python3 feishu.py channels                                                 有哪些通道

通道登记在 ~/.config/yan-feishu/channels.json，仅本人可读写；设了 XDG_CONFIG_HOME 就在它下面。webhook 和密钥不回显，也不进任何输出。

退出码：0 已送达，或按 --once 跳过；1 飞书拒收，没有送达；2 不知道送没送到；3 用法或配置有错。
退出码是 2 时不要直接重发：消息可能已经在群里了，先去看一眼。
"""
from __future__ import annotations

import argparse
import base64
import getpass
import hashlib
import hmac
import http.client
import json
import os
import re
import sys
import textwrap
import time
import urllib.error
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

TOOL = "yan-feishu"
DEFAULT_CHANNEL = "default"
TIMEOUT = 15
# 飞书的规定：一个机器人 100 次/分钟、5 次/秒，单个请求体不超过 20 KB。
BODY_LIMIT = 20_000
# 一片正文的上限，给签名和外层结构留出余量。
PIECE_LIMIT = BODY_LIMIT - 600
# 两条之间的间隔。飞书限一个机器人 5 次/秒、100 次/分钟，连发时留出余量。
GAP = 0.6
# 去重记录留这么多天，过了就清掉。
ONCE_KEEP = timedelta(days=30)

SENT, FAILED, UNKNOWN, SKIPPED = "sent", "failed", "unknown", "skipped"
EXIT = {SENT: 0, SKIPPED: 0, FAILED: 1, UNKNOWN: 2}
USAGE_EXIT = 3
HOOK_PREFIX = "https://open.feishu.cn/open-apis/bot/v2/hook/"
# --raw 自己带完整的消息体，这些选项对它不起作用（--level 有默认值，查不了有没有显式给，不列）。
RAW_IGNORES = ("text", "text_file", "tag", "foot", "title", "line", "md", "link", "at")

# 级别决定标题栏的颜色。颜色取飞书官方的语义色建议：红是异常，橙是警示，绿是完成。
LEVELS = {
    "now": ("red", "🔴"),
    "today": ("orange", "🟠"),
    "later": ("yellow", ""),
    "ok": ("green", "✅"),
    "info": ("blue", ""),
}

# 飞书拒收时回的错误码，以及各自该怎么办。
HINTS = {
    19024: "关键词校验没过：机器人设了关键词，消息里一个都没有。把关键词写进 --tag（卡片还要写进 --title）。",
    19022: "IP 白名单没过：这台机器的出口 IP 不在机器人的白名单里。到机器人的安全设置里加上它。",
    19021: "签名校验没过：密钥不对，或者这台机器的时钟和标准时间差了一小时以上。核对通道的密钥，校准时钟。",
    9499: "请求体不对：消息格式和飞书的示例不一致，或者超过了 20 KB。用了 --raw 的话，对照官方示例检查。",
    11232: "被限流了：同一个机器人超过 100 次/分钟或 5 次/秒，或者撞上了整点、半点。过一会儿再发。",
}


class Usage(Exception):
    """用法或配置有错。"""


# 路径与配置


def _root(kind: str) -> Path:
    """放配置或状态的目录。设了 XDG_CONFIG_HOME、XDG_STATE_HOME 就在它们下面，没设就是 ~/.config、~/.local/state。"""
    variable, default = {"config": ("XDG_CONFIG_HOME", ".config"), "state": ("XDG_STATE_HOME", ".local/state")}[kind]
    home = os.environ.get("YAN_FEISHU_HOME")
    if home:
        # 整体换根，布局不变。
        return Path(home).expanduser() / default / TOOL
    # XDG 的规定：变量是空的，或者不是绝对路径，都用默认位置。
    value = os.environ.get(variable) or ""
    return (Path(value) if os.path.isabs(value) else Path("~").expanduser() / default) / TOOL


def config_path() -> Path:
    return _root("config") / "channels.json"


def once_path() -> Path:
    return _root("state") / "once.json"


def read_channels() -> dict:
    path = config_path()
    if not path.exists():
        return {}
    try:
        data = json.loads(path.read_text(encoding="utf-8"))
    except ValueError as e:
        raise Usage(f"{path} 不是合法的 JSON：{e}")
    if not isinstance(data, dict):
        raise Usage(f"{path} 的顶层应该是一个对象，每个通道一项")
    return data


def write_private(path: Path, text: str) -> None:
    """原子写入，文件 600、目录 700。"""
    path.parent.mkdir(parents=True, exist_ok=True)
    os.chmod(path.parent, 0o700)
    tmp = path.with_name(path.name + ".tmp")
    fd = os.open(tmp, os.O_WRONLY | os.O_CREAT | os.O_TRUNC, 0o600)
    with os.fdopen(fd, "w", encoding="utf-8") as f:
        f.write(text)
    os.chmod(tmp, 0o600)
    os.replace(tmp, path)


def dump(data) -> str:
    return json.dumps(data, ensure_ascii=False, indent=2) + "\n"


def channel(name: str) -> dict:
    """取通道。环境变量 YAN_FEISHU_WEBHOOK 设了，就临时发到它指的机器人。"""
    hook = os.environ.get("YAN_FEISHU_WEBHOOK")
    channels = read_channels()
    if name not in channels and not hook:
        known = "、".join(sorted(channels)) or "一个都没有"
        raise Usage(f"没有叫「{name}」的通道（已登记：{known}）。先运行 add 登记。")
    ch = dict(channels.get(name) or {})
    if hook:
        ch["webhook"] = hook
        if os.environ.get("YAN_FEISHU_SECRET"):
            ch["secret"] = os.environ["YAN_FEISHU_SECRET"]
    if not str(ch.get("webhook") or "").startswith(("http://", "https://")):
        raise Usage(f"通道「{name}」的 webhook 地址不对，重新运行 add。")
    return ch


def mask(url: str) -> str:
    """输出里写 webhook，只留末四位。"""
    if url.startswith(HOOK_PREFIX):
        return HOOK_PREFIX + "…" + url[-4:]
    return re.sub(r"^(https?://[^/]+/.*/?).*(.{4})$", r"\1…\2", url)


# 签名与请求体


def sign(timestamp: int, secret: str) -> str:
    """飞书规定的算法：timestamp、换行、密钥拼成一串做 HMAC 的 key，对空字符串签名，再 base64。

    key 是拼接后的那一串，不是密钥本身；反过来算（密钥做 key、拼接串做消息）签名对不上。
    """
    string_to_sign = f"{timestamp}\n{secret}"
    digest = hmac.new(string_to_sign.encode("utf-8"), digestmod=hashlib.sha256).digest()
    return base64.b64encode(digest).decode("ascii")


def encode(message: dict, secret: "str | None" = None) -> bytes:
    """消息体。机器人开了签名校验时，timestamp 和 sign 放在请求体顶层，和 msg_type 平级。"""
    if secret:
        timestamp = int(time.time())
        message = {"timestamp": str(timestamp), "sign": sign(timestamp, secret), **message}
    body = json.dumps(message, ensure_ascii=False, separators=(",", ":")).encode("utf-8")
    if len(body) > BODY_LIMIT:
        raise Usage(f"消息体 {len(body)} 字节，超过飞书的 20 KB 上限。精简内容，或者改发纯文本（会自动分段）。")
    return body


# 发送与判定


class _NoRedirect(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        return None


_opener = urllib.request.build_opener(_NoRedirect)


def post(url: str, body: bytes, timeout: float):
    """发一次请求，返回 (HTTP 状态码, 应答正文, 异常)。网络错误时状态码是 None。不跟随重定向。"""
    req = urllib.request.Request(url, data=body, headers={"Content-Type": "application/json"}, method="POST")
    try:
        with _opener.open(req, timeout=timeout) as resp:
            return resp.status, resp.read(65536), None
    except urllib.error.HTTPError as e:
        return e.code, e.read(65536), None
    except (urllib.error.URLError, http.client.HTTPException, OSError) as e:
        return None, b"", e


def classify(status: "int | None", body: bytes, error: "BaseException | None"):
    """把一次请求的结果归成三种，返回 (状态, 飞书的 code, 说明)。

    sent：飞书回了 code=0，消息已经进了群。
    failed：飞书明确拒收，或者 HTTP 4xx。没有送达，原样再发还是这个结果。
    unknown：超时、断连、5xx，或者 HTTP 通了但回的不是飞书的应答（代理顶替时会这样）。可能已经送达。
    """
    if error is not None:
        return UNKNOWN, None, f"网络错误：{error}"
    code = msg = None
    try:
        data = json.loads(body.decode("utf-8")) if body else None
    except (ValueError, UnicodeDecodeError):
        data = None
    if isinstance(data, dict):
        # 新版应答用 code、msg；StatusCode、StatusMessage 是兼容旧逻辑的冗余字段。
        code = data["code"] if "code" in data else data.get("StatusCode")
        msg = data.get("msg") or data.get("StatusMessage")
        if isinstance(code, str) and code.lstrip("-").isdigit():
            code = int(code)
    if status is not None and 200 <= status < 300:
        if isinstance(code, int) and not isinstance(code, bool):
            return (SENT if code == 0 else FAILED), code, msg
        shown = body[:120].decode("utf-8", "replace").strip() or "（空）"
        return UNKNOWN, None, f"HTTP {status}，但回的不是飞书的应答：{shown}"
    if status is not None and 400 <= status < 500:
        return FAILED, code, msg or f"HTTP {status}"
    return UNKNOWN, code, msg or (f"HTTP {status}" if status is not None else "没有应答")


def deliver(url: str, body: bytes, timeout: float = TIMEOUT):
    return classify(*post(url, body, timeout))


# 去重


def parse_within(raw: str) -> timedelta:
    m = re.fullmatch(r"\s*(\d+(?:\.\d+)?)\s*([smhd]?)\s*", raw)
    if not m:
        raise Usage(f"看不懂时间窗「{raw}」，写成 90m、6h、7d 这样")
    return timedelta(seconds=float(m.group(1)) * {"s": 1, "m": 60, "h": 3600, "d": 86400}[m.group(2) or "h"])


def load_once() -> dict:
    try:
        data = json.loads(once_path().read_text(encoding="utf-8"))
    except (OSError, ValueError):
        return {}
    return data if isinstance(data, dict) else {}


def last_sent(key: str) -> "datetime | None":
    """这个键上一次送达的时间。记录坏了、读不了，都当作没发过。"""
    raw = load_once().get(key)
    try:
        return datetime.fromisoformat(str(raw.get("at"))) if isinstance(raw, dict) else None
    except (TypeError, ValueError):
        return None


def mark_sent(key: str, now: datetime) -> None:
    """只有送达了才记。被拒收和不知道送没送到都不记，下一轮还会再试。"""
    records = load_once()
    records[key] = {"at": now.astimezone(timezone.utc).isoformat()}
    for old in [k for k, v in records.items() if not isinstance(v, dict) or _older_than(v, now, ONCE_KEEP)]:
        records.pop(old, None)
    write_private(once_path(), dump(records))


def _older_than(record: dict, now: datetime, span: timedelta) -> bool:
    try:
        return now - datetime.fromisoformat(str(record.get("at"))) > span
    except (TypeError, ValueError):
        return True


# 消息


def quoted_bytes(text: str) -> int:
    """这段文字作为 JSON 字符串值在请求体里占的字节数，不含两头的引号。"""
    return len(json.dumps(text, ensure_ascii=False).encode("utf-8")) - 2


def split_text(text: str, room: int) -> "list[str]":
    """把文字切成几片，每片放进请求体不超过 room 字节，尽量在换行处切。按顺序拼回去和原文一样。"""
    pieces, rest = [], text
    while quoted_bytes(rest) > room:
        end, size = 0, 0
        for ch in rest:
            size += quoted_bytes(ch)
            if size > room:
                break
            end += len(ch)
        end = max(end, 1)
        cut = rest.rfind("\n", 0, end)
        cut = cut + 1 if cut > 0 else end
        pieces.append(rest[:cut])
        rest = rest[cut:]
    pieces.append(rest)
    return pieces


def tag_prefix(tag: "str | None", level: "str | None") -> str:
    mark = LEVELS[level][1] if level else ""
    return (f"【{tag}】" if tag else "") + (f"{mark} " if mark else "")


def text_bodies(text: str, ch: dict, *, tag=None, foot=None, level=None, at=()) -> "list[bytes]":
    """纯文本。长了分段，每段开头都带上标签，机器人按关键词过滤时每段都能过。"""
    prefix = tag_prefix(tag, level)
    heads = "".join(f'<at user_id="{who}"></at>' for who in at)
    room = PIECE_LIMIT - quoted_bytes(prefix) - quoted_bytes(heads) - quoted_bytes(foot or "")
    pieces = split_text(text, room)
    bodies = []
    for i, piece in enumerate(pieces):
        content = prefix + (heads if i == 0 else "") + piece
        if foot and i == len(pieces) - 1:
            content += f"\n{foot}"
        bodies.append(encode({"msg_type": "text", "content": {"text": content}}, ch.get("secret")))
    return bodies


def card_body(title: str, ch: dict, *, lines=(), mds=(), links=(), level="info", tag=None, at=()) -> bytes:
    """卡片（JSON 2.0）。--line 走普通文本组件，按字面显示；--md 走富文本，按 markdown 渲染。"""
    color, mark = LEVELS[level]
    header = {"title": {"tag": "plain_text", "content": f"{mark} {title}".strip()}, "template": color}
    if tag:
        header["subtitle"] = {"tag": "plain_text", "content": tag}
    elements = [{"tag": "markdown", "content": f"<at id={who}></at>"} for who in at]
    elements += [{"tag": "div", "text": {"tag": "plain_text", "content": line}} for line in lines]
    elements += [{"tag": "markdown", "content": md} for md in mds]
    if links:
        # 第一个链接是主按钮，其余是次按钮。
        elements.append({"tag": "hr"})
        elements.append({
            "tag": "column_set", "horizontal_spacing": "8px",
            "columns": [
                {"tag": "column", "width": "auto", "elements": [{
                    "tag": "button", "text": {"tag": "plain_text", "content": label},
                    "type": "primary" if i == 0 else "default",
                    "behaviors": [{"type": "open_url", "default_url": url}],
                }]}
                for i, (url, label) in enumerate(links)
            ],
        })
    card = {"schema": "2.0", "header": header, "body": {"elements": elements}}
    return encode({"msg_type": "interactive", "card": card}, ch.get("secret"))


def parse_link(raw: str) -> "tuple[str, str]":
    """--link <地址>|<按钮字>。没给按钮字，用域名。"""
    url, _, label = raw.partition("|")
    url = url.strip()
    if not re.match(r"https?://", url):
        raise Usage(f"链接「{raw}」要以 http:// 或 https:// 开头，飞书只认这两种")
    label = label.strip() or re.sub(r"^https?://([^/]+).*$", r"\1", url)
    return url, label


def guard_keyword(ch: dict, name: str, texts) -> None:
    """通道登记了关键词时先自查：飞书只认 text 和 title 这类字段里的关键词，没有就直接拒收。"""
    keyword = str(ch.get("keyword") or "")
    if keyword and not any(keyword in t for t in texts):
        raise Usage(f"通道「{name}」设了关键词「{keyword}」，消息里没有它。用 --tag 把它带上；卡片还要写进 --title。")


# 发送


def emit(bodies: "list[bytes]", ch: dict, *, name: str, dry_run: bool, as_json: bool, timeout: float) -> dict:
    """逐条发送，返回结果。中途停了就停在那里，已经送出去的条数记在 pieces 里。"""
    if dry_run:
        shown = [json.loads(body.decode("utf-8")) for body in bodies]
        if as_json:
            print(json.dumps({"status": "dry-run", "channel": name, "webhook": mask(ch["webhook"]), "bodies": shown},
                             ensure_ascii=False))
        else:
            for body in shown:
                print(dump(body), end="")
            print(f"{TOOL}: dry-run，{len(shown)} 条消息会发到 {mask(ch['webhook'])}，上面是请求体")
        return {"status": "dry-run", "channel": name, "pieces": len(bodies)}

    result = {"status": SENT, "channel": name, "pieces": 0, "code": 0, "msg": "success"}
    for i, body in enumerate(bodies):
        if i:
            time.sleep(GAP)
        status, code, note = deliver(ch["webhook"], body, timeout)
        if status != SENT:
            if i:
                note = f"第 {i + 1} 条没送成，前面 {i} 条已送达。{note}"
            result.update(status=status, code=code, msg=note if status == FAILED else None, detail=note)
            break
        result["pieces"] += 1
    if as_json:
        print(json.dumps(result, ensure_ascii=False))
    else:
        print(describe(result))
    return result


def describe(result: dict) -> str:
    name = result["channel"]
    if result["status"] == SENT:
        return f"{TOOL}: sent 通道「{name}」，{result['pieces']} 条已送达"
    if result["status"] == FAILED:
        hint = HINTS.get(result["code"], "这是飞书拒收的应答，原样再发还是这个结果。")
        return f"{TOOL}: failed 通道「{name}」，飞书拒收：code={result['code']} {result['msg'] or ''}。{hint}"
    return f"{TOOL}: unknown 通道「{name}」，不知道送没送到：{result['detail']}。可能已经在群里了，先去看一眼，不要直接重发。"


def read_text(args) -> str:
    """纯文本正文。文件和标准输入都去掉末尾的换行：编辑器保存时带的那个不该发进群里。"""
    if args.text:
        return args.text
    if args.text_file:
        return _read_file(args.text_file).rstrip("\n")
    if sys.stdin.isatty():
        raise Usage("没有正文。把一句话放在位置参数里，或者用 --text-file、--raw")
    return sys.stdin.read().rstrip("\n")


def _read_file(raw: str) -> str:
    try:
        return Path(raw).expanduser().read_text(encoding="utf-8")
    except (OSError, ValueError) as e:
        raise Usage(f"读不了 {raw}：{e}")


def cmd_send(args) -> int:
    given = [x for x in (args.text, args.text_file, args.raw) if x]
    if len(given) > 1:
        raise Usage("正文只能给一处：位置参数、--text-file、--raw 选一个")
    ch = channel(args.channel)
    as_card = bool(args.title or args.line or args.md or args.link)

    if args.raw:
        # --raw 自己带完整的消息体，其余选项对它不起作用。静默忽略会让人以为发了卡片。
        extra = ["位置参数" if n == "text" else "--" + n.replace("_", "-") for n in RAW_IGNORES if getattr(args, n)]
        if extra:
            raise Usage(f"--raw 自己带完整的消息体，这些选项对它不起作用：{'、'.join(extra)}")
        raw = sys.stdin.read() if args.raw == "-" else _read_file(args.raw)
        try:
            message = json.loads(raw)
        except ValueError as e:
            raise Usage(f"--raw 的内容不是合法的 JSON：{e}")
        if not isinstance(message, dict):
            raise Usage("--raw 的内容应该是一个 JSON 对象")
        bodies = [encode(message, ch.get("secret"))]
    elif as_card:
        if not args.title:
            raise Usage("卡片要有标题：--title \"一句话说清是什么事\"")
        bodies = [card_body(args.title, ch, lines=args.line, mds=args.md, links=[parse_link(x) for x in args.link],
                            level=args.level, tag=args.tag, at=args.at)]
        guard_keyword(ch, args.channel, [f"{args.title} {args.tag or ''}"])
    else:
        text = read_text(args)
        if not text.strip():
            raise Usage("正文是空的")
        bodies = text_bodies(text, ch, tag=args.tag, foot=args.foot, level=args.level, at=args.at)
        guard_keyword(ch, args.channel, [json.loads(b.decode("utf-8"))["content"]["text"] for b in bodies])

    key, within = None, None
    if args.once:
        key, within = f"{args.channel}/{args.once}", parse_within(args.within)
    now = datetime.now(timezone.utc)
    if key and not args.dry_run:
        ago = last_sent(key)
        if ago and now - ago < within:
            if args.json:
                print(json.dumps({"status": SKIPPED, "channel": args.channel, "pieces": 0, "key": args.once}, ensure_ascii=False))
            else:
                print(f"{TOOL}: skipped 通道「{args.channel}」的「{args.once}」{human_ago(now - ago)}发过，{args.within} 内不重发")
            return 0
    result = emit(bodies, ch, name=args.channel, dry_run=args.dry_run, as_json=args.json, timeout=args.timeout)
    if key and result["status"] == SENT:
        try:
            mark_sent(key, now)
        except OSError as e:
            # 消息已经进了群，只是去重没记上。不改结果，也不当成发送失败。
            print(f"{TOOL}: 去重记录没写成（{e}），下一条同样的提醒还会再发", file=sys.stderr)
    return EXIT.get(result["status"], 0)


def human_ago(delta: timedelta) -> str:
    minutes = int(delta.total_seconds() // 60)
    if minutes < 1:
        return "刚才"
    if minutes < 60:
        return f"{minutes} 分钟前"
    if delta < timedelta(hours=24):
        return f"{delta.total_seconds() / 3600:.0f} 小时前"
    return f"{delta.total_seconds() / 86400:.0f} 天前"


def cmd_check(args) -> int:
    ch = channel(args.channel)
    stamp = datetime.now().astimezone().strftime("%Y-%m-%d %H:%M")
    text = f"链路测试：通道「{args.channel}」，{stamp} 发出。收到这条，说明这个通道能用。"
    result = emit(text_bodies(text, ch, tag=TOOL), ch, name=args.channel, dry_run=args.dry_run, as_json=args.json,
                  timeout=args.timeout)
    return EXIT.get(result["status"], 0)


# 登记通道


def first_line(raw: str) -> str:
    for line in raw.splitlines():
        if line.strip():
            return line.strip()
    return ""


def read_source(path: str, prompt: str) -> str:
    """--xxx-file 给了就读文件的第一行；没给时，终端里不回显地粘贴，管道里读第一行。"""
    if path:
        return first_line(_read_file(path))
    if sys.stdin.isatty():
        return getpass.getpass(prompt).strip()
    return first_line(sys.stdin.read())


def cmd_add(args) -> int:
    hook = read_source(args.webhook_file, "粘贴 webhook 地址（不回显）：")
    if not hook.startswith(("http://", "https://")):
        raise Usage("webhook 地址应该以 http:// 或 https:// 开头")
    channels = read_channels()
    ch = dict(channels.get(args.name) or {})
    ch["webhook"] = hook
    # 同名通道再 add 是更新地址，已有的密钥和说明保留。
    if args.secret_file or sys.stdin.isatty():
        secret = read_source(args.secret_file, "签名密钥，机器人没开签名校验就直接回车（不回显）：")
        if secret:
            ch["secret"] = secret
    if args.note:
        ch["note"] = args.note
    channels[args.name] = ch
    write_private(config_path(), dump(channels))
    line = f"{TOOL}: 已登记通道「{args.name}」→ {mask(hook)}"
    if not ch.get("secret"):
        line += "。没有设密钥；机器人开了签名校验的话，运行 secret 补上"
    if not hook.startswith(HOOK_PREFIX):
        line += "。这不是 open.feishu.cn 的地址，私有化部署没问题，贴错了就重新 add"
    print(line)
    return 0


def cmd_secret(args) -> int:
    channels = read_channels()
    if args.name not in channels:
        raise Usage(f"没有叫「{args.name}」的通道，先运行 add")
    secret = read_source(args.secret_file, "签名密钥（不回显）：")
    if not secret:
        raise Usage("密钥是空的")
    channels[args.name]["secret"] = secret
    write_private(config_path(), dump(channels))
    print(f"{TOOL}: 已给通道「{args.name}」设上签名密钥")
    return 0


def cmd_channels(args) -> int:
    channels = read_channels()
    if not channels:
        print(f"{TOOL}: 还没有登记通道，运行 add <通道名> 登记一个")
        return 0
    for name, ch in sorted(channels.items()):
        parts = [f"{name:<20}", mask(str(ch.get("webhook", ""))), "签名：开" if ch.get("secret") else "签名：关"]
        if ch.get("note"):
            parts.append(str(ch["note"]))
        print("  ".join(parts))
    return 0


# 入口


class _Parser(argparse.ArgumentParser):
    def error(self, message):
        # argparse 自己的用法错误默认退出码是 2，和「不知道送没送到」撞了，统一成用法错误的 3。
        raise Usage(f"{self.prog}: {message}")


def build_parser() -> argparse.ArgumentParser:
    p = _Parser(prog="feishu.py", description="往飞书群发消息（群自定义机器人的 webhook）。")
    sub = p.add_subparsers(dest="cmd", required=True)

    a = sub.add_parser("add", help="登记一个通道")
    a.add_argument("name", help="通道名，例如 default、alert、ops")
    a.add_argument("--webhook-file", help="从这个文件读 webhook 地址（取第一行）")
    a.add_argument("--secret-file", help="从这个文件读签名密钥（取第一行）")
    a.add_argument("--note", help="这个机器人是哪个群，只给人看")
    a.set_defaults(func=cmd_add)

    s = sub.add_parser("secret", help="给通道补签名密钥")
    s.add_argument("name")
    s.add_argument("--secret-file")
    s.set_defaults(func=cmd_secret)

    c = sub.add_parser("channels", help="有哪些通道")
    c.set_defaults(func=cmd_channels)

    d = sub.add_parser("send", help="发消息", formatter_class=argparse.RawDescriptionHelpFormatter, epilog=textwrap.dedent("""\
        例子：
          feishu.py send "每日备份失败了：磁盘空间不足" --tag 每日备份 --once backup-failed
          feishu.py send --title "夜间构建失败了" --level today --line "凌晨 2 点的构建没通过，没有产出新镜像" \\
              --line "你需要：看一下构建记录里失败的 3 个测试" --link "https://ci.example.com/build/4821|构建记录"
    """))
    d.add_argument("text", nargs="?", help="纯文本正文；不给就读标准输入")
    d.add_argument("--text-file", help="纯文本正文从这个文件读")
    d.add_argument("--raw", help="发一份完整的消息体 JSON（文件路径，- 表示标准输入），用于富文本、图片、群名片")
    d.add_argument("--channel", default=os.environ.get("YAN_FEISHU_CHANNEL") or DEFAULT_CHANNEL, help="通道名（默认 default）")
    d.add_argument("--tag", help="来源标签，写在开头：【标签】。机器人按关键词过滤时，关键词放这里")
    d.add_argument("--foot", help="附注，接在正文最后一段的下一行，例如“—— 自动提醒，详情看备份日志”")
    d.add_argument("--title", help="卡片标题。给了它就发卡片")
    d.add_argument("--line", action="append", default=[], help="卡片正文的一段，按字面显示。可重复")
    d.add_argument("--md", action="append", default=[], help="卡片正文的一段，按 markdown 渲染。可重复")
    d.add_argument("--link", action="append", default=[], metavar="地址|按钮字", help="卡片底部的按钮。可重复，第一个是主按钮")
    d.add_argument("--level", choices=sorted(LEVELS), default="info",
                   help="提醒的级别，决定标题栏颜色：now 红、today 橙、later 黄、ok 绿、info 蓝（默认）")
    d.add_argument("--at", action="append", default=[], metavar="OPEN_ID", help="@ 某个人，填 open_id 或 user_id；all 是 @所有人")
    d.add_argument("--once", help="去重的键。同一个键在 --within 的时间里只发一次")
    d.add_argument("--within", default="24h", help="去重的时间窗，默认 24h；写成 90m、6h、7d")
    d.add_argument("--dry-run", action="store_true", help="只打印请求体，不发")
    d.add_argument("--json", action="store_true", help="结果输出成一行 JSON")
    d.add_argument("--timeout", type=float, default=TIMEOUT, help="单次请求的超时秒数，默认 15")
    d.set_defaults(func=cmd_send)

    k = sub.add_parser("check", help="发一条测试消息，验证链路")
    k.add_argument("--channel", default=os.environ.get("YAN_FEISHU_CHANNEL") or DEFAULT_CHANNEL)
    k.add_argument("--dry-run", action="store_true", help="只打印请求体，不发")
    k.add_argument("--json", action="store_true")
    k.add_argument("--timeout", type=float, default=TIMEOUT)
    k.set_defaults(func=cmd_check)
    return p


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8")
    try:
        args = build_parser().parse_args(argv)
        return args.func(args)
    except Usage as e:
        print(f"{TOOL}: error {e}", file=sys.stderr)
        return USAGE_EXIT
    except OSError as e:
        # 读不了、写不了配置文件这一类，归到用法和配置错误。
        print(f"{TOOL}: error 读写文件失败：{e}", file=sys.stderr)
        return USAGE_EXIT
    except KeyboardInterrupt:
        return 130


if __name__ == "__main__":
    sys.exit(main())
