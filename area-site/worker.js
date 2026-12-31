// 가게자리(창업용 상권분석, 시험판) 서버 (Cloudflare Workers)
// - GET /api/near?lat=&lon=&r= : 고른 자리 주변 가게. 소상공인시장진흥공단 상가(상권)정보를 누를 때마다 바로 불러오고 저장하지 않음
// - GET /data/*               : 동네별로 센 숫자(export.py가 만듦)
// 시험판이라 둘 다 비밀번호로 만든 확인값(SITE_TOKEN)이 있어야 열림. 인증키(DATA_GO_KR_KEY)는 화면으로 나가지 않음

const API = "https://apis.data.go.kr/B553077/api/open/sdsc2/storeListInRadius";
const RADII = new Set([300, 500, 1000]);
const ROWS = 1000, MAX_PAGES = 12;
const HEAD = { "Cache-Control": "no-store", "X-Robots-Tag": "noindex", "X-Content-Type-Options": "nosniff" };

const json = (v, status = 200) => Response.json(v, { status, headers: HEAD });

// 걸린 시간으로 확인값을 맞혀 보지 못하게 끝까지 견줌
function same(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}

async function page(env, lat, lon, r, n) {
  const key = env.DATA_GO_KR_KEY.includes("%") ? env.DATA_GO_KR_KEY : encodeURIComponent(env.DATA_GO_KR_KEY);
  const q = new URLSearchParams({ type: "json", radius: r, cx: lon, cy: lat, numOfRows: ROWS, pageNo: n });
  let why = "";
  for (let i = 0; i < 3; i++) {
    try {
      const res = await fetch(`${API}?serviceKey=${key}&${q}`, { signal: AbortSignal.timeout(9000), cf: { cacheTtl: 0 } });
      const text = await res.text();
      let d;
      try { d = JSON.parse(text); } catch { why = /LIMITED|EXCEEDS/.test(text) ? "limit" : `http ${res.status}`; if (why === "limit") break; continue; }
      const code = d.header?.resultCode;
      if (code === "00") return { items: d.body?.items || [], total: +(d.body?.totalCount || 0), ym: d.header.stdrYm || "" };
      if (code === "03") return { items: [], total: 0, ym: d.header.stdrYm || "" };  // 자료 없음
      why = `code ${code}`;
      if (code === "22") { why = "limit"; break; }
    } catch (e) { why = e.name; }  // 오류 글에 주소(인증키)가 섞이지 않게 종류만 남김
  }
  throw Object.assign(new Error(why), { gov: true });
}

// 화면이 쓰는 칸만: [번호, 상호, 대분류, 중분류, 소분류, 길, 위도, 경도, 동]
const row = x => [
  String(x.bizesId || "").replace(/\D/g, "").slice(-18),
  [x.bizesNm, x.brchNm].filter(Boolean).join(" ").trim(), x.indsLclsCd, x.indsMclsNm, x.indsSclsNm,
  (x.rdnm || "").trim().split(/\s+/).pop(), +x.lat, +x.lon,
  [x.ctprvnNm, x.signguNm, x.ldongNm].filter(Boolean).join(" "),
];

async function near(env, url) {
  const lat = +url.searchParams.get("lat"), lon = +url.searchParams.get("lon"), r = +url.searchParams.get("r");
  if (!(lat > 33 && lat < 39 && lon > 124 && lon < 132) || !RADII.has(r)) return json({ error: "자리를 다시 골라 주세요." }, 400);
  const first = await page(env, lat, lon, r, 1);
  const pages = Math.min(MAX_PAGES, Math.ceil(first.total / ROWS));
  const rest = await Promise.all(Array.from({ length: Math.max(0, pages - 1) }, (_, i) => page(env, lat, lon, r, i + 2)));
  const items = [first, ...rest].flatMap(p => p.items).map(row).filter(x => x[6] && x[7]);
  return json({ ym: first.ym, total: first.total, cut: first.total > pages * ROWS, items });
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (req.method !== "GET") return json({ error: "없는 주소예요." }, 404);
    if (env.RL) {
      const { success } = await env.RL.limit({ key: req.headers.get("CF-Connecting-IP") || "-" });
      if (!success) return json({ error: "너무 자주 눌렀어요. 1분 뒤에 다시 해 주세요." }, 429);
    }
    if (!same(req.headers.get("X-Key"), env.SITE_TOKEN)) return json({ error: "비밀번호가 필요해요." }, 401);
    if (url.pathname.startsWith("/data/")) {
      const res = await env.ASSETS.fetch(new Request(url, { method: "GET" }));
      return new Response(res.body, { status: res.status, headers: { ...HEAD, "Content-Type": res.headers.get("Content-Type") || "application/json" } });
    }
    if (url.pathname !== "/api/near") return json({ error: "없는 주소예요." }, 404);
    try {
      return await near(env, url);
    } catch (e) {
      if (!e.gov) throw e;
      console.log("상가정보 받기 실패:", e.message);
      return json({ error: e.message === "limit" ? "오늘 부를 수 있는 횟수를 다 썼어요. 내일 다시 해 주세요." : "정부 자료를 받지 못했어요. 잠시 뒤 다시 해 주세요." }, 502);
    }
  },
};
