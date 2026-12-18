#!/usr/bin/env python3
"""feishu.py 的回归测试：python3 tests/test_feishu.py，或在技能目录下 python3 -m unittest discover -s tests。

全程用本地起的一个假 webhook，不碰真实的机器人。签名的标准答案取自飞书官方文档里的 Python 示例。
"""
import base64
import hashlib
import http.server
import importlib.util
import json
import os
import shutil
import stat
import subprocess
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "feishu.py")

spec = importlib.util.spec_from_file_location("feishu", SCRIPT)
feishu = importlib.util.module_from_spec(spec)
spec.loader.exec_module(feishu)

SECRET = "demo-secret-密钥"
HOOK = "https://open.feishu.cn/open-apis/bot/v2/hook/01234567-89ab-cdef-0123-456789abcdef"


def official_gen_sign(timestamp, secret):
    """飞书官方文档里的 Python 示例，逐字照抄，当标准答案。"""
    import hashlib
    import base64
    import hmac
    string_to_sign = '{}\n{}'.format(timestamp, secret)
    hmac_code = hmac.new(string_to_sign.encode("utf-8"), digestmod=hashlib.sha256).digest()
    sign = base64.b64encode(hmac_code).decode('utf-8')
    return sign


def manual_hmac_sha256(key, msg):
    """不借助 hmac 模块，按定义手算一遍 HMAC。"""
    if len(key) > 64:
        key = hashlib.sha256(key).digest()
    key = key.ljust(64, b"\0")
    inner = hashlib.sha256(bytes(b ^ 0x36 for b in key) + msg).digest()
    return hashlib.sha256(bytes(b ^ 0x5C for b in key) + inner).digest()


class FakeFeishu(http.server.ThreadingHTTPServer):
    """假的飞书 webhook。按路径决定怎么应答，收到的请求都记在 requests 里。"""

    def __init__(self):
        super().__init__(("127.0.0.1", 0), Handler)
        self.requests = []
        self.hits = {}
        self.thread = threading.Thread(target=self.serve_forever, daemon=True)
        self.thread.start()

    def url(self, route):
        return f"http://127.0.0.1:{self.server_address[1]}{route}"

    def close(self):
        self.shutdown()
        self.server_close()


class Handler(http.server.BaseHTTPRequestHandler):
    def do_POST(self):
        body = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        self.server.requests.append({"path": self.path, "body": body, "type": self.headers.get("Content-Type")})
        route = self.path
        self.server.hits[route] = self.server.hits.get(route, 0) + 1
        if route == "/ok":
            return self.reply(200, {"StatusCode": 0, "StatusMessage": "success", "code": 0, "data": {}, "msg": "success"})
        if route == "/legacy":
            return self.reply(200, {"StatusCode": 0, "StatusMessage": "success"})
        if route == "/keyword":
            return self.reply(200, {"code": 19024, "msg": "Key Words Not Found"})
        if route == "/flaky":
            # 第一条收下，第二条拒收：用来看中途失败时怎么报告。
            if self.server.hits[route] == 1:
                return self.reply(200, {"code": 0, "msg": "success"})
            return self.reply(200, {"code": 19024, "msg": "Key Words Not Found"})
        if route == "/sign":
            # 像飞书一样验签：timestamp 和 sign 在请求体顶层，签名不对回 19021。
            data = json.loads(body)
            if data.get("sign") == official_gen_sign(data.get("timestamp"), SECRET):
                return self.reply(200, {"code": 0, "msg": "success", "data": {}})
            return self.reply(200, {"code": 19021, "msg": "sign match fail or timestamp is not within one hour from current time"})
        if route == "/html":
            return self.reply_raw(200, b"<html>gateway</html>", "text/html")
        if route == "/empty":
            return self.reply_raw(200, b"{}", "application/json")
        if route == "/bad":
            return self.reply(400, {"code": 9499, "msg": "Bad Request", "data": {}})
        if route == "/down":
            return self.reply(502, {"code": 99991400, "msg": "gateway error"})
        if route == "/redirect":
            self.send_response(302)
            self.send_header("Location", "/ok")
            self.end_headers()
            return
        if route == "/slow":
            time.sleep(1.2)
            try:
                return self.reply(200, {"code": 0, "msg": "success"})
            except OSError:
                return  # 客户端早就超时走了
        return self.reply(404, {"code": 9499, "msg": "Bad Request"})

    def reply(self, status, data):
        self.reply_raw(status, json.dumps(data).encode("utf-8"), "application/json")

    def reply_raw(self, status, raw, kind):
        self.send_response(status)
        self.send_header("Content-Type", kind)
        self.send_header("Content-Length", str(len(raw)))
        self.end_headers()
        self.wfile.write(raw)

    def log_message(self, *args):
        pass


