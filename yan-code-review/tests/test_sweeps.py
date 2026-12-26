#!/usr/bin/env python3
"""sweeps.py 的回归测试：python3 tests/test_sweeps.py，或在技能目录下 python3 -m unittest discover -s tests。

每条规则用一个该报的写法和一个安全的写法成对验证：既要查得出来，也不能把安全写法报成问题。
"""
import contextlib
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
SCRIPT = os.path.join(HERE, "..", "scripts", "sweeps.py")

spec = importlib.util.spec_from_file_location("sweeps", SCRIPT)
sweeps = importlib.util.module_from_spec(spec)
spec.loader.exec_module(sweeps)


def make_diff(path, new_lines, old_lines=(), start=1):
    """拼出只含一个文件、一个 hunk 的 unified diff。"""
    out = ["diff --git a/{0} b/{0}".format(path), "index 1111111..2222222 100644", "--- a/" + path, "+++ b/" + path,
           "@@ -{0},{1} +{0},{2} @@".format(start, len(old_lines), len(new_lines))]
    out += ["-" + line for line in old_lines] + ["+" + line for line in new_lines]
    return "\n".join(out) + "\n"


def hits_of(text):
    _, _, hits = sweeps.scan(sweeps.parse_diff(text))
    return {(h["path"], h["line"]): h["id"] for h in hits}


def run(argv, stdin=""):
    out, err = io.StringIO(), io.StringIO()
    with contextlib.redirect_stdout(out), contextlib.redirect_stderr(err):
        sys.stdin, saved = io.StringIO(stdin), sys.stdin
        try:
            code = sweeps.main(argv)
        finally:
            sys.stdin = saved
    return code, out.getvalue(), err.getvalue()


