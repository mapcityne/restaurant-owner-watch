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
// - GET  /news        : 관리자가 삭제한 업데이트 소식 번호 목록 (사이트가 이 글들을 안 보여 줌)
// - POST /admin/news  : 업데이트 소식 글 삭제·되살리기 (글 자체는 site/index.html에 있음)
// - POST /admin/didname : 기기 번호에 이름 메모 달기 (IP가 바뀌어도 같은 기기를 알아보는 용도)
// - /admin/collect    : 수집 이력(자료별로 언제 몇 건 받았는지). POST는 자동 갱신(collect_log.py)이 보냄, GET은 관리자 페이지
// - /admin/runs       : 호출 이력(회차마다 어디를 부르고 무슨 일을 했는지)과 보낸 알림. POST는 자동 갱신(run_log.py)이 보냄, GET은 관리자 페이지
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

// 횟수 제한. tries 표에 k마다 시작 시각(ts)과 횟수(n)를 두고, 정한 시간이 지나면 1부터 다시 셈.
// 한 문장으로 더하고 돌려받으므로 여러 개를 동시에 보내도 빠져나가지 못함
const LOG_IP_HOUR = 1000, LOG_DAY = 10000;        // 접속 기록: IP마다 1시간, 전체 하루 (12/28까지 가장 많았던 때 291건, 1,117건)
const ADM_IP = 8, ADM_ALL_HOUR = 30;              // 관리자 비밀번호 틀림: IP마다 15분, 처음 보는 IP를 모두 합쳐 1시간
const MIN15 = 15 * 60e3, HOUR = 3600e3, DAY = 86400e3;
const bump = (db, k, win, add = 1) => db.prepare(`INSERT INTO tries (k, n, ts) VALUES (?1, ?2, ?3) ON CONFLICT(k) DO UPDATE SET
  n=CASE WHEN ts<?4 THEN ?2 ELSE n+?2 END, ts=CASE WHEN ts<?4 THEN ?3 ELSE ts END RETURNING n`).bind(k, add, kst(), kst(Date.now() - win)).first("n");
