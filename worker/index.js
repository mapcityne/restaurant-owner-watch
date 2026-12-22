// 모두의 점빵 접속 기록 서버 (Cloudflare Workers + D1)
// - POST /log         : 사이트가 보내는 이용 기록 저장 (IP는 Cloudflare가 알려 주는 진짜 접속 IP)
// - GET  /admin/logs  : 관리자 비밀번호(ADMIN_PASSWORD)로만 조회
// - POST /req         : 사이트 '의견 보내기'로 보낸 의견 저장 + 텔레그램 알림 (사이트 비밀번호로 만든 REQ_TOKEN 필요)
// - POST /req/edit    : 쓴 사람이 의견 고치기·지우기 (글 비밀번호)
// - POST /req/open    : 비공개 의견을 글 비밀번호로 열기
// - POST /req/file    : 의견에 붙일 사진·문서 올리기 (확장자·실제 내용·크기 검사, 조각으로 나눠 D1에 저장)
// - GET  /admin/file  : 첨부 파일 받기 (관리자만. 파일 그대로가 아니라 글자(base64)로만 내보냄)
// - GET  /req         : 의견 게시판 목록 (REQ_TOKEN 필요, IP는 안 내보냄)
// - /admin/reqs, /admin/req : 관리자가 의견을 보고 답변을 달거나 지움
// - GET  /ct        : 연락 기록(전화 결과·다시 전화할 날·메모) 목록 (REQ_TOKEN 필요, IP·기기 번호는 안 내보냄)
// - POST /ct, /ct/del : 연락 기록 남기기, 내가(같은 기기) 남긴 기록 지우기
// - GET  /news        : 관리자가 삭제한 업데이트 소식 번호 목록 (사이트가 이 글들을 안 보여 줌)
// - POST /admin/news  : 업데이트 소식 글 삭제·되살리기 (글 자체는 site/index.html에 있음)
// - POST /admin/didname : 기기 번호에 이름 메모 달기 (IP가 바뀌어도 같은 기기를 알아보는 용도)
// - 매일 새벽: 보관 기간(RETENTION_DAYS, 기본 180일) 지난 기록 자동 삭제

const EVENTS = new Set(["visit", "login_ok", "login_fail", "auto_login", "logout", "refresh", "click",
  "search", "excel", "admin_view", "admin_excel", "admin_memo", "admin_login_fail"]);

const KINDS = ["오류 수정 요청", "기능 개선", "기타"];
const REQ_MAX = 1000, REQ_IP_HOUR = 10, REQ_DAY = 100;  // 글자 수, IP마다 1시간, 전체 하루 한도

