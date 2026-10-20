/** Phase E 走查用的本地服务：静态托管 dist + 把后端路由同域代理到真实 HCIS。
 *
 * 目的有两个：
 *  1) 不与其它程序抢 5173，也不修改后端的 CORS 允许列表；
 *  2) 浏览器只看到一个 origin，任何 /api 失败都是真的后端失败，不是跨域噪声。
 */
import { createServer } from "node:http";
import { readFile, statSync } from "node:fs";
import { extname, join, normalize } from "node:path";
import { fileURLToPath } from "node:url";

const ROOT = fileURLToPath(new URL("../dist", import.meta.url));
const API = process.env.HCIS_URL ?? "http://127.0.0.1:8765";
const PORT = Number(process.env.PORT ?? 4180);
const API_PREFIXES = ["/api/", "/model-control/", "/models/", "/health"];

const MIME = {
  ".html": "text/html; charset=utf-8", ".js": "text/javascript; charset=utf-8",
  ".css": "text/css; charset=utf-8", ".json": "application/json; charset=utf-8",
  ".svg": "image/svg+xml", ".png": "image/png", ".woff2": "font/woff2", ".ico": "image/x-icon",
};

const proxy = async (req, res) => {
  const target = API + req.url;
  const chunks = [];
  for await (const c of req) chunks.push(c);
  try {
    const upstream = await fetch(target, {
      method: req.method,
      headers: { "content-type": req.headers["content-type"] ?? "application/json" },
      body: chunks.length ? Buffer.concat(chunks) : undefined,
    });
    const body = Buffer.from(await upstream.arrayBuffer());
    res.writeHead(upstream.status, {
      "content-type": upstream.headers.get("content-type") ?? "application/json",
      "x-proxied-from": target,
    });
    res.end(body);
  } catch (error) {
    res.writeHead(502, { "content-type": "application/json" });
    res.end(JSON.stringify({ detail: { code: "PROXY_UNREACHABLE", reason: String(error), target } }));
  }
};

const serveFile = (path, res) => {
  readFile(path, (err, data) => {
    if (err) { res.writeHead(404); res.end("not found"); return; }
    res.writeHead(200, { "content-type": MIME[extname(path)] ?? "application/octet-stream" });
    res.end(data);
  });
};

createServer(async (req, res) => {
  const url = new URL(req.url ?? "/", "http://localhost");
  if (API_PREFIXES.some((p) => url.pathname.startsWith(p))) return proxy(req, res);
  const rel = normalize(url.pathname === "/" ? "index.html" : url.pathname.slice(1));
  const candidate = join(ROOT, rel);
  // statSync 而不是 fs.stat：后者是回调式 API，await 它会立刻拿到 undefined，
  // 于是所有 .js/.css 都被当成"不存在"而回落成 index.html（MIME 错误，页面白屏）
  try {
    if (statSync(candidate).isFile()) return serveFile(candidate, res);
  } catch {
    /* SPA fallback */
  }
  return serveFile(join(ROOT, "index.html"), res);
}).listen(PORT, "127.0.0.1", () => console.log(`phase-e static+api on http://127.0.0.1:${PORT} → ${API}`));