const tried = async (db, k, win) => (await db.prepare("SELECT n FROM tries WHERE k=? AND ts>=?").bind(k, kst(Date.now() - win)).first("n")) || 0;
// IPv6는 한 집·한 회선이 주소를 수없이 바꿔 쓸 수 있어 앞 네 마디(/64)로 묶음
function ipKey(ip) {
  if (!ip.includes(":") || ip.includes(".")) return ip;
  const [a, b] = ip.split("::"), l = a ? a.split(":") : [], r = b ? b.split(":") : [];
  const all = b === undefined ? l : [...l, ...Array(Math.max(0, 8 - l.length - r.length)).fill("0"), ...r];
  return all.slice(0, 4).map(x => x.replace(/^0+(?=.)/, "").toLowerCase()).join(":") + "::/64";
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
    // 관리자가 삭제한 업데이트 소식 (id는 index.html의 data-id)
    db.prepare("CREATE TABLE IF NOT EXISTS news_hidden (id TEXT PRIMARY KEY, ts TEXT NOT NULL)"),
    // 수집 이력. 보관 기간과 상관없이 계속 남김. collect_sum은 지금까지 쌓인 양(한 줄)
    db.prepare("CREATE TABLE IF NOT EXISTS collect (at TEXT NOT NULL, src TEXT NOT NULL, got INTEGER, new INTEGER, ok INTEGER NOT NULL, note TEXT, PRIMARY KEY (src, at))"),
    db.prepare("CREATE INDEX IF NOT EXISTS collect_at ON collect(at)"),
    // 호출 이력. 한 줄이 실행 한 번. steps(단계별 시각)·data(부른 것 하나하나)는 커서 RUN_DAYS가 지나면 비우고 한 줄 요약은 계속 남김
    db.prepare(`CREATE TABLE IF NOT EXISTS runs (id TEXT PRIMARY KEY, at TEXT, fin TEXT, st TEXT, try INTEGER, kind TEXT, note TEXT, svc TEXT,
      region TEXT, old INTEGER, wait TEXT, steps TEXT, data TEXT)`),
    db.prepare("CREATE INDEX IF NOT EXISTS runs_at ON runs(at)"),
    // 보낸 알림(텔레그램·ntfy)
    db.prepare("CREATE TABLE IF NOT EXISTS alerts (at TEXT NOT NULL, ch TEXT NOT NULL, text TEXT NOT NULL, ok INTEGER NOT NULL, err TEXT, run TEXT, PRIMARY KEY (at, ch, text))"),
    // 횟수 제한에 쓰는 셈(bump). 하루 지난 것은 새벽에 지움
    db.prepare("CREATE TABLE IF NOT EXISTS tries (k TEXT PRIMARY KEY, n INTEGER NOT NULL, ts TEXT NOT NULL)"),
    db.prepare("CREATE TABLE IF NOT EXISTS collect_sum (id INTEGER PRIMARY KEY CHECK (id=1), data TEXT NOT NULL)"),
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

// 호출 이력: 보낸 칸만 바꿈(시작·끝·쉬는 동안을 따로 보내 옴)
const RUN_COLS = ["at", "fin", "st", "try", "kind", "note", "svc", "region", "old", "wait", "steps", "data"], RUN_DAYS = 60;
const RUN_IN = `INSERT INTO runs (id, ${RUN_COLS}) VALUES (${"?,".repeat(RUN_COLS.length)}?) ON CONFLICT(id) DO UPDATE SET ${RUN_COLS.map(c => `${c}=COALESCE(excluded.${c}, ${c})`)}`;
const ALERT_IN = "INSERT OR IGNORE INTO alerts (at, ch, text, ok, err, run) VALUES (?,?,?,?,?,?)";
const RUN_LIST = "id, at, fin, st, try, kind, note, svc, region, old, wait";
const val = v => v === undefined || v === null ? null : typeof v === "object" ? JSON.stringify(v) : v;
const runOut = r => r && Object.fromEntries(Object.entries(r).map(([k, v]) => [k, ["svc", "wait", "steps", "data"].includes(k) && v ? JSON.parse(v) : v]));

// 새 의견을 텔레그램으로 알림. 실패해도 의견은 게시판에 남아 있음
async function telegram(env, r) {
  if (!env.TELEGRAM_BOT_TOKEN || !env.TELEGRAM_CHAT_ID) return;
  const site = (env.ALLOWED_ORIGINS || "").split(",")[0].trim();
  // 호출 이력에는 의견 내용을 빼고 남김(쓴 사람이 글을 지우면 내용도 사라져야 하므로)
  const keep = (ok, err) => env.DB.prepare(ALERT_IN).bind(kst(), "텔레그램", `${r.edited ? "고친" : "새"} 의견 ${r.id}번 (내용은 의견 게시판에 있어요)`, ok, err, null).run().catch(() => {});
  try {
    const res = await fetch(`${env.TELEGRAM_API || "https://api.telegram.org"}/bot${env.TELEGRAM_BOT_TOKEN}/sendMessage`, {
      method: "POST", headers: { "Content-Type": "application/json" },
      body: JSON.stringify({ chat_id: env.TELEGRAM_CHAT_ID,
        text: `[모두의 점빵] ${r.edited ? "고친" : "새"} 의견 ${r.id}번${r.edited ? "" : "\n종류: " + r.kind}${r.priv ? " (비공개)" : ""}${r.name ? "\n보낸 사람: " + r.name : ""}${r.files ? `\n첨부 파일: ${r.files}개` : ""}\n\n${r.body}`,
        reply_markup: { inline_keyboard: [[{ text: "답변 달러 가기", url: site + "/ljh.html" }]] } }) });
    if (!res.ok) console.error("텔레그램 실패", res.status, await res.text());
    await keep(res.ok ? 1 : 0, res.ok ? "" : "텔레그램 서버 답 " + res.status);
  } catch (e) { console.error("텔레그램 실패", String(e?.name || "오류")); await keep(0, String(e?.name || "오류")); }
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
      const items = (Array.isArray(body?.items) ? body.items : [body]).slice(0, 20)
        .filter(it => it && EVENTS.has(it.ev) && !it.ev.startsWith("admin"));
      // 도배 막기: 한도를 넘으면 아무것도 저장하지 않음
      const k = "log:" + ipKey(req.headers.get("CF-Connecting-IP") || ""), add = Math.max(1, items.length);
      if (await tried(env.DB, k, HOUR) >= LOG_IP_HOUR || await tried(env.DB, "log:all", DAY) >= LOG_DAY
        || await bump(env.DB, k, HOUR, add) > LOG_IP_HOUR || await bump(env.DB, "log:all", DAY, add) > LOG_DAY) return json({ ok: false }, 429, h);
      for (const it of items) await insert(env, req, it.ev, it.detail, body);
      await saveDevice(env.DB, body.did, body.dev);
      return json({ ok: true }, 200, h);
    }

    if ((url.pathname === "/req" && req.method === "GET") || (["/req", "/req/open", "/req/file", "/req/edit"].includes(url.pathname) && req.method === "POST")) {
      if (!allowed(env, req.headers.get("Origin") || "")) return json({ ok: false, error: "허용되지 않은 접속이에요." }, 403, h);
      if (!env.REQ_TOKEN) return json({ ok: false, error: "의견 게시판이 아직 준비되지 않았어요." }, 503, h);
      const ip = req.headers.get("CF-Connecting-IP") || "";
      const fails = await env.DB.prepare("SELECT COUNT(*) n FROM logs WHERE ev='req_fail' AND ip=? AND ts>=?")
        .bind(ip, kst(Date.now() - 15 * 60e3)).first("n");
      if (fails >= 20) return json({ ok: false, error: "잠시 막혔어요. 15분 뒤에 다시 해 주세요." }, 429, h);
      const tok = (req.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
      if (!tok || !(await same(tok, env.REQ_TOKEN))) {
        if (await tried(env.DB, "log:all", DAY) < LOG_DAY && await bump(env.DB, "log:all", DAY) <= LOG_DAY)
          await insert(env, req, "req_fail", "의견 게시판 확인 실패", { page: "main" });
        return json({ ok: false, error: "비밀번호 확인이 안 됐어요. 나갔다가 다시 들어와 주세요." }, 401, h);
      }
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
      // 비밀번호를 보기 전에 횟수부터 세고, 맞으면 되돌림(동시에 여러 개를 보내는 것도 막음).
      // 전체 한도는 관리자 화면을 연 적이 있는 IP에는 적용하지 않음 → 남이 일부러 틀려도 평소 쓰던 곳에서는 들어갈 수 있음
      const k = "adm:" + ipKey(ip), known = await env.DB.prepare("SELECT 1 y FROM logs WHERE ip=? AND ev='admin_view' LIMIT 1").bind(ip).first("y");
      if (await tried(env.DB, k, MIN15) >= ADM_IP || await bump(env.DB, k, MIN15) > ADM_IP)
        return json({ ok: false, error: "비밀번호를 여러 번 틀려서 15분 동안 막혔어요." }, 429, h);
      if (!known && (await tried(env.DB, "adm:all", HOUR) >= ADM_ALL_HOUR || await bump(env.DB, "adm:all", HOUR) > ADM_ALL_HOUR))
        return json({ ok: false, error: "여러 곳에서 비밀번호를 많이 틀려서, 처음 보는 곳에서는 잠시 못 들어와요. 평소 쓰던 인터넷으로 들어오거나 1시간 뒤에 다시 해 주세요." }, 429, h);
      const pw = (req.headers.get("Authorization") || "").replace(/^Bearer\s+/i, "");
      let pass = ""; try { pass = decodeURIComponent(pw); } catch {}
      if (!env.ADMIN_PASSWORD || !pass || !(await same(pass, env.ADMIN_PASSWORD))) {
        await insert(env, req, "admin_login_fail", "관리자 비밀번호 틀림", { page: "admin" });
        return json({ ok: false, error: "관리자 비밀번호가 맞지 않아요." }, 401, h);
      }
      await env.DB.prepare("DELETE FROM tries WHERE k=?").bind(k).run();
      if (!known) await env.DB.prepare("UPDATE tries SET n=n-1 WHERE k='adm:all' AND n>0").run();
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
      if (url.pathname === "/admin/collect" && req.method === "POST") {
        const b = await req.json().catch(() => null);
        if (!Array.isArray(b?.rows) || b.rows.length > 1000) return json({ ok: false, error: "수집 이력을 읽지 못했어요." }, 400, h);
        await env.DB.prepare(`INSERT OR REPLACE INTO collect (at, src, got, new, ok, note)
          SELECT value->>0, value->>1, value->>2, value->>3, value->>4, value->>5 FROM json_each(?)`).bind(JSON.stringify(b.rows)).run();
        if (b.sum) await env.DB.prepare("INSERT OR REPLACE INTO collect_sum (id, data) VALUES (1, ?)").bind(JSON.stringify(b.sum)).run();
        return json({ ok: true }, 200, h);
      }
      if (url.pathname === "/admin/collect") {
        const p = url.searchParams, from = cut(p.get("from") || kst(Date.now() - 6 * 86400e3), 10), to = cut(p.get("to") || kst(), 10);
        const { results: rows } = await env.DB.prepare("SELECT at, src, got, new, ok, note FROM collect WHERE at>=? AND at<=? ORDER BY at DESC LIMIT 20000")
          .bind(from + " 00:00:00", to + " 23:59:59").all();
        // 자료별로 처음·마지막 받은 때, 마지막으로 새 자료가 온 때, 마지막 시도가 성공했는지
        const { results: last } = await env.DB.prepare(`SELECT src, MIN(CASE WHEN ok=1 THEN at END) first, MAX(CASE WHEN ok=1 THEN at END) last,
          MAX(CASE WHEN new>0 THEN at END) fresh, MAX(at) tried FROM collect GROUP BY src`).all();
        // 새 가게 이름을 모두 확인하는 데 걸린 시간. 이전 묶음과 비교하므로 고른 기간과 상관없이 최근 것부터
        const { results: speed } = await env.DB.prepare("SELECT at, got, note FROM collect WHERE src='speed' ORDER BY at DESC LIMIT 300").all();
        const sum = await env.DB.prepare("SELECT data FROM collect_sum WHERE id=1").first("data");
        return json({ ok: true, rows, last, speed, sum: sum ? JSON.parse(sum) : null }, 200, h);
      }
      if (url.pathname === "/admin/runs" && req.method === "POST") {
        const b = await req.json().catch(() => null), runs = b?.runs || [], alerts = b?.alerts || [];
        if (!Array.isArray(runs) || !Array.isArray(alerts) || runs.length + alerts.length > 100 || !runs.every(r => /^\d{1,20}$/.test(r?.id)) || !alerts.every(a => Array.isArray(a) && a.length === 6))
          return json({ ok: false, error: "호출 이력을 읽지 못했어요." }, 400, h);
        const q = [...runs.map(r => env.DB.prepare(RUN_IN).bind(r.id, ...RUN_COLS.map(c => val(r[c])))), ...alerts.map(a => env.DB.prepare(ALERT_IN).bind(...a.map(val)))];
        if (q.length) await env.DB.batch(q);
        return json({ ok: true }, 200, h);
      }
      if (url.pathname === "/admin/runs") {
        const p = url.searchParams, db = env.DB;
        // 자동 갱신이 빠진 실행을 채울 때 씀: 이미 끝까지 받은 번호, 가장 오래된 시각
        if (p.has("known")) {
          const { results } = await db.prepare("SELECT id FROM runs WHERE id IN (SELECT value FROM json_each(?)) AND st<>'run' AND NOT (old=1 AND data IS NULL AND steps IS NOT NULL AND at>?)").bind(JSON.stringify(p.get("known").split(",").slice(0, 200)), kst(Date.now() - RUN_DAYS * DAY)).all();
          return json({ ok: true, known: results.map(r => r.id) }, 200, h);
        }
        if (p.has("oldest")) return json({ ok: true, oldest: await db.prepare("SELECT MIN(at) t FROM runs WHERE st<>'run'").first("t") }, 200, h);
        if (p.has("id")) return json({ ok: true, row: runOut(await db.prepare("SELECT * FROM runs WHERE id=?").bind(p.get("id")).first()) }, 200, h);
        const from = cut(p.get("from") || kst(), 10) + " 00:00:00", to = cut(p.get("to") || kst(), 10) + " 23:59:59";
        const { results: rows } = await db.prepare(`SELECT ${RUN_LIST} FROM runs WHERE at>=? AND at<=? ORDER BY at DESC LIMIT 5000`).bind(from, to).all();
        const { results: alerts } = await db.prepare("SELECT at, ch, text, ok, err, run FROM alerts WHERE at>=? AND at<=? ORDER BY at DESC LIMIT 2000").bind(from, to).all();
        const now = await db.prepare(`SELECT ${RUN_LIST} FROM runs WHERE kind='auto' AND at IS NOT NULL AND st<>'cancel' ORDER BY at DESC LIMIT 1`).first();
        return json({ ok: true, rows: rows.map(runOut), alerts, now: runOut(now), days: RUN_DAYS }, 200, h);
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
    await env.DB.prepare("DELETE FROM tries WHERE ts < ?").bind(kst(Date.now() - DAY)).run();
    await env.DB.prepare("UPDATE runs SET steps=NULL, data=NULL WHERE at < ? AND data IS NOT NULL").bind(kst(Date.now() - RUN_DAYS * DAY)).run();
    // 이름을 단 기기는 이름만 남기고, 나머지는 통째로 지움
    await env.DB.prepare("DELETE FROM devices WHERE name IS NULL AND (seen IS NULL OR seen < ?)").bind(old).run();
    await env.DB.prepare("UPDATE devices SET info=NULL, seen=NULL WHERE seen < ?").bind(old).run();
    // 첨부 파일은 보관 기간이 지나거나 올리다 만 채 하루가 지나면 지움
    await dropFiles(env.DB, "ts < ? OR (req_id IS NULL AND ts < ?)", old, kst(Date.now() - 86400e3));
    // 의견 글은 이력으로 남기고, 보관 기간이 지난 IP·기기 번호만 지움
    await env.DB.prepare("UPDATE reqs SET ip=NULL, did=NULL WHERE ts < ? AND (ip IS NOT NULL OR did IS NOT NULL)").bind(old).run();
  },
};