// 첨부 파일: 여기 있는 확장자만 받음. 매크로가 들어갈 수 있는 옛 문서(doc, xls, ppt)와 docm·xlsm, 스크립트가 들어가는 svg·html은 받지 않음
const ZIP = "504b0304", OLE = "d0cf11e0a1b11ae1";
const FILES = { png: "89504e470d0a1a0a", jpg: "ffd8ff", jpeg: "ffd8ff", pdf: "255044462d", hwp: OLE, docx: ZIP, xlsx: ZIP, pptx: ZIP, hwpx: ZIP };
const ZIP_MAIN = { docx: /^word\/document\.xml$/, xlsx: /^xl\/workbook\.xml$/, pptx: /^ppt\/presentation\.xml$/, hwpx: /^Contents\// };
const RUNNABLE = "exe|dll|com|scr|pif|msi|msix|bat|cmd|ps1|vbs|vbe|js|jse|mjs|wsf|wsh|hta|jar|apk|lnk|url|reg|cpl|chm|iso|img|sh|php|jsp|asp|aspx|html?|xhtml|svg|docm|xlsm|pptm|xlsb";
const BAD_NAME = new RegExp(`\\.(${RUNNABLE})(\\.|$)`, "i");               // 보고서.exe.pdf 같은 위장
const BAD_ENTRY = new RegExp(`vbaProject|macrosheets\\/|activeX|oleObject|\\.(${RUNNABLE})$`, "i");  // 문서 안의 매크로·실행 파일
const FILE_MAX = 5 * 1024 * 1024, FILE_N = 3, FILE_IP_HOUR = 20, FILE_DAY = 100, FILE_TOTAL = 300 * 1024 * 1024;
const PART = 1048575, FID = /^[0-9a-f]{32}$/;  // 조각 크기(3의 배수라 base64가 딱 떨어짐)
const b64len = n => 4 * Math.ceil(n / 3);

const badFile = m => Object.assign(new Error(m), { user: true });
// 이름에서 경로·제어 문자·글자 방향을 뒤집는 문자(위장용)를 빼고 확장자를 확인
function fileName(v) {
  const name = String(v ?? "").normalize("NFC").split(/[\\/]/).pop()
    .replace(/[\u0000-\u001f\u007f-\u009f\u200b-\u200f\u2028-\u202e\u2060-\u2069\ufeff<>:"|?*]/g, "").replace(/[. ]+$/, "").trim();
  const m = name.match(/^(.+)\.([a-z0-9]+)$/i), ext = m ? m[2].toLowerCase() : "";
  if (!m || !Object.hasOwn(FILES, ext) || BAD_NAME.test(name)) throw badFile("이 종류의 파일은 올릴 수 없어요. png, jpg, pdf, docx, xlsx, pptx, hwp, hwpx만 돼요.");
  return { name: cut(m[1], 80) + "." + ext, ext };
}
// docx·xlsx·pptx·hwpx: 압축 목록을 읽어 진짜 그 문서인지, 매크로나 실행 파일이 들어 있지 않은지 확인
function checkZip(ext, tail) {
  const s = atob(tail), u16 = i => s.charCodeAt(i) | s.charCodeAt(i + 1) << 8, names = [];
  const end = s.lastIndexOf("PK\x05\x06");
  if (end < 0 || end + 22 > s.length) throw badFile("파일이 깨졌거나 문서가 아니에요.");
  const count = u16(end + 10), size = u16(end + 12) + u16(end + 14) * 65536;
  let i = end - size;
  if (i < 0) throw badFile("문서 안이 너무 복잡해서 확인하지 못했어요. PDF로 바꿔서 올려 주세요.");
  while (i < end && s.startsWith("PK\x01\x02", i)) { const n = u16(i + 28); names.push(s.slice(i + 46, i + 46 + n)); i += 46 + n + u16(i + 30) + u16(i + 32); }
  if (i !== end || names.length !== count || !names.some(n => ZIP_MAIN[ext].test(n))) throw badFile("파일 내용이 확장자와 달라요.");
  if (names.some(n => BAD_ENTRY.test(n))) throw badFile("매크로나 실행되는 내용이 든 문서는 올릴 수 없어요. PDF로 바꿔서 올려 주세요.");
}
const dropFiles = (db, where, ...v) => db.batch([
  db.prepare(`DELETE FROM req_parts WHERE fid IN (SELECT id FROM req_files WHERE ${where})`).bind(...v),
  db.prepare(`DELETE FROM req_files WHERE ${where}`).bind(...v)]);

// 올리기 시작({name,size}) → 번호를 받아 조각(?id=&n=)을 차례로 보냄
async function upload(env, req, url, ip) {
  const db = env.DB, fid = url.searchParams.get("id");
  const long = +(req.headers.get("Content-Length") || 0);
  if (long > b64len(PART) + 10) throw badFile("파일이 너무 커요.");
  const text = await req.text();
  if (!fid) {
    if (text.length > 2000) throw badFile("파일 이름이 너무 길어요.");
    let b; try { b = JSON.parse(text) || {}; } catch { throw badFile("파일 정보를 읽지 못했어요."); }
    const { name, ext } = fileName(b.name), size = b.size;
    if (!Number.isInteger(size) || size < 8) throw badFile("빈 파일은 올릴 수 없어요.");
    if (size > FILE_MAX) throw badFile("파일은 하나에 5MB까지 올릴 수 있어요.");
    await dropFiles(db, "req_id IS NULL AND ts<?", kst(Date.now() - 86400e3));  // 올리다 만 파일
    const c = await db.prepare("SELECT COUNT(CASE WHEN ip=?1 AND ts>=?2 THEN 1 END) mine, COUNT(CASE WHEN ts>=?3 THEN 1 END) day, COALESCE(SUM(size),0) total FROM req_files")
      .bind(ip, kst(Date.now() - 3600e3), kst(Date.now() - 86400e3)).first();
    if (c.mine >= FILE_IP_HOUR || c.day >= FILE_DAY || c.total + size > FILE_TOTAL) throw badFile("파일이 너무 많이 올라왔어요. 나중에 다시 하거나 글만 보내 주세요.");
    const id = hex(crypto.getRandomValues(new Uint8Array(16)));
    await db.prepare("INSERT INTO req_files (id, ts, ip, name, ext, size) VALUES (?,?,?,?,?,?)").bind(id, kst(), ip, name, ext, size).run();
    return { ok: true, id };
  }
  const n = +url.searchParams.get("n");
  const f = FID.test(fid) ? await db.prepare("SELECT ext, size FROM req_files WHERE id=? AND req_id IS NULL").bind(fid).first() : null;
  if (!f) throw badFile("파일을 다시 골라 주세요.");
  const parts = Math.ceil(f.size / PART);
  if (!Number.isInteger(n) || n < 0 || n >= parts || text.length !== b64len(n < parts - 1 ? PART : f.size - PART * (parts - 1))
    || !/^[A-Za-z0-9+/]+={0,2}$/.test(text)) throw badFile("파일을 올리다 끊겼어요. 다시 해 주세요.");
  if (n === 0) {
    const head = hex(Uint8Array.from(atob(text.slice(0, 16)), c => c.charCodeAt(0)));
    if (!head.startsWith(FILES[f.ext])) { await dropFiles(db, "id=? AND req_id IS NULL", fid); throw badFile("파일 내용이 확장자와 달라요."); }
  }
  await db.prepare("INSERT OR REPLACE INTO req_parts (fid, n, data) VALUES (?,?,?)").bind(fid, n, text).run();
  return { ok: true };
}
// 의견을 저장하기 전에: 조각이 다 왔는지, 문서 안에 위험한 내용이 없는지 확인
async function checkFiles(env, ids) {
  if (ids === undefined) return [];
  if (!Array.isArray(ids) || ids.length > FILE_N || new Set(ids).size !== ids.length || !ids.every(i => typeof i === "string" && FID.test(i))) throw badFile("파일은 3개까지 올릴 수 있어요.");
  for (const id of ids) {
    const f = await env.DB.prepare("SELECT ext, size, (SELECT COUNT(*) FROM req_parts WHERE fid=id) got FROM req_files WHERE id=? AND req_id IS NULL").bind(id).first();
    if (!f || f.got !== Math.ceil(f.size / PART)) throw badFile("파일이 다 올라오지 않았어요. 파일을 빼고 다시 골라 주세요.");
    if (ZIP_MAIN[f.ext]) {
      const { results } = await env.DB.prepare("SELECT substr(data, -200000) t FROM req_parts WHERE fid=? ORDER BY n DESC LIMIT 2").bind(id).all();
      checkZip(f.ext, results.reverse().map(r => r.t).join(""));
    }
  }
  return ids;
}

// 글 비밀번호 확인 (여러 번 틀리면 잠시 막음). 맞으면 글, 아니면 { error, status }
async function openPriv(env, req, ip, id, b) {
  const bad = await env.DB.prepare("SELECT COUNT(*) n FROM logs WHERE ev='priv_fail' AND ip=? AND ts>=?").bind(ip, kst(Date.now() - 15 * 60e3)).first("n");
  const badAll = await env.DB.prepare("SELECT COUNT(*) n FROM logs WHERE ev='priv_fail' AND detail=? AND ts>=?").bind(`의견 ${id}번 비밀번호`, kst(Date.now() - 86400e3)).first("n");
  if (bad >= 10 || badAll >= 50) return { error: "비밀번호를 여러 번 틀려서 잠시 막혔어요. 나중에 다시 해 주세요.", status: 429 };
  const r = await env.DB.prepare("SELECT body, reply, reply_ts, priv, pwh FROM reqs WHERE id=?").bind(id).first();
  if (!r) return { error: "없는 의견이에요. 새로 고쳐 주세요.", status: 404 };
  if (!r.pwh) return { error: "비밀번호 없이 올린 예전 의견이라 고치거나 지울 수 없어요.", status: 403 };
  const [salt, want] = (r.pwh || ":").split(":");
  if (!want || !(await same(await pwHash(salt, b.pwk), want))) {
    await insert(env, req, "priv_fail", `의견 ${id}번 비밀번호`, { page: "main", did: b.did });
    return { error: "비밀번호가 맞지 않아요.", status: 403 };
  }
  return r;
}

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
    // 기기 번호(did: 첫 방문 때 브라우저에 저장한 무작위 번호)마다 기기 정보와 이름 메모. 정보는 보관 기간이 지나면 지우고 이름만 남김
    db.prepare("CREATE TABLE IF NOT EXISTS devices (did TEXT PRIMARY KEY, name TEXT, info TEXT, seen TEXT)"),
    // 의견 게시판. pwh='소금:해시'는 글 비밀번호(수정·삭제에 필요). priv=1은 비공개(글 비밀번호가 맞거나 관리자일 때만 내용이 보임). status: a=답변 대기, w=검토 중, d=답변 완료
    db.prepare(`CREATE TABLE IF NOT EXISTS reqs (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, ip TEXT, did TEXT,
      kind TEXT NOT NULL, body TEXT NOT NULL, status TEXT NOT NULL DEFAULT 'a', reply TEXT, reply_ts TEXT,
      priv INTEGER NOT NULL DEFAULT 0, pwh TEXT)`),
    // 의견 첨부 파일. req_id가 비어 있으면 아직 의견과 함께 보내지 않은 것(하루 뒤 지움). 내용은 base64 조각으로
    db.prepare(`CREATE TABLE IF NOT EXISTS req_files (id TEXT PRIMARY KEY, req_id INTEGER, ts TEXT NOT NULL, ip TEXT, name TEXT NOT NULL, ext TEXT NOT NULL, size INTEGER NOT NULL)`),
    db.prepare("CREATE INDEX IF NOT EXISTS req_files_req ON req_files(req_id)"),
    db.prepare("CREATE TABLE IF NOT EXISTS req_parts (fid TEXT NOT NULL, n INTEGER NOT NULL, data TEXT NOT NULL, PRIMARY KEY (fid, n))"),
    // 가게별 연락 기록. lcns=인허가번호, res: o=통화함 b=부재중 x=거절, again=다시 전화할 날, chng=기록할 때의 대표자 변경일
    db.prepare(`CREATE TABLE IF NOT EXISTS contacts (id INTEGER PRIMARY KEY AUTOINCREMENT, ts TEXT NOT NULL, lcns TEXT NOT NULL,
      res TEXT NOT NULL, again TEXT, memo TEXT, who TEXT NOT NULL, chng TEXT, did TEXT, ip TEXT)`),
    db.prepare("CREATE INDEX IF NOT EXISTS contacts_ts ON contacts(ts)"),
    // 연락 기록이 바뀔 때마다 1씩 커지는 번호: 그대로면 목록을 다시 읽지 않음
    db.prepare("CREATE TABLE IF NOT EXISTS ct_ver (k INTEGER PRIMARY KEY, v INTEGER NOT NULL)"),
    db.prepare("INSERT OR IGNORE INTO ct_ver (k, v) VALUES (1, 1)"),
    // 관리자가 삭제한 업데이트 소식 (id는 index.html의 data-id)
    db.prepare("CREATE TABLE IF NOT EXISTS news_hidden (id TEXT PRIMARY KEY, ts TEXT NOT NULL)"),
  ]);
  // 12/22에 늘어난 칸: 통신사와 대략 지역 (둘 다 Cloudflare가 IP로 어림잡아 알려 주는 값)
  const has = new Set((await db.prepare("PRAGMA table_info(logs)").all()).results.map(c => c.name));
  for (const c of ["isp", "area"]) if (!has.has(c)) await db.prepare(`ALTER TABLE logs ADD COLUMN ${c} TEXT`).run().catch(e => { if (!/duplicate/i.test(String(e))) throw e; });
  const hasReq = new Set((await db.prepare("PRAGMA table_info(reqs)").all()).results.map(c => c.name));
  if (!hasReq.has("edit_ts")) await db.prepare("ALTER TABLE reqs ADD COLUMN edit_ts TEXT").run().catch(e => { if (!/duplicate/i.test(String(e))) throw e; });
  ready = true;
}