# (规则, 文件, 该报的写法, 安全的写法)。安全的写法不能被同一条规则报出来。
CASES = [
    ("shell-true", "a.py", 'subprocess.run(f"ls {d}", shell=True)', 'subprocess.run(["ls", d], check=True)'),
    ("shell-true", "a.py", 'os.system("echo " + cmd)', "os.getcwd()"),
    ("shell-true", "a.js", "exec(`convert ${file} out.png`);", 'execFile("convert", [file, "out.png"]);'),
    ("shell-true", "a.ts", "exec(cmd);", "pattern.exec(input)"),
    ("shell-true", "a.go", 'exec.Command("sh", "-c", "ls "+dir)', 'exec.Command("ls", dir)'),
    ("shell-true", "app.rb", 'system("convert #{file}")', 'system("convert", file)'),
    ("shell-true", "A.java", 'Runtime.getRuntime().exec("sh -c " + script)', 'new ProcessBuilder("ls", dir).start()'),
    ("dropped-result", "a.go", "_ = conn.Close()", "err := conn.Close()"),
    ("dropped-result", "a.go", "n, _ := strconv.Atoi(s)", "n, err := strconv.Atoi(s)"),
    ("dropped-result", "a.rs", "fetch(url).ok();", "fetch(url)?;"),
    ("dropped-result", "a.rs", "let _ = unused();", "let _unused = unused();"),
    ("dropped-result", "a.swift", "let y = try? other()", "let y = try other()"),
    ("dropped-result", "A.kt", "runCatching { parse() }.getOrNull()", "try { parse() } catch (e: IOException) { log(e) }"),
    ("dropped-result", "a.ts", "void fetch(url);", "await fetch(url);"),
    ("dropped-result", "a.js", "list.forEach(async (x) => { await save(x); });", "for (const x of list) await save(x);"),
    ("dropped-result", "a.py", "with suppress(OSError):", "except OSError as e:"),
    ("unchecked-unwrap", "a.rs", 'let v = cfg.get("k").unwrap();', 'let v = cfg.get("k").ok_or_else(|| Error::Missing)?;'),
    ("unchecked-unwrap", "a.swift", "let x = try! parse()", "let x = try parse()"),
    ("unchecked-unwrap", "A.kt", "val u = user!!", "val u = user ?: return"),
    ("unchecked-unwrap", "a.tsx", "const el = ref.current!;", "const el = ref.current;"),
    ("weak-tls", "a.py", "requests.get(url, verify=False)", "requests.get(url, timeout=5)"),
    ("weak-tls", "a.go", "http.Client{Transport: t, InsecureSkipVerify: true}", "http.Client{Timeout: time.Second}"),
    ("weak-tls", "a.sh", "curl -k https://internal/health", "curl --fail https://internal/health"),
    ("weak-tls", "a.js", "axios.get(url, { rejectUnauthorized: false })", "axios.get(url)"),
    ("hardcoded-secret", "a.py", 'API_KEY = "hf_abcdefghijklmnopqrstuvwxyz0123456789"', 'API_KEY = os.environ["API_KEY"]'),
    ("hardcoded-secret", "a.py", 'password: str = "correct-horse-battery"', 'password: str = os.environ["PASSWORD"]'),
    ("hardcoded-secret", "a.py", 'aws_secret_access_key = "wJalrXUtnFEMI/K7MDENG/bPxRfiCYz9Q2wX7u"', 'api_key_name = "OPENAI_API_KEY"'),
    ("hardcoded-secret", "cfg.yaml", "  db: postgres://admin:S3cretPass@db.local/app", "  db: postgres://$DB_USER:$DB_PASS@db.local/app"),
    ("hardcoded-secret", "cfg.yaml", "  aws: AKIAIOSFODNN7EXAMPLE", "  aws: '{{ aws_key_id }}'"),
    ("hardcoded-secret", "cfg.yaml", "  key: xoxb-123456789012-abcdefghij", "  key: '{{ bot_token }}'"),
    ("hardcoded-secret", "cfg.yaml", '  key: "sk-ant-0123456789abcdefghijklmnopqrstuvwxyz"', '  key: "sk-placeholder"'),
    ("dangerous-eval", "a.py", "data = eval(payload)", "data = ast.literal_eval(payload)"),
    ("dangerous-eval", "a.py", "cfg = yaml.load(text)", "cfg = yaml.safe_load(text)"),
    ("dangerous-eval", "a.py", "obj = pickle.loads(blob)", "obj = json.loads(blob)"),
    ("dangerous-eval", "a.js", "const fn = new Function(code)", "const fn = compile(code)"),
    ("dangerous-eval", "a.php", "$obj = unserialize($payload);", "$obj = json_decode($payload, true);"),
    ("dangerous-eval", "app.rb", "result = eval(code)", "result = code.to_i"),
    ("dangerous-eval", "A.java", "Object o = in.readObject();", "Object o = json.readValue(src, Map.class);"),
    ("focused-test", "a.test.js", "it.only('works', () => {});", "it('works', () => {});"),
    ("focused-test", "a_spec.rb", "fit('works') { }", "it('works') { }"),
    ("debug-leftover", "a.js", 'console.log("debug", user);', 'logger.debug("user", user);'),
    ("debug-leftover", "a.js", "debugger;", "break;"),
    ("debug-leftover", "src/api/a.py", "print('x')", "logging.info('x')"),
    ("debug-leftover", "A.java", 'System.out.println("x");', 'log.info("x");'),
    ("debug-leftover", "a.go", 'fmt.Println("x")', 'log.Printf("x")'),
    ("debug-leftover", "a.rs", 'println!("x")', 'tracing::info!("x");'),
    ("dom-injection", "a.js", "el.innerHTML = `<b>${comment}</b>`;", "el.textContent = comment;"),
    ("dom-injection", "a.tsx", "<div dangerouslySetInnerHTML={{__html: html}} />", "<div>{text}</div>"),
    ("dom-injection", "page.html", "{{ user.bio | safe }}", "{{ user.bio }}"),
    ("dom-injection", "a.py", "return Markup(user_html)", "return render(request, 'page.html')"),
    ("raw-sql", "a.py", 'query = "SELECT * FROM users WHERE id = " + str(uid)', 'cur.execute("SELECT * FROM users WHERE id = %s", (uid,))'),
    ("raw-sql", "a.py", 'query = f"DELETE FROM users WHERE id = {uid}"', 'cur.execute("DELETE FROM users WHERE id = ?", (uid,))'),
    ("raw-sql", "a.js", 'db.query("UPDATE users SET name = " + name)', 'db.query("UPDATE users SET name = $1", [name])'),
    ("timer-listener", "a.js", "setInterval(poll, 1000);", "clearInterval(timer);"),
    ("timer-listener", "a.js", "el.addEventListener('click', onClick);", "el.removeEventListener('click', onClick);"),
    ("timer-listener", "a.py", "asyncio.create_task(sync())", "await sync()"),
    ("timer-listener", "a.go", "go func() { tick() }()", "done := make(chan struct{})"),
    ("timer-listener", "a.rs", "thread::spawn(move || worker());", "worker();"),
    ("timer-listener", "A.java", "new Thread(worker).start();", "worker.run();"),
    ("timer-listener", "a.swift", "Timer.scheduledTimer(withTimeInterval: 1, repeats: true) { _ in poll() }", "timer.invalidate()"),
    ("timer-listener", "a.cs", "Task.Run(() => Loop());", "await LoopAsync();"),
    ("timer-listener", "a.dart", "Timer.periodic(oneSecond, (t) => tick());", "timer.cancel();"),
    ("random-for-security", "a.js", 'const token = Math.random().toString(36);', "const token = crypto.randomUUID();"),
    ("random-for-security", "a.py", "token = str(random.random())", "token = secrets.token_urlsafe(32)"),
    ("random-for-security", "A.java", "String id = String.valueOf(new Random().nextLong());", "String id = UUID.randomUUID().toString();"),
    ("weak-hash", "a.py", 'digest = hashlib.md5(b"x").hexdigest()', 'digest = hashlib.sha256(b"x").hexdigest()'),
    ("weak-hash", "a.py", 'password_hash = hashlib.md5(password.encode()).hexdigest()', 'fingerprint = hashlib.md5(blob).hexdigest()'),
    ("path-from-input", "a.py", 'open(os.path.join(base, f"{name}.json"))', "open(os.path.join(base, 'config.json'))"),
    ("path-from-input", "a.js", 'fs.readFileSync(path.join(dir, name + ".json"));', "fs.readFileSync(path.join(dir, 'config.json'));"),
    ("archive-extract", "a.py", "z.extractall(target)", "safe_extract(z, target)"),
    ("todo", "a.py", "# TODO: handle", "# 已处理边界情况"),
    ("lint-suppression", "a.ts", "// @ts-ignore", "// 类型在 5.6 的重载里已经收窄"),
    ("lint-suppression", "a.py", "# noqa", "# 符合 PEP 8"),
    ("explicit-any", "a.ts", "const cfg: any = await load();", "const cfg: Config = await load();"),
    ("explicit-any", "a.ts", "const raw = payload as any;", "const raw = payload as unknown;"),
    ("explicit-any", "a.ts", "const cache = new Map<string, any>();", "const cache = new Map<string, unknown>();"),
    ("explicit-any", "a.ts", "type Box<T = any> = { value: T };", "type Box<T = unknown> = { value: T };"),
    ("explicit-any", "a.ts", "const tags: Array<any> = [];", "const tags: Array<string> = [];"),
    ("broad-except", "a.py", "except Exception:", "except (ValueError, KeyError) as e:"),
    ("sleep-in-test", "a_test.py", "time.sleep(2)", "wait_until(lambda: ready())"),
    ("sleep-in-test", "a.test.js", "setTimeout(done, 1500);", "await waitFor(() => page.getByText('ok'));"),
    ("skipped-test", "a_test.py", '@pytest.mark.skip(reason="flaky")', '@pytest.mark.parametrize("n", [1, 2])'),
    ("skipped-test", "a.test.js", "test.skip('later')", "test('now', () => {});"),
]