class SignTests(unittest.TestCase):
    def test_matches_official_example(self):
        for secret in ("demo", SECRET):
            for timestamp in (1599360473, 1766000000):
                self.assertEqual(feishu.sign(timestamp, secret), official_gen_sign(timestamp, secret))

    def test_key_is_timestamp_and_secret_message_is_empty(self):
        # 按定义手算：key 是「timestamp\nsecret」，被签名的内容是空串。
        expected = base64.b64encode(manual_hmac_sha256(b"1599360473\ndemo", b"")).decode()
        self.assertEqual(feishu.sign(1599360473, "demo"), expected)

    def test_secret_as_key_gives_another_signature(self):
        # 密钥做 key、拼接串做消息，是另一种算法，飞书不认。这里只断言两者确实不同。
        other = base64.b64encode(manual_hmac_sha256(b"demo", b"1599360473\ndemo")).decode()
        self.assertNotEqual(feishu.sign(1599360473, "demo"), other)


class EncodeTests(unittest.TestCase):
    def test_signed_body_puts_timestamp_and_sign_at_top_level(self):
        with mock.patch.object(feishu.time, "time", return_value=1599360473.5):
            body = json.loads(feishu.encode({"msg_type": "text", "content": {"text": "hi"}}, "demo"))
        self.assertEqual(body["timestamp"], "1599360473")
        self.assertEqual(body["sign"], official_gen_sign(1599360473, "demo"))
        self.assertEqual(body["msg_type"], "text")

    def test_unsigned_body(self):
        body = json.loads(feishu.encode({"msg_type": "text", "content": {"text": "hi"}}))
        self.assertNotIn("timestamp", body)
        self.assertNotIn("sign", body)

    def test_chinese_is_sent_as_utf8(self):
        body = feishu.encode({"msg_type": "text", "content": {"text": "每日备份"}})
        self.assertIn("每日备份".encode("utf-8"), body)
        self.assertNotIn(b"\\u", body)

    def test_body_over_20kb_is_refused_before_sending(self):
        with self.assertRaises(feishu.Usage):
            feishu.encode({"msg_type": "interactive", "card": {"schema": "2.0", "body": {"elements": [
                {"tag": "markdown", "content": "字" * 8000}]}}})


class ClassifyTests(unittest.TestCase):
    def sent(self, body):
        status, code, _ = feishu.classify(200, body, None)
        self.assertEqual((status, code), (feishu.SENT, 0))

    def test_success_shapes(self):
        self.sent(b'{"code":0,"msg":"success","data":{}}')
        self.sent(b'{"StatusCode":0,"StatusMessage":"success","code":0,"data":{},"msg":"success"}')
        self.sent(b'{"StatusCode":0,"StatusMessage":"success"}')  # 只有旧字段
        self.sent(b'{"code":"0","msg":"success"}')  # code 是字符串

    def test_feishu_refusal_is_failed(self):
        status, code, msg = feishu.classify(200, b'{"code":19024,"msg":"Key Words Not Found"}', None)
        self.assertEqual((status, code, msg), (feishu.FAILED, 19024, "Key Words Not Found"))

    def test_http_4xx_is_failed(self):
        status, code, _ = feishu.classify(400, b'{"code":9499,"msg":"Bad Request"}', None)
        self.assertEqual((status, code), (feishu.FAILED, 9499))
        status, code, msg = feishu.classify(403, b"forbidden", None)
        self.assertEqual((status, code, msg), (feishu.FAILED, None, "HTTP 403"))

    def test_network_error_is_unknown(self):
        status, code, note = feishu.classify(None, b"", TimeoutError("timed out"))
        self.assertEqual((status, code), (feishu.UNKNOWN, None))
        self.assertIn("timed out", note)

    def test_5xx_is_unknown(self):
        status, _, _ = feishu.classify(502, b"<html>bad gateway</html>", None)
        self.assertEqual(status, feishu.UNKNOWN)

    def test_2xx_without_feishu_answer_is_unknown(self):
        # HTTP 通了，但回的是代理的页面、空 JSON、空正文：不知道送没送到。
        for body in (b"<html>gateway</html>", b"{}", b"", b"null", b'{"code":true}'):
            with self.subTest(body=body):
                status, code, _ = feishu.classify(200, body, None)
                self.assertEqual((status, code), (feishu.UNKNOWN, None))


