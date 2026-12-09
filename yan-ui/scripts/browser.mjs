// 共享浏览器模块：加载上游 chrome.mjs，通过 CDP 打开页面、执行脚本和截图。
import { createServer } from "node:http";
import { existsSync, mkdirSync, readFileSync, realpathSync, statSync, writeFileSync } from "node:fs";
import { homedir } from "node:os";
import { dirname, extname, isAbsolute, join, relative, resolve, sep } from "node:path";
import { fileURLToPath, pathToFileURL } from "node:url";

const MIME = {
  ".html": "text/html; charset=utf-8",
  ".htm": "text/html; charset=utf-8",
  ".js": "text/javascript; charset=utf-8",
  ".mjs": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8",
  ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml",
  ".png": "image/png",
  ".jpg": "image/jpeg",
  ".jpeg": "image/jpeg",
  ".webp": "image/webp",
  ".gif": "image/gif",
  ".avif": "image/avif",
  ".ico": "image/x-icon",
  ".woff2": "font/woff2",
  ".woff": "font/woff",
  ".ttf": "font/ttf",
  ".otf": "font/otf",
  ".txt": "text/plain; charset=utf-8",
  ".mp4": "video/mp4",
  ".webm": "video/webm",
};

const SENSITIVE_NAME = /^(?:\.env(?:\.|$)|\.git$|\.ssh$|credentials?|secrets?|id_(?:rsa|dsa|ecdsa|ed25519))(?:[._-]|$)/i;

const sleep = (ms) => new Promise((ok) => setTimeout(ok, ms));

export function getUpstreamDir() {
  const raw = process.env.YAN_UPSTREAM_DIR?.trim();
  if (!raw) return join(homedir(), ".agents", "skills", "oil-ui");
  if (raw === "~") return homedir();
  if (raw.startsWith("~/") || raw.startsWith("~\\")) return join(homedir(), raw.slice(2));
  return resolve(raw);
}

async function loadCreateChrome() {
  const upstreamDir = getUpstreamDir();
  const chromeModule = join(upstreamDir, "scripts", "chrome.mjs");
  if (!existsSync(chromeModule)) {
    throw new Error(
      `找不到上游浏览器模块：${chromeModule}。请确认已安装 oil-ui，或设置环境变量 YAN_UPSTREAM_DIR 指向 oil-ui 根目录。`
    );
  }
  const mod = await import(pathToFileURL(chromeModule).href);
  if (typeof mod.createChrome !== "function") {
    throw new Error(`上游模块缺少 createChrome 导出：${chromeModule}。请检查 oil-ui 版本是否完整。`);
  }
  return mod.createChrome;
}

export function isHttpUrl(value) {
  return /^https?:\/\//i.test(String(value || "").trim());
}