class RuleCases(unittest.TestCase):
    def test_bad_line_is_flagged_and_safe_line_is_not(self):
        for rid, path, bad, safe in CASES:
            with self.subTest(rule=rid, path=path):
                flagged = {v for (p, _), v in hits_of(make_diff(path, [bad])).items() if p == path}
                self.assertIn(rid, flagged, "该报的写法没有报出来：{}".format(bad))
                leaked = {v for (p, _), v in hits_of(make_diff(path, [safe])).items() if p == path and v == rid}
                self.assertEqual(leaked, set(), "安全的写法被 {} 报出来了：{}".format(rid, safe))

    def test_parameterized_sql_is_not_flagged(self):
        text = make_diff("a.py", ['rows = db.execute("SELECT name FROM users WHERE age > %s", (age,))'])
        self.assertEqual(hits_of(text), {})

    def test_unwrap_is_fine_in_tests_but_only_is_not(self):
        self.assertEqual(hits_of(make_diff("tests/a_test.rs", ['let v = cfg.get("k").unwrap();'])), {})
        self.assertIn("unchecked-unwrap", hits_of(make_diff("src/a.rs", ['let v = cfg.get("k").unwrap();'])).values())
        self.assertIn("focused-test", hits_of(make_diff("tests/a.test.js", ["it.only('x', () => {});"])).values())
        self.assertEqual(hits_of(make_diff("src/app.js", ["it.only('x', () => {});"])), {})

    def test_secret_assignment_skipped_in_tests_but_key_format_is_not(self):
        self.assertEqual(hits_of(make_diff("tests/a_test.py", ['password = "correct-horse-battery"'])), {})
        self.assertIn("hardcoded-secret", hits_of(make_diff("tests/a_test.py", ['token = "sk-ant-0123456789abcdefghijklmnopqrstuvwxyz"'])).values())

    def test_print_is_fine_in_cli_scripts(self):
        self.assertEqual(hits_of(make_diff("scripts/tool.py", ['print("hello")'])), {})
        self.assertEqual(hits_of(make_diff("cli.py", ['print("hello")'])), {})
        self.assertIn("debug-leftover", hits_of(make_diff("src/api/a.py", ['print("hello")'])).values())

    def test_explicit_any_is_fine_in_tests_and_plain_words_are_not_flagged(self):
        self.assertEqual(hits_of(make_diff("tests/a.test.ts", ["const mock = dep as any;"])), {})
        self.assertEqual(hits_of(make_diff("src/a.ts", ["// accept any of these forms", "const many = items.length;", "company.label = 'Acme';"])), {})

    def test_timer_rule_leaves_waits_in_tests_alone(self):
        self.assertEqual(set(hits_of(make_diff("tests/a.test.js", ["setTimeout(done, 1500);"])).values()), {"sleep-in-test"})

    def test_priority_rules_are_never_truncated(self):
        lines = ["_ = f{}".format(i) + "()" for i in range(30)] + ['fmt.Println("x")'] * 30
        path = "src/a.go"
        _, _, hits = sweeps.scan(sweeps.parse_diff(make_diff(path, lines)))
        groups = {g["id"]: g for g in sweeps.summarize(hits, 5)}
        self.assertEqual((groups["dropped-result"]["count"], groups["dropped-result"]["truncated"]), (30, 0))
        self.assertEqual((groups["debug-leftover"]["count"], groups["debug-leftover"]["truncated"]), (30, 25))

    def test_ordinary_rules_are_truncated(self):
        path = "src/a.py"
        _, _, hits = sweeps.scan(sweeps.parse_diff(make_diff(path, ["# TODO x"] * 9)))
        group = sweeps.summarize(hits, 4)[0]
        self.assertEqual((group["count"], len(group["shown"]), group["truncated"]), (9, 4, 5))
        self.assertEqual(len(sweeps.summarize(hits, 0)[0]["shown"]), 9)