const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, "0")).join("");
// 브라우저가 이미 PBKDF2로 바꿔 보낸 값(pwk)을 소금과 함께 한 번 더 해시해 저장
const pwHash = async (salt, pwk) => hex(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(salt + pwk)));
const PWK = /^[0-9a-f]{64}$/;

// 한국 시간 'YYYY-MM-DD HH:MM:SS'
const kst = (ms = Date.now()) => new Date(ms + 9 * 3600e3).toISOString().slice(0, 19).replace("T", " ");
const cut = (v, n) => String(v ?? "").slice(0, n);
const DID = /^[a-z0-9]{6,40}$/;
// 사이트가 보낸 기기 정보(운영체제) 저장. 브라우저와 버전은 접속 기록의 ua에 이미 있음
async function saveDevice(db, did, d) {
  if (!d || typeof d !== "object" || typeof did !== "string" || !DID.test(did)) return;
  const info = JSON.stringify({ os: cut(d.os, 30) });
  await db.prepare("INSERT INTO devices (did, info, seen) VALUES (?,?,?) ON CONFLICT(did) DO UPDATE SET info=excluded.info, seen=excluded.seen").bind(did, info, kst()).run();
}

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
  status, headers: { "Content-Type": "application/json; charset=utf-8", "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff", ...h } });

