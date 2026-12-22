// 모두의 점빵 접속 기록 서버 (Cloudflare Workers + D1)
// - POST /log         : 사이트가 보내는 이용 기록 저장 (IP는 Cloudflare가 알려 주는 진짜 접속 IP)
// - GET  /admin/logs  : 관리자 비밀번호(ADMIN_PASSWORD)로만 조회
// - POST /req         : 사이트 '의견 보내기'로 보낸 의견 저장 + 텔레그램 알림 (사이트 비밀번호로 만든 REQ_TOKEN 필요)
// - POST /req/open    : 비공개 의견을 글 비밀번호로 열기
// - GET  /req         : 의견 게시판 목록 (REQ_TOKEN 필요, IP는 안 내보냄)
// - /admin/reqs, /admin/req : 관리자가 의견을 보고 답변을 달거나 지움
// - GET  /news        : 관리자가 삭제한 업데이트 소식 번호 목록 (사이트가 이 글들을 안 보여 줌)
// - POST /admin/news  : 업데이트 소식 글 삭제·되살리기 (글 자체는 site/index.html에 있음)
// - 매일 새벽: 보관 기간(RETENTION_DAYS, 기본 180일) 지난 기록 자동 삭제

const EVENTS = new Set(["visit", "login_ok", "login_fail", "auto_login", "logout", "refresh", "click",
  "search", "excel", "admin_view", "admin_excel", "admin_memo", "admin_login_fail"]);

const KINDS = ["오류 수정 요청", "기능 개선", "기타"];
const REQ_MAX = 1000, REQ_IP_HOUR = 10, REQ_DAY = 100;  // 글자 수, IP마다 1시간, 전체 하루 한도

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
    // 의견 게시판. priv=1은 비공개(글 비밀번호가 맞거나 관리자일 때만 내용이 보임. pwh='소금:해시'). status: a=답변 대기, w=검토 중, d=답변 완료
    db.prepare(`CREATE TABLE IF NOT EXISTS reqs (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, ip TEXT, did TEXT,
      kind TEXT NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'a', reply TEXT, reply_ts TEXT,
      priv INTEGER NOT NULL DEFAULT 0, pwh TEXT)`),
    // 관리자가 삭제한 업데이트 소식 (id는 index.html의 data-id)
    db.prepare("CREATE TABLE IF NOT EXISTS news_hidden (id TEXT PRIMARY KEY, ts TEXT NOT NULL)"),
  ]);
  ready = true;
}

const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
// 브라우저가 이미 PBKDF2로 바꿔 보낸 값(pwk)을 소금과 함께 한 번 더 해시해 저장
const pwHash = async (salt, pwk) => hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(salt + pwk)));
const PWK = /^[0-9a-f]{64}$/;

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