class EmptyCatch(unittest.TestCase):
    def test_each_shape(self):
        path = "src/a.js"
        text = make_diff(path, [
            "function a() { try { p(); } catch (e) {} }",      # 1 同一行闭合
            "function b() {",                                   # 2
            "  try { p(); } catch (e) {",                       # 3 下一行闭合
            "  }",
            "  promise.catch(() => {});",                       # 5
            "  try {",                                          # 6
            "  } catch (err) {",                                # 7 只有注释
            "    // 以后再说",
            "    /* 或者这样 */",
            "  }",
            "  try {",                                          # 11
            "  } catch (err) {",                                # 12 有实质内容
            "    report(err);",
            "  }",
            "}", "",
        ])
        self.assertEqual({line for (p, line), v in hits_of(text).items() if v == "empty-catch"}, {1, 3, 5, 7})

    def test_python_shapes(self):
        path = "src/a.py"
        text = make_diff(path, [
            "try:",                 # 1
            "    a()",              # 2
            "except Exception: pass",  # 3
            "try:",                 # 4
            "    b()",              # 5
            "except ValueError:",   # 6
            "    # 先记下",           # 7
            "    ...",              # 8
            "try:",                 # 9
            "    c()",              # 10
            "except OSError as e:", # 11
            "    raise",            # 12
        ])
        self.assertEqual({line for (p, line), v in hits_of(text).items() if v == "empty-catch"}, {3, 6})

    def test_lookahead_stops_at_hunk_boundary(self):
        path = "src/a.ts"
        text = make_diff(path, ["try {", "} catch (e) {"], start=10)
        text += make_diff(path, ["}"], start=900)
        self.assertEqual({v for v in hits_of(text).values() if v == "empty-catch"}, set())


