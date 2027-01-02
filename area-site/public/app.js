'use strict';
// 상권분석(창업용) 화면. 자료는 비밀번호로 만든 확인값(X-Key)을 보내야 받을 수 있음(worker.js)
const $ = i => document.getElementById(i), q = s => [...document.querySelectorAll(s)];
const cl = (x, a, b) => Math.max(a, Math.min(b, x)), f = n => Math.round(n).toLocaleString('ko-KR');
const esc = s => String(s).replace(/[&<>"']/g, c => '&#' + c.charCodeAt(0) + ';');
const w = n => (n < 0 ? '-' : '') + (Math.abs(n) >= 9999.5 ? f(Math.floor(Math.round(Math.abs(n)) / 10000)) + '억 ' + (Math.round(Math.abs(n)) % 10000 ? f(Math.round(Math.abs(n)) % 10000) + '만원' : '원') : f(Math.abs(n)) + '만원');
const store = { get(k) { try { return JSON.parse(localStorage.getItem('jrg-' + k)); } catch { return null; } }, set(k, v) { try { localStorage.setItem('jrg-' + k, JSON.stringify(v)); } catch { } } };

// 업종: 가맹 창업비(공정위 2025, 만원), 전국 평균 매출(농식품부 2024, 만원/년), 3년 생존율(국세청 2023, %), 상가정보 업종 번호(near.CATS)
const KS = ['한식', '중식', '일식', '분식', '치킨', '피자', '카페'];
// 손님 한 명이 한 번에 쓰는 돈의 처음 값(가정)
const EAT = { 한식: 11000, 중식: 12000, 일식: 14000, 분식: 8000, 치킨: 20000, 피자: 20000, 카페: 6500 };
const K = { 한식: [9481, 29106, 50.1, 0], 중식: [10296, 25824, 49.4, 5], 일식: [10331, 33924, 53.8, 6], 분식: [6758, 19017, 46.6, 9], 치킨: [5898, 25473, 45.4, 10], 피자: [6992, 30267, 51, 11], 카페: [10599, 19033, 53.2, 14] };
const PY = 3.305785;
const MAT = .407, OPM = .087;  // 재료비 비율, 평균 영업이익률(농식품부 2024)
const FIELDS = ['budget', 'keep', 'dep', 'key', 'ad', 'fac', 'loan', 'rate', 'py'];
const CHK = ['낮 12시에 지나는 사람이 많아요', '저녁 6시에 지나는 사람이 많아요', '1층이고 간판이 잘 보여요', '역이나 버스 정류장에서 가까워요', '차를 댈 곳이 있어요'];
const SIDO = { 대구: '대구광역시', 경기: '경기도', 서울: '서울특별시', 경남: '경상남도', 부산: '부산광역시', 경북: '경상북도', 인천: '인천광역시', 강원: '강원특별자치도', 전북: '전북특별자치도', 충남: '충청남도', 충북: '충청북도', 제주: '제주특별자치도', 대전: '대전광역시', 울산: '울산광역시', 세종: '세종특별자치시', '광주·전남': '광주와 전남' };
const st = { kind: 'all', how: 'my', sort: 'sc', k: 1, cur: null, g: '', pg: 0, tab: {}, rent: null };
let KEY = '', BR = { rows: [], ind: {} }, DB, D, PP, SRC, C = [], cmp = [], cmpU = [], vis = store.get('vis') || {}, seen = store.get('seen') || {}, MR = {}, AV, Z;
const mc = d => MR[regOf(d[0])]; // 그 지역 추천 동네들의 석 달 폐업 비율. 주소를 채운 정도가 지역마다 달라 전국이 아니라 같은 지역과 견줌

// ── 접속 기록(관리자 페이지 ljh.html에서 봄). 기기 번호는 모두의 점빵과 같은 방식 ──
const LOG = (() => {
  const rid = () => Math.random().toString(36).slice(2, 10) + Date.now().toString(36).slice(-4), id = (s, k) => { try { let x = s().getItem(k); if (!x) s().setItem(k, x = rid()); return x; } catch { return ''; } };
  const did = id(() => localStorage, 'ow_did'), sid = id(() => sessionStorage, 'ow_sid'), ua = navigator.userAgent;
  const dev = { os: /iPhone/.test(ua) ? '아이폰' : /iPad/.test(ua) || (/Macintosh/.test(ua) && navigator.maxTouchPoints > 1) ? '아이패드' : /Android/.test(ua) ? '안드로이드' : /Windows/.test(ua) ? '윈도우' : /Macintosh/.test(ua) ? '맥' : '' };
  let Q = [], t = null, sent = 0;
  const flush = () => {
    clearTimeout(t); t = null; if (!Q.length) return;
    const b = JSON.stringify({ did, sid, page: 'main', dev: sent ? undefined : dev, items: Q.splice(0, 20) }); sent = 1;
    try { if (!navigator.sendBeacon?.('/log', new Blob([b], { type: 'text/plain' }))) fetch('/log', { method: 'POST', body: b, keepalive: true }).catch(() => {}); } catch { /* 기록이 안 돼도 화면은 그대로 */ }
  };
  addEventListener('pagehide', flush); document.addEventListener('visibilitychange', () => { if (document.hidden) flush(); });
  return (ev, detail) => { Q.push({ ev, detail: String(detail ?? '').slice(0, 300) }); if (Q.length >= 20) flush(); else t ||= setTimeout(flush, 1500); };
})();
LOG('visit', (document.referrer ? '들어온 곳 ' + document.referrer.slice(0, 80) + ' · ' : '') + `화면 ${screen.width}×${screen.height}`);

// ── 들어오기 ──
async function makeKey(pw) {
  const k = await crypto.subtle.importKey('raw', new TextEncoder().encode(pw), 'PBKDF2', false, ['deriveBits']);
  const b = await crypto.subtle.deriveBits({ name: 'PBKDF2', hash: 'SHA-256', salt: new TextEncoder().encode('gagejari-v1'), iterations: 200000 }, k, 256);
  return hex(b);
}
const hex = b => [...new Uint8Array(b)].map(x => x.toString(16).padStart(2, '0')).join('');
async function get(p) {
  const r = await fetch('/data/' + p, { headers: { 'X-Key': KEY } });
  if (!r.ok) throw Object.assign(new Error('자료를 받지 못했어요.'), { code: r.status });
  return r.json();
}
const why = e => e.code == 401 ? '비밀번호가 맞지 않아요.' : e.code == 429 ? '너무 자주 불렀어요. 1분 뒤에 다시 해 주세요.' : '자료를 받지 못했어요. 잠시 뒤 다시 해 주세요.';
async function enter(key) {
  KEY = key;
  [DB, PP, BR] = await Promise.all([get('rows.json'), get('people.json'), get('brand.json').catch(() => BR)]);
  store.set('k', key);
  init();
  $('gate').hidden = true; $('app').hidden = false; route();
}
$('gf').addEventListener('submit', async e => {
  e.preventDefault();
  const b = $('gf').querySelector('button'); b.disabled = true; $('ge').textContent = '';
  try { await enter(await makeKey($('pw').value)); LOG('login_ok'); } catch (x) { if (x.code == 401) LOG('login_fail', '비밀번호 틀림'); $('ge').textContent = why(x); }
  b.disabled = false;
});

// ── 셈 ──
const v = i => Math.max(0, +$(i).value || 0);
// 동네마다 점심과 저녁에 있는 사람. 사는 사람만 세면 동성로처럼 주민은 적고 손님은 많은 상권이 0점이 됨
// 유동인구 자료가 있는 곳(대구, 서울, 부산): 행정동의 사람 수. 한 행정동에 든 법정동들은 사람과 가게를 함께 셈. 지역마다 세는 방식이 달라 그 지역 평균과 견줌
// 없는 곳: 1km 안 주민 × 모이는 정도. 모이는 정도는 자료가 있는 동네에서 '주민에 견준 음식 가게 수'와 맺은 관계로 추정(상관 0.8쯤)
// Z: 동네 → { real, m 사람, t 새벽의 몇 배, lv 평균의 몇 배, lab 행정동, all 음식 가게 한 곳에 사람, per 업종마다 한 곳에 사람, aAll·aPer 평균, base 견준 곳 }
function crowd() {
  const S = D.map(d => ({ d, p: posOf(d), r: 0, s: 0, k: KS.map(() => 0) })).sort((x, y) => x.p[0] - y.p[0]), add = (o, d) => { o.r += d[2]; o.s += d[1]; o.k.forEach((_, j) => o.k[j] += d[8][j]); }, G = {}, H = ['대구', '서울', '부산'];
  S.forEach((x, i) => { add(x, x.d); for (let n = i + 1; n < S.length && S[n].p[0] - x.p[0] < .0091; n++) if (dist(...x.p, ...S[n].p) <= 1000) { add(x, S[n].d); add(S[n], x.d); } });
  Z = new Map();
  for (const x of S) {
    const q = PP[x.d[0]], hr = q?.[0], ngt = hr ? (hr[2] + hr[3] + hr[4]) / 3 : 0; if (!ngt) continue;
    const at = x.d[0].lastIndexOf(' '), lab = q[5] || x.d[0].slice(at + 1), g = G[x.d[0].slice(0, at) + '|' + lab] ||= { m: (hr[11] + hr[12] + hr[13] + hr[18] + hr[19] + hr[20]) / 6 * 1000, c: lab.split(/(?<=[동읍면가])·/).length, lab: q[5], reg: regOf(x.d[0]), r: 0, s: 0, k: KS.map(() => 0) };
    g.t = g.m / 1000 / ngt; add(g, x.d); x.g = g;
  }
  const L = S.filter(x => x.g), N = S.filter(x => !x.g), X = L.map(x => Math.log(x.s / Math.max(50, x.r))), Y = L.map(x => Math.log(x.g.t)), n = L.length || 1, mx = sum(X, x => x) / n, my = sum(Y, x => x) / n, b = X.reduce((s, x, i) => s + (x - mx) * (Y[i] - my), 0) / (sum(X, x => (x - mx) ** 2) || 1);
  N.forEach(x => { const t = n > 30 ? cl(Math.exp(my + b * (Math.log(x.s / Math.max(50, x.r)) - mx)), .7, 4) : 1; x.g = { m: x.r * t, c: 1, t, r: x.r, s: x.s, k: x.k }; });
  const put = (Q, T, base, real) => { const am = sum(T, g => g.m), lv = am / (sum(T, g => g.c) || 1), aAll = am / (sum(T, g => g.s) || 1), aPer = KS.map((_, j) => am / (sum(T, g => g.k[j]) || 1)); Q.forEach(x => { const g = x.g; Z.set(x.d, { real, base, aAll, aPer, m: g.m, t: g.t, s: g.s, lab: g.lab, lv: g.m / g.c / lv, all: g.m / g.s, k: g.k, per: g.k.map(k => g.m / (k || 1)) }); }); };
  for (const r of H) put(L.filter(x => x.g.reg == r), Object.values(G).filter(g => g.reg == r), r + ' 평균', 1);
  put(N, N.map(x => x.g), '그 밖 지역 평균', 0);
}
const inn = z => `점심과 저녁에 새벽의 ${z.t.toFixed(1)}배${z.real ? '' : '쯤'}`;
const sum = (L, g) => L.reduce((a, x) => a + g(x), 0);
const visit = dong => { const a = vis[dong]; return a && a.some(Boolean) ? a.filter(Boolean).length * 2 : null; };
function calc() {
  const B = v('budget'), out = [], I = v('loan') * v('rate') / 1200, py = Math.max(5, v('py'));
  KS.forEach((k, j) => D.forEach((d, i) => {
    const n = d[8][j];
    const [c0, s0, sv] = K[k], fac = st.how == 'fr' ? (st.br?.k == k ? st.br.cost : c0) : v('fac'), z = Z.get(d), ix = z.per[j] / z.aPer[j], lone = z.k[j] < 5, iy = lone ? Math.min(1, ix) : ix, cr = d[4] / (d[3] + d[4]), rent = Math.round(d[6] * py);
    const S = Math.round(s0 / 12 * (1 + .2 * cl(Math.log2(iy), -1, 1))), F = Math.round(s0 / 12 * (1 - MAT - OPM) - AV.r * 15 + I), pf = S * (1 - MAT) - rent - F, be = (F + rent) / (1 - MAT), tot = fac + v('dep') + v('key') + v('ad') + v('keep');
    const pt = [cl(7.5 * z.lv, 0, 15) + cl(10 * (z.t - .7), 0, 10), cl(7.5 * iy, 0, 15), cl(20 * (1 - (rent / S - .05) / .1), 0, 20), tot > B ? 0 : cl(15 - (tot / B - .6) / .4 * 10, 0, 15), cl((sv - 40) / 15 * 8, 0, 8) + cl(3.5 * (2 - cr / mc(d)), 0, 7), visit(d[0]) ?? 5].map(Math.round);
    out.push({ id: k + '|' + d[0], k, d, n, z, per: z.per[j], ix, lone, cr, rent, S, F, pf, be, tot, fac, sv, pt, sc: pt.reduce((a, b) => a + b), over: tot > B });
  }));
  C = out;
}
const find = id => C.find(c => c.id == id);
const GO = [['Go', '가 볼 만해요', 'v0'], ['Watch', '더 알아보세요', 'v1'], ['Skip', '피하세요', 'v2']];
const few = c => c.d[1] < 100 && c.z.s < 100;  // 가게가 적으면 한두 곳만 닫아도 비율이 크게 바뀜. 동성로2가처럼 잘게 나뉜 도심 동은 둘레 가게까지 세어 가게가 많으면 뺌
// lone: 둘레까지 세어도 같은 업종이 다섯 곳이 안 됨. 손님이 있는지 숫자로 알 수 없어 매출과 경쟁 점수를 평균보다 올리지 않고, Watch까지만 줌
const late = c => c.over * 2 + (few(c) || c.lone);  // 예산을 넘는 곳과 가게가 적은 동네는 목록 뒤쪽으로
function judge(c) {
  if (c.over) return [2, `예산을 ${w(c.tot - v('budget'))} 넘어요`];
  if (c.rent / c.S > .15) return [2, '월세가 예상 매출의 15%를 넘어요'];
  if (c.sc < 45) return [2, '점수가 45점보다 낮아요'];
  if (c.sc < 70) return [1, '점수가 70점보다 낮아요. 현장에서 더 확인하세요'];
  if (few(c)) return [1, '가게가 적은 동네라 현장에서 더 확인하세요'];
  if (c.lone) return [1, `${c.k} 가게가 ${c.n ? '적은' : '없는'} 동네라 손님이 있는지 확인하세요`];
  return c.cr > mc(c.d) * 1.5 ? [1, '점수는 높지만 문 닫은 곳이 지역 평균의 1.5배를 넘어요'] : [0, '예산, 월세, 폐업 기준을 모두 넘겼어요'];
}
const badge = (c, big) => { const x = GO[judge(c)[0]]; return `<span class="gb ${x[2]}${big ? ' big' : ''}"><b>${x[0]}</b>${x[1]}</span>`; };
// 자료 이름이나 물음표를 누르면 설명 창이 뜸(모두의 점빵과 같은 방식과 글)
const src = k => `<button class="src" data-h="${k}" aria-haspopup="dialog">${SRC[k][1]}<i aria-hidden="true">?</i></button>`;
const qm = k => `<button class="qm" data-h="${k}" aria-haspopup="dialog" aria-label="${HELP[k][0]} 설명 보기">?</button>`;
const lb = (k, t) => `<button class="lbh" data-h="${k}" aria-haspopup="dialog">${t}<i aria-hidden="true">?</i></button>`;
const est = k => `<button class="est" data-h="${k}" aria-haspopup="dialog">추정<i aria-hidden="true">?</i></button>`;
// [제목, 설명 줄들, 쓴 자료]
const HELP = {
  rcmp: ['월세와 상가 실거래가', ['국토교통부에 신고된 최근 다섯 해의 상가 매매를 층으로 나눠 평당 가운데 값을 냈어요. 지분만 판 거래와 취소된 거래는 뺐고, 층이 적히지 않은 거래도 뺐어요.', '한 달에 열 건 넘게, 여느 달의 다섯 배 넘게 팔린 달은 새 건물을 한꺼번에 나눠 판 것으로 보고 뺐어요.', '한 해 월세 ÷ 1층 값은 월세 열두 달 치가 1층 값의 몇 %인지예요. 같은 지역 동네들의 가운데 값보다 15% 넘게 낮으면, 1층 월세가 추정보다 비쌀 수 있다고 적었어요.', '상가는 전용면적으로, 월세는 함께 쓰는 면적까지 넣은 평으로 셈한 값이라 견주는 데만 쓰세요.'], ['deal', 'rone', 'land']],
  sales: ['예상 월매출', ['전국 업종 평균 매출(2024년)에서 시작해요.', '가게 한 곳에 돌아가는 사람(점심과 저녁에 동네에 있는 사람 ÷ 같은 업종 가게)이 평균의 두 배면 20% 올리고, 절반이면 20% 내려요. 거기서 위아래 20%를 범위로 적어요.', '같은 업종이 둘레에 5곳보다 적으면 손님이 있는지 숫자로 알 수 없어서 평균보다 올리지 않아요.', '이 동네 가게의 실제 매출이 아니에요. 가게마다 번 돈은 국세청이 공개하지 않아요.'], ['mafra', 'sbiz', 'jumin']],
  profit: ['한 달에 남는 돈', ['예상 월매출에서 재료비 40.7%와 월세, 그 밖의 비용을 빼요.', '그 밖의 비용은 외식업 평균 영업이익률 8.7%(2024년)에 맞춰 거꾸로 구했어요.', '사장 인건비는 빼지 않았어요.'], ['mafra', 'rone']],
  even: ['손해 안 보는 매출', ['월세와 그 밖의 비용을 다 내고 남는 돈이 0원이 되는 한 달 매출이에요. 이보다 많이 팔아야 돈이 남아요.', '시설비 회수는 시설비와 홍보비를 한 달에 남는 돈으로 나눈 기간이에요.'], ['mafra', 'rone']],
  live: ['3년 생존율', ['가게를 연 뒤 3년이 지나도 영업하고 있는 비율이에요.', '업종별 전국 값이에요. 이 자리나 이 동네의 생존율이 아니에요.'], ['nts']],
  score: ['항목별 점수', ['손님 25, 경쟁 15, 월세 20, 창업비 15, 생존 15, 현장 10점을 더해 100점이에요.', '손님 25점은 점심과 저녁에 동네에 있는 사람 수 15점과, 새벽보다 얼마나 더 모이는지 10점이에요. 대구, 서울, 부산은 휴대폰으로 잰 유동인구를 써요.', '유동인구 자료가 없는 지역은 1km 안 주민 수와 음식 가게 수로 추정해요. 자료가 있는 동네에서 맞춰 보니 모이는 정도와 꽤 비슷했어요(상관계수 0.8).', '70점부터 Go, 45점부터 Watch, 그 아래는 Skip이에요. 예산을 넘거나 월세가 예상 매출의 15%를 넘으면 점수와 상관없이 Skip이에요.', '점수가 높은 가게가 정말 오래갔는지는 아직 확인하지 않았어요.'], ['jumin', 'sbiz', 'rone', 'nts']],
  cost: ['예산 배분', ['시설비는 프랜차이즈면 공정거래위원회에 등록된 업종 평균을 쓰고, 혼자 차리면 내가 넣은 금액을 써요.', '보증금, 권리금, 홍보와 허가 비용은 첫 화면의 "돈 나누기와 크기"에서 바꿀 수 있어요.'], ['ftc']],
  card: ['동네별 매출 자료', ['매출 추이, 요일, 시간대, 결제 고객은 지금 서울만 나와요. 서울시가 누구나 쓸 수 있게 공개해요.', '다른 지역은 공개된 최근 자료를 구하지 못해서 비워 뒀어요. 짐작한 숫자로 채우지 않아요.', '소상공인365에서는 다른 지역도 화면으로 볼 수 있어요.'], ['ssale'], ['소상공인365 열기', 'https://bigdata.sbiz.or.kr/']],
  held: ['버틴 기간', ['2016년부터 문 닫은 음식점이 허가받은 날부터 폐업한 날까지예요. 지금 영업 중인 가게는 뺀 숫자예요.', '중간에 사장이 바뀌어도 이어서 셌어요.', '같은 건물이면 층이 달라도 함께 나와요.'], ['closed']],
  around: ['주변 가게', ['건물에서 500m 안에 있는 음식 가게를 곧은 거리로 셌어요.', '소상공인시장진흥공단 상가정보에서 문 닫은 가게는 빼고 셌어요.'], ['sbiz']],
  empty: ['빈 상가 비율', ['한국부동산원이 석 달마다 조사한 작은 상가의 공실률이에요. 그 상권의 값이고 이 건물의 값은 아니에요.'], ['rone']],
  trend: ['월세 흐름', ['작은 상가 임대료 지수가 처음 자료보다 얼마나 오르고 내렸는지예요. 금액이 아니라 흐름만 봐요.'], ['rone']],
  school: ['가까운 학교', ['1km 안의 초등학교, 중학교, 고등학교예요. 곧은 거리로 쟀어요.', '전국초중등학교위치표준데이터를 써요. 학생 수는 이 자료에 없어요.'], []],
  near: ['근처 가게와 견주기', ['가게 이름, 거리, 문 연 해는 실제 자료예요. 문 연 해는 음식점 허가번호에 적힌 해예요.', '월세와 매출은 가게마다 공개된 자료가 없어요. 그래서 크기와 동네 월세로 추정한 값이에요.', '최근에 문을 연 가게는 아직 없을 수 있어요.'], ['sbiz', 'closed', 'rone']],
  nrent: ['근처 가게의 월세', ['가게 크기에 이 동네 작은 상가 1층의 평당 월세를 곱한 값이에요. 그 가게가 실제로 내는 월세가 아니에요.', '가게마다 내는 월세는 공개된 자료가 없어요.'], ['rone']],
  nsale: ['근처 가게의 매출', ['가게마다 버는 돈은 국세청이 공개하지 않아요.', '가게 크기를 아는 곳은 같은 업종 프랜차이즈의 평당 매출(가운데 값)에 크기를 곱해 추정했어요. 프랜차이즈가 아닌 가게는 이보다 적게 팔 수 있어요.', '서울은 그 동네 같은 업종 가게들의 평균 매출을 함께 보여 드려요.', '내 가게의 매출은 전국 업종 평균에서 추정한 값이에요.'], ['ftcb', 'mafra', 'ssale']],
  foot: ['유동인구', ['그 시간에 그 동네에 있던 사람 수예요. 통신사 자료로 지방자치단체가 추정해서 공개해요.', '지금은 대구, 서울, 부산이 나와요. 공개하는 방식이 시·도마다 달라서 다른 지역의 사람 수와 바로 견주지는 마세요.'], ['s4u', 'seoul', 'busan']],
  key: ['권리금', ['대구 음식점의 평균 권리금이에요. 이 자리의 권리금이 아니에요.'], ['rone']],
  bclose: ['프랜차이즈 폐점률', ['한 해 동안 계약이 끝나거나 해지된 가맹점을, 연말에 남은 가맹점과 더한 수로 나눴어요.', '공정거래위원회가 발표하는 폐점률과 셈하는 방법이 조금 달라 숫자가 다를 수 있어요.', '본사가 적어 낸 숫자예요. 주인만 바뀐 가게는 폐점에 넣지 않았어요.'], ['ftcb']],
  bpay: ['본전 기간', ['본사에 내는 창업비에서 돌려받는 보증금을 빼고, 한 달에 남는 돈으로 나눈 기간이에요.', '한 달에 남는 돈은 그 브랜드 가맹점의 평균 매출에 외식업 평균 영업이익률 8.7%(2024년)를 곱한 추정이에요.', '브랜드마다 남는 비율은 공개된 자료가 없어요. 로열티가 높거나 월세가 비싸면 더 오래 걸려요.'], ['ftcb', 'mafra']],
  bcount: ['동네마다 센 가게', ['상가정보에 적힌 가게 이름이 브랜드 이름으로 시작하는 곳을 셌어요.', '본사가 적어 낸 가맹점 수와 40% 넘게 차이 나는 브랜드는 이름이 겹치거나 다르게 적힌 것이라 뺐어요.', '직영점도 함께 세고, 최근에 열거나 닫은 가게는 아직 다를 수 있어요.'], ['sbiz', 'ftcb']],
  bcost: ['창업비 합계', ['가맹비, 교육비, 보증금, 인테리어 같은 그 밖의 비용을 더한 금액이에요. 본사가 정보공개서에 적은 기준 크기의 값이에요.', '가게 보증금, 권리금, 월세는 들어 있지 않아요.'], ['ftcb']],
  shut: ['문 닫은 비율', ['최근 석 달 동안 문 닫은 음식점을, 영업 중인 곳과 문 닫은 곳을 더한 수로 나눴어요.', '음식점은 일반음식점, 휴게음식점, 제과점이에요.', '폐업 신고에 주소가 빠진 곳은 어느 동네인지 몰라 세지 못했어요. 빠진 주소는 행정안전부 인허가 자료로 지역마다 차례대로 채우고 있어요.', '채운 정도가 지역마다 달라 같은 지역의 추천 동네 평균과 견줘요. 평균의 1.5배를 넘으면 점수가 높아도 Watch로 내려요.'], ['closed']],
};
Object.assign(HELP, {
  ksale: ['한 달 평균 매출', ['농림축산식품부가 외식업체를 찾아가 물은 2024년 한 해 매출을 12로 나눈 전국 업종 평균이에요.', '이 동네의 매출이 아니라서 지역을 바꿔도 숫자가 같아요.', '큰 가게도 들어 있어서 작은 가게는 이보다 적게 팔 수 있어요.'], ['mafra']],
  go: ['Go를 받은 동네', ['지금 고른 지역에서 이 업종이 70점 이상을 받은 동네의 수예요. 예산, 월세, 폐업 기준도 넘겨야 세요.', '예산이나 가게 크기를 바꾸면 숫자도 바뀌어요.', '점수와 기준은 저희가 정했고, 점수가 높은 가게가 정말 오래갔는지는 아직 확인하지 않았어요.'], ['mafra', 'sbiz', 'rone', 'nts', 'closed']],
  tot: ['총투자금', ['시설비, 보증금, 권리금, 홍보비, 남겨 둘 돈을 더한 금액이에요.', '혼자 차리면 내가 넣은 시설비를, 프랜차이즈면 공정거래위원회에 등록된 업종 평균 창업비를 써요.', '보증금과 권리금은 이 자리의 실제 금액이 아니라 조건 정하기에서 넣은 값이에요.'], ['ftc']],
  rent: ['월세', ['작은 상가 1층의 평당 월세에 내가 넣은 가게 크기를 곱한 값이에요.', '상권 조사가 없는 동네는 둘레 땅값(표준지 공시지가)으로 추정해요. 땅값도 이어지지 않으면 시·도 평균을 써서 금액이 같을 수 있어요.', '추정은 조사한 상권을 한 곳씩 빼고 시험하면 오차의 가운데 값이 16%쯤이에요.', '이 건물의 실제 월세가 아니에요. 부동산에 꼭 물어보세요.'], ['rone', 'land']],
  back: ['손익분기와 회수', ['손익분기는 월세와 그 밖의 비용을 내고 남는 돈이 0원이 되는 한 달 매출이에요.', '회수는 시설비와 홍보비를 한 달에 남는 돈으로 나눈 기간이에요. 보증금과 권리금은 나갈 때 돌려받을 수도 있는 돈이라 뺐어요.', '예상 매출에서 셈한 추정이에요.'], ['mafra', 'rone']],
  avg: ['점수 견주기', ['지금 조건에 맞는 동네들을 같은 셈법으로 점수 매긴 값이에요.', '예산, 지역, 가게 크기를 바꾸면 점수와 차례도 바뀌어요.', '점수는 100점 만점이고, 저희가 정한 기준이에요.'], ['sbiz', 'rone', 'mafra', 'nts']],
  rank: ['먼저 가 볼 곳을 고른 방법', ['먼저 가 볼 곳은 100점 점수가 가장 높은 곳이에요. 점수가 같으면 더 나은 항목이 많은 곳이에요.', '돈을 많이 남기려면은 한 달에 남는 돈(추정)이 가장 많은 곳이에요.', '오래 버티려면은 석 달 동안 문 닫은 음식점 비율이 가장 낮은 곳이에요.'], ['mafra', 'closed']],
  mat: ['재료비 비율', ['처음 값 41%는 외식업체 경영실태 조사의 전국 평균(40.7%)이에요.', '업종마다 달라요. 내가 아는 값이 있으면 바꿔 주세요.'], ['mafra']],
  etc: ['그 밖의 비용', ['전기, 가스, 평균 인건비, 세금 같은 돈이에요.', '외식업 평균 영업이익률 8.7%(2024년)가 나오도록 매출에서 재료비와 평균 월세를 빼고 거꾸로 구한 추정이에요.', '대출이 있으면 이자도 더해요.'], ['mafra', 'rone']],
  deli: ['배달 비율', ['배달로 판 돈의 10%를 수수료로 빼요. 10%는 저희가 정한 값이에요.', '앱과 요금제마다 수수료와 배달비가 달라요. 가입 전에 앱의 안내를 확인하세요.'], []],
  pay: ['손님 한 명이 쓰는 돈', ['업종마다 저희가 정한 처음 값이고 조사한 자료가 아니에요. 한식 11,000원, 중식 12,000원, 일식 14,000원, 분식 8,000원, 치킨과 피자 20,000원, 카페 6,500원이에요.', '내 메뉴 값으로 꼭 바꿔 보세요.'], []],
  guest: ['하루에 와야 하는 손님', ['손해 안 보는 매출을 손님 한 명이 쓰는 돈과 한 달 26일로 나눴어요.', '손님 한 명이 쓰는 돈과 26일은 저희가 정한 값이에요.'], ['mafra', 'rone']],
  mine: ['내가 정하는 값', ['막대를 움직여 정하는 값이에요. 처음 값은 고른 가게의 추정 값이에요.', '조사한 자료가 아니라서 내 계획에 맞게 바꿔 주세요.'], []],
  ratio: ['월세가 매출에서 차지하는 비율', ['한 달 월세를 한 달 매출로 나눈 값이에요.', '10%까지를 낼 만하다고 보고, 15%를 넘으면 Skip으로 봐요. 이 두 기준은 저희가 정했어요.'], ['rone', 'mafra']],
  hold: ['남겨 둔 돈으로 버티는 달', ['첫 화면에 넣은 남겨 둘 돈을 한 달에 모자라는 돈으로 나눈 값이에요.', '돈이 남으면 버티는 달을 세지 않아요.'], []],
  swing: ['매출이 이렇다면', ['매출만 늘거나 줄고 월세와 그 밖의 비용은 그대로일 때 남는 돈을 셈했어요.'], ['mafra']],
  walk: ['3분 동안 지나간 사람', ['내가 가게 앞에서 센 사람 수에 20을 곱해 한 시간 값으로 바꿔요.', '공개 자료가 아니라 내가 적은 숫자이고, 이 기기에만 남아요.'], []],
  spot: ['동네 한눈에', ['주민은 행정안전부, 음식 가게는 상가정보, 문 닫은 곳은 식품안전나라, 월세와 빈 상가는 부동산원 자료예요.', '사장 바뀐 곳은 2026년 12월 14일부터 저희가 모은 기록이에요.', '월세와 빈 상가는 상권 조사가 없는 동네면 시·도 평균이에요.'], ['jumin', 'sbiz', 'closed', 'rone', 'owner']],
  pros: ['좋은 점과 걸리는 점', ['이 동네의 숫자가 평균이나 저희 기준보다 나은지 못한지 견줘서 적었어요.', '낼 만한 월세는 예상 매출의 10%로 셈한 추정이에요.'], ['rone', 'closed', 'sbiz']],
  bcnt: ['가맹점 수', ['본사가 공정거래위원회에 적어 낸 연말 가맹점 수예요. 새로 연 곳과 닫은 곳은 한 해 동안의 숫자예요.', '늘고 준 비율은 새로 연 곳에서 닫은 곳을 뺀 수를 그해 처음 가맹점 수로 견준 값이에요.', '직영점은 넣지 않았어요.'], ['ftcb']],
  bsale: ['프랜차이즈 매출', ['본사가 적어 낸 가맹점 평균 한 해 매출을 12로 나눈 값이에요.', '평당 매출은 본사가 적어 낸 가게 크기 기준 값이에요.', '평균이라 잘되는 큰 가게가 섞여 있어요. 내 가게 매출과 다를 수 있어요.'], ['ftcb']],
  bown: ['주인이 바뀐 비율', ['한 해 동안 가맹점 주인만 바뀐 곳을 가맹점 수로 나눈 값이에요.', '문을 닫은 것은 아니라서 폐점률에는 넣지 않았어요.'], ['ftcb']],
  bleft: ['점포 얻는 돈과 남는 예산', ['본사에 내는 창업비에 첫 화면에서 넣은 보증금, 권리금, 홍보비, 남겨 둘 돈을 더했어요.', '남는 예산은 내 예산에서 그 금액을 뺀 값이에요.'], ['ftcb']],
  bself: ['혼자 차리기와 견주기', ['혼자 차리기는 내가 넣은 시설비와 전국 업종 평균 매출, 프랜차이즈는 본사가 적어 낸 창업비와 평균 매출을 써요.', '남는 돈은 두 쪽 모두 외식업 평균 이익률 8.7%로 셈한 추정이에요.'], ['mafra', 'ftcb', 'rone']],
  bmid: ['같은 업종 안에서 차례', ['가맹점 수, 매출, 폐점률을 같은 업종 브랜드끼리 견준 차례예요.', '가운데 값은 줄을 세웠을 때 한가운데 있는 값이에요. 평균보다 아주 큰 브랜드에 덜 흔들려요.'], ['ftcb']],
  byear: ['해마다 변화', ['해는 본사가 정보공개서를 낸 해예요. 담긴 숫자는 대개 그 앞 해의 것이에요.', '본사가 적어 내지 않은 해는 비워 뒀어요.'], ['ftcb']],
  bhq: ['본사 자료', ['공정거래위원회 가맹사업 정보에 본사가 적어 낸 살림과 법 위반 기록이에요.', '금액은 공정위가 5% 안팎으로 묶어서 공개한 값이에요.'], ['ftcb']],
  pen: ['위약금 셈', ['처음 들어 있는 숫자는 예시이고 어느 브랜드의 값도 아니에요.', '계약서에 적힌 로열티와 남은 달 수를 넣으면 그 값으로 셈해요.', '브랜드별 위약금은 공개된 자료가 없어요.'], []],
  bldg: ['건물 기록', ['2016년부터 문 닫은 음식점의 허가일과 폐업일을 건물 주소로 모았어요.', '자주 바뀐 건물은 문 닫은 기록이 세 번 이상 있는 작은 건물이에요. 여러 가게가 든 큰 건물은 뺐어요.', '오래된 가게는 음식점 허가번호에 적힌 해로 15년이 넘은 곳이에요.'], ['closed']],
  stat: ['모은 자료', ['음식 가게는 상가정보에서 문 닫은 가게를 뺀 수예요.', '살펴본 동네는 음식 가게가 30곳 넘고 주민 수와 월세 자료가 있는 동네예요.', '프랜차이즈는 공정거래위원회에 등록된 브랜드 수예요.'], ['sbiz', 'ftcb']],
  place: ['지도와 거리', ['점은 그 동네 음식 가게들의 한가운데예요. 가게 자리가 아니에요.', '거리는 모두 곧은 거리예요. 걸어가면 더 멀어요.'], ['sgis', 'sbiz']],
});
// 숫자 제목 옆에 물음표를 붙이는 표: [화면, 제목, 설명]. 화면을 그릴 때마다 아직 설명이 없는 제목에 붙임
const WHY = [
  ['home', /점수가 높은 곳|업종별 점수|업종마다 견주기/, 'avg'],
  ['list', /^총투자금/, 'tot'], ['list', /^예상 월매출/, 'sales'], ['list', /^월 순이익/, 'profit'], ['list', /^손익분기/, 'back'], ['list', /^3년 생존율/, 'live'], ['list', /^자리 점수/, 'score'], ['list', /평균 점수/, 'avg'],
  ['detail', /^좋은 점/, 'pros'], ['detail', /^매출 추이|^요일|^시간대$|^결제 고객/, 'card'], ['detail', /월세/, 'rent'],
  ['compare', /^어디에/, 'place'], ['compare', /^먼저 가 볼|^돈을 많이|^오래 버티/, 'rank'],
  ['sim', /^한 달 매출$|^내 인건비|^직원 월급/, 'mine'], ['sim', /^재료비 비율/, 'mat'], ['sim', /^월세$/, 'rent'], ['sim', /^그 밖의 비용/, 'etc'], ['sim', /^배달/, 'deli'], ['sim', /^손님 한 명/, 'pay'], ['sim', /나가는 곳$|^한 달에 남는 돈/, 'profit'], ['sim', /^얼마나 팔아야|^손해 안/, 'even'], ['sim', /^하루에 와야/, 'guest'], ['sim', /^월세가 매출/, 'ratio'], ['sim', /^남겨 둔/, 'hold'], ['sim', /^매출이 이렇다면/, 'swing'],
  ['visit', /3분 동안/, 'walk'], ['visit', /한눈에$/, 'spot'],
  ['brand', /^(가맹점|새로 연 곳|연 곳|늘고 준 비율|가맹점 수|한 해에 새로 연 곳|이 지역|규모)$|한 해 동안 가맹점$/, 'bcnt'], ['brand', /^(한 달 매출|평당 한 해 매출)(\(만원\))?$/, 'bsale'], ['brand', /^(폐점률|닫은 곳)/, 'bclose'], ['brand', /^주인이 바뀐/, 'bown'], ['brand', /^(점포 얻는|남는 예산|가게를 여는 데)/, 'bleft'], ['brand', /^(창업비|가맹비와|본사에 내는 창업비)/, 'bcost'], ['brand', /^본전/, 'bpay'], ['brand', /^(시설비나 본사|예상 한 달 매출|월세가 매출|한 달에 남는 돈|얼마나 오래)/, 'bself'], ['brand', /^한 달 월세/, 'rent'], ['brand', /가운데 몇 번째$|^한눈에$/, 'bmid'], ['brand', /어떻게 변했나/, 'byear'], ['brand', /많은 (브랜드|동네)$/, 'bcount'], ['brand', /가까운 /, 'place'], ['brand', /점수 높은 곳$/, 'avg'], ['brand', /^본사 살림/, 'bhq'], ['brand', /^계약을 도중에/, 'pen'],
  ['report', /^음식점이 자주|^오래된 가게가/, 'bldg'], ['report', /^버틴 기간|^평균 기간/, 'held'], ['report', /^동네 주민/, 'foot'], ['report', /^사장이 바뀐/, 'spot'],
];
function explain() {
  const w = WHY.filter(x => x[0] == cur), v = $('v-' + cur); if (!w.length || !v) return;
  v.querySelectorAll('h3,h4,th,.kp span,.ctl-label>span,.sim-out .row>span,.sim-out .big>span').forEach(e => {
    if (e.querySelector('[data-h]') || e.closest('button,.kp div')?.querySelector('[data-h^="b"],[data-h="sales"],[data-h="profit"],[data-h="even"],[data-h="live"]')) return;
    const c = e.cloneNode(true); c.querySelectorAll('small,i,u,b').forEach(x => x.remove()); const t = (c.textContent.trim() || e.textContent.trim()).replace(/\s+/g, ' '), m = w.find(x => x[1].test(t));
    if (m) { e.insertAdjacentHTML('beforeend', ' ' + qm(m[2]).replace('class="qm"', 'class="qm q2"')); }
  });
}
let hpB = null, hpK = [];
// 자료 설명 창에 보여 줄 실제 숫자. 보고 있는 가게의 동네 값과 업종별 값
const row2 = (H, R) => R.length ? `<table class="plain num hd"><thead><tr>${H.map(x => `<th>${x}</th>`).join('')}</tr></thead><tbody>${R.map(r => `<tr class="${r.on ? 'on' : ''}">${r.map(x => `<td>${x}</td>`).join('')}</tr>`).join('')}</tbody></table>` : '';
function real(k) {
  const c = find(st.cur) || st.best || C[0], d = c?.d, kt = (H, g) => row2(H, KS.map(x => Object.assign([x, ...g(x)], { on: x == c?.k }))), one = L => d ? [`${d[0]}의 값`, row2(['항목', '값'], L)] : null;
  if (k == 'mafra') return ['업종별 평균 매출(2024년)', kt(['업종', '한 해', '한 달'], x => [w(K[x][1]), w(Math.round(K[x][1] / 12))]) + `<p class="note">재료비는 매출의 ${(MAT * 100).toFixed(1)}%, 영업이익은 ${(OPM * 100).toFixed(1)}%예요.</p>`];
  if (k == 'nts') return ['업종별 3년 생존율(2023년)', kt(['업종', '3년 뒤에도 영업'], x => [K[x][2] + '%'])];
  if (k == 'ftc') return ['업종별 평균 창업비(2025년)', kt(['업종', '가맹비, 교육비, 시설비'], x => [w(K[x][0])])];
  if (k == 'ftcb') return [`업종별 가맹점(${BR.yr || ''}년)`, row2(['업종', '브랜드', '가맹점', '폐점률'], Object.entries(BR.ind).slice(0, 8).map(([x, a]) => Object.assign([x, f(a[0]) + '개', f(a[1]) + '곳', a[2] + '%'], { on: x == c?.k })))];
  if (k == 'sbiz') return one([['음식 가게', f(d[1]) + '곳'], ...KS.map((x, j) => [x, f(d[8][j]) + '곳'])]);
  if (k == 'jumin') return one([['주민', f(d[2]) + '명']]);
  if (k == 'rone') return one([['1층 평당 월세', `${d[6].toFixed(1)}만원 (전국 ${AV.r}만원)`], ['빈 상가', `${d[7]}% (전국 ${AV.v}%)`], ['조사한 상권', d[5] ? esc(d[5]) : d[12] ? '이 동네는 조사하지 않아 월세를 둘레 땅값으로 추정했어요. 빈 상가는 ' + regOf(d[0]) + ' 평균이에요' : `이 동네는 조사하지 않아 ${regOf(d[0])} 평균을 썼어요`]]);
  if (k == 'closed') return one([['영업 중인 음식점', f(d[3]) + '곳'], ['석 달 동안 닫은 곳', f(d[4]) + '곳'], ['닫은 비율', `${(d[4] / (d[3] + d[4]) * 100).toFixed(1)}% (${regOf(d[0])} ${(mc(d) * 100).toFixed(1)}%)`]]);
  if (k == 'owner') return one([['사장이 바뀐 음식점', f(d[9]) + '곳']]);
  if (['s4u', 'seoul', 'busan'].includes(k)) { const n = PP[d?.[0]]?.[3] == k ? d[0] : D.find(x => PP[x[0]]?.[3] == k)?.[0], h = n && PP[n][0]; if (!h) return null;
    const L = [...Array(6).keys()].map(i => [0, 6, 12, 18].flatMap(z => [z + i + '시', f(Math.round(h[z + i] * 10) * 100) + '명']));
    return [`${n}에 있던 사람(0시부터 23시까지)`, `<div class="flow">${bars(h, h.map((x, i) => i + '시'), { u: '천', hi: i => i == fz(h)[0] || i == fz(h)[1], lab: i => i == fz(h)[0] || i == fz(h)[1], tick: i => i % 3 == 0 })}</div>${flowSay(h)}<details class="h24"><summary>24시간 숫자 모두 보기</summary>${row2(['시간', '사람 수', '시간', '사람 수', '시간', '사람 수', '시간', '사람 수'], L)}</details>`]; }
  return null;
}
const qmk = b => { if (!b?.closest?.('#hpS')) { hpB = b; hpK = []; } };
const srcCard = i => { const s = SRC[i]; return `<div class="hs"><b>${s[0]}</b><span>${s[1]}${s[3] ? ', ' + s[3] + ' 기준' : ''}${s[4] ? ', ' + s[4] + (/요$/.test(s[4]) ? '' : ' 바뀌어요') : ''}</span><button class="tx" data-h="${i}">원래 자료 보기</button></div>`; };
function hpShow(t, h) { $('hpT').textContent = t; $('hpS').innerHTML = (hpK.length > 1 ? '<p class="bk"><button class="tx" data-h="back">앞 설명으로 돌아가기</button></p>' : '') + h; if (!$('hp').open) $('hp').showModal(); $('hpS').scrollTop = 0; }
function help(k, b) {
  if (k == 'back') { hpK.pop(); k = hpK.pop(); b = $('hpS').firstChild; }
  const r = SRC[k], x = HELP[k]; if (!r && !x && !/^cmp\d/.test(k)) return;
  qmk(b); hpK.push(k);
  if (/^cmp\d/.test(k)) return cmpHelp(+k.slice(3));
  const ul = L => '<ul>' + L.map(t => `<li>${t}</li>`).join('') + '</ul>', all = '<p><button class="btn" data-go="data">자료와 기준 모두 보기</button></p>';
  if (r) { const v = real(k); return hpShow(r[0], ul(r[2]) + (v ? `<h3>${v[0]}</h3>${v[1]}` : '') + `<h3>출처</h3><div class="hs"><b>${r[0]}</b><span>${r[1]}${r[3] ? ', ' + r[3] + ' 기준' : ''}${r[4] ? ', ' + r[4] + (/요$/.test(r[4]) ? '' : ' 바뀌어요') : ''}</span>${r[5] ? `<span>더 자세히 보려면 <a href="${r[5]}" target="_blank" rel="noopener noreferrer">${r[6] || r[1] + ' 누리집'} 열기</a></span>` : ''}</div>` + all); }
  hpShow(x[0], ul(x[1]) + (x[2]?.length ? '<h3>쓴 자료</h3>' + x[2].map(srcCard).join('') : '') + (x[3] ? `<p><a href="${x[3][1]}" target="_blank" rel="noopener noreferrer">${x[3][0]}</a></p>` : '') + all);
}
// 후보 비교의 한 줄: 세 곳의 값과 셈, 같은 값이 나온 까닭, 출처
function cmpHelp(i) {
  const r = cmpRows()[i], X = cmp.map(find), a = X.map(r[2]), m = CMPS[i], py = Math.max(5, v('py'));
  hpShow(r[1], `<ul>${m[1].map(t => `<li>${t}</li>`).join('')}${new Set(a).size < a.length && m[3] ? `<li><b>같은 숫자가 나온 까닭:</b> ${m[3](X)}</li>` : ''}</ul><h3>세 곳의 셈</h3>${row2(['가게', '값', '어떻게 나왔나요'], X.map((c, n) => [`${c.k}, ${esc(c.d[0])}`, `<b>${r[3](a[n])}</b>`, m[2](c, py)]))}${m[0].length ? '<h3>쓴 자료</h3>' + m[0].filter(k => !/s4u|seoul|busan/.test(k) || X.some(c => PP[c.d[0]]?.[3] == k)).map(srcCard).join('') : ''}`);
}
$('hp').addEventListener('click', e => { if (e.target == $('hp') || e.target.closest('#hpX')) $('hp').close(); });
$('hp').addEventListener('close', () => { $('hp').classList.remove('wide'); if (hpB?.isConnected) hpB.focus({ preventScroll: true }); hpB = null; });

// ── 추천 ──
function draw() {
  calc();
  const B = v('budget'), sd = $('sido').value, rg = $('region').value;
  let L = C.filter(c => (st.kind == 'all' || c.k == st.kind) && (rg == 'all' ? sd == 'all' || regOf(c.d[0]) == sd : c.d[0] == rg || c.d[0].startsWith(rg + ' ')));
  const ok = new Set(L.filter(c => !c.over).map(c => c.k)), all = new Set(L.map(c => c.k));
  $('budgetConv').textContent = '= ' + w(B);
  $('facL').hidden = st.how == 'fr';
  $('msg').innerHTML = `예산 <b>${w(B)}</b>으로 ${st.how == 'fr' ? '프랜차이즈' : '혼자 차리는 가게'} ${all.size}개 업종 가운데 <b>${ok.size}개 업종</b>을 열 수 있어요. 남겨 둘 돈 ${w(v('keep'))}을 빼고 ${w(B - v('keep'))}으로 셈했어요.${!L.length ? ' 고른 조건에 맞는 동네가 없어요. 지역이나 업종을 넓혀 보세요.' : ''}${ok.size && ok.size < all.size ? ' 열 수 있는 업종은 ' + [...ok].join(', ') + '이에요.' : ''}`;
  const by = { sc: (a, b) => b.sc - a.sc, pf: (a, b) => b.pf - a.pf, tot: (a, b) => a.tot - b.tot || b.sc - a.sc, sv: (a, b) => b.sv - a.sv || b.sc - a.sc, S: (a, b) => b.S - a.S, be: (a, b) => back(a) - back(b) }[st.sort];
  L.sort((a, b) => late(a) - late(b) || by(a, b) || b.pf - a.pf);
  homeSide(L, C.filter(c => sd == 'all' && rg == 'all' || (rg == 'all' ? regOf(c.d[0]) == sd : c.d[0] == rg || c.d[0].startsWith(rg + ' '))));
  const n3 = [0, 1, 2].map(g => L.filter(c => judge(c)[0] == g).length);
  $('lsay').textContent = `후보 ${f(L.length)}곳 가운데 예산 ${w(v('budget'))} 안에서 열 수 있는 곳은 ${f(L.filter(c => !c.over).length)}곳이에요. 둘레까지 세어도 음식 가게가 100곳보다 적거나 같은 업종이 5곳보다 적은 동네는 뒤쪽에 나와요.`;
  $('flt').innerHTML = `<button data-g="" class="${st.g === '' ? 'on' : ''}">모두</button>` + GO.map((x, i) => `<button data-g="${i}" class="${st.g === i ? 'on' : ''}">${x[0]} ${f(n3[i])}곳</button>`).join('');
  const A0 = L; if (st.g !== '') L = L.filter(c => judge(c)[0] == st.g);
  // 한 쪽이 한 업종이나 한 동네로 몰리지 않게 섞음. 남은 것은 다음 쪽으로
  const PN = phone() ? (innerHeight < 700 ? 3 : 4) : innerHeight > 1000 ? 9 : innerHeight > 849 ? 7 : 5, nk = st.kind == 'all' ? 2 : 9, nd = D.some(d => d[0] == rg) ? 9 : sd == 'all' ? 1 : 3, T = [];
  st.pg = cl(st.pg, 0, Math.max(0, Math.ceil(L.length / PN) - 1));
  let rest = L;
  for (let g = 0; g <= st.pg; g++) {
    const used = {}, no = []; T.length = 0;
    for (const c of rest) { if (T.length < PN && (used[c.k] || 0) < nk && (used[c.d[0]] || 0) < nd) { used[c.k] = (used[c.k] || 0) + 1; used[c.d[0]] = (used[c.d[0]] || 0) + 1; T.push(c); } else no.push(c); }
    while (T.length < PN && no.length) T.push(no.shift());
    rest = no;
  }
  st.top = T[0]?.id; st.topL = T.map(c => c.id);
  $('cards').innerHTML = !phone() && T.length ? table(T, PN) : T.map(c => `<button class="pick${c.over ? ' over' : ''}${c.id == st.cur ? ' sel' : ''}" data-open="${c.id}">${badge(c)}<span class="pk">${c.k}</span><span class="pl">${c.d[0]}</span><span class="ps"><b>${c.sc}</b>점</span><span class="pm num">남는 돈 ${c.pf < 0 ? f(-c.pf) + '만원 모자라요' : f(c.pf) + '만원'}, 드는 돈 ${w(c.tot)}</span></button>`).join('') || `<div class="empty"><b>맞는 곳이 없어요</b>${st.kind != 'all' && D.some(d => d[0] == rg) ? `이 동네는 ${st.kind} 가게가 5곳보다 적어 점수를 내지 않아요. 다른 업종을 골라 보세요.` : '지역이나 업종을 넓혀 보세요.'}</div>`;
  listSide(A0, T); const xo = !phone() && T.some(c => c.id == st.ex); $('v-list').classList.toggle('xo', xo); if (xo) xfill();
  const np = Math.ceil(L.length / PN), xi = T.findIndex(c => c.id == st.ex);
  $('pgr').innerHTML = xo ? `<button class="btn" data-ex="${esc(T[xi - 1]?.id || '')}"${xi > 0 ? '' : ' disabled'}>앞 가게</button><button class="btn" data-ex="${esc(st.ex)}">목록으로</button><button class="btn" data-ex="${esc(T[xi + 1]?.id || '')}"${xi < T.length - 1 ? '' : ' disabled'}>다음 가게</button>` : np > 1 ? `<button class="btn" data-pg="-1"${st.pg ? '' : ' disabled'}>앞 쪽</button><span class="num">${f(st.pg + 1)} / ${f(np)}쪽</span><button class="btn" data-pg="1"${rest.length ? '' : ' disabled'}>다음 쪽</button>` : '';
  st.cnt = L.length;
  // 직접 고른 곳은 그대로 두고, 나머지는 지금 조건에서 점수 높은 곳으로. 지역이나 업종을 바꾸면 거기에 없는 곳은 뺌
  const sg = [sd, rg, st.kind].join(); if (sg != st.sg) { st.sg = sg; cmpU = cmpU.filter(i => A0.some(c => c.id == i)); }
  cmp = cmp.filter(i => cmpU.includes(i) && find(i)); cmpU.forEach(i => { if (find(i) && !cmp.includes(i) && cmp.length < 3) cmp.push(i); });
  const S0 = [...A0].sort((a, b) => late(a) - late(b) || b.sc - a.sc); st.best = S0[0];
  for (const c of [...S0, ...[...C].sort((a, b) => late(a) - late(b) || b.sc - a.sc)]) { if (cmp.length >= 3) break; if (!cmp.some(i => { const x = find(i); return !D.some(d => d[0] == rg) && x.d[0] == c.d[0] || st.kind == 'all' && x.k == c.k || x.id == c.id; })) cmp.push(c.id); }
  compare(S0);
  if (!st.cur && cmp[0] && cmp[0] != st.sim) load(find(cmp[0]));
  side(); fit();
  store.set('set', Object.fromEntries([...FIELDS.map(i => [i, $(i).value]), ['sido', $('sido').value], ['region', rg], ['kind', st.kind], ['how', st.how], ['cmpU', cmpU]]));
}

// ── 자세히 ──
function pros(c) {
  const p = [], m = [], left = v('budget') - c.tot;
  if (c.lone) m.push(`이 동네에 ${c.k} 가게가 ${c.n ? f(c.n) + '곳뿐이에요' : '없어요'}. 경쟁은 적지만 찾는 손님이 적어서일 수도 있어요. 그래서 예상 매출을 평균보다 올리지 않았어요.`);
  else (c.ix >= 1 ? p : m).push(`${c.k} 한 곳에 돌아가는 사람이 ${f(c.per)}명이에요. ${c.z.base}의 ${c.ix.toFixed(1)}배예요.`);
  if (c.z.t >= 1.2 || c.z.t < .9) (c.z.t > 1 ? p : m).push(c.z.t > 1 ? `${inn(c.z)} 사람이 모여요.${c.z.lab ? ` ${esc(c.z.lab)} 기준이에요.` : ''}` : '점심과 저녁에 사람이 빠져나가는 동네예요.');
  (c.cr <= mc(c.d) ? p : m).push(`석 달 동안 음식점 ${(c.cr * 100).toFixed(1)}%가 문을 닫았어요. ${regOf(c.d[0])} 평균은 ${(mc(c.d) * 100).toFixed(1)}%예요.`);
  (c.over ? m : p).push(c.over ? `예산보다 ${w(-left)}이 더 들어요.` : `예산에서 ${w(left)}이 남아요.`);
  (c.d[7] > AV.v ? m : p).push(`작은 상가 ${c.d[7]}%가 비어 있어요. 전국 평균은 ${AV.v}%예요.`);
  if (few(c)) m.push(`음식 가게가 ${f(c.d[1])}곳뿐인 동네라 한두 곳만 바뀌어도 숫자가 크게 달라져요.`);
  if (!c.d[5]) m.push(c.d[12] ? '이 동네를 조사한 월세가 없어 둘레 땅값으로 추정했어요.' : `이 동네만의 월세 자료가 없어 ${regOf(c.d[0])} 평균으로 셈했어요.`);
  return p.map(x => `<li class="plus">${x}</li>`).join('') + m.map(x => `<li class="minus">${x}</li>`).join('');
}
function bars(V, L, o = {}) {
  const mx = Math.max(...V) || 1;
  return `<div class="bars" role="img" aria-label="${L.map((l, i) => l + ' ' + V[i] + (o.u || '')).join(', ')}">${V.map((x, i) => `<span class="${o.hi?.(i) ? 'hi' : ''}" title="${L[i]} ${x}${o.u || ''}"><em>${o.lab && !o.lab(i) ? '' : x + (o.u || '')}</em><i style="height:${Math.max(2, x / mx * (o.h || 86))}px"></i><small>${o.tick && !o.tick(i) ? '' : L[i]}</small></span>`).join('')}</div>`;
}
const AGE = ['10대', '20대', '30대', '40대', '50대', '60대'];
function pyramid(a) {
  const m = a.filter((x, i) => i % 2 == 0), g = a.filter((x, i) => i % 2), X = Math.max(...a);
  return `<div class="pyr"><div class="sxh"><span>남성 ${Math.round(sum(m, x => x))}%</span><span>여성 ${Math.round(sum(g, x => x))}%</span></div>${AGE.map((t, i) => `<div class="sxr"><span>${m[i].toFixed(1)}%</span><u class="l"><i style="width:${m[i] / X * 100}%"></i></u><b>${t}</b><u><i style="width:${g[i] / X * 100}%"></i></u><span>${g[i].toFixed(1)}%</span></div>`).join('')}</div>`;
}
// 시간대별 사람 수를 읽어 주는 글. 새벽(2~4시)은 사는 사람, 점심(11~13시)과 저녁(18~20시)은 장사 시간으로 봄
const fz = h => [h.indexOf(Math.max(...h)), h.indexOf(Math.min(...h))], av3 = (h, i) => (h[i] + h[i + 1] + h[i + 2]) / 3;
// [어떤 동네인지, 어떤 장사를 먼저 볼지]
function flowIs(h) {
  const n = av3(h, 2), l = av3(h, 11), e = av3(h, 18), a = l / n;
  const who = a >= 1.5 ? '다른 곳에서 일하거나 놀러 온 사람이 낮에 많이 모이는 동네예요.' : a >= 1.05 ? '사는 사람에 일하러 온 사람이 더해지는 동네예요.' : a > .95 ? '낮과 밤의 사람 수가 비슷한, 사는 사람 중심의 동네예요.' : '낮에는 일하러 나가고 밤에 돌아오는, 사는 사람 중심의 동네예요.';
  const do_ = a >= 1.05 ? (e < l * .9 ? '저녁에는 사람이 줄어드니 점심 장사를 먼저 보세요.' : e > l * 1.05 ? '저녁에 사람이 더 늘어나니 저녁과 술 손님까지 보세요.' : '점심과 저녁 장사를 모두 볼 만해요.') : '지나가는 손님보다 사는 사람의 저녁, 주말, 배달 손님을 먼저 보세요.';
  return [who, do_];
}
function flowSay(h) {
  const [hi, lo] = fz(h), n = av3(h, 2), a = av3(h, 11) / n, b = av3(h, 18) / n, [who, do_] = flowIs(h), pc = x => `${Math.abs((x - 1) * 100).toFixed(0)}% ${x < 1 ? '적어요' : '많아요'}`;
  return `<div class="fsay"><h4>이렇게 읽어요</h4><ul><li>가장 많은 때는 <b>${hi}시(${f(Math.round(h[hi] * 10) * 100)}명)</b>, 가장 적은 때는 <b>${lo}시(${f(Math.round(h[lo] * 10) * 100)}명)</b>예요.</li><li>새벽보다 점심에는 <b>${pc(a)}</b>, 저녁에는 <b>${pc(b)}</b>.</li><li>${who}</li><li>${do_}</li></ul><small>새벽 2~4시, 점심 11~13시, 저녁 18~20시의 평균을 견줘 읽은 추정이에요.</small></div>`;
}
function people(dong) {
  const p = PP[dong], rg = regOf(dong); if (!p) return `<div class="nd one"><div><span>유동인구 ${qm('foot')}</span><b>자료 없음</b><small>${['대구', '서울', '부산'].includes(rg) ? '이 동은 공개 자료의 동 이름과 맞지 않아 아직 보여 드리지 못해요' : '이 지역은 쓸 수 있게 공개된 동네별 유동인구를 아직 구하지 못했어요'}</small></div></div>`;
  const [h, a, mt, k, m0, lab] = p, lun = (h[11] + h[12] + h[13]) / 3, ngt = (h[2] + h[3] + h[4]) / 3, r = (lun / ngt - 1) * 100, both = a.length == 12, yo = both ? a[2] + a[3] + a[4] + a[5] : a[3] + a[4], hi = mt.indexOf(Math.max(...mt)), y0 = +m0.slice(0, 4), q0 = +m0.slice(4), mon = mt.map((x, i) => (q0 + i - 1) % 12 + 1 + '월');
  return `<p class="say">${r >= 5 ? `낮에 사람이 모이는 동네예요. 점심에는 새벽보다 사람이 <b>${r.toFixed(0)}% 많아요.</b>` : r <= -5 ? `낮에 사람이 빠져나가는 동네예요. 점심에는 새벽보다 사람이 <b>${(-r).toFixed(0)}% 적어요.</b> 저녁과 배달 손님을 먼저 보세요.` : '낮과 밤의 사람 수가 비슷한 동네예요.'} 20대와 30대는 ${yo.toFixed(0)}%예요.${lab ? ` 행정동 ${esc(lab)} 기준이에요.` : ''}</p>
${one(['시간대', '성별과 나이', '월별'])}<div class="g3 og" data-i="0"><div><h4>시간대별 사람 수 ${src(k)}</h4>${bars(h, h.map((x, i) => i + '시'), { u: '천', hi: i => (i > 10 && i < 14) || (i > 17 && i < 21), lab: i => i == 3 || i == 12 || i == 19, tick: i => i % 6 == 0 })}<p class="note">진한 막대는 점심과 저녁이에요. 단위는 천 명이고, 집에 있는 주민도 들어 있어요.</p></div>
<div><h4>성별과 나이대 ${src(k)}</h4>${both ? pyramid(a) + '<p class="note">10대부터 60대까지만 셌어요.</p>' : sexage(a) + '<p class="note">사는 사람, 일하는 사람, 찾아온 사람을 더한 비율이에요.</p>'}</div>
<div><h4>월별 사람 수 ${src(k)}</h4>${bars(mt, mon, { u: '천', lab: i => i == hi, tick: i => i % 2 == 0, hi: i => i == hi })}<p class="note">${y0}년 ${q0}월부터 열두 달의 점심과 저녁 평균이에요.</p></div></div>`;
}
const one = L => `<div class="seg mob">${L.map((x, i) => `<button data-og="${i}" class="${i ? '' : 'on'}">${x}</button>`).join('')}</div>`;
const sexage = a => `<p class="sx2 num"><i style="width:${a[0]}%">남성 ${a[0].toFixed(0)}%</i><i style="width:${a[1]}%">여성 ${a[1].toFixed(0)}%</i></p>` + bars(a.slice(2).map(Math.round), ['10대', '20대', '30대', '40대', '50대', '60대~'], { u: '%', hi: i => a[2 + i] == Math.max(...a.slice(2)) });
// ── 동네별 매출(서울) ──
async function salesBox(dong, k) {
  const box = $('sl'); if (!box) return;
  const none = t => { box.innerHTML = `<div class="nd">${[['매출 추이', '분기마다 매출이 늘었는지 줄었는지'], ['요일', '어느 요일에 많이 팔리는지'], ['시간대', '몇 시에 많이 팔리는지'], ['결제 고객', '어떤 나이대가 많이 쓰는지']].map(x => `<div><span>${x[0]}</span><b>자료 없음</b><small>${x[1]}</small></div>`).join('')}</div><p class="note">${t} 짐작한 숫자는 넣지 않아요. ${qm('card')}</p>`; fit(); };
  if (regOf(dong) != '서울') return none('이 지역은 누구나 쓸 수 있게 공개된 최근 매출 자료를 구하지 못해 비워 뒀어요.');
  let s; try { s = await load1('sale.json'); } catch (e) { return none(why(e)); }
  const x = s.d[dong]?.[k], av = s.avg[k]; if (!box.isConnected) return;
  if (!x) return none(k == '피자' ? '서울시 자료는 피자 가게를 따로 나누지 않아요.' : '이 동네는 가게가 적어 서울시 자료에 나오지 않아요.');
  const [n, one, wk, hr, mf, ag, tr] = x, mx = L => L.indexOf(Math.max(...L)), W = ['월', '화', '수', '목', '금', '토', '일'], H = ['0~6시', '6~11시', '11~14시', '14~17시', '17~21시', '21~24시'], df = (one / av[1] - 1) * 100, q = tr.map(z => z[0].slice(2, 4) + '.' + z[0][4]), V = tr.map(z => z[1]);
  box.innerHTML = `<p class="say">${esc(s.d[dong].n || dong.split(' ').pop())}의 ${k} 가게 ${f(n)}곳은 한 곳이 한 달에 평균 <b>${f(one)}만원</b>을 팔아요. 서울 평균보다 <b>${Math.abs(df).toFixed(0)}% ${df < 0 ? '적어요' : '많아요'}.</b> ${src('ssale')}</p>
<div class="g4"><div><h4>매출 추이</h4>${bars(V, q, { hi: i => i == V.length - 1, lab: i => i == 0 || i == V.length - 1, tick: i => i % 2 == 0 })}<p class="note">분기마다 한 곳의 한 달 평균이에요. 단위는 만원이에요.</p></div>
<div><h4>요일</h4>${bars(wk.map(Math.round), W, { u: '%', hi: i => i == mx(wk) })}<p class="note">${W[mx(wk)]}요일에 가장 많이 팔려요.</p></div>
<div><h4>시간대</h4>${bars(hr.map(Math.round), H, { u: '%', hi: i => i == mx(hr) })}<p class="note">${H[mx(hr)]}에 가장 많이 팔려요.</p></div>
<div><h4>결제 고객</h4>${bars(ag.map(Math.round), ['10대', '20대', '30대', '40대', '50대', '60대~'], { u: '%', hi: i => i == mx(ag) })}<p class="note">남성 ${mf[0].toFixed(0)}%, 여성 ${mf[1].toFixed(0)}%예요.</p></div></div>`;
  fit();
}
function detail() {
  const c = find(st.cur); if (!c) return go('home');
  const B = v('budget'), kp = v('keep'), inv = Math.max(1, B - kp), left = B - c.tot, V = judge(c), pb = c.pf > 0 ? Math.round((c.fac + v('ad')) / c.pf) : 0;
  const LB = ['손님', '경쟁', '월세', '창업비', '생존', '현장'], MX = [25, 15, 20, 15, 15, 10], SS = ['jumin', 'sbiz', 'rone', 'ftc', 'nts', 'visit'];
  const SP = [[st.how == 'fr' ? '시설비와 가맹비' : '시설과 집기', c.fac, '#1a4fbc'], ['보증금', v('dep'), '#4c78c9'], ['권리금', v('key'), '#8a5a00'], ['홍보와 허가', v('ad'), '#3f7f78'], ['예비비', Math.max(0, left), '#8b95a5']].filter(x => x[1]), tb = sum(SP, x => x[1]) || 1;
  const oc = c.cr / mc(c.d), chg = c.d[9], from = DB.chg_from;
  $('dt').classList.remove('op');
  $('dt').innerHTML = `<div class="dh"><div><h1>${c.k}, ${c.d[0]}</h1><p>${st.how == 'fr' ? '프랜차이즈' : '혼자 차리기'}, ${v('py')}평 기준이에요. ${V[1]}.</p></div>${badge(c, 1)}<div class="dsc num"><b>${c.sc}</b>점</div></div>
${tabs('dt', ['요약', '예산 배분', '근처 가게', '유동인구', '매출', '폐업과 사장 변경', '점수', '의견', '월세와 실거래가'])}<div class="vb">`
    + tp('dt', 0, `<div class="sum"><div><div class="kp num"><div><span>예상 월매출 ${est('sales')}</span><b>${f(c.S * .8)}~${f(c.S * 1.2)}만원</b>${src('mafra')}</div><div><span>한 달에 남는 돈 ${est('profit')}</span><b>${c.pf < 0 ? f(-c.pf) + '만원 모자라요' : f(c.pf) + '만원'}</b><small>내 인건비를 빼기 전이에요</small></div><div><span>손해 안 보는 매출 ${est('even')}</span><b>${f(c.be)}만원</b><small>${pb ? `시설비 회수 ${pb > 11 ? Math.floor(pb / 12) + '년 ' : ''}${pb % 12 ? pb % 12 + '개월' : ''}` : '시설비를 되찾지 못해요'}</small></div><div><span>3년 생존율 ${qm('live')}</span><b>${c.sv}%</b>${src('nts')}<small>전국 ${c.k} 값이에요</small></div></div><div class="two s1"><div><h4>항목별 점수 ${qm('score')}</h4><div class="pts num">${LB.map((l, j) => `<span>${l}</span><u><i style="width:${c.pt[j] / MX[j] * 100}%"></i></u><span><b>${c.pt[j]}</b> / ${MX[j]}</span><span>${src(SS[j])}${j || !PP[c.d[0]] ? '' : src(PP[c.d[0]][3])}</span>`).join('')}</div><p class="note">70점부터 Go, 45점부터 Watch, 그 아래는 Skip이에요. 예산이나 월세 기준을 넘으면 점수와 상관없이 Skip이에요.</p></div><div><h4>좋은 점과 걸리는 점</h4><ul class="why-list">${pros(c)}</ul><p class="note">낼 만한 월세는 <b>${f(c.S * .1)}만원</b>까지예요. 이 동네 ${v('py')}평 월세는 약 ${f(c.rent)}만원이에요. ${src('rone')}</p></div></div>${more(c)}</div><aside class="opn"><h4>${eul(c.d[0].split(' ').pop())} 아는 분들의 말</h4><div id="dtk"></div></aside></div>`)
    + tp('dt', 1, `<h4>예산 배분 ${qm('cost')} ${src('ftc')}</h4><div class="al num"><div class="al1" style="flex:${Math.max(22, kp / B * 100)}"><span>남겨 둘 돈</span><b>${w(kp)}</b></div><div class="al2" style="flex:${Math.min(78, inv / B * 100)}"><span>실투자</span><b>${w(B - kp)}</b></div></div><div class="split">${SP.map(x => `<i style="width:${x[1] / tb * 100}%;background:${x[2]}"></i>`).join('')}</div><table class="plain num al3"><tbody>${SP.map(x => `<tr><td><i class="dot" style="background:${x[2]}"></i>${x[0]}</td><td>${w(x[1])}</td><td>실투자의 ${Math.round(x[1] / inv * 100)}%</td></tr>`).join('')}<tr class="sum"><td>드는 돈(남겨 둘 돈 포함)</td><td>${w(c.tot)}</td><td>${left < 0 ? `<span class="bad">${w(-left)} 모자라요</span>` : '예산 안이에요'}</td></tr></tbody></table>`)
    + tp('dt', 2, `<h4>근처 ${c.k} 가게와 견주기 ${qm('near')}</h4><div id="nr" class="nrb"></div>`)
    + tp('dt', 3, people(c.d[0]))
    + tp('dt', 4, `<h4>이 동네 ${c.k} 매출 ${qm('card')}</h4><div id="sl"><p class="note">매출 자료를 찾는 중이에요.</p></div>`)
    + tp('dt', 5, `<div class="oc"><div><h4>사장이 바뀐 음식점 ${src('owner')}</h4><p class="ocn num">${f(chg)}곳</p><p class="note">${+from.slice(4, 6)}월 ${+from.slice(6)}일부터 센 수예요. 최근 12개월 동안 바뀐 비율이 지수인데, 기록이 2026년 12월 14일부터라 1년 치는 2027년 12월에 차요.</p></div><div><h4>그때까지는 문 닫은 비율로 봐요 ${qm('shut')} ${src('closed')}</h4><p class="ocn num ${oc > 1.5 ? 'bad' : ''}">평균의 ${oc.toFixed(1)}배</p><div class="ocb"><i style="width:${Math.min(100, oc / 2 * 100)}%" class="${oc > 1.5 ? 'w' : ''}"></i><s></s></div><p class="note">${oc > 1.5 ? '경고 기준 1.5배를 넘었어요. 왜 자주 닫는지 먼저 알아보세요.' : '선이 경고 기준 1.5배예요. 넘으면 점수가 높아도 Watch로 내려요.'}</p></div></div>`)
    + tp('dt', 6, `<div><h4>항목별 점수 ${qm('score')}</h4><div class="pts num">${LB.map((l, j) => `<span>${l}</span><u><i style="width:${c.pt[j] / MX[j] * 100}%"></i></u><span><b>${c.pt[j]}</b> / ${MX[j]}</span><span>${src(SS[j])}${j || !PP[c.d[0]] ? '' : src(PP[c.d[0]][3])}</span>`).join('')}</div><p class="note">70점부터 Go, 45점부터 Watch, 그 아래는 Skip이에요. 예산이나 월세 기준을 넘으면 점수와 상관없이 Skip이에요.</p></div>`)
    + tp('dt', 8, `<h4>월세와 상가 실거래가 견주기 ${qm('rcmp')} ${src('deal')}</h4><div id="dcmp"><p class="note">찾는 중이에요.</p></div>`) + `</div>`;
  salesBox(c.d[0], c.k); dealTab(c); dongTalk(c); side(); fit();
  if (st.sim != c.id) { load(c); $('rs').value = regOf(c.d[0]); }
  spot(c);
}

// ── 근처 같은 업종 가게 ──
const shard = {}, load1 = p => shard[p] ||= get(p).catch(e => { delete shard[p]; throw e; });
const cellOf = (a, b) => [Math.floor(a / .04 + 1e-9), Math.floor(b / .05 + 1e-9)];
const dist = (a, b, c, d) => Math.hypot((a - c) * 110950, (b - d) * 111320 * Math.cos(a * Math.PI / 180));
const cellGet = k => load1('c/' + k + '.json').catch(e => { if (e.code == 404) return { d: [], s: [] }; throw e; });
// 한 곳에서 R미터 안의 음식 가게 [업종, 위도, 경도, 상호, 허가 연도, 크기, 동 번호, 거리]
async function within(la, lo, R) {
  const a = R / 110950, b = R / 88000, [y0, x0] = cellOf(la - a, lo - b), [y1, x1] = cellOf(la + a, lo + b), L = [];
  for (let y = y0; y <= y1; y++) for (let x = x0; x <= x1; x++) L.push(y + '_' + x);
  return (await Promise.all(L.map(cellGet))).flatMap(c => c.s).map(x => [...x, dist(la, lo, x[1], x[2])]).filter(x => x[7] <= R).sort((a, b) => a[7] - b[7]);
}
// 크기를 아는 가게의 한 달 매출 추정: 프랜차이즈 업종별 평당 매출(가운데 값) × 크기
const bySize = (k, p) => { const y = BR.ind[k]?.[3]; return y && p ? f(y * p / 12) + '만원' : '크기 모름'; };
const mid = L => [...L].sort((a, b) => a - b)[L.length >> 1];
async function spot(c) {
  const box = $('nr'); box.innerHTML = '<p class="note">근처 가게를 찾는 중이에요.</p>';
  try {
    const S = (await Promise.all(c.d[10].map(cellGet))).flatMap(x => { const i = x.d.indexOf(c.d[0]); return x.s.filter(s => s[6] == i); });
    if (!box.isConnected) return;
    const la = mid(S.map(x => x[1])), lo = mid(S.map(x => x[2]));
    await rivals(box, { la, lo, k: c.k, dong: c.d[0], rent: c.d[6], S: c.S, py: Math.max(5, v('py')), at: '이 동네 음식 가게들의 한가운데에서 잰 거리예요. 정확한 자리는 "자리 이력"에서 주소를 넣으면 그 자리부터 재요.' });
  } catch (e) { if (box.isConnected) box.innerHTML = `<p class="note">${why(e)}</p>`; }
}
let NR = null;
async function rivals(box, o) { const sl = regOf(o.dong || '') == '서울' ? await load1('sale.json').catch(() => null) : null; NR = { ...o, box, R: o.R || 500, p: 0, av: sl?.d[o.dong]?.[o.k] }; await rdraw(); }
async function rdraw() {
  const o = NR, PN = phone() ? (innerHeight < 700 ? 2 : o.box.id == 'nr2' ? 4 : 6) : innerHeight < 700 ? ( o.box.id == 'nr2' ? 4 : 5) : 7, all = await within(o.la, o.lo, o.R), c = K[o.k][3], L = all.filter(x => x[0] == c), has = L.some(x => x[5]);
  if (o != NR || !o.box.isConnected) return;
  const yr = L.filter(x => x[4]), now = +DB.made.slice(0, 4), my = Math.round(o.rent * o.py), old = yr.filter(x => now - x[4] >= 5).length, sz = L.filter(x => x[5]).map(x => x[5] / PY);
  const z = all.length > 600 ? 1.5 : o.R == 1000 ? 1.9 : o.R == 500 ? 2.5 : 3.2, dot = x => { const dx = (x[2] - o.lo) * 111320 * Math.cos(o.la * Math.PI / 180), dy = (x[1] - o.la) * 110950, m = x[0] == c; return `<circle cx="${(115 + dx / o.R * 108).toFixed(1)}" cy="${(115 - dy / o.R * 108).toFixed(1)}" r="${m ? z + 1.2 : z}" class="${m ? 'dm' : 'do'}"/>`; };
  o.box.innerHTML = `<div class="seg rr" role="group" aria-label="거리 고르기">${[300, 500, 1000].map(x => `<button data-r="${x}" class="${x == o.R ? 'on' : ''}">${x == 1000 ? '1km' : x + 'm'}</button>`).join('')}</div>
<p class="say">${o.R == 1000 ? '1km' : o.R + 'm'} 안에 ${o.k} 가게가 <b>${f(L.length)}곳</b> 있어요.${yr.length ? ` 문 연 해를 아는 ${f(yr.length)}곳 가운데 <b>${Math.round(old / yr.length * 100)}%</b>가 5년 넘게 영업하고 있어요.` : ''}${sz.length ? ` 크기는 가운데 값이 <b>${mid(sz).toFixed(0)}평</b>이에요.` : ''}</p>
<div class="nrg"><div><svg viewBox="0 0 230 230" role="img" aria-label="가운데에서 본 음식 가게 위치. 위쪽이 북쪽"><circle cx="115" cy="115" r="111" class="dr"/><circle cx="115" cy="115" r="54" class="dh"/>${all.filter(x => x[0] != c).map(dot).join('')}${L.map(dot).join('')}<circle cx="115" cy="115" r="6" class="dc"/></svg><p class="lgd"><span><i class="dc"></i>가운데</span><span><i class="dm"></i>${o.k}</span><span><i class="do"></i>다른 음식점</span></p></div>
<div class="tbl"><table class="plain num nrt"><thead><tr><th>가게</th><th>거리</th><th>문 연 해</th>${has ? '<th>크기</th>' : ''}<th>한 달 월세 ${est('nrent')}</th><th>한 달 매출 ${est('nsale')}</th></tr></thead><tbody>
<tr class="mine"><td><b>내 가게</b></td><td></td><td>${now}년</td>${has ? `<td>${o.py}평</td>` : ''}<td>${f(my)}만원</td><td>${f(o.S)}만원</td></tr>
${o.av ? `<tr><td><b>이 동네 평균</b></td><td></td><td></td>${has ? '<td></td>' : ''}<td></td><td><b>${f(o.av[1])}만원</b> ${src('ssale')}</td></tr>` : ''}${L.slice(o.p * PN, o.p * PN + PN).map(x => { const p = x[5] ? x[5] / PY : 0; return `<tr><td>${esc(x[3])}</td><td>${x[7] < 10 ? '바로 옆' : f(x[7]) + 'm'}</td><td>${x[4] ? x[4] + '년' : '<span class="un">모름</span>'}</td>${has ? `<td>${p ? (p < 10 ? p.toFixed(1) : f(p)) + '평' : '<span class="un">모름</span>'}</td>` : ''}<td>${p ? f(o.rent * p) + '만원' : `<span class="un">${has ? '모름' : '평당 ' + o.rent.toFixed(1) + '만원'}</span>`}</td><td><span class="un">${bySize(o.k, p)}</span></td></tr>`; }).join('')}</tbody></table>${L.length > PN ? `<div class="pgr"><button class="btn" data-np="-1"${o.p ? '' : ' disabled'}>앞</button><span class="num">${o.p + 1} / ${Math.ceil(L.length / PN)}쪽</span><button class="btn" data-np="1"${(o.p + 1) * PN < L.length ? '' : ' disabled'}>다음</button></div>` : ''}</div></div>
<p class="note">${o.at} 월세와 매출은 그 가게가 실제로 내고 버는 돈이 아니에요.</p>`;
  fit();
}

// ── 손익 ──
const CTL = [['sS', '한 달 매출', 200, 6000, 10, 2100], ['sC', '재료비 비율', 20, 60, 1, 41], ['sR', '월세', 30, 1000, 1, 102], ['sF', '그 밖의 비용', 100, 2500, 10, 970], ['sM', '내 인건비', 0, 500, 10, 0, '0으로 두면 남는 돈이 모두 내 몫이에요.'], ['sW', '직원 월급', 0, 1000, 10, 0, '그 밖의 비용에 이미 평균 인건비가 들어 있어요. 더 쓸 때만 올리세요.'], ['sD', '배달 비율', 0, 100, 5, 0, '배달 매출의 10%를 수수료로 뺀다고 추정했어요.'], ['sU', '손님 한 명이 쓰는 돈', 3000, 40000, 500, 15000, '처음 값은 업종마다 저희가 가정한 돈이에요.']];
const paint = e => e.style.setProperty('--fill', (e.value - e.min) / (e.max - e.min) * 100 + '%');
function load(c) { st.sim = c.id; $('sS').value = c.S; $('sC').value = 41; $('sR').value = c.rent; $('sF').value = c.F; $('sU').value = EAT[c.k]; $('simT').textContent = `${c.k}, ${c.d[0]} 값을 넣었어요. 막대를 움직이면 남는 돈이 바로 바뀌어요.`; sim(); }
function sim() {
  const s0 = v('sS'), S = s0 * st.k, m = 1 - v('sC') / 100 - v('sD') / 100 * .1, fx = v('sR') + v('sF') + v('sM') + v('sW'), N = S * m - fx, be = fx / m, won = i => f(v(i)) + '만원';
  for (const i of ['sS', 'sR', 'sF', 'sM', 'sW']) $(i + 'O').textContent = won(i);
  $('sCO').textContent = v('sC') + '%'; $('sDO').textContent = v('sD') + '%'; $('sUO').textContent = f(v('sU')) + '원';
  $('oN').textContent = N < 0 ? f(-N) + '만원 모자라요' : f(N) + '만원'; $('oN').className = N < 0 ? 'neg' : 'pos';
  $('oB').textContent = f(be) + '만원'; $('oU').textContent = f(Math.ceil(be * 10000 / 26 / v('sU'))) + '명'; $('oR').textContent = (v('sR') / S * 100).toFixed(1) + '%';
  $('oM').textContent = N < 0 ? (v('keep') / -N).toFixed(1) + '달' : '손해가 아니에요';
  $('oT').innerHTML = [['절반만 팔리면', .5], ['20% 덜 팔리면', .8], ['그대로 팔리면', 1], ['20% 더 팔리면', 1.2]].map(x => { const n = s0 * x[1] * m - fx; return `<tr><td>${x[0]}</td><td>${f(s0 * x[1])}만원</td><td class="${n < 0 ? 'bad' : 'good'}">${n < 0 ? f(-n) + '만원 모자라요' : f(n) + '만원 남아요'}</td></tr>`; }).join('');
  q('input[type=range]').forEach(paint); st.net = N; flow(S, S * v('sC') / 100, S * v('sD') / 1000, m, fx, N, be); side();
}

// ── 의견 게시판(한 줄 의견과 답글) ──
const TW = { '창업 준비': 'tw1', '사장님': 'tw2', '동네 손님': 'tw3' }, ASK = ['이 동네 월세는 얼마쯤 하나요?', '점심과 저녁 가운데 언제 손님이 많나요?', '권리금은 얼마가 적당할까요?', '이 동네에 없어서 아쉬운 가게가 있나요?'];
// 내가 쓴 글을 이 기기에서 지울 수 있게 하는 값과 내 글 번호
const tkey = () => { let k = store.get('tkey'); if (!k) store.set('tkey', k = hex(crypto.getRandomValues(new Uint8Array(16)))); return k; }, mineT = id => (store.get('tmy') || []).includes(id);
async function bd(path, body) {
  const r = await fetch('/board' + path, { method: body ? 'POST' : 'GET', headers: { 'X-Key': KEY, ...(body ? { 'Content-Type': 'application/json' } : {}) }, body: body && JSON.stringify(body) }), j = await r.json().catch(() => ({}));
  if (!r.ok) throw new Error(j.error || '게시판에 닿지 못했어요. 잠시 뒤 다시 해 주세요.');
  return j;
}
const eul = s => s + ((s.charCodeAt(s.length - 1) - 0xAC00) % 28 ? '을' : '를');
const ago = t => { const m = (Date.now() - t) / 6e4, d = new Date(t); return m < 1 ? '방금' : m < 60 ? Math.floor(m) + '분 전' : m < 1440 ? Math.floor(m / 60) + '시간 전' : `${d.getMonth() + 1}월 ${d.getDate()}일`; };
const tag = (x, dong) => `<small class="tmt"><i class="tw ${TW[x.who] || 'tw1'}">${esc(x.who)}</i><span>${[dong && (x.dong || x.reg), x.k, x.name != '이름 없음' && x.name].filter(Boolean).map(esc).join(', ')}</span><time>${ago(x.ts)}</time></small>`;
const tdel0 = id => mineT(id) || store.get('boss') ? `<button class="tdl" data-td="${id}">지우기</button>` : '';
const tform = (o, ph) => `<form class="tf" data-o="${esc(JSON.stringify(o))}"><textarea name="body" maxlength="300" rows="2" placeholder="${ph}" aria-label="${ph}" required></textarea><div class="twr">${Object.entries(TW).map(([x, c], i) => `<label class="tw ${c}"><input type="radio" name="who" value="${x}"${(store.get('tw') || '창업 준비') == x ? ' checked' : ''}>${x}</label>`).join('')}<button class="btn btn-point">남기기</button></div><p class="bad" role="alert"></p></form>`;
function tdong(n) { const r = $('tr').value; $('td').innerHTML = '<option value="">모든 동네</option>' + (r ? DB.rows.filter(x => regOf(x[0]) == r).map(x => x[0]).sort((a, b) => a.localeCompare(b, 'ko')).map(x => `<option value="${esc(x)}">${esc(x.split(' ').slice(1).join(' '))}</option>`).join('') : ''); $('td').disabled = !r; if (n) $('td').value = n; }
async function talk() {
  if (!$('tr').options.length) { $('tr').innerHTML = '<option value="">전국</option>' + $('rs').innerHTML; $('tr').value = ''; $('tk').innerHTML = '<option value="">모든 업종</option>' + $('ak').innerHTML; $('tk').value = ''; tdong(); }
  const s = st.tq = {}, V = { reg: $('tr').value, dong: $('td').value, k: $('tk').value }, nm = (V.dong || V.reg || '전국').split(' ').pop();
  const o = JSON.stringify(V); if ($('tw0').dataset.o != o) { const b = $('tw0').querySelector('textarea')?.value || ''; $('tw0').dataset.o = o; $('tw0').innerHTML = `<h4>${V.reg ? esc(nm) + '에' : '전국에'} 한 줄 남기기</h4>` + tform(V, V.reg ? '이 동네에서 장사하거나 살아 봤다면 한 줄 남겨 주세요' : '궁금한 것이나 알려 주고 싶은 것을 적어 주세요') + `<h4>이런 걸 물어보면 어때요?</h4>${ASK.map(x => `<button class="btn" data-ta="${x}">${x}</button>`).join('')}`; $('tw0').querySelector('textarea').value = b; }
  if (!$('tl').innerHTML) $('tl').innerHTML = '<p class="note">의견을 불러오는 중이에요.</p>';
  let r; try { r = await bd('?' + new URLSearchParams({ ...V, who: $('tw').value, p: st.tp || 0 })); } catch (e) { $('tl').innerHTML = `<p class="note">${esc(e.message)}</p>`; return fit(); }
  if (s != st.tq) return;
  const n = Math.ceil(r.n / r.per);
  $('tl').innerHTML = (r.list.length ? `<div class="tll">${r.list.map(x => card(x, 1)).join('')}</div>` : `<div class="tle"><b>${esc(nm)}에는 아직 의견이 없어요</b><p>첫 의견을 남겨 주세요. 실제로 쓴 글만 보여 드려요.</p></div>`) + (n > 1 ? `<div class="pgr"><button class="btn" data-tp2="-1"${st.tp ? '' : ' disabled'}>앞</button><span class="num">${(st.tp || 0) + 1} / ${n}쪽</span><button class="btn" data-tp2="1"${(st.tp || 0) < n - 1 ? '' : ' disabled'}>다음</button></div>` : '');
  fit();
}
const card = (x, dong) => `<article class="tc">${tag(x, dong)}<p>${esc(x.body)}</p><div class="tca"><button data-to="${x.id}">답글${x.re ? ' ' + x.re : ''}</button><button data-tg="${x.id}">도움돼요 <b>${x.good || ''}</b></button>${tdel0(x.id)}</div></article>`;
// 의견 하나와 답글은 창으로 열어 배경 화면을 그대로 둠
async function topen(id) {
  let x; try { x = await bd('/one?id=' + id); } catch (e) { x = { err: e.message, re: [] }; }
  st.to = id; $('hpT').textContent = '의견과 답글';
  $('hpS').innerHTML = x.err ? `<p>${esc(x.err)}</p>` : `<div class="tone"><article class="tc">${tag(x, 1)}<p>${esc(x.body)}</p>${tdel0(x.id) && `<div class="tca">${tdel0(x.id)}</div>`}</article>${x.re.map(r => `<article class="tc re">${tag(r)}<p>${esc(r.body)}</p>${tdel0(r.id) && `<div class="tca">${tdel0(r.id)}</div>`}</article>`).join('') || '<p class="note">아직 답글이 없어요. 아는 것이 있으면 적어 주세요.</p>'}${tform({ up: x.id }, '답글을 적어 주세요')}</div>`;
  if (!$('hp').open) $('hp').showModal();
}
const tnew = async () => { if (cur == 'talk') await talk(); else if (cur == 'detail') await dongTalk(find(st.cur)); };
async function tsend(e) {
  e.preventDefault();
  const F = e.target, o = JSON.parse(F.dataset.o), d = { ...o, body: F.body.value, who: F.who.value, pw: tkey() }, b = F.querySelector('.btn-point'), er = F.querySelector('.bad'); b.disabled = true; er.textContent = '';
  store.set('tw', d.who);
  try { const r = await bd('', d); store.set('tmy', [...(store.get('tmy') || []), r.id].slice(-300)); LOG('click', d.up ? '의견: 답글 씀' : '의견: 한 줄 남김'); F.body.value = ''; st.tp = 0; if (d.up) await topen(d.up); await tnew(); } catch (x) { er.textContent = x.message; fit(); }
  b.disabled = false;
}
async function tdel(id, b) {
  const own = mineT(id), o = b.parentNode.querySelector('input');
  if (!b.dataset.ok) { b.dataset.ok = 1; b.textContent = '정말 지울까요?'; if (!own) b.insertAdjacentHTML('beforebegin', '<input type="password" placeholder="관리자 비밀번호" aria-label="관리자 비밀번호" autocomplete="off">'); return; }
  try { await bd('/del', { id, pw: own ? tkey() : o.value }); } catch (x) { b.textContent = x.message; delete b.dataset.ok; o?.remove(); return; }
  if ($('hp').open) { if (id == st.to) $('hp').close(); else await topen(st.to); }
  await tnew();
}
// 추천 가게를 자세히 보는 화면 옆의 '이 동네를 아는 분들의 말'
async function dongTalk(c) {
  const box = $('dtk'), dong = c?.d[0]; if (!box) return;
  if (!box.innerHTML) box.innerHTML = tform({ reg: regOf(dong), dong, k: c.k }, '이 동네에서 장사하거나 살아 봤다면 한 줄 남겨 주세요') + '<div id="dtl"></div>';
  const L = $('dtl'); let r; try { r = await bd('?' + new URLSearchParams({ dong })); } catch (e) { L.innerHTML = `<p class="note">${esc(e.message)}</p>`; return; }
  if (!L.isConnected) return;
  const n = phone() ? 2 : innerHeight < 700 ? 2 : 4;
  L.innerHTML = (r.list.slice(0, n).map(x => card(x)).join('') || '<p class="tno">아직 이 동네 의견이 없어요. 첫 한 줄을 남겨 주세요.</p>') + `<button class="tal" data-tw2="${esc(dong)}">${r.n ? `의견 ${r.n}개 모두 보기` : '다른 동네 의견 보기'}</button>`;
  fit();
}

// ── 그림 ──
const ICO = {
  한식: '<path d="M3 11h18a9 9 0 0 1-5 8H8a9 9 0 0 1-5-8zM8 7c0-2 2-2 2-4M13 7c0-2 2-2 2-4"/>',
  중식: '<path d="M3 12h18a9 9 0 0 1-5 7H8a9 9 0 0 1-5-7zM7 12V7M10 12V6M13 12V7M4 5l16-2"/>',
  일식: '<path d="M3 15c0-2 2-3 9-3s9 1 9 3v1c0 2-2 3-9 3s-9-1-9-3zM4 13c1-5 5-7 9-7 4 0 7 2 7 6M9 7l2 5M14 6l2 6"/>',
  분식: '<path d="M4 20L20 4"/><circle cx="8" cy="16" r="2.6"/><circle cx="12" cy="12" r="2.6"/><circle cx="16" cy="8" r="2.6"/>',
  치킨: '<path d="M14 4c4-1 7 2 6 6-1 5-6 6-9 5l-4 4-1 2-2-2 2-1 4-4c-1-4 0-9 4-10z"/>',
  피자: '<path d="M12 21L3 6c5-3 13-3 18 0zM5 9c4-2 10-2 14 0"/><circle cx="10" cy="12" r="1"/><circle cx="14" cy="13" r="1"/>',
  카페: '<path d="M5 9h12v6a5 5 0 0 1-5 5h-2a5 5 0 0 1-5-5zM17 10h2a2 2 0 0 1 0 5h-2M9 6c0-2 1-2 1-3M13 6c0-2 1-2 1-3"/>',
}, LBL = ['손님', '경쟁', '월세', '창업비', '생존', '현장'], FULL = [25, 15, 20, 15, 15, 10];
const ic = k => `<svg class="kic" viewBox="0 0 24 24" aria-hidden="true">${ICO[k] || ICO.한식}</svg>`;
const mini = c => `<span class="mini">${c.pt.map((x, i) => `<span title="${LBL[i]} ${x}/${FULL[i]}"><u><i style="width:${x / FULL[i] * 100}%"></i></u><small>${LBL[i]}</small></span>`).join('')}</span>`;
const VC = ['#1a4fbc', '#e3a72f', '#aab3bf'];
const posOf = d => d[11] || (c => [(+c[0] + .5) * .04, (+c[1] + .5) * .05])((d[10][0] || '0_0').split('_'));
const TIP = {}; // 지도마다 [x, y, 후보]
const MAP = {}, land0 = n => MAP[n] ||= fetch('/map/' + n + '.json').then(r => r.ok ? r.json() : Promise.reject()).then(m => { const un = a => { const o = []; let x = 0, y = 0; for (let i = 0; i < a.length; i += 2) o.push([(x += a[i]) / 1e4, (y += a[i + 1]) / 1e4]); return o; }; return { g: m.g.map(x => [x[0], x[1].map(un)]), t: m.t.map(un) }; }).catch(() => { delete MAP[n]; return { g: [], t: [] }; });
// 실제 시·도와 구·군 모양(통계청 경계) 위에 후보 동네를 찍음. o = { n: 지역 번호나 'all', gu: 확대해 볼 구, P: [[위도, 경도, 색, 진하기, 후보]], T: [[위도, 경도, 글자, 색]] }
async function atlas(id, W, H, o) {
  const [A, R] = await Promise.all([land0('all'), o.n == 'all' ? null : land0(o.n)]), e = $(id), g = e?.getContext('2d'); if (!g || e.o0 && e.o0 != o) return;
  const M = R || A, Z = 3; e.width = W * Z; e.height = H * Z; g.scale(Z, Z); g.lineJoin = 'round';
  const gu = o.gu && M.g.find(x => o.gu.split(' ').includes(x[0])), F = gu ? [gu] : M.g.filter(x => x[0] != '옹진군' || M.g.length < 3);
  let b = [200, 90, 0, 0]; const inc = (x, y) => { if (x > 125.75) b = [Math.min(b[0], x), Math.min(b[1], y), Math.max(b[2], x), Math.max(b[3], y)]; };
  F.forEach(x => x[1].forEach(r => r.forEach(p => inc(...p)))); (F.length ? [] : o.P).concat(o.near || []).forEach(p => inc(p[1], p[0])); if (b[2] <= b[0]) return;
  const kx = Math.cos((b[1] + b[3]) / 2 * Math.PI / 180), s = Math.min((W - 16) / ((b[2] - b[0]) * kx), (H - 16) / (b[3] - b[1])), ox = (W - (b[2] - b[0]) * kx * s) / 2, oy = (H - (b[3] - b[1]) * s) / 2, q = o.n + '|' + (o.gu || ''), V = ZM[id]?.q == q ? ZM[id] : (ZM[id] = { q, k: 1, x: 0, y: 0 }), k = V.k;
  V.x = cl(V.x, W * (1 - k), 0); V.y = cl(V.y, H * (1 - k), 0); V.re = () => atlas(id, W, H, o); V.W = W; V.H = H; V.o = o; e.style.touchAction = k > 1 ? 'none' : 'pan-y'; e.classList.toggle('zin', k > 1);
  e.parentNode.querySelectorAll('[data-zm]').forEach(x => x.disabled = x.dataset.zm == '1' ? k >= ZMAX : x.dataset.zm != 'x' && k <= 1);
  const X = x => (ox + (x - b[0]) * kx * s) * k + V.x, Y = y => (oy + (b[3] - y) * s) * k + V.y;
  const path = L => { g.beginPath(); for (const r of L) r.forEach((p, i) => i ? g.lineTo(X(p[0]), Y(p[1])) : g.moveTo(X(p[0]), Y(p[1]))); };
  g.fillStyle = '#dcebf7'; g.fillRect(0, 0, W, H);
  if (R) for (const x of A.g) { path(x[1]); g.fillStyle = '#eceff2'; g.fill(); g.lineWidth = .7; g.strokeStyle = '#d3d9e0'; g.stroke(); }
  const all = M.g.flatMap(x => x[1]); if (R) { path(all); g.lineWidth = 3; g.strokeStyle = '#7f93ad'; g.stroke(); }
  for (const x of M.g) { path(x[1]); g.fillStyle = gu && x != gu ? '#f3f5f7' : '#fffef9'; g.fill(); }
  if (M.t.length) { path(M.t); g.lineWidth = gu ? .8 : .45; g.strokeStyle = '#dfe3da'; g.stroke(); }
  path(all); g.lineWidth = R ? 1 : .8; g.strokeStyle = '#9aabc0'; g.stroke();
  const rr = o.r || (o.P.length > 1500 ? 1.4 : o.P.length > 400 ? 1.9 : gu ? 5 : o.P.length > 100 ? 2.9 : 3.8) * Math.min(2.2, k ** .5);
  for (const p of o.P) { g.globalAlpha = p[3]; g.fillStyle = p[2]; g.beginPath(); g.arc(X(p[1]), Y(p[0]), rr, 0, 7); g.fill(); }
  g.globalAlpha = 1; g.textAlign = 'center'; g.textBaseline = 'middle';
  // 구 이름: 큰 땅부터, 서로 겹치면 작은 쪽을 뺌
  const fam = getComputedStyle(document.body).fontFamily, box = o.T.map(p => [X(p[1]) - 7, Y(p[0]) - 6, X(p[1]) + 7, Y(p[0]) + 6]), hit = q => box.some(a => q[0] < a[2] && q[2] > a[0] && q[1] < a[3] && q[3] > a[1]);
  const mid = r => { let a = 0, x = 0, y = 0; for (let i = 0; i < r.length; i++) { const [p, q] = [r[i], r[(i + 1) % r.length]], k = p[0] * q[1] - q[0] * p[1]; a += k; x += (p[0] + q[0]) * k; y += (p[1] + q[1]) * k; } return [x / a / 3, y / a / 3, Math.abs(a)]; };
  g.font = `700 ${M.g.length > 24 || !R ? 10 : 11.5}px ${fam}`;
  for (const [nm, m] of M.g.filter(x => x[1].length).map(x => [x[0], mid(x[1][0])]).sort((a, b) => b[1][2] - a[1][2])) { const w2 = g.measureText(nm).width / 2; let ok = null; for (const [dx, dy] of [[0, 0], [0, 12], [0, -12], [14, 0], [-14, 0], [0, 20], [0, -20], [18, 14], [-18, 14], [26, 0], [-26, 0]]) { const x = X(m[0]) + dx, y = Y(m[1]) + dy, q = [x - w2, y - 6, x + w2, y + 6]; if (x - w2 < 1 || x + w2 > W - 1 || y < 7 || y > H - 7 || hit(q)) continue; box.push(q); ok = [x, y]; break; } if (!ok) continue; g.lineWidth = 3; g.strokeStyle = 'rgba(255,255,255,.9)'; g.strokeText(nm, ...ok); g.fillStyle = '#33415c'; g.fillText(nm, ...ok); }
  // 크게 보면 동네 이름도 적음
  if (k >= (R ? 2.5 : 7)) { g.font = `600 9.5px ${fam}`; for (const p of o.P.concat(o.T.map(t => [t[0], t[1], 0, 0, { d: [t[4] || ''] }]))) { const nm = p[4].d[0].split(' ').pop(), x = X(p[1]), y = Y(p[0]) + rr + 7, w2 = g.measureText(nm).width / 2, a = [x - w2, y - 5, x + w2, y + 5]; if (!nm || x - w2 < 1 || x + w2 > W - 1 || y < 6 || y > H - 6 || hit(a)) continue; box.push(a); g.lineWidth = 2.5; g.strokeStyle = 'rgba(255,255,255,.9)'; g.strokeText(nm, x, y); g.fillStyle = '#5a6472'; g.fillText(nm, x, y); } }
  g.font = `700 11px ${fam}`;
  [...o.T].reverse().forEach(p => { const x = X(p[1]), y = Y(p[0]); g.beginPath(); g.arc(x, y, 8.5, 0, 7); g.fillStyle = p[3] || '#c92a1e'; g.fill(); g.lineWidth = 2; g.strokeStyle = '#fff'; g.stroke(); g.fillStyle = '#fff'; g.fillText(p[2], x, y + .5); });
  TIP[id] = o.P.map(p => [X(p[1]) / W, Y(p[0]) / H, p[4]]);
}
// 후보를 동네마다 하나(가장 점수 높은 가게)로 모아 지도에
function dots(id, L, top, W, H, x = {}) {
  const best = new Map(); for (const c of L) { const b = best.get(c.d[0]); if (!b || (b.over && !c.over) || (b.over == c.over && c.sc > b.sc)) best.set(c.d[0], c); }
  const ok = a => a[0] > 32 && a[1] < 130.5, sd = $('sido').value, rg = $('region').value, o = { n: sd == 'all' ? 'all' : regNo(sd), gu: rg == 'all' ? '' : rg, ...x };
  o.P = [...best.values()].map(c => [c, judge(c)[0]]).sort((a, b) => b[1] - a[1]).map(([c, j]) => [...posOf(c.d), VC[j], j == 2 ? .5 : .8, c]).filter(ok);
  o.T = top.map((c, i) => [...posOf(c.d), x.ab?.[i] ?? i + 1, x.co?.[i], c.d[0]]).filter(ok); if (x.fit) o.near = o.T;
  TIP[id] = []; if ($(id)) { $(id).o0 = o; atlas(id, W, H, o); }
}
// 지도 키우고 줄이기: 휠, 단추, 두 번 누르기, 두 손가락. 키운 지도는 끌어서 옮김
const ZM = {}, ZMAX = 14, PT = new Map(); let drag = 0, zq = 0;
const zre = V => { cancelAnimationFrame(zq); zq = requestAnimationFrame(() => V.re()); };
function zoom(id, m, fx = .5, fy = .5) { const V = ZM[id]; if (!V) return; const k = cl(V.k * m, 1, ZMAX), x = fx * V.W, y = fy * V.H; V.x = x - (x - V.x) * k / V.k; V.y = y - (y - V.y) * k / V.k; V.k = k; zre(V); }
const fr = (e, c) => { const b = c.getBoundingClientRect(); return [(e.clientX - b.left) / b.width, (e.clientY - b.top) / b.height]; }, isMap = e => e.target.tagName == 'CANVAS' && ZM[e.target.id];
document.addEventListener('wheel', e => { if (!isMap(e)) return; e.preventDefault(); zoom(e.target.id, Math.exp(-cl(e.deltaY * (e.deltaMode ? 33 : 1), -120, 120) / 400), ...fr(e, e.target)); }, { passive: false });
document.addEventListener('dblclick', e => { if (isMap(e) && !near1(e)) zoom(e.target.id, 2, ...fr(e, e.target)); });
document.addEventListener('pointerdown', e => { if (!isMap(e) || e.button) return; if (e.isPrimary) { PT.clear(); drag = 0; } PT.set(e.pointerId, [e.target, ...fr(e, e.target)]); });
document.addEventListener('pointermove', e => {
  const a = PT.get(e.pointerId); if (!a) return; const c = a[0], V = ZM[c.id], [x, y] = fr(e, c), L = [...PT.values()].filter(p => p[0] == c);
  if (L.length == 2) { const o = L.find(p => p != a), d0 = Math.hypot(a[1] - o[1], a[2] - o[2]), d1 = Math.hypot(x - o[1], y - o[2]); drag = 1; if (d0 > .02) zoom(c.id, d1 / d0, (x + o[1]) / 2, (y + o[2]) / 2); }
  else { if (!drag && Math.hypot(x - a[1], y - a[2]) < .012) return; if (!drag && V.k > 1) try { c.setPointerCapture(e.pointerId); } catch { } drag = 1; if (V.k > 1) { V.x += (x - a[1]) * V.W; V.y += (y - a[2]) * V.H; zre(V); } }
  a[1] = x; a[2] = y;
});
for (const t of ['pointerup', 'pointercancel']) document.addEventListener(t, e => PT.delete(e.pointerId));
document.addEventListener('click', e => {
  const b = e.target.closest('[data-zm]'); if (!b) return; const id = b.parentNode.dataset.for, z = b.dataset.zm, V = ZM[id]; if (!V) return;
  if (z == '0') { V.k = 1; V.x = V.y = 0; zre(V); } else if (z != 'x') zoom(id, z == '1' ? 1.7 : 1 / 1.7);
  else { const [W, H] = phone() ? [340, 420] : [720, Math.round(720 * Math.min(.62, (innerHeight - 170) / Math.min(innerWidth - 80, 1160)))]; delete ZM.cv9; $('hpT').textContent = '지도 크게 보기'; $('hpS').innerHTML = mapBox('cv9', W, H, 1); $('hp').classList.add('wide'); $('hp').showModal(); atlas('cv9', W, H, { ...V.o, r: 0 }); }
});
const near1 = e => { const b = e.target.getBoundingClientRect(), x = (e.clientX - b.left) / b.width, y = (e.clientY - b.top) / b.height, h = b.height / b.width; let m = .03, o = null; for (const p of TIP[e.target.id] || []) { const d = Math.hypot(p[0] - x, (p[1] - y) * h); if (d < m) { m = d; o = p[2]; } } return o; };
document.addEventListener('mousemove', e => { if (e.target.tagName != 'CANVAS') return; const c = near1(e), t = e.target.parentNode.querySelector('.mtip'); e.target.style.cursor = c ? 'pointer' : ''; if (PT.size) return; t.textContent = c ? c.t || `${c.d[0]}, ${c.k} ${c.sc}점` : '휠로 키우고, 끌어서 옮겨요'; });
document.addEventListener('click', e => { if (e.target.tagName == 'CANVAS' && !drag) { const c = near1(e); if (c?.id) { if ($('hp').open) $('hp').close(); LOG('click', '지도: ' + c.d[0]); go('detail', c.id); } } });
const lgd = L => { const n = [0, 1, 2].map(g => L.filter(c => judge(c)[0] == g).length); return `<p class="mlg num">${GO.map((x, i) => `<span><i style="background:${VC[i]}"></i>${x[0]} ${f(n[i])}</span>`).join('')}</p>`; };
const mapBox = (id, W, H, big) => `<div class="mbx"><div class="zmb" data-for="${id}"><button data-zm="1" aria-label="지도 키우기" title="키우기">+</button><button data-zm="-1" aria-label="지도 줄이기" title="줄이기">−</button><button data-zm="0" class="zt">처음</button>${big ? '' : '<button data-zm="x" class="zt">크게</button>'}</div><canvas id="${id}" style="aspect-ratio:${W}/${H}" role="img" aria-label="후보 동네 지도"></canvas><p class="mtip">휠로 키우고, 끌어서 옮겨요</p></div>`; // 경계 출처는 '자료와 기준'에 적음
// 첫 화면 오른쪽: 지도와 지금 조건의 상위 다섯 곳, 아래: 업종 비교
function homeSide(L, R) {
  if (phone()) return;
  // 업종을 '전체'로 두면 한 업종(일식)이 다 차지하지 않게 업종마다 가장 점수가 높은 곳을 하나씩. 동네 하나를 고르면 그 동네의 일곱 업종을 모두
  const all = st.kind == 'all', one = D.some(d => d[0] == $('region').value), T = [], s = new Set();
  for (const c of L) { if (c.over || !one && s.has(c.d[0]) || all && s.has(c.k)) continue; s.add(c.d[0]).add(c.k); T.push(c); if (T.length == (all ? KS.length : 5)) break; }
  const where = $('region').value != 'all' ? $('region').value : $('sido').value != 'all' ? $('sido').value : '전국';
  $('hmap').innerHTML = `${mapBox('cv1', 330, 400)}<div class="htop"><h4>${all && one ? `${esc(where)}의 업종별 점수` : all ? `${esc(where)}에서 업종마다 점수가 높은 곳` : `${esc(where)}에서 점수가 높은 곳`}</h4>${lgd(L)}${T.map((c, i) => `<button data-open="${c.id}"><em>${i + 1}</em>${ic(c.k)}<span><b>${c.k}</b><small>${c.d[0]}</small></span><strong class="num">${c.sc}<small>점</small></strong></button>`).join('') || `<p class="note">${L.length ? '드는 돈이 모두 예산을 넘어요. 예산을 늘리거나 시설비와 권리금을 줄여 보세요.' : '이 조건에 맞는 동네가 없어요.'}</p>`}</div>`;
  dots('cv1', L, one ? T.slice(0, 1) : T, 330, 400, one ? { ab: ['★'] } : {});
  $('kstrip').innerHTML = `<h4>업종마다 견주기 <small>지금 조건으로 셈했어요</small></h4><div class="ks">${KS.map(k => { const X = R.filter(c => c.k == k), g = X.filter(c => !judge(c)[0]).length, b = BR.ind[k]; return `<div class="ksc${st.kind == k ? ' on' : ''}"><button class="kt" data-kk="${k}" aria-pressed="${st.kind == k}">${ic(k)}<b>${k}</b></button><p>${lb('ksale', '한 달 평균 매출')}<i>${f(K[k][1] / 12)}만원</i></p><p>${lb('live', '3년 생존율')}<i>${K[k][2]}%</i></p>${b ? `<p>${lb('bclose', '프랜차이즈 폐점률')}<i>${b[2]}%</i></p>` : ''}${X.length ? `<p>${lb('go', 'Go를 받은 동네')}<i>${f(g)}곳</i></p>` : ''}</div>`; }).join('')}</div>`;
}
// 추천 표: 한 줄에 한 곳. '상세 보기'를 누르면 투자금 내역과 점수 근거가 펼쳐짐
const back = c => c.pf > 0 ? Math.ceil((c.fac + v('ad')) / c.pf) : 9999, mon = n => n > 999 ? '되찾지 못해요' : (n > 11 ? Math.floor(n / 12) + '년 ' : '') + (n % 12 ? n % 12 + '개월' : '');
function table(T, PN) {
  const H = (k, l) => `<button data-s="${k}" class="${st.sort == k ? 'on' : ''}">${l}<i aria-hidden="true">↕</i></button>`, x0 = T.findIndex(c => c.id == st.ex), V = x0 < 0 ? T : [T[x0]], B = v('budget');
  return `<table class="rk num"><thead><tr><th>업종과 자리</th><th>${H('tot', '총투자금')}</th><th>${H('S', '예상 월매출')}</th><th>${H('pf', '월 순이익')}</th><th>${H('be', '손익분기와 회수')}</th><th>${H('sv', '3년 생존율')}</th><th>${H('sc', '자리 점수')}</th></tr></thead><tbody>${V.map(c => { const n = st.pg * PN + T.indexOf(c) + 1, j = judge(c)[0], o = c.id == st.ex; return `<tr class="${o ? 'op' : ''}"><td><div class="rk1">${ic(c.k)}<div><button class="rkn" data-open="${c.id}"><em>${n}.</em> ${c.k} <span>${c.d[0]}</span></button><p class="tg"><span class="t${j}">${GO[j][0]}</span><span>월세 ${f(c.rent)}만원</span><span>${v('key') ? '권리금 ' + w(v('key')) : '무권리'}</span><span>${c.over ? w(c.tot - B) + ' 넘음' : '남는 예산 ' + w(B - c.tot)}</span><button data-ex="${esc(c.id)}" aria-expanded="${o}">상세 보기 ${o ? '▴' : '▾'}</button></p></div></div></td><td><b>${w(c.tot)}</b></td><td>${f(c.S * .8)}~${f(c.S * 1.2)}만원</td><td><b class="${c.pf < 0 ? 'bad' : ''}">${c.pf < 0 ? '-' : ''}${f(Math.abs(c.pf))}만원</b></td><td>${f(c.be)}만원<small>회수 ${mon(back(c))}</small></td><td><b>${c.sv}%</b><u><i style="width:${c.sv}%"></i></u></td><td class="p${j}"><strong>${c.sc}</strong>점<u><i style="width:${c.sc}%"></i></u></td></tr>${o ? `<tr class="rkx"><td colspan="7">${xall(c)}</td></tr>` : ''}`; }).join('')}</tbody></table>`;
}
// '상세 보기'를 누르면 다른 화면으로 가지 않고 이 자리의 정보를 한 판에 모두
const STAT = (l, b, s = '') => `<p class="xas"><span>${l}</span><b>${b}</b>${s}</p>`;
function xall(c) {
  const d = c.d, h = PP[d[0]]?.[0], k = PP[d[0]]?.[3], py = Math.max(5, v('py')), nm = d[0].split(' ').pop();
  return `<div class="xa num"><section><h4>투자금 내역 ${qm('cost')}</h4>${inv(c)}${STAT('합계', w(c.tot))}</section>
<section><h4>점수 근거 ${qm('score')}</h4><div class="kav">${LBL.map((l, i) => `<span>${l}</span><u><i style="width:${c.pt[i] / FULL[i] * 100}%"></i></u><b>${c.pt[i]} / ${FULL[i]}</b>`).join('')}</div></section>
<section><h4>매출과 남는 돈 ${est('sales')}</h4>${STAT('예상 월매출', `${f(c.S * .8)}~${f(c.S * 1.2)}만원`)}${STAT('한 달에 남는 돈', c.pf < 0 ? f(-c.pf) + '만원 모자라요' : f(c.pf) + '만원')}${STAT('손해 안 보는 매출', f(c.be) + '만원')}${STAT('시설비 회수', mon(back(c)))}${STAT(`이 동네 ${py}평 월세`, f(c.rent) + '만원')}${STAT('낼 만한 월세', f(c.S * .1) + '만원까지')}<div id="xsl"></div></section>
<section><h4>좋은 점과 걸리는 점 ${qm('pros')}</h4><ul class="why-list">${pros(c)}</ul></section>
<section><h4>시간대별 사람 ${h ? src(k) : qm('foot')}</h4>${h ? `${bars(h, h.map((x, i) => i + '시'), { u: '천', h: innerHeight < 701 ? 40 : 62, hi: i => (i > 10 && i < 14) || (i > 17 && i < 21), lab: i => i == 3 || i == 12 || i == 19, tick: i => i % 6 == 0 })}<p class="xat">${flowIs(h).join(' ')}</p>` : '<p class="xat">이 동네는 쓸 수 있게 공개된 시간대별 유동인구를 아직 구하지 못했어요.</p>'}</section>
<section><h4>사는 사람 ${src('jumin')}</h4><div id="xpp"><p class="xat">찾는 중이에요.</p></div></section>
<section><h4>500m 안 ${c.k} 가게 ${qm('around')}</h4><div id="xnr"><p class="xat">찾는 중이에요.</p></div></section>
<section><h4>${nm} 음식점이 문 닫은 기록 ${qm('held')}</h4><div id="xcl"><p class="xat">찾는 중이에요.</p></div></section>
<section><h4>월세와 상가 실거래가 ${qm('rcmp')}</h4><div id="xdc"><p class="xat">찾는 중이에요.</p></div></section></div>`;
}
// 월세와 상가 실거래가 견주기. o는 동네 숫자(r/*.json), d는 추천 표의 한 줄 → [줄, 해석]
function dealCmp(o, d) {
  const F = o?.fl || {}, L = [['1층 상가 한 평', F.f1], ['2층 이상 상가 한 평', F.up], ['건물을 통째로 살 때 한 평', F.b]].filter(x => x[1]).map(x => [x[0], `${f(x[1][0])}만원`, `${f(x[1][1])}건`]), T = [], rg = regOf(d[0]), b = DB.y1?.[rg] ?? DB.y1?.['전국'], kind = d[12] ? '추정한 월세' : '조사한 월세';
  if (o?.sell && !L.length) L.push([`최근 1년 ${o.sell[2]} 상가 한 평`, `${f(o.sell[0])}만원`, `${f(o.sell[1])}건`]);
  if (F.y && b) {
    L.push(['한 해 월세 ÷ 1층 값', `${F.y}%`, `${DB.y1[rg] ? rg : '전국'} ${b}%`]);
    T.push(F.y < b * .85 ? `1층이 팔린 값에 견주면 ${kind}가 낮은 편이에요. <b>1층은 이보다 비싸게 부를 수 있으니 실제 월세를 꼭 물어보세요.</b>` : F.y > b * 1.2 ? `1층이 팔린 값에 견주면 ${kind}가 높은 편이에요. 월세를 깎아 달라고 해 볼 만해요.` : `1층이 팔린 값에 견준 월세가 다른 동네와 비슷해요.`);
  } else if (F.f1 && F.f1[1] < 3) T.push('1층 거래가 세 건이 안 돼서 월세와 견주지 않았어요.');
  else if (F.f1) T.push('이 동네만의 월세 값이 없어 견주지 않았어요.');
  else if (L.length && !o?.fl) T.push('층별 거래는 지역 차례대로 받는 중이에요. 이 동네는 아직 층을 나누지 못했어요.');
  else if (L.length) T.push('다섯 해 동안 신고된 1층 거래가 없어요.');
  else T.push('신고된 상가 거래가 적어 견줄 값이 없어요.');
  if (F.m) T.push(`${F.m[0].slice(0, 4)}년 ${+F.m[0].slice(4)}월에 한꺼번에 팔린 ${f(F.m[1])}건은 빼고 셌어요.`);
  return [L, T.join(' ')];
}
async function dealTab(c) {
  const e = $('dcmp'); if (!e) return;
  try {
    const d = c.d, G = await load1(`r/${regNo(regOf(d[0]))}.json`), [L, t] = dealCmp(G.dong[d[0].split(' ').slice(1).join(' ')], d); if (!e.isConnected) return;
    e.innerHTML = `<p class="say">${t}</p>` + (L.length ? `<table class="plain num"><thead><tr><th>견준 것</th><th>이 동네</th><th>거래 수, 견줄 값</th></tr></thead><tbody>${L.map(x => `<tr><td>${esc(x[0])}</td><td><b>${x[1]}</b></td><td>${x[2]}</td></tr>`).join('')}<tr><td>1층 한 평 한 달 월세</td><td><b>${d[6].toFixed(1)}만원</b></td><td>${d[5] ? esc(d[5]) + ' 상권 조사 값' : d[12] ? '둘레 땅값으로 추정' : regOf(d[0]) + ' 평균'}</td></tr></tbody></table>` : '');
  } catch (x) { e.innerHTML = `<p class="note">${why(x)}</p>`; }
  fit();
}
async function xfill() {
  const c = find(st.ex); if (!c || !$('xnr')) return;
  const d = c.d, rg = regOf(d[0]), n = regNo(rg), nm = d[0].split(' ').slice(1).join(' '), on = () => st.ex == c.id && $('xnr'), put = (id, h) => { if (on()) { $(id).innerHTML = h; } }, no = e => `<p class="xat">${why(e)}</p>`;
  await Promise.all([
    load1(`r/${n}.json`).then(G => {
      const [L, tx] = dealCmp(G.dong[nm], d); put('xdc', L.map(x => STAT(x[0], x[1], `<small>${x[2]}</small>`)).join('') + `<p class="xat">${tx}</p>`);
      const p = G.dong[nm]?.ppl, a = p?.[1]; if (!a) return put('xpp', '<p class="xat">주민 자료가 없어요.</p>');
      const t = sum(a, x => x), P = a.map(x => Math.round(x / t * 100)), m = P.indexOf(Math.max(...P)), A = ['19세까지', '20대', '30대', '40대', '50대', '60대~'];
      put('xpp', bars(P, A, { u: '%', h: innerHeight < 701 ? 40 : 62, hi: i => i == m }) + STAT('주민', f(t) + '명') + (p[3] ? STAT('아파트', f(p[3]) + '세대') : '') + STAT('가까운 학교', (L => L.length ? L.length + '곳' : '1km 안에 없어요')(G.school.filter(x => dist(x[1], x[2], ...G.dong[nm].xy) <= 1000))));
    }).catch(e => { put('xpp', no(e)); put('xdc', no(e)); }),
    load1(`t/${n}.json`).then(T => {
      const t = T[nm], y = +DB.made.slice(0, 4), Y = t && (DB.made.slice(5, 7) == '01' ? t[0].slice(0, -1) : t[0]), all = t ? sum(t[1], x => x) : 0;
      put('xcl', (t ? bars(Y, Y.map((x, i) => `${16 + i}년`), { u: '', h: innerHeight < 701 ? 40 : 62, tick: i => i % 2 == 0, hi: i => Y[i] == Math.max(...Y) }) : '<p class="xat">문 닫은 기록이 없어요.</p>') + STAT('지금 영업하는 음식점', f(d[3]) + '곳') + STAT('석 달 동안 닫은 곳', `${f(d[4])}곳, ${(c.cr * 100).toFixed(1)}%`, `<small>${rg} ${(mc(d) * 100).toFixed(1)}%</small>`) + (all ? STAT('닫은 가게가 버틴 기간', `평균 ${span(t[2])}`) : '') + STAT('사장이 바뀐 곳', f(d[9]) + '곳'));
    }).catch(e => put('xcl', no(e))),
    (async () => {
      const S = (await Promise.all(d[10].map(cellGet))).flatMap(x => { const i = x.d.indexOf(d[0]); return x.s.filter(s => s[6] == i); });
      const at = S.length ? [mid(S.map(x => x[1])), mid(S.map(x => x[2]))] : posOf(d), A = await within(...at, 500), L = A.filter(x => x[0] == K[c.k][3]);
      put('xnr', STAT('같은 업종', f(L.length) + '곳') + STAT('모든 음식 가게', f(A.length) + '곳') + (L.length ? `<table class="plain xnt"><tbody>${L.slice(0, 5).map(x => `<tr><td>${esc(x[3])}</td><td>${f(x[7])}m</td><td>${x[4] ? x[4] + '년부터' : '연 해 모름'}</td></tr>`).join('')}</tbody></table>` : '<p class="xat">500m 안에 같은 업종 가게가 없어요.</p>') + '<p class="xat">동네 음식 가게들의 한가운데에서 잰 거리예요.</p>');
    })().catch(e => put('xnr', no(e))),
    rg == '서울' ? load1('sale.json').then(s => { const x = s.d[d[0]]?.[c.k]; if (x) put('xsl', STAT(`이 동네 ${c.k} 평균 매출 ${src('ssale')}`, f(x[1]) + '만원')); }).catch(() => {}) : 0]);
  if (on()) fit();
}
const inv = c => { const X = [[st.how == 'fr' ? '시설비와 가맹비' : '시설과 집기', c.fac, '#1a4fbc'], ['보증금', v('dep'), '#4c78c9'], ['권리금', v('key'), '#8a5a00'], ['홍보와 허가', v('ad'), '#3f7f78'], ['남겨 둘 돈', v('keep'), '#8b95a5']].filter(x => x[1]), T = sum(X, x => x[1]) || 1; return `<div class="fbar">${X.map(x => `<i style="width:${x[1] / T * 100}%;background:${x[2]}"></i>`).join('')}</div>${X.map(x => `<p class="iv"><i style="background:${x[2]}"></i>${x[0]}<b>${w(x[1])}</b></p>`).join('')}`; };
// 추천 화면 오른쪽: 이 쪽의 가게 위치와 업종별 평균 점수
function listSide(L, T) {
  if (innerWidth < 1500) return;
  $('lside').innerHTML = `${mapBox('cv2', 290, 330)}${lgd(L)}<h4>업종별 평균 점수</h4><div class="kav num">${KS.map(k => { const X = L.filter(c => c.k == k); return X.length ? [k, sum(X, c => c.sc) / X.length] : null; }).filter(Boolean).sort((a, b) => b[1] - a[1]).map(x => `<span>${x[0]}</span><u><i style="width:${x[1]}%"></i></u><b>${x[1].toFixed(0)}점</b>`).join('')}</div>`;
  dots('cv2', L, T, 290, 330);
}
// 비교 화면 오른쪽: 여섯 항목을 겹쳐 그린 그림
const CC = ['#1a4fbc', '#d9480f', '#2b8a3e'];
function cmpSide(X, N) {
  const pt = (i, r) => { const a = (i * 60 - 90) * Math.PI / 180; return [120 + Math.cos(a) * r, 104 + Math.sin(a) * r].map(x => x.toFixed(1)).join(','); }, hex6 = r => [0, 1, 2, 3, 4, 5].map(i => pt(i, r)).join(' ');
  $('cside').innerHTML = `<h4>항목별 점수 겹쳐 보기 ${qm('score')}</h4><svg viewBox="0 0 240 208" role="img" aria-label="후보 세 곳의 항목별 점수">${[20, 40, 60, 80].map(x => `<polygon points="${hex6(x)}" class="rg"/>`).join('')}${X.map((c, n) => `<polygon points="${c.pt.map((x, i) => pt(i, 8 + x / FULL[i] * 72)).join(' ')}" fill="${CC[n]}" fill-opacity=".07" stroke="${CC[n]}" stroke-width="2"/>`).join('')}${LBL.map((l, i) => { const [x, y] = pt(i, 94).split(','); return `<text x="${x}" y="${+y + 4}" text-anchor="middle">${l}</text>`; }).join('')}</svg>
<h4 class="cm">어디에 있나요</h4>${mapBox('cv3', 300, 250)}`;
  const R = new Set(X.map(c => regOf(c.d[0]))); dots('cv3', [], X, 300, 250, { n: R.size > 1 ? 'all' : regNo([...R][0]), gu: '', ab: ['가', '나', '다'], co: CC, fit: 1 });
}
// 손익 화면: 매출이 어디로 나가는지, 매출에 따라 남는 돈
function flow(S, mat, del, m, fx, N, be) {
  const X = [['재료비', mat, '#8b95a5'], ['배달 수수료', del, '#b7a27a'], ['월세', v('sR'), '#c98a1b'], ['그 밖의 비용', v('sF'), '#6d83a8'], ['인건비', v('sM') + v('sW'), '#3f7f78'], [N < 0 ? '모자라는 돈' : '남는 돈', Math.abs(N), N < 0 ? '#c92a1e' : '#1a4fbc']].filter(x => x[1] > 0), T = sum(X, x => x[1]) || 1;
  const mx = Math.max(S * 1.6, be * 1.35, 1), lo = -fx, hi = mx * m - fx, x = s => 46 + s / mx * 540, y = n => 12 + (hi - n) / (hi - lo) * 118;
  $('flow').innerHTML = `<h4>한 달 매출 ${f(S)}만원이 나가는 곳</h4><div class="fbar">${X.map(a => `<i style="width:${a[1] / T * 100}%;background:${a[2]}"></i>`).join('')}</div><p class="flg num">${X.map(a => `<span><i style="background:${a[2]}"></i>${a[0]} <b>${f(a[1])}만</b></span>`).join('')}</p>
<div class="tall"><h4>얼마나 팔아야 남을까요</h4><svg viewBox="0 0 600 160" role="img" aria-label="매출에 따라 남는 돈. 손해 안 보는 매출은 ${f(be)}만원"><polygon points="${x(0)},${y(0)} ${x(0)},${y(lo)} ${x(be)},${y(0)}" fill="#f8dcd8"/><polygon points="${x(be)},${y(0)} ${x(mx)},${y(hi)} ${x(mx)},${y(0)}" fill="#dfe8fa"/><line x1="${x(0)}" x2="${x(mx)}" y1="${y(0)}" y2="${y(0)}" stroke="#8b95a5"/><line x1="${x(0)}" y1="${y(lo)}" x2="${x(mx)}" y2="${y(hi)}" stroke="#1a4fbc" stroke-width="2.5"/><circle cx="${x(be)}" cy="${y(0)}" r="5" fill="#fff" stroke="#c92a1e" stroke-width="2.5"/><text x="${x(be) + 8}" y="${y(0) + 19}">손해 안 보는 매출 ${f(be)}만원</text><circle cx="${x(S)}" cy="${y(N)}" r="6" fill="#1a4fbc"/><text x="${x(S) - 10}" y="${y(N) - 9}" text-anchor="end" class="tb">지금 ${f(S)}만원</text><text x="42" y="${y(0) + 4}" text-anchor="end">0</text></svg></div>`;
}
// 동네 숫자에서 나온 물어볼 것
function asks(d) {
  const r = D.find(x => x[0] == d), h = PP[d]?.[0]; if (!r) return [];
  const cr = r[4] / (r[3] + r[4]), Q = [];
  if (r[7] > AV.v * 1.2) Q.push(['빈 상가가 왜 많은지', `작은 상가 ${r[7]}%가 비어 있어요. 전국 평균은 ${AV.v}%예요. 월세를 깎아 달라고 해 볼 만해요.`]);
  if (cr > mc(r) * 1.2) Q.push(['왜 자주 문을 닫는지', `석 달 동안 음식점 ${(cr * 100).toFixed(1)}%가 닫았어요. ${regOf(d)} 평균은 ${(mc(r) * 100).toFixed(1)}%예요.`]);
  if (r[6] > AV.r * 1.2) Q.push(['월세가 비싼 까닭', `평당 ${r[6].toFixed(1)}만원으로 전국 평균 ${AV.r}만원보다 비싸요. 옆 가게 월세도 물어보세요.`]);
  if (Z.get(r).all < Z.get(r).aAll * .8) Q.push(['손님을 얼마나 나눠 갖는지', `음식 가게 한 곳에 돌아가는 사람이 ${f(Z.get(r).all)}명이에요. ${Z.get(r).base}은 ${f(Z.get(r).aAll)}명이에요. 옆 가게에 손님이 차는지 보세요.`]);
  if (h && Math.max(h[18], h[19], h[20]) < h[12] * .8) Q.push(['저녁에도 손님이 있는지', '점심보다 저녁에 사람이 크게 줄어요. 저녁 장사가 되는지 봐야 해요.']);
  if (r[9] > 2) Q.push(['사장이 왜 바뀌었는지', `최근에 음식점 ${r[9]}곳의 사장이 바뀌었어요.`]);
  for (const x of [['앞 가게가 왜 나갔는지', '집주인 말과 옆 가게 말이 같은지 견줘 보세요.'], ['배달이 얼마나 되는지', '배달 오토바이가 얼마나 서는지 저녁 6시에 보세요.'], ['근처에 곧 생길 가게', '공사 중인 상가가 있으면 어떤 가게가 들어오는지 물어보세요.'], ['손님이 줄어드는 달', '방학이나 휴가철에 얼마나 주는지 옆 가게에 물어보세요.']]) if (Q.length < 4) Q.push(x);
  return Q.slice(0, 4);
}
// 계약 전 확인: 가 볼 동네의 숫자와 가 볼 시간
function visitSide(d) {
  const r = D.find(x => x[0] == d), p = PP[d]; if (!r) return $('vside').innerHTML = '';
  const h = p?.[0], pk = h && [11, 12, 13, 17, 18, 19, 20].reduce((a, b) => h[b] > h[a] ? b : a), L = C.filter(c => c.d[0] == d).sort((a, b) => b.sc - a.sc), gu = d.split(' ').slice(0, -1).join(' ');
  $('vside').innerHTML = `<h4>${esc(d.split(' ').slice(-2).join(' '))} 한눈에</h4><div class="vm">${mapBox('cv4', 300, 170)}</div><div class="vf num">${[['jumin', '주민', f(r[2]) + '명'], ['sbiz', '음식 가게', f(r[1]) + '곳'], ['shut', '석 달 동안 닫은 곳', r[4] + '곳'], ['rent', '평당 월세', r[6].toFixed(1) + '만원'], ['empty', '빈 상가', r[7] + '%'], ['owner', '사장 바뀐 곳', r[9] + '곳']].map(x => `<p>${lb(x[0], x[1])}<b>${x[2]}</b></p>`).join('')}</div>${h ? `<div class="tall"><h4>사람이 많은 시간 ${src(p[3])}</h4>${bars(h, h.map((_, i) => i + '시'), { u: '천', hi: i => i == pk, lab: i => i == pk, tick: i => i % 6 == 0 })}</div>` : ''}<p class="note">${h ? `식사 시간 가운데 <b>${pk}시</b>에 사람이 가장 많아요. 그때 한 번, 한산한 오후에 한 번 가 보세요.` : '시간대별 사람 수 자료가 없는 동네예요. 평일 점심과 저녁, 주말 저녁에 가 보세요.'}</p>`;
  dots('cv4', C.filter(c => c.d[0].startsWith(gu + ' ')), L.slice(0, 1), 300, 170, { n: regNo(regOf(d)), gu, ab: ['★'], r: 4 });
  $('vq').innerHTML = `<h3 class="gh">${esc(d.split(' ').pop())}에서 꼭 물어볼 것</h3><ol class="vq">${asks(d).map(x => `<li><b>${x[0]}</b>${x[1]}</li>`).join('')}</ol>`;
}
// 자세히 보기 요약의 아래쪽(큰 화면만)
function more(c) {
  const h = PP[c.d[0]]?.[0], N = KS.map((k, i) => [k, c.d[8][i]]).sort((a, b) => b[1] - a[1]), mx = N[0][1] || 1, rest = c.d[1] - sum(N, x => x[1]);
  return `<div class="tall two"><div><h4>이 동네 음식 가게 ${f(c.d[1])}곳 ${src('sbiz')}</h4><div class="kav num">${N.map(x => `<span>${x[0]}</span><u><i style="width:${x[1] / mx * 100}%"${x[0] == c.k ? ' class="me"' : ''}></i></u><b>${f(x[1])}곳</b>`).join('')}</div><p class="note">주점, 빵집 같은 다른 음식 가게는 ${f(rest)}곳이에요.</p></div><div>${h ? `<h4>시간대별 사람 수 ${src(PP[c.d[0]][3])}</h4>${bars(h, h.map((_, i) => i + '시'), { u: '천', hi: i => (i > 10 && i < 14) || (i > 17 && i < 21), lab: i => i == 3 || i == 12 || i == 19, tick: i => i % 6 == 0 })}<p class="note">진한 막대는 점심과 저녁이에요.</p>` : `<h4>주변 숫자</h4><div class="vf num">${[['주민', f(c.d[2]) + '명'], [c.k + ' 한 곳에 사람', f(c.per) + '명쯤'], ['평당 월세', c.d[6].toFixed(1) + '만원'], ['빈 상가', c.d[7] + '%'], ['석 달 동안 문 닫은 곳', c.d[4] + '곳'], ['사장 바뀐 곳', c.d[9] + '곳']].map(x => `<p><span>${x[0]}</span><b>${x[1]}</b></p>`).join('')}</div>`}</div></div>`;
}

// ── 비교 ──
// [묶음, 이름, 값, 적는 법, 클수록 좋은가, 큰 화면에서만]
function cmpRows() {
  const mo = x => x > 999 ? '못 되찾아요' : mon(x);
  return [['돈', '드는 돈', c => c.tot, w, 0], ['돈', '한 달 월세', c => c.rent, w, 0], ['돈', '한 달에 남는 돈', c => Math.round(c.pf), w, 1], ['돈', '들인 돈을 되찾는 기간', back, mo, 0], ['장사', '예상 월매출', c => Math.round(c.S), w, 1], ['장사', '손해 안 보는 매출', c => Math.round(c.be), w, 0], ['장사', '하루에 와야 하는 손님', c => Math.ceil(c.be * 1e4 / EAT[c.k] / 26), x => f(x) + '명', 0, 1], ['장사', '3년 생존율', c => c.sv, x => x + '%', 1], ['장사', '프랜차이즈 폐점률', c => BR.ind[c.k]?.[2] ?? 0, x => x ? x + '%' : '자료 없음', 0, 1], ['동네', '같은 업종 가게', c => c.n, x => f(x) + '곳', 0], ['동네', '점심, 저녁에 있는 사람', c => Math.round(c.z.m / 100) * 100, x => f(x) + '명', 1, 1], ['동네', '같은 업종 한 곳에 사람', c => Math.round(c.per), x => f(x) + '명', 1], ['동네', '석 달 동안 닫은 음식점', c => +(c.cr * 100).toFixed(1), x => x + '%', 0], ['동네', '빈 상가', c => c.d[7], x => x + '%', 0, 1]];
}
// 비교 줄마다 [쓴 자료, 설명, 셈, 같은 값이 나오는 까닭]. 차례는 cmpRows와 같음
const rFrom = d => d[5] ? esc(d[5]) + ' 상권' : d[12] ? '땅값으로 추정한' : regOf(d[0]) + ' 평균';
const myIn = '내가 넣은 값', vacWhy = X => X.every(c => c.d[5]) ? '같은 상권이거나 조사 값이 같아요.' : '부동산원이 빈 상가를 조사한 상권은 몇 곳뿐이에요. 조사하지 않은 동네는 시·도 평균을 똑같이 써서 숫자가 같아요. 빈 점포가 얼마나 되는지 직접 세어 보세요.', rentWhy = X => X.every(c => c.d[5] || c.d[12]) ? '같은 상권이거나 조사 값이 같아요.' : `부동산원이 월세를 조사한 상권은 몇 곳뿐이에요. 조사하지 않은 동네는 시·도 평균(${[...new Set(X.filter(c => !c.d[5] && !c.d[12]).map(c => `${regOf(c.d[0])} 평당 ${c.d[6].toFixed(1)}만원`))].join(', ')})을 똑같이 써서 금액이 같아요. 실제 월세는 부동산에 꼭 물어보세요.`;
const CMPS = [
  [['ftc'], ['시설비에 보증금, 권리금, 홍보비, 남겨 둘 돈을 더한 금액이에요.', '혼자 차리면 내가 넣은 시설비를, 프랜차이즈면 공정위에 등록된 창업비를 써요.'], c => `시설비 ${f(c.fac)} + 보증금 ${f(v('dep'))} + 권리금 ${f(v('key'))} + 홍보비 ${f(v('ad'))} + 남겨 둘 돈 ${f(v('keep'))}만원`, () => '동네와 상관없이 조건 정하기에서 넣은 금액으로 셈해서 같아요. 가게마다 보증금과 권리금을 알면 그 값으로 바꿔 보세요.'],
  [['rone'], ['동네의 1층 평당 월세에 내가 넣은 가게 크기를 곱한 값이에요.', '이 건물의 실제 월세가 아니에요.'], (c, py) => `${rFrom(c.d)} 평당 ${c.d[6].toFixed(1)}만원 × ${f(py)}평`, rentWhy],
  [['mafra', 'rone'], ['예상 월매출에서 재료비, 월세, 그 밖의 비용을 뺀 추정이에요.', '사장 인건비는 빼지 않았어요.'], c => `매출 ${f(c.S)} - 재료비 ${f(Math.round(c.S * MAT))} - 월세 ${f(c.rent)} - 그 밖의 비용 ${f(c.F)}만원`, () => '매출과 월세가 같은 값으로 추정되면 남는 돈도 같아요.'],
  [['mafra', 'ftc'], ['시설비와 홍보비를 한 달에 남는 돈으로 나눈 기간이에요.'], c => c.pf > 0 ? `${f(c.fac + v('ad'))}만원 ÷ 한 달 ${f(Math.round(c.pf))}만원` : '남는 돈이 없어 셈할 수 없어요', () => '시설비와 한 달에 남는 돈이 같아서 기간도 같아요.'],
  [['mafra', 'sbiz', 'jumin'], ['전국 업종 평균 매출(2024년)을 동네에 맞춰 위아래 20% 안에서 바꾼 추정이에요.', '이 동네 가게의 실제 매출이 아니에요.'], c => `${c.k} 전국 평균 ${f(Math.round(K[c.k][1] / 12))}만원에서 ${(c.S / (K[c.k][1] / 12) * 100 - 100).toFixed(0)}% 바꿈`, () => '같은 업종이고, 두 동네 모두 더하거나 빼는 한도인 20%에 닿았거나 손님 사정이 비슷해요.'],
  [['mafra', 'rone'], ['월세와 그 밖의 비용을 내고 남는 돈이 0원이 되는 한 달 매출이에요.'], c => `(월세 ${f(c.rent)} + 그 밖의 비용 ${f(c.F)}) ÷ ${(1 - MAT).toFixed(3)}`, () => '월세와 그 밖의 비용이 같은 값이라서 같아요.'],
  [['mafra', 'rone'], ['손해 안 보는 매출을 손님 한 명이 쓰는 돈과 한 달 26일로 나눴어요.', '손님 한 명이 쓰는 돈은 저희가 정한 값이에요. 손익 계산에서 바꿔 볼 수 있어요.'], c => `${f(Math.round(c.be))}만원 ÷ ${f(EAT[c.k])}원 ÷ 26일`, () => '손해 안 보는 매출과 손님 한 명이 쓰는 돈이 같아서 같아요.'],
  [['nts'], ['가게를 연 뒤 3년이 지나도 영업하는 비율이에요. 업종별 전국 값이에요.'], c => `전국 ${c.k} 값`, () => '동네별 값은 공개되지 않아서 업종이 같으면 숫자도 같아요.'],
  [['ftcb'], ['한 해 동안 계약이 끝나거나 해지된 가맹점의 비율이에요.'], c => `전국 ${c.k} 프랜차이즈 값`, () => '업종별 전국 값이라 업종이 같으면 숫자도 같아요.'],
  [['sbiz', 'closed'], ['그 동네에서 영업하는 같은 업종 가게 수예요.'], c => `${esc(c.d[0])} 안에서 셈`],
  [['s4u', 'seoul', 'busan', 'jumin', 'sbiz'], ['점심과 저녁에 그 동네에 있는 사람 수예요. 백 명 단위로 적었어요.', '대구, 서울, 부산은 유동인구 자료를 쓰고, 나머지 지역은 주민 수와 음식 가게 수로 추정해요.'], c => c.z.real ? `유동인구 자료(${SRC[PP[c.d[0]]?.[3]]?.[0] || '시에서 공개한 값'})` : '주민 수와 음식 가게 수로 추정'],
  [['s4u', 'seoul', 'busan', 'sbiz'], ['점심과 저녁에 있는 사람을 둘레의 같은 업종 가게 수로 나눈 값이에요. 클수록 손님이 넉넉해요.'], c => `${/평균$/.test(c.z.base) ? c.z.base : c.z.base + ' 평균'}은 ${f(Math.round(c.per / c.ix))}명`],
  [['closed'], ['최근 석 달 동안 문 닫은 음식점의 비율이에요. 업종을 나누지 않은 음식점 전체 값이에요.'], c => `${f(c.d[4])}곳 ÷ ${f(c.d[3] + c.d[4])}곳`],
  [['rone'], ['작은 상가의 공실률이에요. 이 건물의 값이 아니에요.'], c => c.d[5] ? esc(c.d[5]) + ' 상권 조사 값' : regOf(c.d[0]) + ' 평균', vacWhy],
];
const cmpS = i => { const r = CMPS[i][0]; return i == 0 && st.how != 'fr' ? myIn : i == 10 || i == 11 ? '유동인구, 상가정보' : r.map(k => SRC[k][1]).filter((x, n, a) => a.indexOf(x) == n).slice(0, 2).join(', '); };
function compare(S0) {
  const O = S0.slice(0, 80), X = cmp.map(find), nm = c => `${c.k}, ${c.d[0].split(' ').pop()}`;
  cmp.forEach(i => { if (!O.some(c => c.id == i)) O.push(find(i)); });
  const R = cmpRows();
  const V = R.map(r => X.map(r[2])), B = V.map((a, i) => R[i][4] ? Math.max(...a) : Math.min(...a)), win = X.map((_, n) => V.filter((a, i) => a[n] == B[i] && a.some(x => x != a[n])).length), rank = X.map(c => 1 + X.filter(x => x.sc > c.sc).length), ab = ['가', '나', '다'];
  const pro = (c, n) => { const a = V.map((a, i) => a[n] == B[i] && a.some(x => x != a[n]) ? R[i][1] : '').filter(Boolean); return a.length ? `가장 나은 항목 ${a.length}개: ${a.slice(0, 2).join(', ')}` : '가장 앞서는 항목은 없어요'; };
  $('cs').innerHTML = `<div class="cx ch"><b>비교할 곳</b><small>목록을 눌러 바꿀 수 있어요</small></div>` + X.map((c, n) => { const j = judge(c)[0]; return `<div class="cc" style="--c:${CC[n]}"><select data-c="${n}" aria-label="비교 ${n + 1}">${O.map(o => `<option value="${o.id}" ${o.id == c.id ? 'selected' : ''}>${o.k}, ${o.d[0]}</option>`).join('')}</select><div class="cx ct"><em>${ab[n]}</em>${ic(c.k)}<span class="tg"><span class="t${j}">${GO[j][0]}</span><span>${rank[n]}위</span></span><strong class="num">${c.sc}<small>점</small></strong></div><p class="cx">${pro(c, n)}</p></div>`; }).join('') + '<div class="cx ch so"><b>출처</b><small>누르면 셈한 방법이 나와요</small></div>';
  let g = ''; const cnt = k => R.filter(r => r[0] == k);
  $('ct').innerHTML = `<thead><tr><th colspan="2">항목</th>${X.map(c => `<th>${c.k}<br>${c.d[0]}</th>`).join('')}<th class="so">출처</th></tr></thead>` + ['돈', '장사', '동네'].map(k => `<tbody>${cnt(k).map(r => { const i = R.indexOf(r), a = V[i], mx = Math.max(1, ...a.map(x => x > 999 && r[2] == back ? 0 : Math.abs(x))), same = a.every(x => x == a[0]), h = g != k ? `<th class="gp" rowspan="99">${k}</th>` : ''; g = k; return `<tr class="${r[5] ? 'tl' : ''}">${h}<th><button class="rl" data-h="cmp${i}" aria-haspopup="dialog">${r[1]}<i aria-hidden="true">?</i></button></th>${a.map((x, n) => `<td class="${x == B[i] && !same ? 'win' : ''}"><span>${r[3](x)}</span><u><i style="width:${Math.min(100, Math.abs(x) / mx * 100)}%"></i></u></td>`).join('')}<td class="so"><p><button class="tx" data-h="cmp${i}" aria-haspopup="dialog">${cmpS(i)}</button>${CMPS[i][3] && new Set(a).size < a.length ? `<button class="eq" data-h="cmp${i}" aria-haspopup="dialog">같은 까닭</button>` : ''}</p></td></tr>`; }).join('')}</tbody>`).join('');
  const s0 = [...X].sort((a, b) => b.sc - a.sc || win[X.indexOf(b)] - win[X.indexOf(a)]), best = s0[0], bi = X.indexOf(best), mny = [...X].sort((a, b) => b.pf - a.pf)[0], chp = [...X].sort((a, b) => a.cr - b.cr)[0], gap = s0.length > 1 ? best.sc - s0[1].sc : 0;
  $('cend').innerHTML = X.length ? `<div><h4>먼저 가 볼 곳</h4><p><b style="color:${CC[bi]}">${ab[bi]}. ${nm(best)}</b><br>${gap ? `점수가 ${gap}점 앞서고, ` : '점수는 비슷하지만, '}${R.length}개 항목 가운데 ${win[bi]}개에서 가장 나아요.</p></div><div><h4>돈을 많이 남기려면</h4><p><b style="color:${CC[X.indexOf(mny)]}">${ab[X.indexOf(mny)]}. ${nm(mny)}</b><br>한 달에 ${f(mny.pf)}만원쯤 남을 것으로 추정했어요.</p></div><div><h4>오래 버티려면</h4><p><b style="color:${CC[X.indexOf(chp)]}">${ab[X.indexOf(chp)]}. ${nm(chp)}</b><br>석 달 동안 음식점 ${(chp.cr * 100).toFixed(1)}%만 닫아서 셋 가운데 가장 적어요.</p></div><button class="btn btn-point" data-open="${best.id}">${ab[bi]} 자세히 보기</button>` : '';
  cmpSide(X);
}

// ── 자리 이력 ──
const ROAD = /^(.+?(?:로|길))\s*(?:지하\s*)?(\d+(?:-\d+)?)(?=$|[\s,(])/, LOT = /^(.+?(?:동|가|리))\s*(산?\s*\d+(?:-\d+)?)(?=$|[\s,(]|번지)/;
// near.addr_key와 똑같이 만들어야 같은 건물을 찾음
async function hash(name, no) {
  const t = name.split(' ').filter(x => !/^[가-힣0-9]+[읍면]$/.test(x)).join('') + '|' + no.replace(/ /g, '');
  return hex((await crypto.subtle.digest('SHA-256', new TextEncoder().encode(t))).slice(0, 8));
}
async function bldg(n, h) {
  const b = (await load1(`b/${n}/${h.slice(0, 2)}.json`))[h];
  return typeof b == 'string' ? bldg(n, b) : b;
}
const REGW = [['대구'], ['경기'], ['서울'], ['경남', '경상남도'], ['광주광역시', '광주시', '광주', '전남광주통합특별시', '전남', '전라남도'], ['부산'], ['경북', '경상북도'], ['인천'], ['강원'], ['전북', '전라북도'], ['충남', '충청남도'], ['충북', '충청북도'], ['제주'], ['대전'], ['울산'], ['세종']];
const regNo = x => DB.regs.findIndex(r => r[0] == x);
// 주소 → {n: 지역 번호, G: 지역 자료, b: 건물, at: 찾은 주소}. 시·도를 안 적으면 고른 지역에서 찾음
async function lookup(text) {
  let a = text.trim().replace(/\s+/g, ' '), n = regNo($('rs').value), t = a.split(' ')[0];
  const w = !(t == '광주시' && n == regNo('경기')) ? REGW.findIndex(L => L.some(x => t == x || (x.length == 2 && new RegExp(`^${x}(광역시|특별시|특별자치시|특별자치도|시|도)$`).test(t)))) : -1;
  if (w >= 0) { n = w; a = a.slice(t.length).trim(); }
  const m = a.match(ROAD) || a.match(LOT);
  if (!m) return { bad: 1 };
  const G = await load1(`r/${n}.json`), city = n != regNo('세종') && !/도$/.test(G.pre[0]) && n != regNo('광주·전남');
  const g = G.gu.find(x => m[1].startsWith(x + ' ')) ?? (G.gu.length ? null : ''), road = ROAD.test(a);
  const L = g != null ? [''] : city ? G.gu.map(x => x + ' ') : [];
  if (!L.length) return { nogu: 1, n, G };
  // 시·도 이름이 바뀐 곳은 자료마다 적힌 이름이 달라 모두 찾아봄
  const P = g != null ? G.pre.filter(p => n != regNo('광주·전남') || !/^(광주|전라남|전남)/.test(p) || (/^광주/.test(p) == /^(동구|서구|남구|북구|광산구)$/.test(g)) || /통합/.test(p)) : G.pre.slice(0, 1);
  for (const pre of P.length ? P : G.pre) for (const x of L) {
    const nm = pre + ' ' + x + m[1], b = await bldg(n, await hash(nm, m[2]));
    if (b) { const c = !b[0] && road ? await around(n, nm, m[2]) : null; return { n, G, b: c ? [c.b[0], c.b[1], b[2] || c.b[2], ...b.slice(3)] : b, at: nm + ' ' + m[2], spot: c?.no }; }
  }
  if (g == null) return { nogu: 1, n, G };
  if (!road) return {};
  const nm = G.pre[0] + ' ' + m[1], c = await around(n, nm, m[2]);
  return c ? { n, G, b: [c.b[0], c.b[1], c.b[2], [], [], [], 0], at: nm + ' ' + m[2], from: c.no } : {};
}
// 기록이나 위치가 없는 건물이면 같은 길의 가까운 번호를 기준으로 둘레를 셈
async function around(rn, road, no) {
  const n = parseInt(no), L = [0, 1, 2, 3, 4, 5, 6].flatMap(i => i ? [n + i * 2, n - i * 2] : []).concat(n + 1, n - 1).filter(i => i > 0 && i + '' != no);
  const B = await Promise.all(L.map(async i => bldg(rn, await hash(road, i + '')))), i = B.findIndex(b => b && b[0]);
  return i < 0 ? null : { b: B[i], no: L[i] };
}
const ym = s => s.slice(0, 4) + '.' + s.slice(4, 6), months = (a, b) => (b.slice(0, 4) - a.slice(0, 4)) * 12 + (b.slice(4, 6) - a.slice(4, 6)) - (b.slice(6) < a.slice(6)), span = m => m < 1 ? '한 달 안' : (m > 11 ? Math.floor(m / 12) + '년 ' : '') + (m % 12 ? m % 12 + '개월' : '');
// 주소를 넣기 전에 보이는 첫 화면: 고른 지역의 실제 기록
async function land() {
  const box = $('rl'), rg = $('rs').value, n = regNo(rg); if (n < 0) return;
  let T, G; try { [T, G] = await Promise.all([load1(`t/${n}.json`), load1(`r/${n}.json`)]); } catch (e) { box.innerHTML = `<p class="note">${why(e)}</p>`; return; }
  if ($('rs').value != rg) return;
  if (st.lr != rg) { st.lr = rg; st.ld = ''; }
  if (!T['']) { box.innerHTML = '<p class="note">이 지역의 기록을 아직 모으지 못했어요.</p>'; return; }
  const d = T[st.ld] ? st.ld : '', [Y0, H, avg, mv, old] = T[d], Y = DB.made.slice(5, 7) == '01' ? Y0.slice(0, -1) : Y0, all = sum(H, x => x), y0 = 2016, PN = phone() ? (innerHeight < 700 ? 3 : 5) : innerHeight < 700 ? 6 : 10, O = Object.entries(G.dong).filter(([k]) => !d || k == d).reduce((a, [, x]) => [a[0] + x.open, a[1] + x.closed], [0, 0]), nm = d ? d.split(' ').pop() : rg, mx = Y.indexOf(Math.max(...Y)), a = x => `<button class="bb" data-ad="${esc(x)}">${esc(x)}</button>`;
  box.innerHTML = `<div class="lh"><h3>${esc(nm)}의 실제 기록</h3><select id="ld" aria-label="동네"><option value="">${rg} 전체</option>${Object.keys(T).filter(x => x && G.dong[x]).sort((p, q) => p.localeCompare(q, 'ko')).map(x => `<option${x == d ? ' selected' : ''}>${esc(x)}</option>`).join('')}</select></div>
<div class="r-stats num"><div><span>지금 영업하는 음식점</span><b>${f(O[0])}곳</b></div><div><span>석 달 동안 문 닫은 곳 ${qm('shut')}</span><b>${f(O[1])}곳</b></div><div><span>문 닫은 가게가 버틴 기간 ${qm('held')}</span><b>${all ? span(avg) : '기록 없음'}</b></div><div><span>3년을 못 채운 가게</span><b>${all ? Math.round((H[0] + H[1]) / all * 100) + '%' : '기록 없음'}</b></div></div>
<div class="g3 num"><div><h4>음식점이 자주 바뀐 건물</h4>${mv.length ? `<table class="plain"><thead><tr><th>주소</th><th>마지막에 닫은 가게</th><th>문 닫은 곳</th><th>평균 기간</th></tr></thead><tbody>${mv.slice(0, PN).map(x => `<tr><td>${a(x[0])}</td><td>${esc(x[5])}</td><td>${x[1]}곳</td><td>${span(x[2])}</td></tr>`).join('')}</tbody></table>` : '<p class="note">세 번 넘게 문 닫은 건물이 없어요.</p>'}</div>
<div class="pc"><h4>오래된 가게가 있는 건물</h4>${old.length ? `<table class="plain"><thead><tr><th>주소</th><th>가게 이름</th><th>허가받은 해</th></tr></thead><tbody>${old.slice(0, PN).map(x => `<tr><td>${a(x[0])}</td><td>${esc(x[4])}</td><td>${x[1]}년</td></tr>`).join('')}</tbody></table>` : '<p class="note">15년 넘은 가게를 찾지 못했어요.</p>'}</div>
<div class="pc"><h4>해마다 문 닫은 음식점 ${src('closed')}</h4>${bars(Y, Y.map((_, i) => (y0 + i) % 100 + '년'), { hi: i => i == mx, lab: i => i == mx || i == Y.length - 1, tick: i => i % 2 == 0 })}<p class="note">${y0 + mx}년에 ${f(Y[mx])}곳으로 가장 많았어요. ${Y == Y0 ? `${y0 + Y.length - 1}년은 지금까지의 수예요.` : ''}</p></div></div><p class="note">주소를 누르면 그 자리의 이력을 바로 보여 드려요. 2016년부터의 기록이고, 여러 가게가 든 큰 건물은 뺐어요. 허가를 이어받은 가게는 앞 가게가 허가받은 해로 나와요.</p>`;
  fit();
}
async function report(e) {
  e?.preventDefault();
  const t = $('addr').value; if (!t.trim()) return $('addr').focus();
  $('v-report').classList.remove('has'); $('v-report').classList.add('q'); const box = (h, p) => $('rp').innerHTML = `<div class="empty"><b>${h}</b>${p}</div>`;
  box('찾는 중이에요', '');
  let r;
  let food = null;
  try { r = await lookup(t); if (r.b?.[0]) food = await within(r.b[0], r.b[1], 500); } catch (x) { return box('자료를 받지 못했어요', why(x)); }
  LOG('click', `자리 이력 조회: ${$('rs').value} ${t.trim().slice(0, 80)}, ${$('ak').value}${r.b ? '' : ' (못 찾음)'}`);
  if (r.bad) return box('주소를 다시 확인해 주세요', '도로 이름 뒤에 건물 번호까지 넣어 주세요. 예: 중구 달구벌대로 2077');
  if (r.nogu) return box('구 이름까지 넣어 주세요', '이 주소의 음식점 기록을 찾지 못했어요. 구 이름을 앞에 넣으면 같은 길의 가까운 건물로 다시 찾아 드려요. 예: ' + esc((r.G.gu.at(-1) || '') + ' ' + t.trim()));
  if (!r.b) return box('이 건물의 음식점 기록이 없어요', '주소와 지역이 맞는지 확인해 주세요. 음식점이 들어온 적 없는 건물일 수도 있어요.');
  const [la, lo, dong, H, own, act, now] = r.b, k = $('ak').value, M = H.map(x => months(x[0], x[1])), avg = M.length ? Math.round(sum(M, x => x) / M.length) : 0;
  const near = food, same = near?.filter(x => x[0] == K[k][3]).length;
  const G = r.G, reg = DB.regs[r.n][0], full = dong ? reg + ' ' + dong : '', o = G.dong[dong] || {}, ra = G.area, top = o.rent?.split('>')[0] || Object.keys(ra).find(x => !x.includes('>')), ok1 = x => ra[x]?.r && ra[x].v != null, rk = ok1(o.rent) ? o.rent : ok1(top) ? top : '', R = rk ? ra[rk] : AV, rn = rk ? rk.split('>').pop() : '전국', ix = Object.entries(G.idx[rk] || G.idx[top] || {}).sort(), i0 = ix[0], i1 = ix.at(-1), dv = i0 ? (i1[1] / i0[1] - 1) * 100 : 0;
  st.rent = R.r;
  const sch = la ? G.school.map(s => [s[0], dist(la, lo, s[1], s[2])]).filter(s => s[1] <= 1000).sort((a, b) => a[1] - b[1]).slice(0, 5) : [], five = H.filter(x => x[1] >= String(+DB.made.slice(0, 4) - 5)).length;
  const ver = r.from ? ['warn', '둘레만 셌어요'] : H.length >= 30 ? ['warn', '가게가 많은 건물이에요'] : five >= 3 || (M.length > 1 && avg < 36) ? ['warn', '까닭을 물어보세요'] : ['ok', H.length ? '자주 바뀐 자리는 아니에요' : '문 닫은 기록이 없어요'];
  $('rp').innerHTML = `<div class="report-card"><div class="r-head"><div><h3>${esc(r.at)}</h3><p>${dong ? esc(dong) + (/[읍면동]$/.test(dong) ? '이에요. ' : '예요. ') : ''}${k}${'피자카페'.includes(k) ? '를' : '을'} 연다고 보고 둘레를 셌어요.${r.from ? ` 이 건물은 음식점 기록이 없어서 같은 길 ${r.from}번을 기준으로 셌어요.` : r.spot ? ` 건물 위치를 몰라서 같은 길 ${r.spot}번을 기준으로 셌어요.` : ''}</p></div><span class="verdict ${ver[0]}">${ver[1]}</span><button class="btn" data-rb="1">다른 자리 보기</button></div>${tabs('rp', ['요약', '열고 닫은 기록', '근처 가게', '유동인구', '더 볼 것'])}`
    + tp('rp', 0, `<div class="r-stats num"><div><span>평균 버틴 기간 ${qm('held')}</span><b>${M.length ? span(avg) : '기록 없음'}</b><small>2016년부터 문 닫은 음식점 ${H.length}곳</small></div><div><span>500m 안 ${k} ${qm('around')}</span><b>${near ? f(same) + '곳' : '위치 모름'}</b><small>${near ? `음식 가게 ${f(near.length)}곳 가운데 ${near.length ? Math.round(same / near.length * 100) : 0}%` : '건물 위치를 몰라 세지 못했어요'}</small></div><div><span>빈 상가 비율 ${qm('empty')}</span><b>${R.v}%</b><small>${esc(rn)}, 작은 상가</small></div><div><span>월세 흐름 ${qm('trend')}</span><b>${i0 ? Math.abs(dv).toFixed(1) + '% ' + (dv < 0 ? '내림' : '오름') : '자료 없음'}</b><small>${i0 ? `${i0[0].slice(0, 4)}년 ${+i0[0].slice(4)}분기와 견줌` : ''}</small></div></div>
<div class="rs2"><div class="gauge"><div class="g-cap"><span>이 월세, 비싼가요</span><span class="inl num"><label>부른 월세 <input type="number" id="ask" inputmode="numeric" value="${Math.round(R.r * 15)}"> 만원</label><label><input type="number" id="askp" inputmode="numeric" value="15"> 평</label></span></div><div class="g-bar"><i class="s1"></i><i class="s2"></i><i class="s3"></i><div class="g-pin" id="pin"></div></div><div class="g-ends"><span>30% 싸요</span><span>조사한 월세</span><span>30% 비싸요</span></div><p class="g-text" id="askT"></p></div><div class="nms"><h4>이 건물의 음식점 ${src('closed')}</h4>${names(act, H)}</div></div>
`) + tp('rp', 1, `<h4>열고 닫은 기록 ${src('closed')}</h4>${H.length || act.length ? `<div id="hs"></div><p class="note">${H.length >= 30 ? '백화점이나 큰 상가처럼 여러 가게가 함께 든 건물이라, 잠깐 열고 닫은 가게도 들어 있어요. ' : ''}같은 건물의 다른 층 가게일 수도 있어요. 까닭이 월세였는지 손님이었는지 건물 주인과 옆 가게에 물어보세요.</p>` : '<p class="note">2016년부터 이 건물에서 영업하거나 문 닫은 음식점 기록이 없어요.</p>'}
`) + tp('rp', 2, la ? `<h4>근처 ${k} 가게와 견주기 ${qm('near')}</h4><div id="nr2" class="nrb"></div>` : '<p class="note">건물 위치를 몰라 근처 가게를 찾지 못했어요.</p>')
    + tp('rp', 3, dong ? people(full) : '<p class="note">이 건물이 어느 동인지 몰라요.</p>') + tp('rp', 4, `<table class="plain lk num"><tbody>
<tr><th>지금 영업 신고된 음식점 ${src('closed')}</th><td>${act.length ? `${act.length}곳이에요. ${act.slice(0, 6).map(x => esc(x[1]) + '(' + x[0] + '년)').join(', ')}${act.length > 6 ? '처럼 오래된 곳부터 적었어요.' : ''}` : '찾지 못했어요.'}</td></tr>
<tr><th>사장이 바뀐 날</th><td>${own.length ? own.map(x => `${ym(x)}.${x.slice(6)}`).join(', ') : '2026년 12월 14일 뒤로는 없어요. 그 전 기록은 없어요.'} ${src('owner')}</td></tr>
${o.ppl ? `<tr><th>동네 주민</th><td>${f(sum(o.ppl[1], x => x))}명이에요.${o.ppl[3] ? ` 아파트는 ${f(o.ppl[3])}세대예요.` : ''} ${src('jumin')}</td></tr>` : ''}
${o.sell ? `<tr><th>상가 매매가</th><td>평당 ${f(o.sell[0])}만원이에요. ${esc(o.sell[2])}에서 최근 1년 동안 팔린 ${f(o.sell[1])}건의 가운데 값이에요. ${src('deal')}</td></tr>` : ''}
<tr><th>가까운 학교 ${qm('school')}</th><td>${sch.length ? sch.map(s => `${esc(s[0])} ${f(s[1] / 10) * 10}m`).join(', ') : la ? '1km 안에 없어요.' : '건물 위치를 몰라요.'}</td></tr>
<tr><th>권리금 견주기 ${qm('key')}</th><td>${reg == '대구' ? '대구 음식점 평균 권리금은 2,745만원(2025년)이에요. 부른 금액과 견줘 보세요. ' + src('rone') : '이 지역의 평균 권리금은 아직 넣지 못했어요.'}</td></tr></tbody></table>
`) + '</div>';
  $('v-report').classList.add('has'); HS = [...H, ...act.map(x => [x[0] + '', '', x[1], x[2]])]; st.hp = 0; hist(); st.at = r.at; side(); fit();
  ask();
  if (la) { const c = C.find(c => c.k == k && c.d[0] == full), py = Math.max(5, v('py')); rivals($('nr2'), { la, lo, k, dong: full, rent: R.r, py, S: c ? c.S : K[k][1] / 12, at: '이 건물에서 잰 거리예요.' }).catch(e => { $('nr2').innerHTML = `<p class="note">${why(e)}</p>`; }); }
}
function ask() {
  const b = st.rent * Math.max(1, v('askp')), p = Math.round((v('ask') / b - 1) * 100);
  $('pin').style.left = cl(50 + p / 30 * 50, 0, 100) + '%';
  $('askT').innerHTML = `조사한 월세는 <b>${f(b)}만원</b>이에요. 부른 월세가 <b>${p == 0 ? '비슷해요' : Math.abs(p) + '% ' + (p > 0 ? '비싸요' : '싸요')}</b>. 작은 상가 1층 기준이고, 관리비는 빠져 있어요. ${src('rone')}`;
}

// ── 현장 확인 ──
const DOCS = [['등기부등본', '집주인이 맞는지, 잡힌 빚이 얼마인지 봤어요'], ['건축물대장', '음식점을 할 수 있는 용도이고 위반 건축물이 아니에요'], ['임대차 계약서', '계약 기간, 관리비, 원상 복구 조건을 읽었어요'], ['권리금 계약서', '넘겨받을 시설을 하나씩 적었어요'], ['관리비', '월세 말고 다달이 내는 돈이 얼마인지 물어봤어요'], ['시설', '전기 용량, 가스, 물, 환기구를 직접 봤어요'], ['간판', '어디에 얼마나 크게 달 수 있는지 물어봤어요'], ['앞 가게', '왜 나갔는지 집주인과 옆 가게에 물어봤어요']];
let pap = store.get('pap') || {};
const ready = d => sum(vis[d] || [], x => x) + sum(pap[d] || [], x => x);
function field() {
  const d = $('vp').value, a = vis[d] || [], s = seen[d] || [], p = pap[d] || [], n = visit(d), N = CHK.length + DOCS.length, k = ready(d);
  $('vs').textContent = n == null ? '현장 점수 5점 (아직 안 가 봄)' : `현장 점수 ${n} / 10점`;
  $('vg').innerHTML = `<u><i style="width:${k / N * 100}%"></i></u><b class="num">${k} / ${N}</b><span>${k == N ? '확인할 것을 모두 봤어요' : `계약 전에 ${N - k}가지를 더 확인하세요`}</span>`;
  visitSide(d);
  $('ck').innerHTML = CHK.map((x, i) => `<label class="ck"><input type="checkbox" class="vk" ${a[i] ? 'checked' : ''}>${x}</label>`).join('');
  const li = i => `<label class="ck dk"><input type="checkbox" class="vd" data-i="${i}" ${p[i] ? 'checked' : ''}><span><b>${DOCS[i][0]}</b>${DOCS[i][1]}</span></label>`;
  $('cd').innerHTML = [0, 1, 2, 3].map(li).join(''); $('ce').innerHTML = [4, 5, 6, 7].map(li).join('');
  $('ctb').innerHTML = ['평일', '주말'].map((x, i) => `<tr><th>${x}</th>${[0, 1, 2].map(j => `<td><input type="number" min="0" inputmode="numeric" class="sn" data-i="${i * 3 + j}" value="${esc(s[i * 3 + j] ?? '')}" aria-label="${x} 지나간 사람"></td>`).join('')}</tr>`).join('');
  count();
}
// 3분 동안 센 사람으로 한 시간에 지나가는 사람을 추정
function count() {
  const s = seen[$('vp').value] || [], T = ['평일 낮 12시', '평일 오후 3시', '평일 저녁 6시', '주말 낮 12시', '주말 오후 3시', '주말 저녁 6시'], L = T.map((t, i) => [t, (+s[i] || 0) * 20]).filter(x => x[1]).sort((a, b) => b[1] - a[1]);
  $('cty').innerHTML = L.length ? `한 시간에 지나가는 사람은 <b>${L[0][0]}</b>에 약 <b>${f(L[0][1])}명</b>으로 가장 많아요.${L.length > 1 ? ` ${L.at(-1)[0]}에는 약 ${f(L.at(-1)[1])}명이에요.` : ''}` : '가게 앞에서 3분만 세어 적으면 한 시간에 몇 명이 지나가는지 셈해 드려요.';
}

const CATS = ['한식', '고기구이', '족발·보쌈', '횟집·해산물', '국수·냉면', '중식', '일식', '양식', '아시아 음식', '분식', '치킨', '피자', '버거·샌드위치', '빵·디저트', '카페', '주점', '기타']; // near.CATS
// 자리 이력 요약에 보이는 가게 이름: 영업 중인 곳 먼저, 그다음 최근에 문 닫은 곳
const names = (act, H) => { const n = phone() ? 3 : innerHeight < 700 ? 4 : 9, L = [...act.slice().reverse().map(x => [x[1], x[2] < 0 ? '' : CATS[x[2]], x[0] + '년부터', 1]), ...H.slice().reverse().map(x => [x[2], '', ym(x[0]) + '~' + ym(x[1]), 0])]; return L.length ? `<table class="plain num"><tbody>${L.slice(0, n).map(x => `<tr><td><b>${esc(x[0] || '이름 없음')}</b>${x[1] ? ` <small>${x[1]}</small>` : ''}</td><td>${x[2]}</td><td class="${x[3] ? 'good' : 'mute'}">${x[3] ? '영업 중' : '문 닫음'}</td></tr>`).join('')}</tbody></table>${L.length > n ? `<button class="bb" data-t="rp:1">모두 ${f(L.length)}곳 보기</button>` : ''}` : '<p class="note">이 건물에서 영업하거나 문 닫은 음식점 기록을 찾지 못했어요.</p>'; };
// 열고 닫은 기록을 두 줄로 나눠 한 쪽씩
let HS = [];
function hist() {
  const e = $('hs'); if (!e) return;
  const col = phone() ? 1 : 2, PN = innerHeight < 700 ? 6 : 8, per = PN * col, L = HS.slice().reverse(), n = Math.ceil(L.length / per), P = L.slice(st.hp * per, st.hp * per + per);
  const T = X => `<table class="plain num"><thead><tr><th>가게 이름</th><th>연 때</th><th>닫은 때</th><th>버틴 기간</th></tr></thead><tbody>${X.map(x => `<tr><td><b>${esc(x[2] || "이름 없음")}</b></td>${x[1] ? `<td>${ym(x[0])}</td><td>${ym(x[1])}</td><td>${span(months(x[0], x[1]))}</td>` : `<td>${x[0]}년</td><td class="good">영업 중</td><td>${DB.made.slice(0, 4) - x[0] || 1}년쯤</td>`}</tr>`).join('')}</tbody></table>`;
  e.innerHTML = `<div class="${P.length > PN ? 'two' : ''}">${T(P.slice(0, PN))}${P.length > PN ? T(P.slice(PN)) : ''}</div>${n > 1 ? `<div class="pgr"><button class="btn" data-hp2="-1"${st.hp ? '' : ' disabled'}>앞</button><span class="num">${st.hp + 1} / ${n}쪽</span><button class="btn" data-hp2="1"${st.hp < n - 1 ? '' : ' disabled'}>다음</button></div>` : ''}`;
  fit();
}
// ── 자료 표 ──
function sources() {
  const g = DB.gen || '', qq = DB.q || '20263', pm = '', day = s => `${s.slice(0, 4)}년 ${+s.slice(5, 7)}월 ${+s.slice(8, 10)}일`;
  const M = s => s ? `${s.slice(0, 4)}년 ${+s.slice(4, 6)}월` : '최근 것', made = day(DB.made);
  const L = [['동네 값', [
    ['s4u', '대구시 서비스인구', '대구시', '동네별 시간대, 성별과 나이대, 월별 사람 수', '2025년 1~12월', '한 해에 한 번', 'https://s4u.daegu.go.kr/user/resource/list.do'],
    ['seoul', '서울 생활인구', '서울시·KT', '동네별 시간대, 성별과 나이대, 월별 사람 수', '2025년 8월~2026년 7월', '2026년 7월로 끝났어요', 'https://data.seoul.go.kr/dataList/OA-14991/S/1/datasetView.do'],
    ['busan', '부산 생활인구', '부산시', '동네별 시간대, 성별과 나이대, 월별 사람 수', '2025년 8월~2026년 7월', '부산시가 올릴 때', 'https://data.busan.go.kr/bdip/opendata/detail.do?publicdatapk=PD_LP00003'],
    ['ssale', '서울 상권분석서비스', '서울시', '동네와 업종별 매출, 요일, 시간대, 결제 고객', '2024~2025년', '석 달마다', 'https://data.seoul.go.kr/dataList/OA-22175/S/1/datasetView.do'],
    ['owner', '대표자 변경 기록', '우리 기록', '사장이 바뀐 날짜와 수. 이름은 싣지 않아요', '2026년 12월 14일부터', '날마다', ''],
    ['closed', '음식점 허가와 폐업 기록', '식품안전나라', '열고 닫은 날짜, 석 달 폐업 비율', made, '날마다', 'https://www.foodsafetykorea.go.kr/'],
    ['sbiz', '상가정보', '소상공인365', '업종마다 가게 수와 위치', M(g), '석 달마다', 'https://www.data.go.kr/data/15012005/openapi.do'],
    ['land', '표준지 공시지가', '국토교통부', '월세 추정에 쓴 땅값', '2026년 1월', '한 해에 한 번', 'https://www.realtyprice.kr/'],
    ['neis', '학교 위치', '교육부', '초등학교, 중학교, 고등학교의 자리', '최근 것', '학기마다', 'https://www.schoolinfo.go.kr/'],
    ['jumin', '주민등록 인구', '행정안전부', '동네 주민 수', M(pm), '달마다', 'https://jumin.mois.go.kr/'],
    ['rone', '상업용부동산 임대동향조사', '부동산원', '상권별 평당 월세, 빈 상가 비율, 권리금', `${qq.slice(0, 4)}년 ${+qq.slice(4)}분기`, '석 달마다', 'https://www.reb.or.kr/r-one/'],
    ['deal', '상가 실거래가', '국토교통부', '최근 1년 상가 매매가와 다섯 해의 층별 값', made, '날마다', 'https://rt.molit.go.kr/']]],
  ['전국 값', [
    ['sgis', '지도 경계', '통계청', '시·도와 구·군, 동의 모양', '2026년 10월', '행정구역이 바뀔 때', 'https://sgis.kostat.go.kr/'],
    ['ftc', '가맹 정보공개서', '공정위', '업종별 창업비', '2025년', '한 해에 한 번', 'https://franchise.ftc.go.kr/'],
    ['ftcb', '브랜드별 가맹점과 창업 금액', '공정위', '브랜드별 가맹점 수, 폐점률, 평균 매출, 창업비', BR.yr + '년', '한 해에 한 번', 'https://www.data.go.kr/data/15110241/openapi.do'],
    ['mafra', '외식업체 경영실태 조사', '농식품부', '업종별 평균 매출, 재료비 비율', '2024년', '한 해에 한 번', 'https://www.mafra.go.kr/bbs/home/792/577439/artclView.do', '농식품부 발표 자료'],
    ['nts', '생활업종 생존율', '국세청', '업종별 3년 생존율', '2023년', '한 해에 한 번', 'http://joseplus.com/news/newsview.php?ncode=1065602898102777', '발표 내용을 옮긴 기사(조세플러스)']]],
  ['직접 넣는 값', [['visit', '현장 점수', '직접 확인', '직접 가서 체크한 것', '', '', '']]]];
  const T = {
    s4u: ["SK텔레콤 가입자 위치로 대구시가 추정한 숫자예요.", "길을 지나간 사람 수가 아니라 그 시간에 그 동네에 있던 사람 수예요. 집에 있는 주민도 들어 있어요."],
    seoul: ["서울시와 KT가 휴대폰 신호로 추정한, 그 시간에 그 동네에 있던 사람 수예요.", "집에 있는 주민도 들어 있어요. 서울시가 2026년 7월까지만 만들어서 그 뒤 자료는 없어요.", "출처: 서울특별시·KT, 서울시 통신데이터"],
    busan: ["부산시가 통신사 자료로 추정한 사람 수예요. 사는 사람, 일하는 사람, 찾아온 사람을 더했어요.", "성별과 나이대를 따로 공개해서 둘을 나눠 보여 드려요."],
    ssale: ["서울신용보증재단이 카드 매출로 추정한 동네 전체 매출을 가게 수로 나눈 값이에요.", "가게 한 곳이 실제로 번 돈이 아니라 그 동네 같은 업종의 평균이에요. 큰 가게가 많으면 높게 나와요."],
    sgis: ["통계청 통계지리정보서비스(SGIS)가 공공누리 제1유형으로 공개한 경계예요.", "vuski/admdongkor가 가공한 자료(CC BY 4.0)를 다시 단순하게 다듬어서, 땅 넓이나 경계를 재는 데에는 쓸 수 없어요."],
    owner: ["구청에 사장이 바뀌었다고 신고한 날짜와 수예요. 이름은 싣지 않아요.", "2026-12-14부터 모아서 그 전에 바뀐 적이 있는지는 알 수 없어요."],
    closed: ["음식점이 구청에서 허가받은 날과 폐업한 날이에요.", "동을 알 수 없는 폐업 기록은 뺐어요."],
    sbiz: ["소상공인시장진흥공단 상가정보(석 달마다)예요. 그 뒤 문 닫은 가게는 빼고 세요.", "최근에 문을 연 가게는 아직 없을 수 있어요."],
    jumin: ["행정안전부 주민등록으로 센, 그 동네에 사는 사람 수예요.", "지나다니는 사람(유동인구)이 아니에요."],
    rone: ["한국부동산원이 작은 상가의 1층을 조사한 값이에요. 보증금을 월세로 바꿔 더하고, 관리비는 뺀 값이에요.", "그 상권의 평균이라 이 건물의 월세와는 달라요. 상권 조사가 없는 동네는 둘레 땅값으로 추정하고, 그것도 안 되면 시·도 평균을 써요."],
    land: ["국토교통부가 해마다 1월 1일 기준으로 매긴 땅값이에요. 동네마다 대표로 뽑은 땅만 값이 있어요.", "월세를 조사하지 않은 동네의 월세를 추정할 때만 써요."],
    deal: ["국토교통부 실거래가(상가와 상가건물)의 가운데 값이에요.", "그 동네에 1년 동안 거래가 적으면 구 전체 값을 써요.", "층별 값은 최근 다섯 해의 신고로 냈어요. 지역 차례대로 며칠에 걸쳐 채우고 있어요."],
    neis: ["학교 주소를 지도 자리로 바꾼 값이에요. 분교나 새로 생긴 학교는 빠져 있을 수 있어요."],
    ftc: ["프랜차이즈 본사가 공정거래위원회에 등록한 창업비의 업종 평균이에요.", "가맹비, 교육비, 시설비가 들어 있고 점포를 얻는 돈은 빠져 있어요."],
    ftcb: ["프랜차이즈 본사가 공정거래위원회에 등록한 정보공개서의 숫자예요.", "매출은 가맹점 평균이라 내 가게의 매출과 다를 수 있어요. 적어 내지 않은 브랜드는 없음으로 보여요."],
    mafra: ["2024년 매출이 지금 나온 가장 최근 값이에요. 2025년 가을에 2024년 한 해 매출을 물어 2026년 3월 29일에 발표했어요.", "해마다 한 번 나와서 2025년 매출은 아직 발표되지 않았어요. 새로 나오면 바꿔 넣을게요.", "농림축산식품부가 해마다 외식업체를 찾아가 조사한 전국 평균이에요.", "큰 가게도 들어 있어서 작은 가게는 이보다 적게 팔 수 있어요."],
    nts: ["국세청이 낸 업종별 전국 값이에요. 가게를 연 뒤 3년이 지나도 영업하는 비율이에요.", "이 자리나 이 동네의 생존율이 아니에요."],
    visit: ['내가 "계약 전 확인"에서 체크한 것이에요. 하나에 2점이고, 가 보기 전에는 5점으로 둬요.', "이 기기에만 남아요."],
  };
  SRC = Object.fromEntries(L.flatMap(x => x[1]).map(x => [x[0], [x[1], x[2], T[x[0]], x[4], x[5], x[6], x[7]]]));
  $('dn').textContent = `${made}에 모은 자료예요. 자료 이름을 누르면 설명이 나와요.`;
  L.forEach(([, R], n) => { const x = n ? 1 : 0, h = `<table class="plain srcT"><thead><tr><th>자료</th><th>보여 주는 것</th><th>기준</th><th>바뀌는 때</th></tr></thead><tbody>${R.map(r => `<tr id="src-${r[0]}"><td><button class="sb" data-h="${r[0]}" aria-haspopup="dialog">${r[1]}<i aria-hidden="true">?</i></button><span class="sub2">${r[2]}</span></td><td>${r[3]}</td><td>${r[4]}</td><td>${r[5]}</td></tr>`).join('')}</tbody></table>`; $('srcs' + x).innerHTML = n < 2 ? h : $('srcs' + x).innerHTML.replace('</tbody></table>', '') + h.slice(h.indexOf('<tbody>') + 7); });
  $('srcs0').innerHTML += `<p class="note">유동인구는 대구, 서울, 부산 ${f(D.filter(d => PP[d[0]]).length)}개 동만 나와요. 매출 추이, 요일, 시간대, 결제 고객은 서울만 나와요.</p>`;
}

// ── 화면 옮기기: 주소 뒤 #으로 기억해 뒤로 가기가 됨 ──
const STEP = ['home', 'dong', 'list', 'compare', 'sim', 'visit', 'paper'], VIEWS = [...STEP, 'detail', 'brand', 'report', 'talk', 'data'], SNAME = { talk: '의견 게시판', data: '자료와 기준', home: '조건 정하기', dong: '동네 알아보기', list: '추천 가게', detail: '자세히 보기', brand: '프랜차이즈', compare: '후보 비교', report: '자리 이력', sim: '손익 계산', visit: '계약 전 확인', paper: '보고서 출력' };
const phone = () => innerWidth < 900;
const tabs = (n, L) => `<div class="tabs" role="tablist" data-tb="${n}">${L.map((x, i) => `<button role="tab" data-t="${n}:${i}" class="${i == (st.tab[n] || 0) ? 'on' : ''}" aria-selected="${i == (st.tab[n] || 0)}">${x}</button>`).join('')}</div>`;
const tp = (n, i, h) => `<div class="tp" data-tp="${n}:${i}"${i == (st.tab[n] || 0) ? '' : ' hidden'}>${h}</div>`;
function tab(n, i) {
  const s = i; // 휴대폰의 '의견' 탭은 요약 칸의 오른쪽 부분을 보여 줌
  if (n == 'dt') { $('dt').classList.toggle('op', i == 7); if (i == 7) i = 0; }
  st.tab[n] = i;
  q(`[data-t^="${n}:"]`).forEach(b => { const on = b.dataset.t == n + ':' + s; b.classList.toggle('on', on); b.setAttribute('aria-selected', on); if (on) b.parentNode.scrollLeft = b.offsetLeft - 40; });
  q(`[data-tp^="${n}:"]`).forEach(e => e.hidden = e.dataset.tp != n + ':' + i);
  if (n == 'br') return brands(); if (n == 'dv') { dvDraw(); return fit(); } if (n == 'bd' && i == 3) near3(BR.rows[st.bd]);
  fit();
}
// 한 화면에 다 들어오게 내용 크기를 맞춤. 휴대폰에서 그래도 넘치면 내용 칸만 밀어서 봄
function fit() {
  const e = document.querySelector('.view:not([hidden]) .vb'); if (!e) return;
  const box = e.parentNode.closest('#dt') || e.parentNode, room = () => box.getBoundingClientRect().bottom - e.getBoundingClientRect().top;
  e.style.zoom = 1; if (cur == 'paper') return paperFit(); explain();
  let z = phone() ? 1 : Math.min(1.5, Math.max(1, innerHeight / 700));
  const ok = x => { e.style.zoom = x; return e.scrollHeight * (e.currentCSSZoom ? x : 1) <= room() + 1 && e.scrollWidth <= e.clientWidth + 1; };
  const lo = phone() ? .84 : .72; while (!ok(z) && z > lo) z = Math.max(lo, z - .04);
}
addEventListener('resize', () => { if (DB && !$('app').hidden) { fit(); } });
// 글꼴은 쓰인 글자만큼 나눠서 늦게 오므로, 다 오면 줄이 바뀐 만큼 다시 맞춤
document.fonts?.addEventListener('loadingdone', () => { if (DB && !$('app').hidden) fit(); });
let cur = 'home';
function side() {
  const c = find(st.cur), sd = $('sido').value, rg = $('region').value, kd = st.kind == 'all' ? '모든 업종' : st.kind, V = { home: `${w(v('budget'))}, ${rg == 'all' ? (sd == 'all' ? '전국' : sd) : rg.split(' ').slice(1).join(' ')}, ${kd}`, dong: (st.dv || '').split(' ').slice(-2).join(' ') || '동네를 골라요', list: f(st.cnt || 0) + '곳', detail: c ? `${c.k}, ${c.d[0].split(' ').slice(-2).join(' ')}` : '', brand: st.br ? st.br.nm : st.how == 'fr' ? '브랜드를 골라요' : BR.rows.length + '개 브랜드', compare: cmp.length + '곳', report: st.at ? st.at.split(' ').slice(-2).join(' ') : '주소를 넣어요', sim: st.net == null ? '' : st.net < 0 ? f(-st.net) + '만원 모자라요' : '한 달 ' + f(st.net) + '만원', paper: st.ppn ? `A4 ${st.ppn}장` : '인쇄와 PDF', visit: `확인 ${ready($('vp').value)} / 13` };
  for (const k in V) if ($('ss-' + k)) $('ss-' + k).textContent = V[k];
  const now = cur == 'detail' ? 'list' : cur; // 자세히 보기는 추천 가게 안에서 여는 화면
  if (STEP.includes(now)) st.ls = now;
  const i = STEP.indexOf(now), at = STEP.indexOf(st.ls || 'home');
  $('cond').innerHTML = `<span>내 조건</span><b>${esc(V.home)}</b>`;
  q('#top [data-m]').forEach(b => { const on = b.dataset.m == (i < 0 ? cur : 'home'); b.classList.toggle('on', on); b.toggleAttribute('aria-current', on); });
  q('#steps button').forEach((b, n) => { b.classList.toggle('on', n == i); b.classList.toggle('done', at > n || (i < 0 && at == n)); b.toggleAttribute('aria-current', n == i); });
  $('prev').hidden = i == 0; $('prev').textContent = i < 0 ? '돌아가기: ' + SNAME[STEP[at]] : phone() ? '이전' : '이전: ' + SNAME[STEP[i - 1]];
  if (cur == 'detail' && !phone()) $('prev').textContent = '이전: 추천 가게';
  $('next').hidden = i < 0 || i == STEP.length - 1; $('next').textContent = '다음: ' + SNAME[STEP[i + 1]];
  $('fact').innerHTML = cur == 'detail' && c ? `<button class="btn" data-cmp="${c.id}">비교에 넣기</button>` : '';
}
function step(n) { if (cur == 'detail') return go(n > 0 ? 'compare' : 'list'); if (!STEP.includes(cur)) return go(n > 0 ? 'list' : st.ls || 'home'); go(STEP[STEP.indexOf(cur) + n]); }
function go(x, id) { if (x == 'detail' && !id) id = find(st.cur) ? st.cur : st.top; const h = '#' + (id ? 'detail/' + encodeURIComponent(id) : x); if (location.hash == h || (x == 'home' && !location.hash)) route(); else location.hash = h; }
function route() {
  if (!DB) return;
  if ($('hp').open) $('hp').close();
  let h; try { h = decodeURIComponent(location.hash.slice(1)); } catch { h = ''; }
  if (h.startsWith('dong/')) { st.dv = h.slice(5); h = 'dong'; }
  const d = h.startsWith('detail/') && find(h.slice(7)), x = d ? 'detail' : VIEWS.includes(h) && h != 'detail' ? h : 'home';
  q('.view').forEach(e => e.hidden = e.id != 'v-' + x);
  cur = x;
  if (d) { if (st.cur != d.id) st.tab.dt = 0; st.cur = d.id; detail(); } else if (x == 'visit') { const c = find(st.cur) || st.best; if (c && st.vd != c.d[0]) { st.vd = c.d[0]; $('vr').value = regOf(st.vd); dongs('vp', regOf(st.vd)); $('vp').value = st.vd; } field(); } else if (x == 'report' && !$('v-report').classList.contains('q')) land(); else if (x == 'list') draw(); else if (x == 'dong') dong(); else if (x == 'brand') brands(); else if (x == 'talk') talk(); else if (x == 'paper') { const c = find(st.cur); if (c && st.ppc != c.id) { st.ppc = c.id; st.pp = c.id; } paper(); }
  side(); fit();
}
addEventListener('hashchange', route);
document.addEventListener('submit', e => { if (e.target.classList.contains('tf')) tsend(e); });

document.addEventListener('click', e => {
  const b = e.target.closest('button'); if (!b || !DB) return;
  const d = b.dataset, tx = b.textContent.trim().replace(/\s+/g, ' ').slice(0, 60), cur = find(st.cur);
  LOG('click', d.open ? '추천 카드: ' + d.open.replace('|', ', ') : d.h ? '설명 보기: ' + (SRC[d.h] || HELP[d.h] || [tx])[0] : d.go ? '메뉴: ' + (SNAME[d.go] || tx) : d.r || d.np ? '근처 가게: ' + tx : tx && tx != '조회' ? '버튼: ' + tx + (d.sim || d.cmp || d.vis ? ` (${cur ? cur.k + ', ' + cur.d[0] : ''})` : '') : b.id == 'hpX' ? '설명 닫기' : '버튼: ' + tx);
  if (d.go) { if ($('hp').open) { hpB = null; $('hp').close(); } return go(d.go); }
  if (d.r) { NR.R = +d.r; NR.p = 0; return rdraw(); }
  if (d.ex) { st.ex = st.ex == d.ex ? '' : d.ex; return draw(); }
  if (d.open) return go('', d.open);
  if (d.h) return help(d.h, b);
  if ('g' in d) { st.g = d.g === '' ? '' : +d.g; st.pg = 0; return draw(); }
  if (d.cmp) { if (!cmpU.includes(d.cmp)) cmpU = [d.cmp, ...cmpU].slice(0, 3); cmp = [...cmpU]; draw(); return go('compare'); }
  if (d.sim) { load(find(d.sim)); return go('sim'); }
  if (d.vis) { $('vr').value = regOf(d.vis); dongs('vp', regOf(d.vis)); $('vp').value = d.vis; return go('visit'); }
  if (d.budget) { $('budget').value = $('budgetNum').value = d.budget; draw(); return sim(); }
  if (d.v) { st[b.parentNode.id] = d.v; st.pg = 0; [...b.parentNode.children].forEach(x => x.classList.toggle('on', x == b)); return draw(); }
  if (d.t) { const [n, i] = d.t.split(':'); return tab(n, +i); }
  if (brandClick(d) || paperClick(b) || dongClick(d, b)) return;
  if (d.kk) { st.kind = st.kind == d.kk ? 'all' : d.kk; [...$('kind').children].forEach(x => x.classList.toggle('on', x.dataset.v == st.kind)); st.pg = 0; return draw(); }
  if (d.ta) { const a = $('tw0').querySelector('textarea'); a.value = d.ta; return a.focus(); }
  if (d.to) return topen(+d.to);
  if (d.tp2) { st.tp = (st.tp || 0) + +d.tp2; return talk(); }
  if (d.tg) { bd('/good', { id: +d.tg }).then(r => b.querySelector('b').textContent = r.good).catch(() => {}); return; }
  if (d.td) return tdel(+d.td, b);
  if (d.tw2) { const dg = d.tw2, no = b.textContent.startsWith('다른'); go('talk'); setTimeout(async () => { await talk(); $('tr').value = no ? '' : regOf(dg); tdong(no ? '' : dg); st.tp = 0; talk(); }); return; }
  if (d.ad) { $('addr').value = d.ad; return report(); }
  if (d.rb) { $('v-report').classList.remove('has', 'q'); $('rp').innerHTML = ''; $('addr').value = ''; st.at = ''; side(); return land(); }
  if (d.og) { b.parentNode.nextElementSibling.dataset.i = d.og; [...b.parentNode.children].forEach(x => x.classList.toggle('on', x == b)); return fit(); }
  if (d.np) { NR.p += +d.np; return rdraw(); }
  if (d.hp2) { st.hp += +d.hp2; return hist(); }
  if (d.s) { st.sort = d.s; st.pg = 0; st.ex = ''; q('[data-s]').forEach(x => x.classList.toggle('on', x == b)); return draw(); }
  if (d.k) { st.k = +d.k; q('[data-k]').forEach(x => x.classList.toggle('on', x == b)); return sim(); }
  if (d.pg) { st.pg += +d.pg; return draw(); }
  if (b.id == 'next' || b.id == 'prev') return step(b.id == 'next' ? 1 : -1);
});
document.addEventListener('input', e => {
  const t = e.target; if (!DB) return;
  if (t.id == 'budget') $('budgetNum').value = t.value;
  if (t.id == 'budgetNum') { if (+t.value < 3000 || +t.value > 100000) return; $('budget').value = t.value; }
  if (t.dataset.c) { cmp[+t.dataset.c] = t.value; cmpU = [...cmp]; return draw(); }
  if (t.id == 'vr') { dongs('vp', t.value); return field(); }
  if (t.id == 'vp') return field();
  if (t.id == 'sido') { areas(t.value); st.pg = 0; return draw(); }
  if (t.classList.contains('vk')) { vis[$('vp').value] = q('.vk').map(x => +x.checked); store.set('vis', vis); field(); return draw(); }
  if (t.classList.contains('vd')) { const k = $('vp').value, a = pap[k] ||= DOCS.map(() => 0); a[+t.dataset.i] = +t.checked; store.set('pap', pap); field(); return side(); }
  if (t.classList.contains('sn')) { (seen[$('vp').value] ||= [])[+t.dataset.i] = t.value; store.set('seen', seen); return count(); }
  if (t.id == 'ask' || t.id == 'askp') return ask();
  if (['tr', 'td', 'tk', 'tw'].includes(t.id)) { if (t.id == 'tr') tdong(); st.tp = 0; return talk(); }
  if (t.id == 'rs') { $('v-report').classList.remove('has', 'q'); $('rp').innerHTML = ''; return land(); }
  if (t.id == 'ld') { st.ld = t.value; return land(); }
  if (brandInput(t) || paperInput(t) || dongInput(t)) return;
  if (/^p[RMFW]$/.test(t.id)) return pen();
  if (/^s[A-Z]$/.test(t.id)) return sim();
  if (t.closest('.finder')) { if (t.id == 'region' && D.some(d => d[0] == t.value)) st.dv = t.value; st.pg = 0; draw(); sim(); }
});

const regOf = k => k.split(' ')[0];
// 지역 하나의 시·군·구와 동네 고르기 칸
function group(x, a) {
  const L = D.filter(d => regOf(d[0]) == x).map(d => d[0]), gu = k => k.split(' ').slice(1, -1).join(' '), opt = k => `<option value="${k}">${k.split(' ').slice(1).join(' ')}</option>`, G = [...new Set(L.map(gu))].sort();
  return G.map(g => g ? `<optgroup label="${g}">${a ? `<option value="${x} ${g}">${g} 전체</option>` : ''}${L.filter(k => gu(k) == g).map(opt).join('')}</optgroup>` : L.map(opt).join('')).join('');
}
function areas(x) { const e = $('region'); e.disabled = x == 'all'; e.innerHTML = `<option value="all">${x == 'all' ? '시·도를 먼저 고르세요' : SIDO[x] + ' 전체'}</option>` + (x == 'all' ? '' : group(x, 1)); }
function dongs(id, x) { $(id).innerHTML = group(x); }

function init() {
  Object.assign(HELP, DVH); st.dv = store.get('dv') || '';
  D = DB.rows; AV = DB.nat;
  for (const r of new Set(D.map(d => regOf(d[0])))) { const L = D.filter(d => regOf(d[0]) == r); MR[r] = sum(L, d => d[4]) / (sum(L, d => d[3] + d[4]) || 1) || .001; } crowd();
  const so = DB.regs.filter(r => r[1]).map(r => `<option value="${r[0]}">${SIDO[r[0]] || r[0]}</option>`).join('');
  $('sido').innerHTML = '<option value="all">전국</option>' + so; $('rs').innerHTML = $('vr').innerHTML = so;
  for (const k in vis) if (!D.some(d => d[0] == k) && D.some(d => d[0] == '대구 ' + k)) { vis['대구 ' + k] = vis[k]; delete vis[k]; } // 대구만 있던 때 적은 것
  for (const k in seen) if (D.some(d => d[0] == '대구 ' + k)) { seen['대구 ' + k] = seen[k]; delete seen[k]; }
  $('kind').innerHTML = ['all', ...KS].map(k => `<button data-v="${k}">${k == 'all' ? '전체' : k}</button>`).join('');
  $('ak').innerHTML = KS.map(k => `<option>${k}</option>`).join('');
  $('ctl').innerHTML = CTL.map(c => `<div class="ctl"><div class="ctl-label"><span>${c[1]}</span><output id="${c[0]}O"></output></div><input type="range" id="${c[0]}" min="${c[2]}" max="${c[3]}" step="${c[4]}" value="${c[5]}" aria-label="${c[1]}">${c[6] ? `<p class="note">${c[6]}</p>` : ''}</div>`).join('');
  const s = store.get('set') || {};
  FIELDS.forEach(i => { if (s[i] != null && s[i] !== '') $(i).value = s[i]; });
  $('budgetNum').value = $('budget').value;
  if (s.sido) $('sido').value = s.sido; if (!$('sido').value) $('sido').value = 'all';
  areas($('sido').value); if (s.region) $('region').value = s.region; if (!$('region').value) $('region').value = 'all';
  const r0 = $('sido').value == 'all' ? '대구' : $('sido').value; $('rs').value = $('vr').value = r0; dongs('vp', r0);
  if (KS.includes(s.kind)) st.kind = s.kind;
  if (s.how == 'fr') st.how = 'fr';
  if (Array.isArray(s.cmpU)) cmpU = s.cmpU.slice(0, 3);
  for (const i of ['kind', 'how']) [...$(i).children].forEach(b => b.classList.toggle('on', b.dataset.v == st[i]));
  $('stat').innerHTML = `<b>모은 자료</b> ${qm('stat')}<p><span>음식 가게</span><i>${f(sum(D, d => d[1]))}곳</i></p><p><span>살펴본 동네</span><i>${f(D.length)}곳</i></p><p><span>프랜차이즈</span><i>${f(BR.all || BR.rows.length)}개</i></p><small>${+DB.made.slice(5, 7)}월 ${+DB.made.slice(8, 10)}일에 새로 고쳤어요</small>`;
  sources(); draw(); load(find(cmp[0]));
  $('af').addEventListener('submit', report);
  $('dvf').addEventListener('submit', e => { e.preventDefault(); dvFind($('dvq').value); });
  $('ak').addEventListener('change', () => { if ($('rp').innerHTML) report(); });
}
if (store.get('k')) enter(store.get('k')).then(() => LOG('auto_login', '기억된 비밀번호로 자동 들어가기')).catch(e => { if (e.code) { if (e.code == 401) store.set('k', null); else $('ge').textContent = why(e); } else { console.error(e); $('ge').textContent = why(e); } });