async function same(a, b) {
  const enc = new TextEncoder();
  const [x, y] = await Promise.all([a, b].map(s => crypto.subtle.digest("SHA-256", enc.encode(s))));
  const u = new Uint8Array(x), v = new Uint8Array(y);
  let d = 0; for (let i = 0; i < u.length; i++) d |= u[i] ^ v[i];
  return d === 0;
}

const AREA = { 11: "서울", 26: "부산", 27: "대구", 28: "인천", 29: "광주", 30: "대전", 31: "울산", 41: "경기", 42: "강원", 43: "충북", 44: "충남", 45: "전북", 46: "전남", 47: "경북", 48: "경남", 49: "제주", 50: "세종", 51: "강원", 52: "전북" };
const ISP = [[/korea telecom|^kt\b/i, "KT"], [/sk ?telecom/i, "SK텔레콤"], [/sk ?broadband|hanaro/i, "SK브로드밴드"], [/^lg ?(u\+|uplus|powercomm|dacom|telecom)/i, "LG유플러스"]];
const ispOf = cf => { const o = cf?.asOrganization || ""; return cut((ISP.find(([re]) => re.test(o)) || [0, o])[1], 60); };
const areaOf = cf => cut((cf?.country === "KR" && AREA[cf.regionCode]) || cf?.region || cf?.city, 40);
async function insert(env, req, ev, detail, extra = {}) {
  await env.DB.prepare("INSERT INTO logs (ts, ip, country, did, sid, ev, detail, page, ua, isp, area) VALUES (?,?,?,?,?,?,?,?,?,?,?)")
    .bind(kst(), req.headers.get("CF-Connecting-IP") || "", req.cf?.country || "", cut(extra.did, 40),
      cut(extra.sid, 40), ev, cut(detail, 400), cut(extra.page, 60), cut(req.headers.get("User-Agent"), 300), ispOf(req.cf), areaOf(req.cf)).run();
}