class Parsing(unittest.TestCase):
    def test_line_numbers_context_and_deletes(self):
        text = ("diff --git a/src/a.py b/src/a.py\n--- a/src/a.py\n+++ b/src/a.py\n@@ -40,2 +41,3 @@\n"
                "-gone\n old\n+added\n+print(1)\n@@ -900 +901 @@\n tail\n")
        files = sweeps.parse_diff(text)
        # 上下文行保留并占新文件行号，删除的行不占；hunk 之间插一条分界，预读不越过它。
        self.assertEqual([(n, t, a) for n, t, a in files["src/a.py"]],
                         [(41, "old", False), (42, "added", True), (43, "print(1)", True), sweeps.BOUNDARY, (901, "tail", False)])

    def test_deleted_renamed_and_quoted_paths(self):
        text = ("diff --git a/old.md b/old.md\n--- a/old.md\n+++ /dev/null\n@@ -1 +0,0 @@\n-bye\n"
                "diff --git a/x.md b/y.md\nsimilarity index 100%\nrename from x.md\nrename to y.md\n"
                'diff --git "a/sp ace.py" "b/sp ace.py"\n--- "a/sp ace.py"\n+++ "b/sp ace.py"\n@@ -0,0 +1 @@\n+print("x")\n')
        files = sweeps.parse_diff(text)
        self.assertEqual(sorted(files), ["sp ace.py"])
        self.assertEqual([(n, t, a) for n, t, a in files["sp ace.py"]], [(1, 'print("x")', True)])

    def test_plain_patch_keeps_header_like_source_in_its_hunk(self):
        text = ("--- a/x.txt\n+++ b/x.txt\n@@ -0,0 +1 @@\n+++ literal\n"
                "--- a/y.py\n+++ b/y.py\n@@ -0,0 +1 @@\n+breakpoint()\n")
        self.assertEqual(list(sweeps.parse_diff(text)), ["x.txt", "y.py"])
        self.assertEqual(hits_of(text), {("y.py", 1): "debug-leftover"})

    def test_skipped_paths(self):
        for path in ("package-lock.json", "node_modules/x/index.js", "dist/a.js", "src/api/x_pb2.py", "img/logo.png", "yarn.lock"):
            self.assertTrue(sweeps.SKIP_RE.search(path), path)
        for path in ("src/api/client.py", "tests/a.test.js", "web/package.json", "build_utils.go"):
            self.assertFalse(sweeps.SKIP_RE.search(path), path)

    def test_lockfile_logic(self):
        text = make_diff("package.json", ['  "deps": {}']) + make_diff("Cargo.toml", ["[dependencies]"]) + make_diff("Cargo.lock", ['name = "x"'])
        self.assertEqual(sorted(p for (p, _), v in hits_of(text).items() if v == "lockfile-out-of-sync"), ["package.json"])

    def test_same_line_counted_once_per_rule(self):
        text = make_diff("cfg.yaml", ['  api_key: "sk-ant-0123456789abcdefghijklmnopqrstuvwxyz"'])
        self.assertEqual(list(hits_of(text).values()), ["hardcoded-secret"])


class Cli(unittest.TestCase):
    def test_empty_input_fails(self):
        code, _, err = run([])
        self.assertEqual((code, "没有读到 diff" in err), (1, True))

    def test_untracked_needs_repo(self):
        with self.assertRaises(SystemExit):
            run(["--untracked"])

    def test_secret_not_echoed_by_any_hit_on_the_line(self):
        value = "correct-horse-battery"
        text = make_diff("src/a.py", [f'password = "{value}"  # TODO'])
        for args in ([], ["--json"]):
            code, out, _ = run(args, stdin=text)
            self.assertEqual(code, 0)
            self.assertNotIn(value, out)
        self.assertIn("hardcoded-secret", out)

    def test_debug_output_does_not_echo_bearer_values(self):
        text = make_diff("src/a.py", ['print("Authorization: Bearer fake-bearer-fixture")'])
        _, out, _ = run(["--json"], stdin=text)
        self.assertIn("debug-leftover", out)
        self.assertNotIn("fake-bearer-fixture", out)

    def test_json_has_everything(self):
        text = make_diff("src/a.py", ["# TODO x"])
        code, out, _ = run(["--json"], stdin=text)
        data = json.loads(out)
        self.assertEqual(code, 0)
        self.assertEqual((data["tool"], data["added_lines"], data["hits"][0]["id"]), ("yan-code-review/sweeps", 1, "todo"))
        self.assertIn("question", data["by_rule"][0])

    def test_untracked_files_are_scanned_as_added(self):
        with tempfile.TemporaryDirectory() as tmp:
            subprocess.run(["git", "init", "-q", "-b", "main"], cwd=tmp, check=True)
            with open(os.path.join(tmp, "new.py"), "w", encoding="utf-8") as fh:
                fh.write("import os\nbreakpoint()\n")
            with open(os.path.join(tmp, "blob.bin"), "wb") as fh:
                fh.write(b"\x00\x01\x02")
            code, out, _ = run(["-", "--repo", tmp, "--untracked", "--json"], stdin="")
            self.assertEqual(code, 0)
            data = json.loads(out)
            self.assertEqual([(h["path"], h["line"], h["id"]) for h in data["hits"]], [("new.py", 2, "debug-leftover")])


if __name__ == "__main__":
    unittest.main()