// 새 의견을 텔레그램으로 알림. 실패해도 의견은 게시판에 남아 있음
async function telegram(env, r) {
  if (!env.TELEGRAM_BOT_TOKEN || !env.TELEGRAM_CHAT_ID) return;
  const site = (env.ALLOWED_ORIGINS || "").split(",")[0].trim();
  try {
    const res = await fetch(`${env.TELEGRAM_API || "https://api.telegram.org"}/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID,
        text: `[모두의 점빵] 새 의견 ${r.id}번\n종류: ${r.kind}${r.priv ? " (비공개)" : ""}${r.name ? "\n보낸 사람: " + r.name : ""}\n\n${r.body}`,
        reply_markup: { inline_keyboard: [[{ text: "답변 달러 가기", url: site + "/ljh.html" }]] } }) });
    if (!res.ok) console.error("텔레그램 실패", res.status, await res.text());
  } catch (e) { console.error("텔레그램 실패", String(e?.name || "오류")); }
}

export default {
  async fetch(req, env, ctx) {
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

    if ((url.pathname === "/req" && req.method === "GET") || (["/req", "/req/open"].includes(url.pathname) && req.method === "POST")) {
      if (!allowed(env, req.headers.get("Origin") || "")) return json({ ok: false, error: "허용되지 않은 접속이에요." }, 403, h);
      if (!env.REQ_TOKEN) return json({ ok: false, error: "의견 게시판이 아직 준비되지 않았어요." }, 503, h);
      const ip = req.headers.get("CF-Connecting-IP") || "";
      const fails = await env.DB.prepare("SELECT COUNT(*) n FROM logs WHERE ev='req_fail' AND ip=? AND ts>=?")
        .bind(ip, kst(Date.now() - 15 * 60e3)).first("n");
      if (fails >= 20) return json({ ok: false, error: "잠시 막혔어요. 15분 뒤에 다시 해 주세요." }, 429, h);
      const tok = (req.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
      if (!tok || !(await same(tok, env.REQ_TOKEN))) {
        await insert(env, req, "req_fail", "의견 게시판 확인 실패", { page: "main" });
        return json({ ok: false, error: "비밀번호 확인이 안 됐어요. 나갔다가 다시 들어와 주세요." }, 401, h);
      }
      if (req.method === "GET") {
        const { results } = await env.DB.prepare(
          "SELECT id, ts, kind, body, status, reply, reply_ts, priv FROM reqs ORDER BY id DESC LIMIT 300").all();
        // 비공개 글은 내용·답변을 아예 내보내지 않음
        const rows = results.map(r => r.priv ? { id: r.id, ts: r.ts, kind: r.kind, status: r.status, reply_ts: r.reply_ts, priv: 1 } : r);
        return json({ ok: true, rows }, 200, h);
      }
      const text = await req.text();
      if (text.length > 6000) return json({ ok: false, error: "내용이 너무 길어요." }, 413, h);
      let b; try { b = JSON.parse(text) || {}; } catch { return json({ ok: false, error: "내용을 읽지 못했어요." }, 400, h); }
      if (url.pathname === "/req/open") {
        const id = +b.id;
        if (!Number.isInteger(id) || !PWK.test(b.pwk || "")) return json({ ok: false, error: "비밀번호를 넣어 주세요." }, 400, h);
        const bad = await env.DB.prepare("SELECT COUNT(*) n FROM logs WHERE ev='priv_fail' AND ip=? AND ts>=?").bind(ip, kst(Date.now() - 15 * 60e3)).first("n");
        const badAll = await env.DB.prepare("SELECT COUNT(*) n FROM logs WHERE ev='priv_fail' AND detail=? AND ts>=?").bind(`비공개 의견 ${id}번`, kst(Date.now() - 86400e3)).first("n");
        if (bad >= 10 || badAll >= 50) return json({ ok: false, error: "비밀번호를 여러 번 틀려서 잠시 막혔어요. 나중에 다시 해 주세요." }, 429, h);
        const r = await env.DB.prepare("SELECT body, reply, reply_ts, pwh FROM reqs WHERE id=? AND priv=1").bind(id).first();
        if (!r) return json({ ok: false, error: "없는 의견이에요. 새로 고쳐 주세요." }, 404, h);
        const [salt, want] = (r.pwh || ":").split(":");
        if (!want || !(await same(await pwHash(salt, b.pwk), want))) {
          await insert(env, req, "priv_fail", `비공개 의견 ${id}번`, { page: "main", did: b.did });
          return json({ ok: false, error: "비밀번호가 맞지 않아요." }, 403, h);
        }
        return json({ ok: true, body: r.body, reply: r.reply, reply_ts: r.reply_ts }, 200, h);
      }
      const body = String(b.body ?? "").trim();
      if (!KINDS.includes(b.kind)) return json({ ok: false, error: "종류를 골라 주세요." }, 400, h);
      if (!body) return json({ ok: false, error: "내용을 적어 주세요." }, 400, h);
      if (body.length > REQ_MAX) return json({ ok: false, error: `내용은 ${REQ_MAX}자까지 적을 수 있어요.` }, 400, h);
      const priv = b.priv === true ? 1 : 0;
      if (priv && !PWK.test(b.pwk || "")) return json({ ok: false, error: "비공개 비밀번호를 정해 주세요." }, 400, h);
      const mine = await env.DB.prepare("SELECT COUNT(*) n FROM reqs WHERE ip=? AND ts>=?").bind(ip, kst(Date.now() - 3600e3)).first("n");
      const all = await env.DB.prepare("SELECT COUNT(*) n FROM reqs WHERE ts>=?").bind(kst(Date.now() - 86400e3)).first("n");
      if (mine >= REQ_IP_HOUR || all >= REQ_DAY) return json({ ok: false, error: "의견이 너무 많이 들어왔어요. 나중에 다시 보내 주세요." }, 429, h);
      const salt = hex(crypto.getRandomValues(new Uint8Array(16)));
      const id = await env.DB.prepare("INSERT INTO reqs (ts, ip, did, kind, body, priv, pwh) VALUES (?,?,?,?,?,?,?) RETURNING id")
        .bind(kst(), ip, cut(b.did, 40), b.kind, body, priv, priv ? salt + ":" + await pwHash(salt, b.pwk) : null).first("id");
      const name = await env.DB.prepare("SELECT name FROM ip_names WHERE ip=?").bind(ip).first("name");
      ctx.waitUntil(telegram(env, { id, kind: b.kind, body, name, priv }));
      return json({ ok: true, id }, 200, h);
    }

    if (url.pathname === "/news" && req.method === "GET") {
      const { results } = await env.DB.prepare("SELECT id FROM news_hidden ORDER BY id").all();
      return json({ ok: true, hidden: results.map(r => r.id) }, 200, h);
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
      if (url.pathname === "/admin/reqs") {
        const { results } = await env.DB.prepare("SELECT r.id, r.ts, r.ip, r.kind, r.body, r.status, r.reply, r.reply_ts, r.priv, n.name FROM reqs r LEFT JOIN ip_names n ON n.ip=r.ip ORDER BY r.id DESC LIMIT 300").all();
        return json({ ok: true, rows: results }, 200, h);
      }
      // 의견에 답변 달기·상태 바꾸기·지우기
      if (url.pathname === "/admin/req" && req.method === "POST") {
        const b = await req.json().catch(() => ({}));
        const id = +b.id, reply = cut(b.reply, 2000).trim();
        if (!Number.isInteger(id)) return json({ ok: false, error: "의견 번호가 없어요." }, 400, h);
        let r;
        if (b.del === true) r = await env.DB.prepare("DELETE FROM reqs WHERE id=?").bind(id).run();
        else {
          if (!["a", "w", "d"].includes(b.status)) return json({ ok: false, error: "상태가 맞지 않아요." }, 400, h);
          if (b.status === "d" && !reply) return json({ ok: false, error: "답변을 적어 주세요." }, 400, h);
          // 답변 글이 바뀐 때만 답변 시각을 새로 적음
          r = await env.DB.prepare(`UPDATE reqs SET status=?1, reply_ts=CASE WHEN ?2='' THEN NULL WHEN reply IS ?2 THEN reply_ts ELSE ?3 END,
            reply=NULLIF(?2,'') WHERE id=?4`).bind(b.status, reply, kst(), id).run();
        }
        if (!r.meta.changes) return json({ ok: false, error: "없는 의견이에요. 새로 고쳐 주세요." }, 404, h);
        await insert(env, req, "admin_req", `의견 ${id}번 ${b.del === true ? "지움" : { a: "답변 대기", w: "검토 중", d: "답변 완료" }[b.status]}`, { page: "admin", did: b.did });
        return json({ ok: true }, 200, h);
      }
      // 업데이트 소식 글 삭제·되살리기
      if (url.pathname === "/admin/news" && req.method === "POST") {
        const b = await req.json().catch(() => ({}));
        const id = String(b.id ?? "");
        if (!/^\d{8}(-\d{1,3})?$/.test(id) || typeof b.del !== "boolean") return json({ ok: false, error: "소식 번호가 맞지 않아요." }, 400, h);
        if (b.del) await env.DB.prepare("INSERT OR IGNORE INTO news_hidden (id, ts) VALUES (?,?)").bind(id, kst()).run();
        else await env.DB.prepare("DELETE FROM news_hidden WHERE id=?").bind(id).run();
        await insert(env, req, "admin_news", `${cut(b.title, 80) || id} ${b.del ? "삭제" : "되살림"}`, { page: "admin", did: b.did });
        return json({ ok: true }, 200, h);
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
    const old = kst(Date.now() - days * 86400e3);
    await env.DB.prepare("DELETE FROM logs WHERE ts < ?").bind(old).run();
    // 의견 글은 이력으로 남기고, 보관 기간이 지난 IP·기기 번호만 지움
    await env.DB.prepare("UPDATE reqs SET ip=NULL, did=NULL WHERE ts < ? AND (ip IS NOT NULL OR did IS NOT NULL)").bind(old).run();
  },
};
