// 의견 게시판: 한 줄 의견과 답글. 저장소는 접속 기록과 같은 D1(store-log)의 talk, talk_up 표
// - GET  /board?reg=&dong=&k=&who=&p=  목록(8개씩)과 지역마다 글 수
// - GET  /board/one?id=                글 하나와 답글
// - POST /board                        글(up 없음)이나 답글(up=글 번호) 쓰기
// - POST /board/del                    쓴 기기에 저장된 값이나 관리자 비밀번호로 지우기
// - POST /board/good                   도움돼요(한 사람이 한 번)
// IP는 그대로 두지 않고 되돌릴 수 없는 값으로만 남김(너무 많이 쓰는 것을 막는 데 씀)
const WHO = ["창업 준비", "사장님", "동네 손님"];
const PER = 8, HOUR = 12, DAY = 400, TRY = 10;
const TABLES = [
  "CREATE TABLE IF NOT EXISTS talk(id INTEGER PRIMARY KEY AUTOINCREMENT, up INTEGER, ts INTEGER NOT NULL, reg TEXT, dong TEXT, k TEXT, who TEXT, name TEXT, body TEXT NOT NULL, pw TEXT NOT NULL, ip TEXT NOT NULL)",
  "CREATE INDEX IF NOT EXISTS talk_up_ts ON talk(up, ts)",
  "CREATE TABLE IF NOT EXISTS talk_up(id INTEGER, ip TEXT, ts INTEGER, PRIMARY KEY(id, ip))",
  "CREATE TABLE IF NOT EXISTS talk_try(ip TEXT, ts INTEGER)",
];
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
async function mac(key, text) {
  const e = new TextEncoder(), k = await crypto.subtle.importKey("raw", e.encode(key), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  return hex(await crypto.subtle.sign("HMAC", k, e.encode(text)));
}
async function pwh(env, pw, salt = hex(crypto.getRandomValues(new Uint8Array(8)))) {
  const e = new TextEncoder(), k = await crypto.subtle.importKey("raw", e.encode(pw), "PBKDF2", false, ["deriveBits"]);
  return salt + ":" + hex(await crypto.subtle.deriveBits({ name: "PBKDF2", hash: "SHA-256", salt: e.encode(salt + env.SITE_TOKEN), iterations: 20000 }, k, 256));
}
// 보이지 않는 글자를 빼고, 길이를 자름
const text = (v, n, line) => typeof v === "string" ? v.normalize("NFC").replace(line ? /[\p{C}\s]+/gu : /[^\P{C}\n]/gu, line ? " " : "").replace(/\n{3,}/g, "\n\n").trim().slice(0, n) : "";

let ready = null;
export async function board(req, env, url, json, same) {
  const db = env.DB, bad = (m, c = 400) => json({ error: m }, c), now = Date.now(), act = url.pathname.slice(6), q = url.searchParams;
  // 표가 없을 때만 만듦(읽을 때마다 쓰기가 겹치지 않게)
  ready ||= db.prepare("SELECT 1 FROM talk_try LIMIT 1").all().catch(() => db.batch(TABLES.map(x => db.prepare(x)))).catch(e => { ready = null; throw e; });
  await ready;
  const ip = (await mac(env.SITE_TOKEN, "talk|" + (req.headers.get("CF-Connecting-IP") || "-"))).slice(0, 24);
  const GOOD = "(SELECT COUNT(*) FROM talk_up u WHERE u.id=t.id) good";
  if (req.method === "GET" && act === "") {
    const w = ["t.up IS NULL"], a = [];
    for (const c of ["reg", "dong", "k", "who"]) if (q.get(c)) { w.push(`t.${c}=?`); a.push(q.get(c).slice(0, 60)); }
    const p = Math.min(500, Math.max(0, parseInt(q.get("p")) || 0)), W = w.join(" AND ");
    const [L, n, r] = await db.batch([
      db.prepare(`SELECT t.id, t.ts, t.reg, t.dong, t.k, t.who, t.name, t.body, (SELECT COUNT(*) FROM talk c WHERE c.up=t.id) re, ${GOOD} FROM talk t WHERE ${W} ORDER BY t.id DESC LIMIT ${PER} OFFSET ${p * PER}`).bind(...a),
      db.prepare(`SELECT COUNT(*) n FROM talk t WHERE ${W}`).bind(...a),
      db.prepare("SELECT reg, COUNT(*) n FROM talk WHERE up IS NULL GROUP BY reg"),
    ]);
    return json({ list: L.results, n: n.results[0].n, per: PER, regs: r.results });
  }
  if (req.method === "GET" && act === "/one") {
    const id = parseInt(q.get("id")), c = "t.id, t.ts, t.reg, t.dong, t.k, t.who, t.name, t.body";
    if (!(id > 0)) return bad("글 번호가 없어요.");
    const t = await db.prepare(`SELECT ${c}, ${GOOD} FROM talk t WHERE t.id=? AND t.up IS NULL`).bind(id).first();
    if (!t) return bad("지워진 글이에요.", 404);
    return json({ ...t, re: (await db.prepare(`SELECT ${c} FROM talk t WHERE t.up=? ORDER BY t.id LIMIT 200`).bind(id).all()).results });
  }
  if (req.method !== "POST" || !["", "/del", "/good"].includes(act)) return bad("없는 주소예요.", 404);
  if (+(req.headers.get("Content-Length") || 0) > 20000) return bad("글이 너무 길어요.", 413);
  let b; try { b = await req.json(); } catch { b = null; }
  if (!b || typeof b !== "object") return bad("보낸 내용을 읽지 못했어요.");
  if (act === "/good") {
    const id = parseInt(b.id);
    if (!await db.prepare("SELECT 1 FROM talk WHERE id=? AND up IS NULL").bind(id || 0).first()) return bad("지워진 글이에요.", 404);
    await db.prepare("INSERT OR IGNORE INTO talk_up(id,ip,ts) VALUES(?,?,?)").bind(id, ip, now).run();
    return json({ good: await db.prepare("SELECT COUNT(*) n FROM talk_up WHERE id=?").bind(id).first("n") });
  }
  const pw = typeof b.pw === "string" ? b.pw : "";
  if (act === "/del") {
    await db.prepare("DELETE FROM talk_try WHERE ts<?").bind(now - 3600e3).run();
    if (await db.prepare("SELECT COUNT(*) n FROM talk_try WHERE ip=?").bind(ip).first("n") >= TRY) return bad("비밀번호를 너무 많이 틀렸어요. 한 시간 뒤에 다시 해 주세요.", 429);
    const t = await db.prepare("SELECT id, pw FROM talk WHERE id=?").bind(parseInt(b.id) || 0).first();
    if (!t) return bad("이미 지워진 글이에요.", 404);
    const boss = env.ADMIN_PASSWORD && same(await mac(env.SITE_TOKEN, pw), await mac(env.SITE_TOKEN, env.ADMIN_PASSWORD));
    if (!boss && !same(await pwh(env, pw.slice(0, 40), t.pw.split(":")[0]), t.pw)) {
      await db.prepare("INSERT INTO talk_try(ip,ts) VALUES(?,?)").bind(ip, now).run();
      return bad("비밀번호가 맞지 않아요.", 403);
    }
    await db.batch([db.prepare("DELETE FROM talk_up WHERE id=?").bind(t.id), db.prepare("DELETE FROM talk WHERE id=? OR up=?").bind(t.id, t.id)]);
    return json({ ok: true });
  }
  const up = b.up ? parseInt(b.up) : null, body = text(b.body, 300), name = text(b.name, 12, 1) || "이름 없음", who = WHO.includes(b.who) ? b.who : WHO[0];
  if (body.length < 2) return bad("두 글자 넘게 적어 주세요.");
  if (pw.length < 16 || pw.length > 40) return bad("화면을 새로 고친 뒤 다시 써 주세요.");
  if (/https?:|www\.|\.(com|net|kr|co|me|io)\b/i.test(body + " " + name)) return bad("광고를 막으려고 인터넷 주소는 적을 수 없어요.");
  if (/01[016789][-. ]?\d{3,4}[-. ]?\d{4}/.test(body + " " + name)) return bad("누구나 보는 곳이라 전화번호는 적을 수 없어요.");
  if (up !== null && !await db.prepare("SELECT 1 FROM talk WHERE id=? AND up IS NULL").bind(up || 0).first()) return bad("지워진 글이에요.", 404);
  const mine = await db.prepare("SELECT COUNT(*) n FROM talk WHERE ip=? AND ts>?").bind(ip, now - 3600e3).first("n"), all = await db.prepare("SELECT COUNT(*) n FROM talk WHERE ts>?").bind(now - 86400e3).first("n");
  if (mine >= HOUR || all >= DAY) return bad("짧은 시간에 글이 너무 많아요. 나중에 다시 써 주세요.", 429);
  const r = await db.prepare("INSERT INTO talk(up,ts,reg,dong,k,who,name,body,pw,ip) VALUES(?,?,?,?,?,?,?,?,?,?)")
    .bind(up, now, up ? null : text(b.reg, 20, 1) || null, up ? null : text(b.dong, 40, 1) || null, up ? null : text(b.k, 10, 1) || null, who, name, body, await pwh(env, pw), ip).run();
  return json({ id: r.meta.last_row_id });
}
