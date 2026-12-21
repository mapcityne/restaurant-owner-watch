// 모두의 점빵 접속 기록 서버 (Cloudflare Workers + D1)
// - POST /log         : 사이트가 보내는 이용 기록 저장 (IP는 Cloudflare가 알려 주는 진짜 접속 IP)
// - GET  /admin/logs  : 관리자 비밀번호(ADMIN_PASSWORD)로만 조회
// - 매일 새벽: 보관 기간(RETENTION_DAYS, 기본 180일) 지난 기록 자동 삭제

const EVENTS = new Set(["visit", "login_ok", "login_fail", "auto_login", "logout", "refresh", "click",
  "search", "excel", "admin_view", "admin_excel", "admin_memo", "admin_login_fail"]);

let ready = false;
async function init(db) {
  if (ready) return;
  await db.batch([
    db.prepare(`CREATE TABLE IF NOT EXISTS logs (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL,
      ip TEXT, country TEXT, did TEXT, sid TEXT, ev TEXT, detail TEXT, page TEXT, ua TEXT)`),
    db.prepare("CREATE INDEX IF NOT EXISTS logs_ts ON logs(ts)"),
    db.prepare("CREATE INDEX IF NOT EXISTS logs_ip ON logs(ip, ts)"),
    // 관리자가 IP에 붙여 둔 이름 메모 (예: 218.158.34.200 → 홍길동). 보관 기간과 상관없이 남아 있음
    db.prepare("CREATE TABLE IF NOT EXISTS ip_names (ip TEXT PRIMARY KEY, name TEXT NOT NULL, updated TEXT)"),
  ]);
  ready = true;
}

// 한국 시간 'YYYY-MM-DD HH:MM:SS'
const kst = (ms = Date.now()) => new Date(ms + 9 * 3600e3).toISOString().slice(0, 19).replace("T", " ");
const cut = (v, n) => String(v ?? "").slice(0, n);