export function parseLocalTarget(value, base = process.cwd()) {
  if (/^file:\/\//i.test(value)) {
    const url = new URL(value);
    return { path: fileURLToPath(url), search: url.search, hash: url.hash };
  }
  const literal = resolve(base, value);
  if (existsSync(literal)) return { path: literal, search: "", hash: "" };
  for (let i = value.length - 1; i >= 0; i--) {
    if (value[i] !== "?" && value[i] !== "#") continue;
    const prefix = resolve(base, value.slice(0, i));
    if (!existsSync(prefix)) continue;
    const m = value.slice(i).match(/^(\?[^#]*)?(#.*)?$/s);
    if (m) return { path: prefix, search: m[1] || "", hash: m[2] || "" };
  }
  const [, rawPath, search = "", hash = ""] = value.match(/^([^?#]*)(\?[^#]*)?(#.*)?$/s);
  return { path: resolve(base, rawPath), search, hash };
}

export function resolveLocalFile(target) {
  const { path: rawPath, search, hash } = parseLocalTarget(target);
  if (!existsSync(rawPath)) {
    throw new Error(`找不到本地页面文件：${target}。请检查路径是否正确。`);
  }
  const stat = statSync(rawPath);
  const filePath = stat.isDirectory() ? join(rawPath, "index.html") : rawPath;
  if (!existsSync(filePath) || !statSync(filePath).isFile()) {
    throw new Error(`找不到可打开的 HTML 文件：${filePath}。请直接传入具体的 HTML 文件路径。`);
  }
  return { filePath: realpathSync(filePath), search, hash };
}

export function computeSharedRoot(targets) {
  const localFiles = targets.filter((t) => !isHttpUrl(t)).map((t) => resolveLocalFile(t).filePath);
  if (!localFiles.length) return null;
  let shared = dirname(localFiles[0]);
  for (const file of localFiles.slice(1)) {
    while (true) {
      const rel = relative(shared, file);
      if (rel && rel !== ".." && !rel.startsWith(`..${sep}`) && !isAbsolute(rel)) break;
      const parent = dirname(shared);
      if (parent === shared) {
        throw new Error("多个本地页面不在同一个根目录树下，无法共用静态服务；请分别检查或传入公共 --root。");
      }
      shared = parent;
    }
  }
  return shared;
}

function hasBlockedPart(relPath) {
  return relPath.split(/[\\/]/).some((part) => part && SENSITIVE_NAME.test(part));
}

async function startStaticServer(rootDir) {
  const realRoot = realpathSync(rootDir);
  const server = createServer((req, res) => {
    try {
      const addr = server.address();
      const origin = `http://127.0.0.1:${addr.port}`;
      const url = new URL(req.url || "/", origin);
      if (req.headers.host !== `127.0.0.1:${addr.port}` || !["GET", "HEAD"].includes(req.method)) {
        res.writeHead(404).end();
        return;
      }
      const pathname = decodeURIComponent(url.pathname).replace(/^\/+/, "");
      const candidate = resolve(realRoot, pathname);
      if (!existsSync(candidate)) {
        res.writeHead(404).end();
        return;
      }
      const local = realpathSync(candidate);
      const fromRoot = relative(realRoot, local);
      const mime = MIME[extname(local).toLowerCase()];
      if (
        !fromRoot ||
        fromRoot === ".." ||
        fromRoot.startsWith(`..${sep}`) ||
        isAbsolute(fromRoot) ||
        hasBlockedPart(fromRoot) ||
        !mime ||
        !statSync(local).isFile()
      ) {
        res.writeHead(404).end();
        return;
      }
      res.writeHead(200, {
        "Content-Type": mime,
        "X-Content-Type-Options": "nosniff",
        "Cache-Control": "no-store",
      });
      res.end(req.method === "HEAD" ? undefined : readFileSync(local));
    } catch {
      res.writeHead(404).end();
    }
  });
  await new Promise((ok, no) => {
    server.once("error", (err) => no(new Error(`启动本地静态服务失败：${err.message}`)));
    server.listen(0, "127.0.0.1", ok);
  });
  return {
    root: realRoot,
    port: server.address().port,
    urlFor(filePath, search = "", hash = "") {
      const rel = relative(realRoot, filePath);
      if (!rel || rel === ".." || rel.startsWith(`..${sep}`) || isAbsolute(rel)) {
        throw new Error(`本地文件不在静态服务根目录内：${filePath}`);
      }
      const encoded = rel.split(sep).map(encodeURIComponent).join("/");
      return `http://127.0.0.1:${server.address().port}/${encoded}${search}${hash}`;
    },
    close() {
      return new Promise((ok) => {
        try {
          server.closeAllConnections?.();
          server.close(() => ok());
        } catch {
          ok();
        }
      });
    },
  };
}

/**
 * 打开页面并返回 CDP 操作句柄。
 * 支持通过 navigate() 在同一浏览器实例上复用多个页面或视口尺寸。
 */
export async function openPage({ target, width = 1440, height = 900, root = null, wait = 600 } = {}) {
  if (typeof WebSocket !== "function") {
    throw new Error("需要 Node 22 或更高版本（缺少全局 WebSocket）。请升级 Node 后重试。");
  }
  if (!target) {
    throw new Error("缺少要打开的页面地址或本地 HTML 文件路径。");
  }
  if (!Number.isFinite(width) || width < 1 || !Number.isFinite(height) || height < 1) {
    throw new Error(`视口宽高无效：${width}x${height}，需要正整数。`);
  }
  const waitMs = Number(wait);
  if (!Number.isFinite(waitMs) || waitMs < 0) {
    throw new Error(`等待时间无效：${wait}，需要非负毫秒数。`);
  }

  let server = null;
  let browser = null;
  let ws = null;
  let sessionId = null;
  let closed = false;
  let closePromise = null;
  let seq = 0;
  const pending = new Map();
  const listeners = new Set();

  function failAllPending(error) {
    for (const req of pending.values()) {
      clearTimeout(req.timer);
      req.no(error);
    }
    pending.clear();
  }

  const onExit = () => {
    try { server?.close(); } catch {}
    try { browser?.dispose(); } catch {}
  };
  const onSigInt = async () => {
    await close();
    process.exit(130);
  };
  const onSigTerm = async () => {
    await close();
    process.exit(143);
  };

  async function close() {
    if (closePromise) return closePromise;
    closed = true;
    closePromise = (async () => {
      process.off("exit", onExit);
      process.off("SIGINT", onSigInt);
      process.off("SIGTERM", onSigTerm);
      failAllPending(new Error("浏览器会话已关闭。"));
      listeners.clear();
      try {
        if (browser) await browser.stop(ws);
      } catch {}
      try {
        if (ws && ws.readyState === WebSocket.OPEN) ws.close();
      } catch {}
      try {
        if (server) await server.close();
      } catch {}
      browser = null;
      ws = null;
      server = null;
      sessionId = null;
    })();
    return closePromise;
  }

  async function ensureServerFor(localFile, explicitRoot) {
    if (server) {
      const rel = relative(server.root, localFile);
      if (rel && rel !== ".." && !rel.startsWith(`..${sep}`) && !isAbsolute(rel)) return server;
      await server.close();
      server = null;
    }
    const chosenRoot = explicitRoot ? realpathSync(resolve(explicitRoot)) : dirname(localFile);
    if (!existsSync(chosenRoot) || !statSync(chosenRoot).isDirectory()) {
      throw new Error(`静态服务根目录不存在或不是目录：${chosenRoot}`);
    }
    server = await startStaticServer(chosenRoot);
    return server;
  }

  async function resolveUrl(pageTarget, explicitRoot) {
    if (isHttpUrl(pageTarget)) return pageTarget;
    const { filePath, search, hash } = resolveLocalFile(pageTarget);
    const srv = await ensureServerFor(filePath, explicitRoot);
    return srv.urlFor(filePath, search, hash);
  }

  function send(method, params = {}, targetSession = null, timeout = 30000) {
    return new Promise((ok, no) => {
      if (closed || !ws || ws.readyState !== WebSocket.OPEN) {
        no(new Error(`无法发送 CDP 命令 ${method}：浏览器连接已断开。`));
        return;
      }
      const id = ++seq;
      const timer = setTimeout(() => {
        pending.delete(id);
        no(new Error(`CDP 命令 ${method} 超过 ${Math.round(timeout / 1000)} 秒无响应。请重试或检查页面是否阻塞主线程。`));
      }, timeout);
      pending.set(id, { ok, no, timer });
      try {
        ws.send(JSON.stringify({ id, method, params, ...(targetSession ? { sessionId: targetSession } : {}) }));
      } catch (err) {
        clearTimeout(timer);
        pending.delete(id);
        no(new Error(`发送 CDP 命令 ${method} 失败：${err.message}`));
      }
    });
  }

  const cdp = (method, params = {}, timeout = 30000) => send(method, params, sessionId, timeout);

  async function evaluate(expression) {
    const res = await cdp("Runtime.evaluate", {
      expression,
      awaitPromise: true,
      returnByValue: true,
    });
    if (res.exceptionDetails) {
      const desc = res.exceptionDetails.exception?.description || res.exceptionDetails.text || "未知页面脚本异常";
      throw new Error(`页面脚本执行失败：${desc}`);
    }
    return res.result?.value;
  }

  async function setViewport(w, h) {
    await cdp("Emulation.setDeviceMetricsOverride", {
      width: Math.round(w),
      height: Math.round(h),
      deviceScaleFactor: 1,
      mobile: w < 600,
    });
    await cdp("Emulation.setTouchEmulationEnabled", { enabled: w < 600 });
  }

  let hasNavigated = false;

  async function navigate({ target: nextTarget, width: nextW, height: nextH, wait: nextWait = waitMs, root: nextRoot = root }) {
    const url = await resolveUrl(nextTarget, nextRoot);
    if (hasNavigated) {
      // 先回到空白页，确保同地址切换视口时重新触发布局与入场动画。
      await cdp("Page.navigate", { url: "about:blank" });
      await sleep(50);
    }
    await setViewport(nextW, nextH);

    let loadHandler;
    let loadTimer;
    const loaded = new Promise((ok) => {
      loadHandler = (msg) => {
        if (msg.sessionId === sessionId && msg.method === "Page.loadEventFired") ok();
      };
      listeners.add(loadHandler);
      loadTimer = setTimeout(ok, 15000);
    });

    try {
      let nav = await cdp("Page.navigate", { url });
      if (nav.errorText === "net::ERR_ABORTED") {
        await sleep(300);
        nav = await cdp("Page.navigate", { url });
      }
      if (nav.errorText) {
        throw new Error(`页面打开失败（${nextTarget}）：${nav.errorText}。请检查地址是否可访问或服务是否已启动。`);
      }
      await loaded;
      // 字体加载加 5 秒兜底，避免外链字体不可达时永久卡住。
      await evaluate(`Promise.race([
        document.fonts ? document.fonts.ready.then(() => true) : Promise.resolve(true),
        new Promise((r) => setTimeout(() => r(false), 5000))
      ])`);
      if (nextWait > 0) await sleep(nextWait);
      hasNavigated = true;
    } finally {
      clearTimeout(loadTimer);
      if (loadHandler) listeners.delete(loadHandler);
    }
  }

  async function screenshot(filePath, { full = false } = {}) {
    if (!filePath) throw new Error("截图缺少保存路径。");
    const absPath = resolve(filePath);
    mkdirSync(dirname(absPath), { recursive: true });
    let clip;
    if (full) {
      const { contentSize } = await cdp("Page.getLayoutMetrics");
      clip = {
        x: 0,
        y: 0,
        width: Math.max(1, Math.ceil(contentSize.width)),
        height: Math.max(1, Math.ceil(contentSize.height)),
        scale: 1,
      };
    }
    const { data } = await cdp(
      "Page.captureScreenshot",
      { format: "png", captureBeyondViewport: !!full, ...(clip ? { clip } : {}) },
      60000
    );
    writeFileSync(absPath, Buffer.from(data, "base64"));
    return absPath;
  }

  process.on("exit", onExit);
  process.on("SIGINT", onSigInt);
  process.on("SIGTERM", onSigTerm);

  try {
    // 提前校验本地目标，避免找不到文件还白启动一次浏览器。
    if (!isHttpUrl(target)) resolveLocalFile(target);

    const createChrome = await loadCreateChrome();
    browser = createChrome({ prefix: "yan-ui-", label: "yan-ui" });
    const wsUrl = await browser.launch();

    ws = new WebSocket(wsUrl);
    await new Promise((ok, no) => {
      const timer = setTimeout(() => no(new Error("连接浏览器 DevTools 超时（30 秒）。请重试或关闭占用过高的进程。")), 30000);
      ws.onopen = () => {
        clearTimeout(timer);
        ok();
      };
      ws.onerror = () => {
        clearTimeout(timer);
        no(new Error("连接浏览器 DevTools 失败。请检查本机 Chrome 是否可正常无头启动。"));
      };
      ws.onclose = () => {
        clearTimeout(timer);
        no(new Error("浏览器 DevTools 连接在握手阶段断开。"));
      };
    });

    ws.onmessage = (event) => {
      let msg;
      try {
        msg = JSON.parse(event.data);
      } catch {
        return;
      }
      if (msg.id && pending.has(msg.id)) {
        const req = pending.get(msg.id);
        pending.delete(msg.id);
        clearTimeout(req.timer);
        if (msg.error) req.no(new Error(`CDP ${msg.error.message || "调用失败"}`));
        else req.ok(msg.result);
      } else if (msg.method) {
        for (const fn of listeners) fn(msg);
      }
    };
    ws.onclose = () => {
      if (!closed) failAllPending(new Error("浏览器连接意外断开。"));
    };
    ws.onerror = () => {
      if (!closed) failAllPending(new Error("浏览器连接发生错误。"));
    };

    const { targetId } = await send("Target.createTarget", { url: "about:blank" });
    ({ sessionId } = await send("Target.attachToTarget", { targetId, flatten: true }));
    await cdp("Page.enable");
    await cdp("Runtime.enable");

    await navigate({ target, width, height, wait: waitMs, root });

    return { evaluate, screenshot, navigate, close };
  } catch (error) {
    await close();
    if (error instanceof Error) throw error;
    throw new Error(`打开页面失败：${String(error)}`);
  }
}