class SplitTests(unittest.TestCase):
    def setUp(self):
        self.room = 200

    def check(self, text):
        pieces = feishu.split_text(text, self.room)
        self.assertEqual("".join(pieces), text)
        for piece in pieces[:-1]:
            self.assertLessEqual(feishu.quoted_bytes(piece), self.room)
        return pieces

    def test_short_text_is_one_piece(self):
        self.assertEqual(self.check("一句话\n第二行"), ["一句话\n第二行"])

    def test_cuts_after_a_newline(self):
        text = "\n".join(f"第{i}行" + "字" * 30 for i in range(20))
        pieces = self.check(text)
        self.assertGreater(len(pieces), 1)
        for piece in pieces[:-1]:
            self.assertTrue(piece.endswith("\n"))

    def test_long_line_without_newline_still_splits(self):
        pieces = self.check("a" * 997)
        self.assertGreater(len(pieces), 1)

    def test_counts_bytes_not_characters(self):
        # 中文一个字三个字节，还要算上 JSON 转义。
        text = '引号"反斜杠\\换行\n' * 60
        self.check(text)

    def test_escaped_characters_counted_in_bytes(self):
        self.assertEqual(feishu.quoted_bytes('"'), 2)
        self.assertEqual(feishu.quoted_bytes("中"), 3)
        self.assertEqual(feishu.quoted_bytes(""), 0)


class MessageTests(unittest.TestCase):
    def test_text_pieces_each_carry_the_tag_and_the_foot_only_once(self):
        text = "\n".join(f"第{i}行" + "字" * 200 for i in range(80))
        bodies = feishu.text_bodies(text, {}, tag="每日备份", foot="详情看备份日志", level="now")
        self.assertGreater(len(bodies), 1)
        texts = [json.loads(b)["content"]["text"] for b in bodies]
        for t in texts:
            self.assertTrue(t.startswith("【每日备份】🔴 "))
        for t in texts[:-1]:
            self.assertNotIn("详情看备份日志", t)
        self.assertTrue(texts[-1].endswith("详情看备份日志"))

    def test_text_at_goes_first(self):
        body = json.loads(feishu.text_bodies("看一下", {}, at=["ou_abc"])[0])
        self.assertEqual(body["content"]["text"], '<at user_id="ou_abc"></at>看一下')

    def test_card_structure(self):
        ch = {}
        card = json.loads(feishu.card_body("夜间构建失败了", ch, lines=["凌晨的构建没通过"], mds=["**bold**"],
                                           links=[("https://example.com/a", "详情"), ("https://example.com/b", "原文")],
                                           level="today", tag="每日备份", at=["ou_abc"]))
        self.assertEqual((card["msg_type"], card["card"]["schema"]), ("interactive", "2.0"))
        header = card["card"]["header"]
        self.assertEqual(header["title"], {"tag": "plain_text", "content": "🟠 夜间构建失败了"})
        self.assertEqual((header["template"], header["subtitle"]["content"]), ("orange", "每日备份"))
        kinds = [e["tag"] for e in card["card"]["body"]["elements"]]
        self.assertEqual(kinds, ["markdown", "div", "markdown", "hr", "column_set"])
        elements = card["card"]["body"]["elements"]
        self.assertEqual(elements[0]["content"], "<at id=ou_abc></at>")
        self.assertEqual(elements[1]["text"], {"tag": "plain_text", "content": "凌晨的构建没通过"})
        buttons = [c["elements"][0] for c in elements[-1]["columns"]]
        self.assertEqual([(b["type"], b["behaviors"][0]["default_url"]) for b in buttons],
                         [("primary", "https://example.com/a"), ("default", "https://example.com/b")])

    def test_levels(self):
        self.assertEqual(feishu.LEVELS["now"], ("red", "🔴"))
        self.assertEqual(feishu.LEVELS["ok"], ("green", "✅"))
        self.assertEqual(feishu.tag_prefix(None, "info"), "")
        self.assertEqual(feishu.tag_prefix("备份", "info"), "【备份】")

    def test_literal_line_keeps_markdown_characters(self):
        # --line 走普通文本组件，路径和星号原样放着，不转义。
        card = json.loads(feishu.card_body("t", {}, lines=["~/.config/a_b/*.ts ** 不是粗体"]))
        self.assertEqual(card["card"]["body"]["elements"][0]["text"]["content"], "~/.config/a_b/*.ts ** 不是粗体")

    def test_parse_link(self):
        self.assertEqual(feishu.parse_link("https://example.com/x|详情"), ("https://example.com/x", "详情"))
        self.assertEqual(feishu.parse_link("https://example.com/x"), ("https://example.com/x", "example.com"))
        with self.assertRaises(feishu.Usage):
            feishu.parse_link("example.com/x")