function allowed(env, origin) {
  const list = (env.ALLOWED_ORIGINS || "").split(",").map(s => s.trim()).filter(Boolean);
  return !!origin && (list.includes(origin) || /^http:\/\/(localhost|127\.0\.0\.1)(:\d+)?$/.test(origin));
}
function cors(env, req) {
  const o = req.headers.get("Origin") || "";
  return allowed(env, o) ? {
    "Access-Control-Allow-Origin": o, "Vary": "Origin",
    "Access-Control-Allow-Headers": "Authorization, Content-Type",
    "Access-Control-Allow-Methods": "GET, POST, OPTIONS", "Access-Control-Max-Age": "86400",
  } : {};
}
const json = (obj, status, h) => new Response(JSON.stringify(obj), {
  status, headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", ...h } });

async function same(a, b) {
  const enc = new TextEncoder();
  const [x, y] = await Promise.all([a, b].map(s => crypto.subtle.digest("SHA-256", enc.encode(s))));
  const u = new Uint8Array(x), v = new Uint8Array(y);
  let d = 0; for (let i = 0; i < u.length; i++) d |= u[i] ^ v[i];
  return d === 0;
}

async function insert(env, req, ev, detail, extra = {}) {
  await env.DB.prepare("INSERT INTO logs (ts, ip, country, did, sid, ev, detail, page, ua) VALUES (?,?,?,?,?,?,?,?,?)")
    .bind(kst(), req.headers.get("CF-Connecting-IP") || "", req.cf?.country || "", cut(extra.did, 40),
      cut(extra.sid, 40), ev, cut(detail, 400), cut(extra.page, 60), cut(req.headers.get("User-Agent"), 300)).run();
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url), h = cors(env, req);
    if (req.method === "OPTIONS") return new Response(null, { status: 204, headers: h });
    await init(env.DB);

    if (url.pathname === "/log" && req.method === "POST") {
      if (!allowed(env, req.headers.get("Origin") || "")) return json({ ok: false }, 403, h);
      const text = await req.text();
      if (text.length > 12000) return json({ ok: false }, 413, h);
      let body; try { body = JSON.parse(text); } catch { return json({ ok: false }, 400, h); }
      const items = (Array.isArray(body.items) ? body.items : [body]).slice(0, 20);
      for (const it of items) {
        if (!EVENTS.has(it.ev) || it.ev.startsWith("admin")) continue;
        await insert(env, req, it.ev, it.detail, body);
      }
      return json({ ok: true }, 200, h);
    }

    if (url.pathname.startsWith("/admin/")) {
      const ip = req.headers.get("CF-Connecting-IP") || "";
      const since = kst(Date.now() - 15 * 60e3);
      const fails = await env.DB.prepare("SELECT COUNT(*) n FROM logs WHERE ev='admin_login_fail' AND ip=? AND ts>=?")
        .bind(ip, since).first("n");
      if (fails >= 5) return json({ ok: false, error: "비밀번호를 여러 번 틀려서 15분 동안 막혔어요." }, 429, h);
      const pw = (req.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
      let pass = ""; try { pass = decodeURIComponent(pw); } catch {}
      if (!env.ADMIN_PASSWORD || !pass || !(await same(pass, env.ADMIN_PASSWORD))) {
        await insert(env, req, "admin_login_fail", "관리자 비밀번호 틀림", { page: "admin" });
        return json({ ok: false, error: "관리자 비밀번호가 맞지 않아요." }, 401, h);
      }
      if (url.pathname === "/admin/logs") {
        const p = url.searchParams;
        const from = cut(p.get("from") || kst(Date.now() - 7 * 86400e3).slice(0, 10), 10);
        const to = cut(p.get("to") || kst().slice(0, 10), 10);
        const limit = Math.min(Math.max(+p.get("limit") || 5000, 1), 20000);
        const { results } = await env.DB.prepare(
          "SELECT id, ts, ip, country, did, sid, ev, detail, page, ua FROM logs WHERE ts>=? AND ts<=? ORDER BY ts DESC, id DESC LIMIT ?")
          .bind(from + " 00:00:00", to + " 23:59:59", limit).all();
        const names = {};
        (await env.DB.prepare("SELECT ip, name FROM ip_names").all()).results.forEach(r => { names[r.ip] = r.name; });
        await insert(env, req, "admin_view", `${from} ~ ${to} 조회`, { page: "admin", did: p.get("did") });
        return json({ ok: true, from, to, retention: +(env.RETENTION_DAYS || 180), rows: results, names }, 200, h);
      }
      // IP 이름 메모 저장 (name이 비어 있으면 메모 지움)
      if (url.pathname === "/admin/ipname" && req.method === "POST") {
        const b = await req.json().catch(() => ({}));
        const ip = cut(b.ip, 60).trim(), name = cut(b.name, 30).trim();
        if (!ip) return json({ ok: false, error: "IP가 비어 있어요." }, 400, h);
        if (name) await env.DB.prepare("INSERT INTO ip_names (ip, name, updated) VALUES (?,?,?) " +
          "ON CONFLICT(ip) DO UPDATE SET name=excluded.name, updated=excluded.updated").bind(ip, name, kst()).run();
        else await env.DB.prepare("DELETE FROM ip_names WHERE ip=?").bind(ip).run();
        await insert(env, req, "admin_memo", name ? `${ip} → ${name}` : `${ip} 메모 지움`, { page: "admin", did: b.did });
        return json({ ok: true, ip, name }, 200, h);
      }
      if (url.pathname === "/admin/note" && req.method === "POST") {
        const b = await req.json().catch(() => ({}));
        await insert(env, req, "admin_excel", cut(b.detail, 200), { page: "admin", did: b.did });
        return json({ ok: true }, 200, h);
      }
    }
    return json({ ok: false, error: "없는 주소" }, 404, h);
  },

  async scheduled(_ev, env) {
    await init(env.DB);
    const days = +(env.RETENTION_DAYS || 180);
    await env.DB.prepare("DELETE FROM logs WHERE ts < ?").bind(kst(Date.now() - days * 86400e3)).run();
  },
};
