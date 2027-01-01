// 상권분석(창업용, 시험판) 서버 (Cloudflare Workers)
// - GET /data/* : 대구 동네와 건물 자료(export.py, people.py가 만듦). 비밀번호로 만든 확인값(SITE_TOKEN)이 있어야 열림
// - /board* : 게시판(board.js). 같은 확인값이 있어야 읽고 쓸 수 있음
// - POST /log, /admin/* : 접속 기록 서버(store-log)로 넘김. 관리자 비밀번호는 거기서 확인
// 화면 파일(html, css, js)은 이 코드를 거치지 않고 바로 나감. 주소 store.k-apts.co.kr은 Pages(pages/_worker.js)가 여기로 넘김

import { board } from "./board.js";

const HEAD = { "Cache-Control": "no-store", "X-Robots-Tag": "noindex", "X-Content-Type-Options": "nosniff" };
const json = (v, status = 200) => Response.json(v, { status, headers: HEAD });

// 걸린 시간으로 확인값을 맞혀 보지 못하게 끝까지 견줌
function same(a, b) {
  if (!a || !b || a.length !== b.length) return false;
  let d = 0;
  for (let i = 0; i < a.length; i++) d |= a.charCodeAt(i) ^ b.charCodeAt(i);
  return d === 0;
}

export default {
  async fetch(req, env) {
    const url = new URL(req.url);
    if (url.pathname === "/log" || url.pathname === "/news" || url.pathname.startsWith("/admin/")) return env.LOG.fetch(req);
    const bd = url.pathname === "/board" || url.pathname.startsWith("/board/");
    if (!bd && (req.method !== "GET" || !url.pathname.startsWith("/data/"))) return json({ error: "없는 주소예요." }, 404);
    const { success } = await env.RL.limit({ key: req.headers.get("CF-Connecting-IP") || "-" });
    if (!success) return json({ error: "너무 자주 불렀어요. 1분 뒤에 다시 해 주세요." }, 429);
    if (!same(req.headers.get("X-Key"), env.SITE_TOKEN)) return json({ error: "비밀번호가 필요해요." }, 401);
    if (bd) return board(req, env, url, json, same);
    const res = await env.ASSETS.fetch(new Request(url, { method: "GET" }));
    if (res.status !== 200) return json({ error: "없는 자료예요." }, 404);
    return new Response(res.body, { headers: { ...HEAD, "Content-Type": "application/json; charset=utf-8" } });
  },
};