class OnceTests(unittest.TestCase):
    def test_parse_within(self):
        self.assertEqual(feishu.parse_within("24h"), timedelta(hours=24))
        self.assertEqual(feishu.parse_within("90m"), timedelta(minutes=90))
        self.assertEqual(feishu.parse_within("7d"), timedelta(days=7))
        self.assertEqual(feishu.parse_within("6"), timedelta(hours=6))
        with self.assertRaises(feishu.Usage):
            feishu.parse_within("明天")

    def test_only_a_delivered_message_is_remembered(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"YAN_FEISHU_HOME": home}):
            now = datetime.now(timezone.utc)
            self.assertIsNone(feishu.last_sent("default/backup"))
            feishu.mark_sent("default/backup", now)
            ago = feishu.last_sent("default/backup")
            self.assertLess(now - ago, timedelta(seconds=1))

    def test_old_records_are_dropped(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"YAN_FEISHU_HOME": home}):
            now = datetime.now(timezone.utc)
            feishu.mark_sent("default/old", now - timedelta(days=40))
            feishu.mark_sent("default/new", now)
            self.assertIsNone(feishu.last_sent("default/old"))
            self.assertIsNotNone(feishu.last_sent("default/new"))

    def test_broken_state_counts_as_never_sent(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"YAN_FEISHU_HOME": home}):
            feishu.once_path().parent.mkdir(parents=True)
            feishu.once_path().write_text("{not json", encoding="utf-8")
            self.assertIsNone(feishu.last_sent("default/x"))