// 이름을 안 단 기기의 주인을 지난 이력으로 추정: ① 이름 메모가 있는 IP를 쓴 적이 있으면 그 이름(가장 많이 쓴 것)
// ② 없으면, 이름을 단 기기와 같은 IP를 쓰고 기기 종류도 같으면 그 이름 (방문 기록을 지워 번호가 새로 생긴 경우)
async function guessNames(db, names, devs) {
  const { results } = await db.prepare("SELECT did, ip, MAX(ua) ua, COUNT(*) n FROM logs WHERE did<>'' AND ip<>'' GROUP BY did, ip").all();
  const kind = ua => String(ua || "").replace(/[\d._]+/g, ""), byIp = {}, votes = {};
  for (const r of results) if (devs[r.did]?.name) (byIp[r.ip] ||= []).push({ name: devs[r.did].name, kind: kind(r.ua) });
  for (const r of results) {
    if (devs[r.did]?.name) continue;
    const v = votes[r.did] ||= { ip: {}, dev: {} };
    if (names[r.ip]) v.ip[names[r.ip]] = (v.ip[names[r.ip]] || 0) + r.n;
    else for (const name of new Set((byIp[r.ip] || []).filter(x => x.kind === kind(r.ua)).map(x => x.name))) v.dev[name] = (v.dev[name] || 0) + r.n;
  }
  for (const [did, v] of Object.entries(votes)) {
    const by = Object.keys(v.ip).length ? "ip" : "dev", top = Object.entries(v[by]).sort((a, b) => b[1] - a[1]);
    if (top.length) devs[did] = { ...devs[did], guess: top[0][0], why: { by, n: top[0][1], other: top.slice(1, 4).map(x => x[0]) } };
  }
}

// 연락 기록: 사이트 비밀번호를 통과한 사람끼리 함께 봄. 지우기는 남긴 기기에서만
const CT_IP_HOUR = 300, CT_DAY = 3000, CT_MEMO = 300;
async function contacts(env, req, url, ip, h) {
  const db = env.DB, bump = db.prepare("UPDATE ct_ver SET v=v+1 WHERE k=1");
  if (req.method === "GET") {
    const v = String(await db.prepare("SELECT v FROM ct_ver WHERE k=1").first("v"));
    if (url.searchParams.get("v") === v) return json({ ok: true, same: true }, 200, h);
    const did = cut(url.searchParams.get("did"), 40);
    const { results } = await db.prepare("SELECT id, ts, lcns, res, again, memo, who, chng, (?1<>'' AND did=?1) mine FROM contacts ORDER BY id DESC LIMIT 20000").bind(did).all();
    return json({ ok: true, v, rows: results }, 200, h);
  }
  const text = await req.text();
  if (text.length > 3000) return json({ ok: false, error: "내용이 너무 길어요." }, 413, h);
  let b; try { b = JSON.parse(text) || {}; } catch { return json({ ok: false, error: "내용을 읽지 못했어요." }, 400, h); }
  const did = typeof b.did === "string" && DID.test(b.did) ? b.did : "";
  if (url.pathname === "/ct/del") {
    if (!Number.isInteger(b.id) || !did) return json({ ok: false, error: "지울 기록을 찾지 못했어요." }, 400, h);
    const r = await db.prepare("DELETE FROM contacts WHERE id=? AND did=?").bind(b.id, did).run();
    if (!r.meta.changes) return json({ ok: false, error: "이 기기에서 남긴 기록만 지울 수 있어요." }, 403, h);
    await bump.run();
    await insert(env, req, "ct_del", `연락 기록 ${b.id}번 지움`, { page: "main", did });
    return json({ ok: true }, 200, h);
  }
  const lcns = String(b.lcns ?? ""), who = String(b.who ?? "").trim(), memo = String(b.memo ?? "").trim(), again = String(b.again ?? ""), chng = String(b.chng ?? "");
  if (!/^[0-9A-Za-z-]{5,30}$/.test(lcns)) return json({ ok: false, error: "가게를 다시 골라 주세요." }, 400, h);
  if (!["o", "b", "x"].includes(b.res)) return json({ ok: false, error: "전화 결과를 골라 주세요." }, 400, h);
  if (!who || who.length > 20) return json({ ok: false, error: "기록하는 사람 이름을 20자까지 적어 주세요." }, 400, h);
  if (memo.length > CT_MEMO) return json({ ok: false, error: `메모는 ${CT_MEMO}자까지 적을 수 있어요.` }, 400, h);
  if (again && (!/^\d{4}-\d\d-\d\d$/.test(again) || isNaN(Date.parse(again)) || again < kst().slice(0, 10))) return json({ ok: false, error: "다시 전화할 날은 오늘이나 그 뒤로 골라 주세요." }, 400, h);
  const c = await db.prepare("SELECT COUNT(*) day, COUNT(CASE WHEN ip=?1 AND ts>=?2 THEN 1 END) mine FROM contacts WHERE ts>=?3").bind(ip, kst(Date.now() - 3600e3), kst(Date.now() - 86400e3)).first();
  if (c.mine >= CT_IP_HOUR || c.day >= CT_DAY) return json({ ok: false, error: "기록이 너무 많이 들어왔어요. 나중에 다시 해 주세요." }, 429, h);
  await db.batch([db.prepare("INSERT INTO contacts (ts, lcns, res, again, memo, who, chng, did, ip) VALUES (?,?,?,?,?,?,?,?,?)")
    .bind(kst(), lcns, b.res, again || null, memo || null, who, /^\d{8}$/.test(chng) ? chng : null, did, ip), bump]);
  return json({ ok: true }, 200, h);
}