class ChannelTests(unittest.TestCase):
    def test_file_is_private_and_secret_never_shows(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"YAN_FEISHU_HOME": home}):
            feishu.write_private(feishu.config_path(), feishu.dump({"default": {"webhook": HOOK, "secret": "s3cr3t"}}))
            path = feishu.config_path()
            self.assertEqual(stat.S_IMODE(os.stat(path).st_mode), 0o600)
            self.assertEqual(stat.S_IMODE(os.stat(path.parent).st_mode), 0o700)
            self.assertEqual(feishu.channel("default")["webhook"], HOOK)
            self.assertEqual(feishu.mask(HOOK), feishu.HOOK_PREFIX + "…cdef")
            self.assertNotIn("s3cr3t", feishu.mask(HOOK))

    def test_missing_channel_tells_what_exists(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"YAN_FEISHU_HOME": home}):
            with self.assertRaises(feishu.Usage) as ctx:
                feishu.channel("nope")
            self.assertIn("一个都没有", str(ctx.exception))
            feishu.write_private(feishu.config_path(), feishu.dump({"alert": {"webhook": HOOK}}))
            with self.assertRaises(feishu.Usage) as ctx:
                feishu.channel("nope")
            self.assertIn("alert", str(ctx.exception))

    def test_env_var_points_to_another_bot(self):
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"YAN_FEISHU_HOME": home}):
            with mock.patch.dict(os.environ, {"YAN_FEISHU_WEBHOOK": "http://127.0.0.1:9/x", "YAN_FEISHU_SECRET": "k"}):
                ch = feishu.channel("anywhere")
            self.assertEqual((ch["webhook"], ch["secret"]), ("http://127.0.0.1:9/x", "k"))

    def test_config_and_state_follow_xdg_directories(self):
        # YAN_FEISHU_HOME 优先于 XDG 的变量，跑测试的人可能设着它，这里清掉。
        with tempfile.TemporaryDirectory() as xdg, mock.patch.dict(
                os.environ, {"XDG_CONFIG_HOME": xdg, "XDG_STATE_HOME": xdg, "YAN_FEISHU_HOME": ""}):
            self.assertEqual(feishu.config_path(), Path(xdg) / "yan-feishu" / "channels.json")
            self.assertEqual(feishu.once_path(), Path(xdg) / "yan-feishu" / "once.json")
            # XDG 的规定：变量是空的，或者不是绝对路径，都用默认位置。
            os.environ["XDG_CONFIG_HOME"] = "relative/path"
            self.assertEqual(feishu.config_path(), Path("~/.config/yan-feishu/channels.json").expanduser())
            os.environ["XDG_STATE_HOME"] = ""
            self.assertEqual(feishu.once_path(), Path("~/.local/state/yan-feishu/once.json").expanduser())
        with tempfile.TemporaryDirectory() as home, mock.patch.dict(os.environ, {"YAN_FEISHU_HOME": home}):
            # YAN_FEISHU_HOME 整体换根，优先于 XDG。
            os.environ["XDG_CONFIG_HOME"] = "/nowhere"
            self.assertEqual(feishu.config_path(), Path(home) / ".config" / "yan-feishu" / "channels.json")