// 새 의견을 텔레그램으로 알림. 실패해도 의견은 게시판에 남아 있음
async function telegram(env, r) {
  if (!env.TELEGRAM_BOT_TOKEN || !env.TELEGRAM_CHAT_ID) return;
  const site = (env.ALLOWED_ORIGINS || "").split(",")[0].trim();
  try {
    const res = await fetch(`${env.TELEGRAM_API || "https://api.telegram.org"}/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID,
        text: `[모두의 점빵] ${r.edited ? "고친" : "새"} 의견 ${r.id}번${r.edited ? "" : "\n종류: " + r.kind}${r.priv ? " (비공개)" : ""}${r.name ? "\n보낸 사람: " + r.name : ""}${r.files ? `\n첨부 파일: ${r.files}개` : ""}\n\n${r.body}`,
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
      await saveDevice(env.DB, body.did, body.dev);
      return json({ ok: true }, 200, h);
    }

    if ((["/req", "/ct"].includes(url.pathname) && req.method === "GET") || (["/req", "/req/open", "/req/file", "/req/edit", "/ct", "/ct/del"].includes(url.pathname) && req.method === "POST")) {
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
      if (url.pathname.startsWith("/ct")) return contacts(env, req, url, ip, h);
      if (req.method === "GET") {
        const { results } = await env.DB.prepare(
          "SELECT id, ts, kind, body, status, reply, reply_ts, priv, edit_ts, pwh IS NOT NULL pw, (SELECT COUNT(*) FROM req_files f WHERE f.req_id=reqs.id) files FROM reqs ORDER BY id DESC LIMIT 300").all();
        // 비공개 글은 내용·답변을 아예 내보내지 않음
        const rows = results.map(r => r.priv ? { id: r.id, ts: r.ts, kind: r.kind, status: r.status, reply_ts: r.reply_ts, priv: 1, pw: r.pw, edit_ts: r.edit_ts, files: r.files } : r);
        return json({ ok: true, rows }, 200, h);
      }
      if (url.pathname === "/req/file") {
        try { return json(await upload(env, req, url, ip), 200, h); }
        catch (e) { if (!e.user) throw e; return json({ ok: false, error: e.message }, 400, h); }
      }
      const text = await req.text();
      if (text.length > 6000) return json({ ok: false, error: "내용이 너무 길어요." }, 413, h);
      let b; try { b = JSON.parse(text) || {}; } catch { return json({ ok: false, error: "내용을 읽지 못했어요." }, 400, h); }
      if (url.pathname === "/req/open") {
        const id = +b.id;
        if (!Number.isInteger(id) || !PWK.test(b.pwk || "")) return json({ ok: false, error: "비밀번호를 넣어 주세요." }, 400, h);
        const r = await openPriv(env, req, ip, id, b);
        if (r.error) return json({ ok: false, error: r.error }, r.status, h);
        return json({ ok: true, body: r.body, reply: r.reply, reply_ts: r.reply_ts }, 200, h);
      }
      // 쓴 사람이 글 비밀번호로 고치기·지우기
      if (url.pathname === "/req/edit") {
        const id = +b.id;
        if (!Number.isInteger(id) || !PWK.test(b.pwk || "")) return json({ ok: false, error: "비밀번호를 넣어 주세요." }, 400, h);
        const r = await openPriv(env, req, ip, id, b);
        if (r.error) return json({ ok: false, error: r.error }, r.status, h);
        const many = await env.DB.prepare("SELECT COUNT(*) n FROM logs WHERE ev='req_edit' AND ip=? AND ts>=?").bind(ip, kst(Date.now() - 3600e3)).first("n");
        if (many >= 30) return json({ ok: false, error: "너무 자주 고쳤어요. 나중에 다시 해 주세요." }, 429, h);
        if (b.del === true) {
          await env.DB.prepare("DELETE FROM reqs WHERE id=?").bind(id).run();
          await dropFiles(env.DB, "req_id=?", id);
        } else {
          const body = String(b.body ?? "").trim();
          if (!body) return json({ ok: false, error: "내용을 적어 주세요." }, 400, h);
          if (body.length > REQ_MAX) return json({ ok: false, error: `내용은 ${REQ_MAX}자까지 적을 수 있어요.` }, 400, h);
          // 답변이 달린 뒤에는 질문과 답변이 어긋나지 않게 못 고침
          const u = await env.DB.prepare("UPDATE reqs SET body=?, edit_ts=? WHERE id=? AND status<>'d' AND reply IS NULL").bind(body, kst(), id).run();
          if (!u.meta.changes) return json({ ok: false, error: "답변이 달린 의견은 고칠 수 없어요. 새로 보내 주세요." }, 409, h);
          ctx.waitUntil(telegram(env, { id, body, priv: r.priv, edited: true }));
        }
        await insert(env, req, "req_edit", `의견 ${id}번 ${b.del === true ? "쓴 사람이 지움" : "쓴 사람이 고침"}`, { page: "main", did: b.did });
        return json({ ok: true }, 200, h);
      }
      const body = String(b.body ?? "").trim();
      if (!KINDS.includes(b.kind)) return json({ ok: false, error: "종류를 골라 주세요." }, 400, h);
      if (!body) return json({ ok: false, error: "내용을 적어 주세요." }, 400, h);
      if (body.length > REQ_MAX) return json({ ok: false, error: `내용은 ${REQ_MAX}자까지 적을 수 있어요.` }, 400, h);
      const priv = b.priv === true ? 1 : 0;
      if (!PWK.test(b.pwk || "")) return json({ ok: false, error: "비밀번호를 4자 이상 정해 주세요." }, 400, h);
      const mine = await env.DB.prepare("SELECT COUNT(*) n FROM reqs WHERE ip=? AND ts>=?").bind(ip, kst(Date.now() - 3600e3)).first("n");
      const all = await env.DB.prepare("SELECT COUNT(*) n FROM reqs WHERE ts>=?").bind(kst(Date.now() - 86400e3)).first("n");
      if (mine >= REQ_IP_HOUR || all >= REQ_DAY) return json({ ok: false, error: "의견이 너무 많이 들어왔어요. 나중에 다시 보내 주세요." }, 429, h);
      let files; try { files = await checkFiles(env, b.files); }
      catch (e) { if (!e.user) throw e; return json({ ok: false, error: e.message }, 400, h); }
      const salt = hex(crypto.getRandomValues(new Uint8Array(16)));
      const id = await env.DB.prepare("INSERT INTO reqs (ts, ip, did, kind, body, priv, pwh) VALUES (?,?,?,?,?,?,?) RETURNING id")
        .bind(kst(), ip, cut(b.did, 40), b.kind, body, priv, salt + ":" + await pwHash(salt, b.pwk)).first("id");
      const name = await env.DB.prepare("SELECT COALESCE((SELECT name FROM devices WHERE did=?), (SELECT name FROM ip_names WHERE ip=?)) name").bind(cut(b.did, 40), ip).first("name");
      if (files.length) await env.DB.batch(files.map(f => env.DB.prepare("UPDATE req_files SET req_id=? WHERE id=? AND req_id IS NULL").bind(id, f)));
      ctx.waitUntil(telegram(env, { id, kind: b.kind, body, name, priv, files: files.length }));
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
          "SELECT id, ts, ip, country, did, sid, ev, detail, page, ua, isp, area FROM logs WHERE ts>=? AND ts<=? ORDER BY ts DESC, id DESC LIMIT ?")
          .bind(from + " 00:00:00", to + " 23:59:59", limit).all();
        const names = {};
        (await env.DB.prepare("SELECT ip, name FROM ip_names").all()).results.forEach(r => { names[r.ip] = r.name; });
        const devs = {};
        (await env.DB.prepare("SELECT did, name, info FROM devices WHERE name IS NOT NULL OR seen>=?").bind(from + " 00:00:00").all()).results
          .forEach(r => { devs[r.did] = { name: r.name || "", ...JSON.parse(r.info || "{}") }; });
        await guessNames(env.DB, names, devs);
        await insert(env, req, "admin_view", `${from} ~ ${to} 조회`, { page: "admin", did: p.get("did") });
        return json({ ok: true, from, to, retention: +(env.RETENTION_DAYS || 180), rows: results, names, devs }, 200, h);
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
      // 기기 이름 메모 저장 (name이 비어 있으면 메모 지움)
      if (url.pathname === "/admin/didname" && req.method === "POST") {
        const b = await req.json().catch(() => ({}));
        const id = String(b.id ?? ""), name = cut(b.name, 30).trim();
        if (!DID.test(id)) return json({ ok: false, error: "기기 번호가 맞지 않아요." }, 400, h);
        if (name) await env.DB.prepare("INSERT INTO devices (did, name) VALUES (?,?) ON CONFLICT(did) DO UPDATE SET name=excluded.name").bind(id, name).run();
        else await env.DB.prepare("UPDATE devices SET name=NULL WHERE did=?").bind(id).run();
        const code = "기기 " + id.slice(0, 4).toUpperCase();
        await insert(env, req, "admin_memo", name ? `${code} → ${name}` : `${code} 메모 지움`, { page: "admin", did: b.did });
        return json({ ok: true }, 200, h);
      }
      if (url.pathname === "/admin/reqs") {
        const { results } = await env.DB.prepare("SELECT r.id, r.ts, r.ip, r.kind, r.body, r.status, r.reply, r.reply_ts, r.priv, r.edit_ts, COALESCE(d.name, n.name) name FROM reqs r LEFT JOIN ip_names n ON n.ip=r.ip LEFT JOIN devices d ON d.did=r.did ORDER BY r.id DESC LIMIT 300").all();
        const files = (await env.DB.prepare("SELECT id, req_id, name, ext, size FROM req_files WHERE req_id IS NOT NULL ORDER BY rowid").all()).results;
        return json({ ok: true, rows: results.map(r => ({ ...r, files: files.filter(f => f.req_id === r.id) })) }, 200, h);
      }
      // 첨부 파일 조각 받기
      if (url.pathname === "/admin/file" && req.method === "GET") {
        const id = url.searchParams.get("id") || "", n = +(url.searchParams.get("n") || 0);
        const r = FID.test(id) && Number.isInteger(n) ? await env.DB.prepare(
          "SELECT p.data, f.size FROM req_parts p JOIN req_files f ON f.id=p.fid WHERE p.fid=? AND p.n=? AND f.req_id IS NOT NULL").bind(id, n).first() : null;
        if (!r) return json({ ok: false, error: "없는 파일이에요. 새로 고쳐 주세요." }, 404, h);
        return json({ ok: true, data: r.data, parts: Math.ceil(r.size / PART) }, 200, h);
      }
      // 의견에 답변 달기·상태 바꾸기·지우기
      if (url.pathname === "/admin/req" && req.method === "POST") {
        const b = await req.json().catch(() => ({}));
        const id = +b.id, reply = cut(b.reply, 2000).trim();
        if (!Number.isInteger(id)) return json({ ok: false, error: "의견 번호가 없어요." }, 400, h);
        let r;
        if (b.del === true) {
          r = await env.DB.prepare("DELETE FROM reqs WHERE id=?").bind(id).run();
          await dropFiles(env.DB, "req_id=?", id);
        }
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
    // 이름을 단 기기는 이름만 남기고, 나머지는 통째로 지움
    await env.DB.prepare("DELETE FROM devices WHERE name IS NULL AND (seen IS NULL OR seen < ?)").bind(old).run();
    await env.DB.prepare("UPDATE devices SET info=NULL, seen=NULL WHERE seen < ?").bind(old).run();
    // 첨부 파일은 보관 기간이 지나거나 올리다 만 채 하루가 지나면 지움
    await dropFiles(env.DB, "ts < ? OR (req_id IS NULL AND ts < ?)", old, kst(Date.now() - 86400e3));
    // 의견 글은 이력으로 남기고, 보관 기간이 지난 IP·기기 번호만 지움
    await env.DB.prepare("UPDATE reqs SET ip=NULL, did=NULL WHERE ts < ? AND (ip IS NOT NULL OR did IS NOT NULL)").bind(old).run();
    // 연락 기록도 이력으로 남기고 보관 기간이 지난 IP만 지움(기기 번호는 남긴 사람이 지울 때 필요해서 둠)
    await env.DB.prepare("UPDATE contacts SET ip=NULL WHERE ts < ? AND ip IS NOT NULL").bind(old).run();
  },
};