class CliTests(unittest.TestCase):
    """端到端：跑真正的命令行，发到本地假的 webhook。"""

    def setUp(self):
        self.server = FakeFeishu()
        self.tmp = tempfile.TemporaryDirectory()
        self.env = {**os.environ, "YAN_FEISHU_HOME": self.tmp.name, "PYTHONIOENCODING": "utf-8"}
        self.write_channels({"ok": {"webhook": self.server.url("/ok")}, "legacy": {"webhook": self.server.url("/legacy")},
                             "keyword": {"webhook": self.server.url("/keyword")}, "html": {"webhook": self.server.url("/html")},
                             "empty": {"webhook": self.server.url("/empty")}, "bad": {"webhook": self.server.url("/bad")},
                             "down": {"webhook": self.server.url("/down")}, "redirect": {"webhook": self.server.url("/redirect")},
                             "flaky": {"webhook": self.server.url("/flaky")},
                             "slow": {"webhook": self.server.url("/slow")}, "sign": {"webhook": self.server.url("/sign"), "secret": SECRET},
                             "guarded": {"webhook": self.server.url("/ok"), "keyword": "每日备份"},
                             "ops": {"webhook": self.server.url("/ok"), "note": "运维群"}})

    def tearDown(self):
        self.server.close()
        self.tmp.cleanup()

    def write_channels(self, channels):
        path = os.path.join(self.tmp.name, ".config", "yan-feishu")
        os.makedirs(path, exist_ok=True)
        with open(os.path.join(path, "channels.json"), "w", encoding="utf-8") as f:
            json.dump(channels, f)

    def run_cli(self, *args, stdin=""):
        return subprocess.run([sys.executable, SCRIPT, *args], input=stdin, capture_output=True, text=True, encoding="utf-8",
                              env=self.env, timeout=30)

    def sent_texts(self):
        return [json.loads(r["body"])["content"]["text"] for r in self.server.requests]

    def test_plain_text_is_sent(self):
        r = self.run_cli("send", "每日备份失败了", "--channel", "ok", "--tag", "每日备份", "--foot", "详情看备份日志")
        self.assertEqual((r.returncode, r.stdout.strip()), (0, "yan-feishu: sent 通道「ok」，1 条已送达"))
        self.assertEqual(self.sent_texts(), ["【每日备份】每日备份失败了\n详情看备份日志"])
        self.assertEqual(self.server.requests[0]["type"], "application/json")

    def test_text_from_stdin_and_from_file(self):
        r = self.run_cli("send", "--channel", "ok", stdin="tail -3 error.log\n")
        self.assertEqual(r.returncode, 0)
        target = os.path.join(self.tmp.name, "msg.txt")
        with open(target, "w", encoding="utf-8") as f:
            f.write("from file\n")
        r = self.run_cli("send", "--channel", "ok", "--text-file", target)
        self.assertEqual((r.returncode, self.sent_texts()[-1]), (0, "from file"))

    def test_card_json(self):
        r = self.run_cli("send", "--channel", "ok", "--json", "--title", "夜间构建失败了", "--level", "today",
                         "--line", "凌晨的构建没通过", "--link", "https://example.com|后台")
        result = json.loads(r.stdout)
        self.assertEqual((r.returncode, result["status"], result["pieces"]), (0, "sent", 1))
        card = json.loads(self.server.requests[0]["body"])["card"]
        self.assertEqual((card["schema"], card["header"]["template"]), ("2.0", "orange"))

    def test_legacy_and_string_codes(self):
        self.assertEqual(self.run_cli("send", "x", "--channel", "legacy").returncode, 0)

    def test_refusal_explains_how_to_fix(self):
        r = self.run_cli("send", "x", "--channel", "keyword")
        self.assertEqual(r.returncode, 1)
        self.assertIn("failed", r.stdout)
        self.assertIn("code=19024 Key Words Not Found", r.stdout)
        self.assertIn("--tag", r.stdout)
        r = self.run_cli("send", "x", "--channel", "bad")
        self.assertEqual(r.returncode, 1)
        self.assertIn("9499", r.stdout)

    def test_unknown_is_exit_2_and_says_not_to_resend(self):
        for name in ("html", "empty", "down", "slow", "redirect"):
            with self.subTest(channel=name):
                r = self.run_cli("send", "x", "--channel", name, "--timeout", "0.4")
                self.assertEqual(r.returncode, 2, r.stdout + r.stderr)
                self.assertIn("unknown", r.stdout)
                self.assertIn("不要直接重发", r.stdout)
        # 302 没有被跟过去：/ok 一次都没收到请求。
        self.assertEqual([r["path"] for r in self.server.requests].count("/ok"), 0)

    def test_signature_passes_verification(self):
        r = self.run_cli("send", "带签名的消息", "--channel", "sign")
        self.assertEqual((r.returncode, self.server.requests[0]["path"]), (0, "/sign"))

    def test_signed_piece_carries_valid_sign(self):
        self.run_cli("send", "x", "--channel", "sign")
        body = json.loads(self.server.requests[0]["body"])
        self.assertEqual(body["sign"], official_gen_sign(body["timestamp"], SECRET))
        self.assertLess(abs(time.time() - int(body["timestamp"])), 60)

    def test_once_skips_the_second_time(self):
        first = self.run_cli("send", "还在失败", "--channel", "ok", "--once", "backup-failed")
        second = self.run_cli("send", "还在失败", "--channel", "ok", "--once", "backup-failed")
        self.assertEqual((first.returncode, second.returncode), (0, 0))
        self.assertIn("sent", first.stdout)
        self.assertIn("skipped", second.stdout)
        self.assertIn("刚才", second.stdout)
        self.assertEqual(len(self.server.requests), 1)

    def test_once_narrow_window_expires(self):
        self.run_cli("send", "x", "--channel", "ok", "--once", "k", "--within", "0.000001h")
        time.sleep(0.05)
        self.run_cli("send", "x", "--channel", "ok", "--once", "k", "--within", "0.000001h")
        self.assertEqual(len(self.server.requests), 2)

    def test_once_is_not_remembered_when_feishu_refuses(self):
        self.run_cli("send", "x", "--channel", "keyword", "--once", "k")
        r = self.run_cli("send", "x", "--channel", "keyword", "--once", "k")
        self.assertEqual(r.returncode, 1)
        self.assertIn("failed", r.stdout)
        self.assertEqual(len(self.server.requests), 2)

    def test_once_state_file_is_private(self):
        self.run_cli("send", "x", "--channel", "ok", "--once", "k")
        state = os.path.join(self.tmp.name, ".local", "state", "yan-feishu", "once.json")
        self.assertEqual(stat.S_IMODE(os.stat(state).st_mode), 0o600)

    def test_unwritable_once_record_keeps_a_delivered_message_delivered(self):
        # 去重记录写不了：消息已经进了群，结果还是 sent、退出码还是 0，只是提醒一句。
        os.makedirs(os.path.join(self.tmp.name, ".local", "state"))
        with open(os.path.join(self.tmp.name, ".local", "state", "yan-feishu"), "w") as f:
            f.write("占住位置的不是目录")
        r = self.run_cli("send", "x", "--channel", "ok", "--once", "k")
        self.assertEqual((r.returncode, len(self.server.requests)), (0, 1))
        self.assertIn("sent", r.stdout)
        self.assertIn("去重记录没写成", r.stderr)

    def test_unreadable_config_is_a_usage_error(self):
        shutil.rmtree(os.path.join(self.tmp.name, ".config"))
        os.makedirs(os.path.join(self.tmp.name, ".config", "yan-feishu", "channels.json"))  # 该是文件的地方是目录
        r = self.run_cli("send", "x", "--channel", "ok")
        self.assertEqual((r.returncode, self.server.requests), (3, []))
        self.assertIn("读写文件失败", r.stderr)
        r = self.run_cli("channels")
        self.assertEqual(r.returncode, 3)

    def test_dry_run_prints_the_body_and_sends_nothing(self):
        r = self.run_cli("send", "先看看", "--channel", "ok", "--dry-run")
        self.assertEqual(r.returncode, 0)
        self.assertIn('"text": "先看看"', r.stdout)
        self.assertEqual(self.server.requests, [])

    def test_registered_keyword_is_checked_before_sending(self):
        r = self.run_cli("send", "x", "--channel", "guarded")
        self.assertEqual((r.returncode, len(self.server.requests)), (3, 0))
        self.assertIn("每日备份", r.stderr)
        r = self.run_cli("send", "x", "--channel", "guarded", "--tag", "每日备份")
        self.assertEqual(r.returncode, 0)

    def test_usage_errors(self):
        # (参数, 标准输入, 应出现的提示)
        cases = [
            (["send", "x", "--channel", "nope"], "", "没有叫「nope」"),
            (["send", "x", "y", "--channel", "ok"], "", "unrecognized arguments"),
            (["send", "--channel", "ok"], "", "正文是空的"),
            (["send", "--line", "有正文没标题", "--channel", "ok"], "", "卡片要有标题"),
            (["send", "x", "--channel", "ok", "--title", "t", "--link", "example.com"], "", "http:// 或 https://"),
            (["send", "x", "--channel", "ok", "--once", "k", "--within", "明天"], "", "看不懂时间窗"),
            (["send", "--raw", "no-such.json", "--channel", "ok"], "", "读不了"),
            (["send", "--raw", "-", "--channel", "ok"], "not json", "不是合法的 JSON"),
            (["send", "--raw", "-", "--channel", "ok"], "[]", "JSON 对象"),
            (["secret", "nope"], "", "先运行 add"),
            ([], "", "required"),
            (["send", "x", "--channel", "ok", "--level", "urgent"], "", "invalid choice"),
        ]
        for args, stdin, message in cases:
            with self.subTest(args=args):
                r = self.run_cli(*args, stdin=stdin)
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertIn(message, r.stderr)
        self.assertEqual(self.server.requests, [])

    def test_help_exits_zero(self):
        for args in (["--help"], ["send", "--help"]):
            r = self.run_cli(*args)
            self.assertEqual((r.returncode, self.server.requests), (0, []))

    def test_raw_body(self):
        target = os.path.join(self.tmp.name, "post.json")
        with open(target, "w", encoding="utf-8") as f:
            json.dump({"msg_type": "post", "content": {"post": {"zh_cn": {"title": "t", "content": [[{"tag": "text", "text": "x"}]]}}}}, f)
        r = self.run_cli("send", "--channel", "sign", "--raw", target)
        self.assertEqual(r.returncode, 0)
        body = json.loads(self.server.requests[0]["body"])
        self.assertEqual(body["msg_type"], "post")
        self.assertIn("sign", body)  # --raw 也补签

    def test_raw_cannot_be_mixed_with_card_or_text_options(self):
        raw = os.path.join(self.tmp.name, "raw.json")
        with open(raw, "w", encoding="utf-8") as f:
            json.dump({"msg_type": "text", "content": {"text": "x"}}, f)
        for extra in (["--title", "卡片"], ["--line", "一行"], ["--tag", "备份"], ["--link", "https://example.com"],
                      ["--md", "**x**"], ["--at", "all"], ["--foot", "附注"]):
            with self.subTest(extra=extra):
                r = self.run_cli("send", "--channel", "ok", "--raw", raw, *extra)
                self.assertEqual(r.returncode, 3, r.stdout + r.stderr)
                self.assertIn("--raw 自己带完整的消息体", r.stderr)
        self.assertEqual(self.server.requests, [])

    def test_second_piece_failing_reports_how_many_went_out(self):
        r = self.run_cli("send", "\n".join("字" * 1500 for _ in range(30)), "--channel", "flaky")
        self.assertEqual(r.returncode, 1)
        self.assertEqual(len(self.server.requests), 2)
        self.assertIn("第 2 条没送成，前面 1 条已送达", r.stdout)
        self.assertIn("code=19024", r.stdout)
        self.server.hits.clear()
        r = self.run_cli("send", "\n".join("字" * 1500 for _ in range(30)), "--channel", "flaky", "--json")
        self.assertEqual(json.loads(r.stdout)["pieces"], 1)

    def test_add_from_file_and_list(self):
        hook_file = os.path.join(self.tmp.name, "hook")
        with open(hook_file, "w", encoding="utf-8") as f:
            f.write(HOOK + "\n")
        r = self.run_cli("add", "legacy-place", "--webhook-file", hook_file, "--note", "老位置")
        self.assertEqual(r.returncode, 0)
        self.assertIn("…cdef", r.stdout)
        self.assertNotIn("01234567", r.stdout)
        self.assertIn("没有设密钥", r.stdout)
        r = self.run_cli("channels")
        self.assertEqual(r.returncode, 0)
        self.assertIn("legacy-place", r.stdout)
        self.assertIn("…cdef", r.stdout)
        self.assertIn("签名：关", r.stdout)
        self.assertIn("老位置", r.stdout)
        self.assertNotIn("01234567", r.stdout)

    def test_add_then_send_with_secret_file(self):
        hook_file = os.path.join(self.tmp.name, "hook")
        secret_file = os.path.join(self.tmp.name, "secret")
        with open(hook_file, "w", encoding="utf-8") as f:
            f.write(self.server.url("/sign") + "\n")
        with open(secret_file, "w", encoding="utf-8") as f:
            f.write(SECRET + "\n")
        self.assertEqual(self.run_cli("add", "signed", "--webhook-file", hook_file, "--secret-file", secret_file).returncode, 0)
        self.assertEqual(self.run_cli("send", "x", "--channel", "signed").returncode, 0)
        r = self.run_cli("channels")
        self.assertIn("签名：开", r.stdout)
        self.assertNotIn(SECRET, r.stdout)

    def test_check_sends_a_test_message(self):
        r = self.run_cli("check", "--channel", "ok")
        self.assertEqual(r.returncode, 0)
        self.assertIn("链路测试", self.sent_texts()[0])
        self.assertTrue(self.sent_texts()[0].startswith("【yan-feishu】"))
        r = self.run_cli("check", "--channel", "ok", "--dry-run")
        self.assertEqual(len(self.server.requests), 1)

    def test_check_on_missing_channel(self):
        r = self.run_cli("check", "--channel", "nope")
        self.assertEqual(r.returncode, 3)


if __name__ == "__main__":
    unittest.main()
