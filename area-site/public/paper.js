// 7단계 보고서 출력: 고른 가게 한 곳을 표지부터 부록까지 A4 보고서로 엮어 인쇄하거나 PDF로 저장.
// 모두의 점빵의 상권분석보고서와 같은 모양. app.js보다 먼저 읽히므로 app.js의 이름은 함수 안에서만 씀
const PCH = ['분석 개요', '업종과 경쟁 분석', '손님 분석', '임대와 매매 분석', '돈과 손익 분석', '프랜차이즈와 후보 비교', '종합 진단과 할 일', '맺음말', '부록'], PTB = ['개요', '업종·경쟁', '손님', '임대·매매', '돈·손익', '비교', '할 일', '맺음말'];
const paperOn = () => { const a = store.get('pps2'); return Array.isArray(a) && a.length == 9 ? a : Array(9).fill(1); };
const PNOW = () => { const d = new Date(); return `${d.getFullYear()}년 ${d.getMonth() + 1}월 ${d.getDate()}일`; };
const KG = k => k == '카페' ? k : k + ' 가게';
const KN = ['한식', '고기구이', '족발·보쌈', '횟집·해산물', '국수·냉면', '중식', '일식', '양식', '아시아 음식', '분식', '치킨', '피자', '버거·샌드위치', '빵·디저트', '카페', '주점', '기타'];
const xB = '#1560bd', xN = '#0d3b7a', xP = '#d6246e', xG = '#b9c4d3';

// ── 글 도구 ──
const fn = n => n == '*' ? '<sup class="xf xa">*</sup>' : `<sup class="xf">${n})</sup>`;
// 받침에 맞는 조사. J('카페', '은는')
const J = (s, j) => { s = String(s); const ch = s.replace(/[^가-힣0-9]+$/, '').slice(-1), k = /\d/.test(ch) ? '136780'.includes(ch) : (ch.charCodeAt(0) - 0xAC00) % 28 > 0; return s + (k ? j[0] : j[1]); };
const xh = (t, s = '') => `<h2 class="xh"><i>§</i>${t}<small>${s}</small></h2>`;
const xs = (n, t, s = '') => `<h3 class="xs"><b>§.${n}</b>${t}<small>${s}</small></h3>`;
const ct = (t, s = '') => `<b class="xc">${t}${s ? `<small>${s}</small>` : ''}</b>`;
const res = (...L) => `<div class="xr"><b>분석 결과${fn('*')}</b><ul>${L.filter(Boolean).map(x => `<li>${x}</li>`).join('')}</ul></div>`;
const xt = (H, R, W, A = '') => `<table class="xt num"><colgroup>${W.map(x => `<col style="width:${x}%">`).join('')}</colgroup>${H ? `<thead><tr>${H.map((x, i) => `<th class="${A[i] || 'l'}">${x}</th>`).join('')}</tr></thead>` : ''}<tbody>${R.map(r => `<tr${r.hi ? ' class="hi"' : ''}>${(r.c || r).map((x, i) => `<td class="${A[i] || 'l'}">${x}</td>`).join('')}</tr>`).join('')}</tbody></table>`;
const two = (a, b, g = '1fr 1fr') => `<div class="x2" style="grid-template-columns:${g}"><div>${a}</div><div>${b}</div></div>`;
const xnote = (L, a) => `<div class="xn">${L.length ? `<p><b>공식자료 활용</b><span>${L.map((x, i) => `<em>${i + 1})</em> ${x}`).join(' ')}</span></p>` : ''}${a ? `<p class="a"><b>분석</b><span><em>*</em> ${a}</span></p>` : ''}</div>`;
const pc = (a, b, n = 1) => b ? (a / b * 100).toFixed(n) + '%' : '0%';
const won = n => w(Math.round(n)), net = n => n < 0 ? `<span class="wn">-${won(-n)}</span>` : won(n);
const yr = m => m < 12 ? m + '개월' : Math.floor(m / 12) + '년' + (m % 12 ? ' ' + m % 12 + '개월' : '');
const bk = n => n > 999 ? '되찾기 어려움' : yr(n);
const ymd = s => `${s.slice(0, 4)}년 ${+s.slice(4, 6)}월 ${+s.slice(6, 8)}일`;

// ── 그림 도구(모두 SVG) ──
const svg = (W, H, s, l = '') => `<svg viewBox="0 0 ${W} ${H}" width="100%" role="img" aria-label="${esc(l)}" style="display:block">${s}</svg>`;
const T = (x, y, s, z = 13, c = '#1f2937', b = 400, a = 'start') => `<text x="${(+x).toFixed(1)}" y="${(+y).toFixed(1)}" font-size="${z}" fill="${c}" font-weight="${b}" text-anchor="${a}">${s}</text>`;
function hbar(L, W, lab, o = {}) {
  const mx = o.mx || Math.max(...L.map(x => x[1]), .001), rh = o.rh || 25, bh = o.bh || 15, F = o.f || f, u = o.u ?? '곳';
  return svg(W, L.length * rh + 2, L.map(([n, v0], i) => { const h = o.hi?.(n, i), bw = Math.max(v0 / mx * (W - lab - (o.r || 64)), 2); return T(0, i * rh + 17, esc(n), 13, '#1f2937', h ? 700 : 400) + `<rect x="${lab}" y="${i * rh + 5}" width="${bw.toFixed(0)}" height="${bh}" rx="2" fill="${h ? xP : xB}"/>` + T(lab + bw + 6, i * rh + 17, F(v0) + u, 13, '#1f2937', 700); }).join(''), L.map(x => x[0] + ' ' + F(x[1]) + u).join(', '));
}
function vbar(L, W, H, o = {}) {
  const mx = o.mx || Math.max(...L.map(x => x[1]), .001), s = W / L.length, bw = Math.min(s * (o.g || .56), 54), F = o.f || f, u = o.u ?? '곳';
  return svg(W, H, `<line x1="0" x2="${W}" y1="${H - 24}" y2="${H - 24}" stroke="#94a3b8"/>` + L.map(([n, v0], i) => { const x = s * (i + .5), h = Math.max(1, v0 / mx * (H - 52)), hi = o.hi?.(i); return `<rect x="${(x - bw / 2).toFixed(1)}" y="${(H - 24 - h).toFixed(1)}" width="${bw.toFixed(1)}" height="${h.toFixed(1)}" rx="2" fill="${hi ? xP : xB}"/>` + (!o.lab || o.lab(i) ? T(x, H - 30 - h, F(v0) + u, o.z || 12.5, '#1f2937', 700, 'middle') : '') + (!o.tick || o.tick(i) ? T(x, H - 7, n, 12, '#475569', 400, 'middle') : ''); }).join(''), L.map(x => x[0] + ' ' + F(x[1]) + u).join(', '));
}
// 둘레 500m의 음식 가게 점 그림. 분홍이 같은 업종
function ring(x) {
  const R = 500, z = x.n500.length > 500 ? 1.9 : 2.7, me = K[x.c.k][3], co = k => k == me ? xP : k == 14 || k == 13 ? '#d8a95a' : k > 14 ? '#a9b4c3' : xB;
  const D0 = [...x.n500].sort((a, b) => (a[0] == me) - (b[0] == me)).map(s => { const dx = (s[2] - x.lo) * 111320 * Math.cos(x.la * Math.PI / 180), dy = (s[1] - x.la) * 110950; return `<circle cx="${(160 + dx / R * 150).toFixed(1)}" cy="${(160 - dy / R * 150).toFixed(1)}" r="${s[0] == me ? z + 1.5 : z}" fill="${co(s[0])}"${s[0] == me ? ' stroke="#fff" stroke-width=".8"' : ' fill-opacity=".75"'}/>`; }).join('');
  return svg(320, 320, `<circle cx="160" cy="160" r="154" fill="#f5f8fd" stroke="#cbd5e1"/><circle cx="160" cy="160" r="75" fill="none" stroke="#94a3b8" stroke-dasharray="4 4"/>${D0}<circle cx="160" cy="160" r="7" fill="#111827" stroke="#fff" stroke-width="2"/><g stroke="#f5f8fd" stroke-width="4" paint-order="stroke">${T(160, 89, '250m', 11, '#334155', 700, 'middle')}${T(160, 22, '북', 12, '#334155', 700, 'middle')}</g>`, `가운데에서 500m 안 음식 가게 ${x.n500.length}곳`);
}
// 시간에 따른 선 여러 개. L = [[이름, [[x글자, 값]...], 색]]
function lines2(L, W, H, lab) {
  const X = [...new Set(L.flatMap(l => l[1].map(p => p[0])))].sort(), V = L.flatMap(l => l[1].map(p => p[1])), a = Math.min(...V), b = Math.max(...V), pad = Math.max((b - a) * .15, .3), lo = a - pad, hi = b + pad, qn = t => +t.slice(0, 4) * 4 + +t.slice(4), px = t => 34 + (qn(t) - qn(X[0])) / Math.max(1, qn(X.at(-1)) - qn(X[0])) * (W - 150), py = n => 10 + (hi - n) / (hi - lo) * (H - 38);
  const st0 = (hi - lo) / 3; let g = ''; for (let i = 0; i < 4; i++) { const n = lo + st0 * i; g += `<line x1="34" x2="${W - 116}" y1="${py(n).toFixed(1)}" y2="${py(n).toFixed(1)}" stroke="#e2e8f0"/>` + T(28, py(n) + 4, n.toFixed(1), 11, '#64748b', 400, 'end'); }
  X.forEach((t, i) => { if (lab(t, i, X)) g += T(px(t), H - 6, lab(t, i, X), 11.5, '#475569', 400, 'middle'); });
  let last = -99; const E = L.map(l => [l, py(l[1].at(-1)[1])]).sort((p, q) => p[1] - q[1]); for (const e of E) { e[1] = last = Math.max(e[1], last + 15); }
  return svg(W, H, g + E.map(([l, y]) => `<polyline points="${l[1].map(p => px(p[0]).toFixed(1) + ',' + py(p[1]).toFixed(1)).join(' ')}" fill="none" stroke="${l[2]}" stroke-width="2.6" stroke-linejoin="round"/>` + T(W - 110, y + 4, `${esc(l[0])} ${l[1].at(-1)[1].toFixed(1)}`, 12, l[2], 700)).join(''), L.map(l => l[0]).join(', '));
}
const PX = ['손님', '경쟁', '월세', '창업비', '생존', '현장'], PM = [25, 15, 20, 15, 15, 10], XC = [xB, xP, '#2b8a3e'];
function radar(L, W = 250) {
  const pt = (i, r) => { const a = (i * 60 - 90) * Math.PI / 180; return [125 + Math.cos(a) * r, 108 + Math.sin(a) * r].map(n => n.toFixed(1)); }, hx = r => [0, 1, 2, 3, 4, 5].map(i => pt(i, r).join(',')).join(' ');
  return `<div style="max-width:${W}px;margin:0 auto">${svg(250, 216, [20, 40, 60, 80].map(r => `<polygon points="${hx(r)}" fill="none" stroke="#dbe3ee"/>`).join('') + L.map((c, n) => `<polygon points="${c.pt.map((p, i) => pt(i, 6 + p / PM[i] * 74).join(',')).join(' ')}" fill="${XC[n]}" fill-opacity=".12" stroke="${XC[n]}" stroke-width="2.2"/>`).join('') + PX.map((l, i) => { const [a, b] = pt(i, 95); return T(a, +b + 4, l, 12.5, '#334155', 600, 'middle'); }).join(''), '항목별 점수')}</div>`;
}
const EMB = (z, a, b) => `<svg width="${z}" height="${z}" viewBox="0 0 120 120"><path d="M24 54h72v44H24z" fill="${a == '#fff' ? 'none' : '#fff'}" stroke="${a}" stroke-width="3"/><rect x="33" y="66" width="24" height="32" fill="${a}"/><rect x="65" y="66" width="23" height="18" fill="${a == '#fff' ? 'none' : '#e3eefc'}" stroke="${a}" stroke-width="2.4"/><path d="M22 22h76l6 12H16z" fill="${a}"/>${[0, 1, 2, 3, 4, 5].map(i => `<path d="M${18 + i * 14} 34h14v16a7 7 0 0 1-14 0z" fill="${i % 2 ? '#fff' : b}" stroke="${a}" stroke-width="2.4"/>`).join('')}<path d="M16 98h88" stroke="${a}" stroke-width="3.5" stroke-linecap="round"/></svg>`;
const PIC = [['상권', '<circle cx="16" cy="13" r="4"/><path d="M16 29s-10-9.5-10-16a10 10 0 0 1 20 0c0 6.5-10 16-10 16z"/>'], ['경쟁', '<path d="M5 27h22M8 27V17h4v10M14 27V11h4v16M20 27V5h4v22"/>'], ['손님', '<circle cx="12" cy="11" r="4"/><path d="M4 26c0-5 4-8 8-8s8 3 8 8M21 8a3.5 3.5 0 0 1 0 7M23 18c3 1 5 4 5 8"/>'], ['임대료', '<rect x="4" y="8" width="24" height="16" rx="2"/><circle cx="16" cy="16" r="4"/><path d="M8 12v.1M24 20v.1"/>'], ['할 일', '<rect x="6" y="6" width="20" height="22" rx="2"/><path d="M11 4v5M21 4v5M6 13h20M12 20l3 3 6-6"/>']];

// 업종마다 다른 말: [대표 메뉴를 정하는 법, 손님 한 명이 쓰는 돈 네 가지(가정), 배달에서 볼 것, 바쁜 때, 꼭 볼 시설]
const KW = {
  한식: ['찌개나 국밥처럼 자신 있는 한 가지를 간판 메뉴로 정하고, 반찬은 네 가지 안에서 맛을 고르게 지키십시오.', [9000, 11000, 13000, 16000], '국물이 새지 않는지, 밥이 눅눅해지지 않는지', '평일 점심', '가스 용량과 환기구, 잔반 처리'],
  중식: ['짜장면과 짬뽕의 맛을 먼저 고르게 하고, 요리는 두세 가지만 두십시오.', [9000, 12000, 16000, 20000], '면이 불지 않는지, 국물과 면을 따로 담는지', '평일 점심과 주말 저녁', '센 불을 쓸 가스 용량과 환기구'],
  일식: ['대표 메뉴 한두 가지로 재료가 그날 다 나가게 하십시오. 날것은 남으면 그대로 손해입니다.', [11000, 14000, 18000, 25000], '날것을 다루는 온도와 도착까지 걸리는 시간', '점심과 저녁', '냉장과 냉동 용량, 수도와 배수'],
  분식: ['떡볶이와 김밥처럼 함께 시키는 묶음을 먼저 정하고, 나오는 시간을 5분 안으로 맞추십시오.', [6000, 8000, 10000, 13000], '튀김이 눅눅해지지 않는지, 묶음으로 얼마나 남는지', '학교가 끝나는 오후와 점심', '튀김기를 놓을 자리와 환기구'],
  치킨: ['대표 맛 두 가지를 정하고 튀기는 시간을 재어 누가 튀겨도 같은 맛이 나게 하십시오.', [15000, 20000, 24000, 30000], '도착했을 때도 바삭한지, 수수료와 배달비를 빼고 얼마가 남는지', '저녁과 밤, 주말', '튀김기 전기와 가스 용량, 기름때가 빠지는 환기구'],
  피자: ['대표 피자 세 가지와 반반 메뉴로 시작하고, 재료가 겹치게 짜서 버리는 양을 줄이십시오.', [15000, 20000, 25000, 32000], '도착했을 때 치즈가 굳지 않는지, 상자값까지 빼고 얼마가 남는지', '저녁과 주말', '화덕이나 오븐을 쓸 전기 용량'],
  카페: ['커피 맛을 먼저 고르게 하고, 디저트는 한두 가지만 직접 만들거나 좋은 곳에서 받아 오십시오.', [5000, 6500, 8000, 10000], '얼음이 녹지 않는지, 한 잔만 시켜도 남는지', '점심 뒤와 주말 오후', '커피 기계를 쓸 전기 용량과 수도, 앉을 자리'],
};
const PCK = [['낮 12시에 지나는 사람이 많다', '저녁 6시에 지나는 사람이 많다', '1층이고 간판이 잘 보인다', '역이나 버스 정류장에서 가깝다', '차를 댈 곳이 있다'], [['등기부등본', '집주인이 맞는지, 잡힌 빚이 얼마인지'], ['건축물대장', '음식점을 할 수 있는 용도이고 위반 건축물이 아닌지'], ['임대차 계약서', '계약 기간, 관리비, 원상 복구 조건'], ['권리금 계약서', '넘겨받을 시설을 하나씩 적었는지'], ['관리비', '월세 말고 다달이 내는 돈이 얼마인지'], ['시설', '전기 용량, 가스, 수도, 환기구'], ['간판', '어디에 얼마나 크게 달 수 있는지'], ['앞 가게', '왜 나갔는지 집주인과 옆 가게에 물었는지']]];

// ── 자료 모으기 ──
async function paperData(c) {
  const key = c.d[0], reg = regOf(key), n = regNo(reg), dn = key.split(' ').slice(1).join(' '), wait = ms => new Promise(r => setTimeout(r, ms));
  // 잠깐 끊기면 두 번 더 받아 봄. 꼭 있어야 하는 자료(must)를 못 받으면 쪽이 빠진 보고서 대신 안내를 보여 줌
  const must = async (g, i = 0) => { try { return await g(); } catch (e) { if (i > 1 || e.code == 404) throw e; await wait(700 * (i + 1)); return must(g, i + 1); } }, ok = g => must(g).catch(() => null);
  const [G, TT, sl, S] = await Promise.all([must(() => load1(`r/${n}.json`)), must(() => load1(`t/${n}.json`)), reg == '서울' ? ok(() => load1('sale.json')) : null, must(() => Promise.all(c.d[10].map(cellGet)).then(L => L.flatMap(x => { const i = x.d.indexOf(key); return x.s.filter(s => s[6] == i); })))]);
  const P0 = S?.length ? [mid(S.map(x => x[1])), mid(S.map(x => x[2]))] : posOf(c.d), N = await must(() => within(P0[0], P0[1], 1000));
  const o = G?.dong[dn] || {}, ra = G?.area || {}, fine = a => ra[a]?.r && ra[a].v != null, top = o.rent?.split('>')[0] || reg, rk = fine(o.rent) ? o.rent : fine(top) ? top : '';
  const map = await ok(() => paperMap(c, n, key));
  return { c, r: c.d, key, reg, dn, sh: dn.split(' ').pop(), G, o, ra, fine, top, rk, T: TT?.[dn], TA: TT?.[''], sale: sl?.d[key]?.[c.k], sAv: sl?.avg[c.k], sN: sl?.d[key]?.n, la: P0[0], lo: P0[1], n1k: N, n500: N.filter(x => x[7] <= 500), n300: N.filter(x => x[7] <= 300), map, pp: PP[key], ...money0(c) };
}
// 실제 시·군·구 지도에 이 동네를 찍어 그림으로 바꿈
async function paperMap(c, n, key) {
  const e = document.createElement('canvas'), b = document.createElement('div'), gu = key.split(' ').slice(1, -1).join(' '); e.id = 'ppcv'; b.hidden = true; b.append(e); document.body.append(b);
  try { const all = D.filter(d => regOf(d[0]) == regOf(key)), o = { n, gu: '', P: all.map(d => [...posOf(d), d[0] == key ? xP : '#7fa8dc', .7, { d }]), T: [[...posOf(c.d), '★', xP, key]], r: 2.6 }; e.o0 = o; await atlas('ppcv', 300, 236, o); return e.toDataURL('image/png'); } finally { b.remove(); delete ZM.ppcv; delete TIP.ppcv; }
}
// 손익 계산 화면에서 이 가게로 정한 값이 있으면 그 값으로
function money0(c) {
  const mine = st.sim == c.id, S = mine ? v('sS') : Math.round(c.S), mt = mine ? v('sC') / 100 : MAT, dl = mine ? v('sD') / 1000 : 0, rent = mine ? v('sR') : c.rent, etc = mine ? v('sF') : Math.round(c.F), ppl = mine ? v('sM') + v('sW') : 0, m = 1 - mt - dl, fx = rent + etc + ppl, be = m > 0 ? fx / m : 0;
  return { mine: mine && (Math.abs(S - c.S) > 20 || Math.abs(rent - c.rent) > 3 || Math.abs(etc - c.F) > 20 || ppl || dl), S, mt, dl, rent, etc, ppl, m, fx, be, N: S * m - fx, inv0: c.fac + v('ad'), pay: S * m - fx > 0 ? Math.ceil((c.fac + v('ad')) / (S * m - fx)) : 9999 };
}
const SRCN = { sbiz: () => `소상공인시장진흥공단 상가정보(${DB.gen ? DB.gen.slice(0, 4) + '년 ' + +DB.gen.slice(4) + '월' : '최근'})`, rone: () => `한국부동산원 상업용부동산 임대동향조사(${DB.q.slice(0, 4)}년 ${+DB.q.slice(4)}분기)`, jumin: x => `행정안전부 주민등록 인구(${x?.o.ppl ? x.o.ppl[0].slice(0, 4) + '년 ' + +x.o.ppl[0].slice(4) + '월' : '최근'})`, food: () => `식품안전나라 음식점 인허가·폐업 정보(${ymd(DB.made.replace(/\D/g, ''))})`, mafra: () => '농림축산식품부 외식업체 경영실태조사(2024년)', nts: () => '국세청 생활업종 생존율(2023년)', ftc: () => `공정거래위원회 가맹사업 정보공개서(${BR.yr || 2025}년)` };

// ── 판단 ──
function views(x) {
  const { c, r, sh } = x, L = [], add = (k, g, t) => L.push([k, g, t]), left = v('budget') - c.tot, rr = x.rent / x.S;
  add('경쟁', c.lone ? 0 : c.ix >= 1.05 ? 1 : c.ix < .95 ? -1 : 0, c.lone ? `같은 업종이 ${c.n ? f(c.n) + '곳뿐입니다' : '없습니다'}. 경쟁은 적지만 찾는 손님이 적을 수도 있습니다.` : `${J(c.k, '은는')} 한 곳에 돌아가는 사람이 ${f(c.per)}명으로 ${c.z.base}의 ${c.ix.toFixed(1)}배입니다.`);
  const h = x.pp?.[0], lun = h ? (h[11] + h[12] + h[13]) / 3 / ((h[2] + h[3] + h[4]) / 3) : 0;
  if (h) add('낮 손님', lun >= 1.05 ? 1 : lun < .95 ? -1 : 0, lun >= 1 ? `점심에 사람이 새벽보다 ${((lun - 1) * 100).toFixed(0)}% 많아 밖에서 들어오는 동네입니다.` : `점심에 사람이 새벽보다 ${((1 - lun) * 100).toFixed(0)}% 적어 낮에 빠져나가는 동네입니다.`);
  else add('낮 손님', c.z.t >= 1.2 ? 1 : c.z.t < .9 ? -1 : 0, `유동인구 자료가 없어 주민과 음식 가게 수로 추정하면 점심과 저녁에 새벽의 ${c.z.t.toFixed(1)}배쯤 모입니다.`);
  add('월세 부담', rr <= .1 ? 1 : rr > .15 ? -1 : 0, `예상 월세 ${won(x.rent)}은 예상 매출의 ${(rr * 100).toFixed(1)}%입니다. 저희는 10%까지를 낼 만하다고 봅니다.`);
  add('자리 여유', r[7] > AV.v * 1.1 ? 0 : 1, r[7] > AV.v * 1.1 ? `작은 상가의 ${r[7]}%가 비어 전국 평균 ${AV.v}%보다 많습니다. 손님이 줄었는지 살피고, 월세는 깎아 볼 만합니다.` : `작은 상가의 빈자리가 ${r[7]}%로 전국 평균 ${AV.v}%와 비슷하거나 적습니다.`);
  add('폐업', c.cr <= mc(c.d) * .95 ? 1 : c.cr > mc(c.d) * 1.15 ? -1 : 0, `최근 석 달 동안 음식점 ${(c.cr * 100).toFixed(1)}%가 문을 닫았습니다. ${regOf(c.d[0])} 평균은 ${(mc(c.d) * 100).toFixed(1)}%입니다.`);
  add('예산', left >= 0 ? 1 : -1, left >= 0 ? `드는 돈 ${won(c.tot)}으로 예산 ${won(v('budget'))} 안에서 열 수 있습니다.` : `드는 돈 ${J(won(c.tot), '이가')} 예산보다 ${won(-left)} 많습니다.`);
  add('남는 돈', x.N > x.S * .1 ? 1 : x.N <= 0 ? -1 : 0, x.N > 0 ? `평균만큼 팔면 한 달에 ${J(won(x.N), '이가')} 남습니다. 사장님 인건비를 ${x.ppl ? '뺀' : '빼기 전'} 금액입니다.` : `평균만큼 팔아도 한 달에 ${J(won(-x.N), '이가')} 모자랍니다.`);
  add('생존율', c.sv >= 51 ? 1 : c.sv < 48 ? -1 : 0, `전국 ${KG(c.k)}는 100곳 가운데 ${Math.round(c.sv)}곳이 3년 뒤에도 영업하고 있습니다.`);
  return L;
}
const GP = ['<b class="gd">유리</b>', '<b class="nu">보통</b>', '<b class="wn">주의</b>'], gp = g => GP[1 - g];
const VT = [['가 볼 만합니다', '예산, 월세, 폐업 기준을 모두 넘겼습니다. 현장을 보고 계약 조건을 이야기해 볼 단계입니다.'], ['더 알아보셔야 합니다', ''], ['지금 조건으로는 권하지 않습니다', '']];
function vtxt(x) {
  const { c } = x, j = judge(c)[0]; if (!j) return VT[0];
  if (j == 2) return [VT[2][0], c.over ? `예산보다 ${won(c.tot - v('budget'))}이 더 듭니다. 시설비나 권리금을 줄일 수 있는 자리를 먼저 찾으십시오.` : c.rent / c.S > .15 ? '월세가 예상 매출의 15%를 넘습니다. 더 작은 가게나 월세가 낮은 옆 동네를 함께 보십시오.' : `점수가 ${c.sc}점으로 45점보다 낮습니다. 다른 업종이나 동네와 함께 견줘 보십시오.`];
  return [VT[1][0], c.sc < 70 ? `점수가 ${c.sc}점입니다. 70점에 못 미친 까닭을 현장에서 확인한 뒤에 정하십시오.` : c.lone && !few(c) ? '점수는 높지만 같은 업종이 거의 없는 동네입니다. 찾는 손님이 있는지 현장에서 먼저 보십시오.' : few(c) ? '점수는 높지만 음식 가게가 적은 동네라 숫자가 쉽게 흔들립니다. 현장을 꼭 보십시오.' : '점수는 높지만 문 닫은 곳이 지역 평균의 1.5배를 넘습니다. 까닭부터 알아보십시오.'];
}

// ── 쪽 ──  [장 번호, 목차에 적을 말, 내용, 아래 설명]
function pagesOf(x) {
  const { c, r, sh, G, o, ra } = x, P = [], V = views(x), py = Math.max(5, v('py')), fr = st.how == 'fr', br = fr && st.br?.k == c.k ? BR.rows[st.br.i] : null, left = v('budget') - c.tot, me = K[c.k][3], M1 = SRCN.sbiz(), M2 = SRCN.rone(), M3 = SRCN.food(), M4 = SRCN.jumin(x), t = store.get('ppt') || {}, cnt = (L, k) => L.reduce((a, s) => a + (s[0] == k), 0), same500 = x.n500.filter(s => s[0] == me), same1k = x.n1k.filter(s => s[0] == me), N5 = x.n500.length, N1 = x.n1k.length, now = +DB.made.slice(0, 4), good = V.filter(a => a[1] > 0), bad = V.filter(a => a[1] < 0), vt = vtxt(x), jd = judge(c)[0];
  const add = (ch, toc, b, n) => P.push({ ch, toc, b, n });
  const rname = x.rk ? x.rk.split('>').pop() : '전국', rown = x.rk.includes('>');

  // 1 개요
  add(0, ['§.1 분석 조건 · §.2 상권 지도와 주요 정보 · §.3 종합 의견'], xh('분석 개요') + xs(1, '분석 조건')
    + xt(['분석 지역', '분석 업종', '가게 조건', '자료 기준'], [[esc(x.key), `${c.k}<br>${fr ? '프랜차이즈' + (br ? ' ' + nmB(br) : '') : '혼자 차리기'}`, `${py}평, 예산 ${won(v('budget'))}<br>보증금 ${won(v('dep'))}`, `상가정보 ${DB.gen.slice(0, 4)}년 ${+DB.gen.slice(4)}월<br>임대동향 ${DB.q.slice(0, 4)}년 ${+DB.q.slice(4)}분기`]], [25, 21, 27, 27])
    + xs(2, '상권 지도와 주요 정보', '동네 음식 가게들의 한가운데에서 반경 500m')
    + two(ring(x) + `<p class="xl"><span><i style="background:${xP}"></i>${c.k}</span><span><i style="background:${xB}"></i>다른 밥집</span><span><i style="background:#d8a95a"></i>카페·빵</span><span><i style="background:#a9b4c3"></i>주점·기타</span></p>`,
      `<div class="xk num">${[['500m 안 음식 가게', f(N5) + '곳', `1km 안 ${f(N1)}곳${fn(1)}`], [`500m 안 ${c.k}`, f(same500.length) + '곳', `음식 가게의 ${pc(same500.length, N5)}${fn(1)}`], [`가장 가까운 ${c.k}`, same1k[0] ? f(same1k[0][7]) + 'm' : '1km 안에 없음', same1k[0] ? esc(same1k[0][3].slice(0, 14)) + fn(1) : ''], [`${sh} 주민`, f(r[2]) + '명', `점심·저녁에 ${f(Math.round(c.z.m / 100) * 100)}명${c.z.real ? fn(4) : fn('*')}`], ['1층 평당 월세', r[6].toFixed(1) + '만원', `전국 ${AV.r}만원${fn(2)}`], ['작은 상가 공실률', r[7] + '%', `전국 ${AV.v}%${fn(2)}`], ['예상 월매출', f(x.S) + '만원', `추정${fn('*')}`], ['한 달에 남는 돈', x.N < 0 ? '-' + f(-x.N) + '만원' : f(x.N) + '만원', `추정${fn('*')}`]].map(a => `<div><small>${a[0]}</small><b>${a[1]}</b><span>${a[2]}</span></div>`).join('')}</div>`, '290px 1fr')
    + xs(3, '종합 의견' + fn('*')) + xt(['항목', '판단', '근거'], V.map(a => [`<b>${a[0]}</b>`, gp(a[1]), a[2]]), [15, 10, 75], ['l', 'c', 'l']),
    xnote([M1 + ' 집계. 그 뒤 문을 닫은 음식점은 뺐습니다.', M2 + ', 작은 상가.', M4 + '.', ...(c.z.real ? [`유동인구(${({ s4u: '대구광역시·SK텔레콤', seoul: '서울특별시·KT', busan: '부산광역시' })[x.pp[3]]})${c.z.lab ? ', ' + esc(c.z.lab) + ' 기준' : ''}.`] : [])], '유리, 보통, 주의는 저희가 자료를 보고 나눈 것입니다. 매출과 남는 돈은 전국 평균에서 추정한 값이며 결과를 약속하지 않습니다.'));
  add(0, ['§.4 판정과 점수 · §.5 이 동네의 자리'], xs(4, '판정과 점수' + fn('*'))
    + `<div class="xv j${jd}"><b>${GO[jd][0]}</b><div><strong>${vt[0]}</strong><span>${vt[1]}</span></div><em>${c.sc}<small>점</small></em></div>`
    + two(radar([c], 300), xt(['항목', '점수', '무엇을 보았나'], [['손님', 0, '점심과 저녁에 있는 사람 수, 새벽보다 더 모이는 정도'], ['경쟁', 1, `${c.k} 한 곳에 돌아가는 사람`], ['월세', 2, '예상 매출 가운데 월세의 몫'], ['창업비', 3, '예산 가운데 드는 돈의 몫'], ['생존', 4, '전국 3년 생존율과 동네 폐업'], ['현장', 5, c.pt[5] == 5 && !vis[x.key]?.some(Boolean) ? '아직 가 보지 않아 절반만 줌' : '직접 가서 확인한 것']].map(a => [`<b>${a[0]}</b>`, `<b>${c.pt[a[1]]}</b> / ${PM[a[1]]}`, a[2]]), [20, 20, 60], ['l', 'c', 'l']), '250px 1fr')
    + res(`가장 높은 항목은 ${PX[bestI(c, 1)]}, 가장 낮은 항목은 ${PX[bestI(c, 0)]}입니다. 낮은 항목은 자리를 바꾸거나 조건을 고쳐서 올릴 수 있는지 먼저 보십시오.`, good.length ? `유리한 항목이 ${good.length}개, 주의할 항목이 ${bad.length}개입니다.${bad.length ? ` ${bad.map(a => a[0]).join(', ')} 쪽을 계약 전에 꼭 확인하십시오.` : ' 크게 걸리는 항목은 없지만 현장은 꼭 보십시오.'}` : '')
    + xs(5, '이 동네의 자리', `${x.reg}에서 ${esc(x.dn)}의 위치${fn(1)}`)
    + two(x.map ? `<img class="xm" src="${x.map}" alt="${x.reg} 지도에서 ${esc(x.dn)}의 위치">` : ring(x), rankT(x), '300px 1fr')
    + (t.M ? `<div class="xmemo"><b>메모</b>${esc(t.M).replace(/\n/g, '<br>')}</div>` : ''),
    xnote(['지도 경계는 통계청 통계지리정보서비스(SGIS). 순위는 ' + M1 + ', ' + M4 + ', ' + M2 + ' 값으로 셌습니다.'], '점수는 100점 만점이며 저희가 정한 기준입니다. 점수가 높은 가게가 실제로 오래갔는지는 아직 확인하지 않았습니다.'));

  // 2 업종과 경쟁
  const byK = KN.map((n, i) => [n, cnt(x.n500, i), cnt(x.n1k, i), i]).filter(a => a[2]).sort((a, b) => b[1] - a[1] || b[2] - a[2]), tb = byK.slice(0, 12); if (!tb.some(a => a[3] == me)) { const q = byK.find(a => a[3] == me); if (q) tb[11] = q; }
  const rest = byK.filter(a => !tb.includes(a)), mx5 = Math.max(1, ...tb.map(a => a[1])), cafe = cnt(x.n500, 14) + cnt(x.n500, 13), pub = cnt(x.n500, 15), rice = N5 - cafe - pub - cnt(x.n500, 16);
  if (N5) add(1, ['§.1 음식 가게 세부 업종 · §.2 밥집, 카페, 주점의 비율'], xh('업종과 경쟁 분석') + xs(1, '음식 가게 세부 업종', `500m와 1km 비교${fn(1)}`)
    + xt(['세부 업종', '500m', '비중', '1km', '비중', '500m 비중 막대'], [...tb.map(a => ({ hi: a[3] == me, c: [a[3] == me ? `<b>${a[0]}</b>` : a[0], f(a[1]) + '곳', pc(a[1], N5), f(a[2]) + '곳', pc(a[2], N1), `<svg width="100%" height="12"><rect width="${(a[1] / mx5 * 100).toFixed(0)}%" height="12" rx="2" fill="${a[3] == me ? xP : xB}"/></svg>`] })), ...(rest.length ? [['그 밖의 업종', f(sum(rest, a => a[1])) + '곳', pc(sum(rest, a => a[1]), N5), f(sum(rest, a => a[2])) + '곳', pc(sum(rest, a => a[2]), N1), '']] : []), ['<b>합계</b>', `<b>${f(N5)}곳</b>`, '<b>100.0%</b>', `<b>${f(N1)}곳</b>`, '<b>100.0%</b>', '']], [23, 12, 12, 12, 12, 29], ['l', 'r', 'r', 'r', 'r', 'l'])
    + res(((a, b) => a ? `500m 안에서 가장 많은 업종은 ${a[0]}(${pc(a[1], N5)})${b ? `, 다음은 ${b[0]}(${pc(b[1], N5)})` : ''}입니다.` : '')(...tb.filter(a => a[3] != 16)), same500.length / Math.max(1, N5) > same1k.length / Math.max(1, N1) * 1.1 ? `${J(c.k, '은는')} 1km보다 500m 안에서 비중이 더 큽니다. 동네 가운데로 갈수록 경쟁이 세다는 뜻입니다.` : same500.length / Math.max(1, N5) < same1k.length / Math.max(1, N1) * .9 ? `${J(c.k, '은는')} 500m 안의 비중이 1km보다 작습니다. 동네 가운데에는 아직 빈 곳이 있는 셈입니다.` : `${c.k}의 비중은 500m와 1km에서 비슷합니다. 자리에 따른 경쟁 차이가 크지 않습니다.`)
    + xs(2, '밥집, 카페, 주점의 비율', `500m 안${fn(1)}`) + share([['밥집', rice, xN], ['카페·빵', cafe, '#5b9be6'], ['주점', pub, '#c9dcf5'], ['기타', N5 - rice - cafe - pub, '#dfe4ea']], N5)
    + res(pub / N5 > .15 ? '주점이 많은 동네입니다. 저녁과 밤 손님이 있지만 낮 장사가 되는지 따로 확인하십시오.' : cafe / N5 > .28 ? '카페와 빵집이 많은 동네입니다. 밥을 먹고 머무는 손님이 있다는 뜻이며, 밥집은 점심 뒤 손님을 카페와 나눌 수 있습니다.' : '밥집이 대부분인 동네입니다. 식사하러 오는 손님이 이미 있지만, 손님이 고를 집도 그만큼 많습니다.'),
    xnote([M1 + '의 업종 분류로 직선거리 안을 집계했습니다. 그 뒤 문을 닫은 음식점은 뺐습니다.'], '업종 분류가 실제 메뉴와 다를 수 있습니다. 손님의 움직임은 업종 구성을 보고 해석했습니다.'));
  const yrs = same1k.filter(s => s[4]), old = yrs.filter(s => now - s[4] >= 5).length, ten = yrs.filter(s => now - s[4] >= 10).length, sz = same1k.filter(s => s[5]).map(s => s[5] / PY), rb = [['300m', x.n300], ['500m', x.n500], ['1km', x.n1k]], nl = (same500.length >= 4 ? same500 : same1k).slice(0, 10);
  const yb = [['3년 미만', s => now - s[4] < 3], ['3~5년', s => now - s[4] >= 3 && now - s[4] < 5], ['5~10년', s => now - s[4] >= 5 && now - s[4] < 10], ['10~20년', s => now - s[4] >= 10 && now - s[4] < 20], ['20년 이상', s => now - s[4] >= 20]].map(a => [a[0], yrs.filter(a[1]).length]);
  if (N1) add(1, [`§.3 ${KG(c.k)} 현황 · §.4 ${KG(c.k)}가 버틴 기간`], xs(3, `${KG(c.k)} 현황`, `가까운 경쟁 가게${fn(1)}`)
    + two(ct('거리별 가게 수') + vbar(rb.map(a => [a[0], cnt(a[1], me)]), 300, 170, { hi: i => i == 1 }) + xt(['반경', c.k, '음식 가게', '비중'], rb.map(a => [a[0], f(cnt(a[1], me)) + '곳', f(a[1].length) + '곳', pc(cnt(a[1], me), a[1].length)]), [22, 26, 28, 24], ['l', 'r', 'r', 'r']),
      ct(`가까운 ${KG(c.k)}`) + (nl.length ? xt(['상호', '거리', '문 연 해', '크기'], nl.map(s => [esc(s[3].length > 15 ? s[3].slice(0, 14) + '…' : s[3]), f(s[7]) + 'm', s[4] ? s[4] + '년' : '', s[5] ? f(s[5] / PY) + '평' : '']), [46, 18, 20, 16], ['l', 'r', 'r', 'r']) : '<p class="xp">1km 안에 같은 업종이 없습니다.</p>'), '300px 1fr')
    + res(same500.length ? `500m 안에 ${KG(c.k)}가 ${f(same500.length)}곳 있습니다. 가장 가까운 ${J(esc(same500[0][3]), '을를')} 포함해 세 곳은 직접 먹어 보고 가격과 나오는 시간을 적어 두십시오.` : `500m 안에는 ${KG(c.k)}가 없습니다. 손님이 없어서인지 아직 아무도 열지 않아서인지 꼭 구분하십시오.`, sz.length > 2 ? `크기를 아는 ${KG(c.k)}의 가운데 값은 ${mid(sz).toFixed(0)}평입니다. 생각하시는 ${py}평은 ${py < mid(sz) * .85 ? '이보다 작아 포장과 배달 비중을 높이는 편이 맞습니다.' : py > mid(sz) * 1.15 ? '이보다 커서 자리를 채울 손님이 더 필요합니다.' : '비슷한 크기입니다.'}` : '')
    + (yrs.length > 3 ? xs(4, `${KG(c.k)}가 버틴 기간`, `1km 안에서 문 연 해를 아는 ${f(yrs.length)}곳${fn(2)}`) + two(vbar(yb, 400, 158, {}), `<div class="xbig"><small>5년 넘게 영업</small><b>${pc(old, yrs.length, 0)}</b><small>10년 넘게 영업</small><b>${pc(ten, yrs.length, 0)}</b></div>`, '1fr 190px')
      + res(old / yrs.length >= .5 ? '절반 넘는 가게가 5년을 넘겼습니다. 자리 잡으면 오래가는 동네지만, 단골을 가진 집과 겨루게 됩니다.' : '5년을 넘긴 가게가 절반이 되지 않습니다. 새 가게가 자주 들어오고 나가는 편이니, 오래된 집이 무엇으로 버티는지 보십시오.') : ''),
    xnote([M1 + ', 직선거리 집계.', '식품안전나라 음식점 허가번호에 적힌 허가 연도입니다.'], '같은 업종이라도 파는 메뉴와 가격이 다를 수 있습니다. 최근에 문을 연 가게는 아직 빠져 있을 수 있습니다.'));
  const H = x.T, HA = x.TA, Y = H && (DB.made.slice(5, 7) == '01' ? H[0].slice(0, -1) : H[0]), hn = H ? sum(H[1], a => a) : 0, mv = (H?.[3] || []).slice(0, 6), LB = ['1년 미만', '1~3년', '3~5년', '5~10년', '10년 이상'];
  if (hn > 4) { const y3 = (H[1][0] + H[1][1]) / hn, a3 = (HA[1][0] + HA[1][1]) / Math.max(1, sum(HA[1], a => a)), up = Y.length > 4 && Y.at(-1) > (Y.at(-2) + Y.at(-3) + Y.at(-4)) / 3;
    add(1, ['§.5 폐업한 가게 · §.6 자주 바뀐 건물'], xs(5, '폐업한 가게', `${sh} 음식점, 2016년부터${fn(1)}`)
      + two(ct(`폐업한 ${f(hn)}곳의 영업 기간`) + vbar(LB.map((l, i) => [l, H[1][i]]), 340, 166, { hi: i => H[1][i] == Math.max(...H[1]) }), ct(`${sh} 음식점의 움직임`) + xt(['항목', sh, x.reg == '광주·전남' ? '광주·전남' : x.reg], [['영업 중', f(r[3]) + '곳', f(sum(D.filter(d => regOf(d[0]) == x.reg), d => d[3])) + '곳'], ['석 달 동안 폐업', f(r[4]) + '곳', f(sum(D.filter(d => regOf(d[0]) == x.reg), d => d[4])) + '곳'], ['석 달 폐업 비율', (c.cr * 100).toFixed(1) + '%', (() => { const L = D.filter(d => regOf(d[0]) == x.reg), a = sum(L, d => d[4]); return pc(a, a + sum(L, d => d[3])); })()], ['폐업까지 평균', yr(H[2]), yr(HA[2])], ['3년을 못 채운 비율', pc(y3, 1, 0), pc(a3, 1, 0)], ['최근 사장이 바뀐 곳', f(r[9]) + '곳', '']], [44, 28, 28], ['l', 'r', 'r']))
      + ct('해마다 문을 닫은 음식점', '') + vbar(Y.map((n, i) => [2016 + i + '년', n]), 686, 140, { hi: i => i == Y.length - 1, z: 12 })
      + res(`문을 닫은 가게 가운데 ${pc(y3, 1, 0)}가 3년을 넘기지 못했습니다. ${y3 > a3 + .03 ? `${x.reg} 평균 ${pc(a3, 1, 0)}보다 높으니 첫 3년을 버틸 돈을 더 넉넉히 잡으십시오.` : y3 < a3 - .03 ? `${x.reg} 평균 ${pc(a3, 1, 0)}보다 낮아 비교적 오래 버티는 동네입니다.` : `${x.reg} 평균과 비슷합니다.`}`, up ? '지난해에 문을 닫은 곳이 그 앞 세 해의 평균보다 많습니다. 왜 늘었는지 부동산과 옆 가게에 물어보십시오.' : '지난해에 문을 닫은 곳이 그 앞 세 해의 평균보다 많지 않습니다.')
      + (mv.length ? xs(6, '자주 바뀐 건물', `세 번 넘게 문을 닫은 건물${fn(1)}`) + xt(['주소', '마지막에 닫은 가게', '문 닫은 곳', '평균 기간'], mv.map(a => [esc(a[0]), esc(a[5]), a[1] + '곳', yr(a[2])]), [34, 36, 14, 16], ['l', 'l', 'r', 'r']) + `<p class="xp">이 건물에 자리가 나왔다면 까닭을 먼저 물어보십시오. 같은 건물의 다른 층 가게일 수도 있습니다.${fn('*')}</p>` : ''),
      xnote([M3 + `. 영업 기간은 허가일부터 폐업일까지이며, 폐업 비율은 ${DB.since ? ymd(DB.since) + '부터' : '최근 석 달 동안'} 폐업한 곳을 영업 중인 곳과 더한 수로 나눴습니다. 사장이 바뀐 곳은 ${ymd(DB.chg_from)}부터 셌습니다.`], '폐업한 까닭은 자료에 없습니다. 자주 바뀐 건물이 모두 나쁜 자리라는 뜻은 아닙니다.')); }

  // 3 손님
  const A = o.ppl?.[1], AL = ['19세 이하', '20대', '30대', '40대', '50대', '60세 이상'], sch = (G?.school || []).map(s => [s[0], dist(x.la, x.lo, s[1], s[2])]).filter(s => s[1] <= 1000).sort((a, b) => a[1] - b[1]);
  if (A) { const tA = sum(A, a => a), hi = A.indexOf(Math.max(...A)), yo = (A[1] + A[2]) / tA, ol = A[5] / tA, GA = Object.values(G.dong).filter(d => d.ppl?.[1]).reduce((a, d) => a.map((n, i) => n + d.ppl[1][i]), [0, 0, 0, 0, 0, 0]), tG = sum(GA, a => a) || 1;
    add(2, ['§.1 동네 주민 · §.2 가까운 학교와 아파트'], xh('손님 분석') + xs(1, '동네 주민', `${sh}에 사는 ${f(tA)}명${fn(1)}`)
      + two(ct('나이대별 주민') + hbar(AL.map((l, i) => [l, A[i]]), 330, 72, { u: '명', hi: (n, i) => i == hi, r: 76 }), ct(`${x.reg} 전체와 비교`) + xt(['나이대', sh, x.reg, '차이'], AL.map((l, i) => { const a = A[i] / tA * 100, b = GA[i] / tG * 100; return [l, a.toFixed(1) + '%', b.toFixed(1) + '%', `<span class="${a > b + 2 ? 'gd' : a < b - 2 ? 'wn' : ''}">${a >= b ? '+' : ''}${(+a.toFixed(1) - +b.toFixed(1)).toFixed(1)}</span>`]; }), [31, 23, 23, 23], ['l', 'r', 'r', 'r']))
      + res(`${J(AL[hi], '이가')} ${pc(A[hi], tA)}로 가장 많습니다. 20대와 30대를 더하면 ${pc(yo, 1)}${hi == 5 ? '' : `, 60세 이상은 ${pc(ol, 1)}`}입니다.`, custom(c.k, yo, ol, A[0] / tA))
      + ct('가게 한 곳에 돌아가는 사람', `점심과 저녁에 동네에 있는 사람${c.z.real ? '' : '(추정)'} ÷ 가게 수`) + hbar([[`${sh} ${c.k}`, c.per], [`${c.z.base} ${c.k}`, c.per / c.ix], [`${sh} 음식 가게 모두`, c.z.all], [`${c.z.base} 음식 가게`, c.z.aAll]], 686, 170, { u: '명', hi: (n, i) => !i, rh: 24, r: 80 })
      + xs(2, '가까운 학교와 아파트', `1km 안${fn(2)}`)
      + two(sch.length ? xt(['학교', '거리'], sch.slice(0, 6).map(s => [esc(s[0]), f(s[1] / 10) * 10 + 'm']), [72, 28], ['l', 'r']) : '<p class="xp">1km 안에 초등학교, 중학교, 고등학교가 없습니다.</p>', xt(['항목', '값'], [['1km 안 학교', sch.length + '곳'], ['초등학교', sch.filter(s => /초등/.test(s[0])).length + '곳'], ['중·고등학교', sch.filter(s => /중학|고등/.test(s[0])).length + '곳'], ['아파트 세대', o.ppl[3] ? f(o.ppl[3]) + '세대' : '자료 없음'], ['아파트 단지', o.ppl[2] ? f(o.ppl[2]) + '곳' : '자료 없음']], [55, 45], ['l', 'r']))
      + res(sch.length > 3 ? '학교가 많은 동네입니다. 오후 3시부터 6시 사이에 학생이 지나는 길인지 보고, 방학에는 손님이 얼마나 주는지 옆 가게에 물어보십시오.' : sch.length ? '걸어올 만한 학교가 있습니다. 등하굣길이 생각하시는 자리와 겹치는지 지도에서 확인하십시오.' : '학생 손님은 기대하기 어렵습니다. 직장인과 주민 쪽으로 메뉴와 시간을 맞추십시오.', o.ppl[3] ? `아파트에 ${f(o.ppl[3])}세대가 삽니다. 가족이 함께 오거나 배달시키기 쉬운 메뉴를 하나 두면 좋습니다.` : ''),
      xnote([M4 + '. 그 동네에 주소를 둔 사람 수입니다.', '전국초중등학교위치표준데이터, 국토교통부 공동주택 단지 정보. 직선거리입니다.'], '주민이 모두 손님이 되는 것은 아닙니다. 일하러 오거나 놀러 오는 사람은 이 표에 없습니다.')); }
  if (x.pp) { const [h, a, mt, k, m0] = x.pp, lun = (h[11] + h[12] + h[13]) / 3, din = (h[18] + h[19] + h[20]) / 3, ngt = (h[2] + h[3] + h[4]) / 3, pk = h.indexOf(Math.max(...h)), hm = mt.indexOf(Math.max(...mt)), lm = mt.indexOf(Math.min(...mt)), q0 = +m0.slice(4), mn = mt.map((_, i) => (q0 + i - 1) % 12 + 1 + '월'), both = a.length == 12, ag = both ? [0, 1, 2, 3, 4, 5].map(i => a[i * 2] + a[i * 2 + 1]) : a.slice(2), mw = both ? [sum(a.filter((_, i) => i % 2 == 0), n => n), sum(a.filter((_, i) => i % 2), n => n)] : a.slice(0, 2), ah = ag.indexOf(Math.max(...ag)), AN = ['10대', '20대', '30대', '40대', '50대', '60대 이상'];
    add(2, ['§.3 시간대별 사람 수 · §.4 성별과 나이, 계절'], xs(3, '시간대별 사람 수', `단위는 천 명, 분홍 막대는 점심과 저녁${fn(1)}`)
      + vbar(h.map((n, i) => [i + '시', n]), 686, 200, { u: '', f: n => n.toFixed(1), hi: i => (i > 10 && i < 14) || (i > 17 && i < 21), tick: i => i % 2 == 0, z: 10.5, g: .66 })
      + xt(['때', '새벽 (2~4시)', '점심 (11~13시)', '저녁 (18~20시)', '가장 많은 때'], [['평균 사람 수', f(ngt * 1000) + '명', f(lun * 1000) + '명', f(din * 1000) + '명', `${pk}시`], ['새벽과 비교', '', `${lun >= ngt ? '+' : ''}${((lun / ngt - 1) * 100).toFixed(0)}%`, `${din >= ngt ? '+' : ''}${((din / ngt - 1) * 100).toFixed(0)}%`, '']], [18, 20, 22, 22, 18], ['l', 'r', 'r', 'r', 'r'])
      + res(lun > ngt * 1.05 ? '낮에 사람이 들어오는 동네입니다. 점심 장사에 힘을 싣고, 주문부터 나올 때까지 걸리는 시간을 줄이십시오.' : lun < ngt * .95 ? '낮에 사람이 빠져나가는 동네입니다. 평일 점심만 믿기 어려우니 저녁과 주말, 배달을 함께 짜십시오.' : '낮과 밤의 사람 수가 비슷한 동네입니다. 사는 사람이 주된 손님이니 단골을 만드는 데 힘을 쓰십시오.', din > lun * 1.03 ? '점심보다 저녁에 사람이 더 많습니다. 저녁 메뉴와 문 닫는 시간을 먼저 정하십시오.' : din < lun * .9 ? '저녁에는 점심보다 사람이 줄어듭니다. 저녁 인건비를 들일 만한지 한 달만 시험해 보십시오.' : '점심과 저녁의 차이가 크지 않아 두 때를 모두 노려볼 만합니다.')
      + xs(4, '성별과 나이, 계절' + fn(1))
      + two(ct('나이대 비율', `남성 ${mw[0].toFixed(0)}%, 여성 ${mw[1].toFixed(0)}%`) + vbar(ag.map((n, i) => [AN[i], n]), 330, 170, { u: '%', f: n => n.toFixed(0), hi: i => i == ah }), ct('월별 사람 수', '점심과 저녁 평균, 천 명') + vbar(mt.map((n, i) => [mn[i], n]), 330, 170, { u: '', f: n => n.toFixed(1), hi: i => i == hm, z: 10.5, g: .66, mx: Math.max(...mt) * 1 }))
      + res(`있는 사람은 ${J(AN[ah], '이가')} ${ag[ah].toFixed(0)}%로 가장 많습니다. 주민 나이와 다르다면 밖에서 오는 손님이 섞인 것입니다.`, mt[hm] / mt[lm] > 1.08 ? `${mn[hm]}에 가장 많고 ${mn[lm]}에 가장 적습니다. 차이가 ${((mt[hm] / mt[lm] - 1) * 100).toFixed(0)}%이니 적은 달의 월세를 미리 떼어 두십시오.` : '달에 따른 차이가 크지 않아 한 해 내내 고른 장사를 기대할 수 있습니다.'),
      xnote([{ s4u: '대구광역시 서비스인구', seoul: '서울특별시·KT 서울 생활인구', busan: '부산광역시 생활인구' }[k] + `(${m0.slice(0, 4)}년 ${q0}월부터 열두 달). 통신사 자료로 추정한 그 시간에 그 동네에 있던 사람 수입니다.`], '집에 있는 주민도 들어 있어 가게 앞을 지나간 사람 수와 다릅니다. 가게 앞은 직접 세어 보셔야 합니다.')); }
  if (x.sale) { const [n, one, wk, hr, mf, ag, tr] = x.sale, mi = L => L.indexOf(Math.max(...L)), W = ['월', '화', '수', '목', '금', '토', '일'], HR = ['0~6시', '6~11시', '11~14시', '14~17시', '17~21시', '21~24시'], AN = ['10대', '20대', '30대', '40대', '50대', '60대 이상'], df = one / x.sAv[1] - 1, t0 = tr[0][1], t1 = tr.at(-1)[1];
    add(2, ['§.5 이 동네의 실제 매출'], xs(5, '이 동네의 실제 매출', `${esc(x.sN || sh)} ${c.k} ${f(n)}곳의 평균${fn(1)}`)
      + `<div class="xk k3 num"><div><small>한 곳의 한 달 평균</small><b>${f(one)}만원</b><span>서울 평균 ${f(x.sAv[1])}만원</span></div><div><small>서울 평균과 비교</small><b class="${df < 0 ? 'wn' : ''}">${df >= 0 ? '+' : ''}${(df * 100).toFixed(0)}%</b><span>${c.k} 기준</span></div><div><small>여덟 분기 동안</small><b>${t1 >= t0 ? '+' : ''}${((t1 / t0 - 1) * 100).toFixed(0)}%</b><span>${tr[0][0].slice(0, 4)}년 ${tr[0][0][4]}분기부터</span></div></div>`
      + ct('분기별 매출', '한 곳의 한 달 평균, 만원') + vbar(tr.map(a => [a[0].slice(2, 4) + '년 ' + a[0][4] + '분기', a[1]]), 686, 170, { u: '', hi: i => i == tr.length - 1 })
      + two(ct('요일별 비중') + vbar(wk.map((a, i) => [W[i], a]), 330, 160, { u: '%', f: a => a.toFixed(0), hi: i => i == mi(wk) }), ct('시간대별 비중') + vbar(hr.map((a, i) => [HR[i], a]), 330, 160, { u: '%', f: a => a.toFixed(0), hi: i => i == mi(hr) }))
      + ct('누가 샀나', `남성 ${mf[0].toFixed(0)}%, 여성 ${mf[1].toFixed(0)}%`) + vbar(ag.map((a, i) => [AN[i], a]), 686, 150, { u: '%', f: a => a.toFixed(0), hi: i => i == mi(ag) })
      + res(`${W[mi(wk)]}요일과 ${HR[mi(hr)]}에 가장 많이 팔립니다. 직원과 재료를 그때에 맞추고, 쉬는 날은 ${W[wk.indexOf(Math.min(...wk))]}요일로 잡는 편이 손해가 적습니다.`, `이 보고서의 예상 매출 ${f(x.S)}만원은 전국 평균에서 추정한 값입니다. 이 동네의 실제 평균 ${J(f(one) + '만원', '과와')} 차이가 나면 실제 평균 쪽을 더 믿으십시오.`),
      xnote(['서울특별시 상권분석서비스 추정매출(행정동). 서울신용보증재단이 카드 매출로 추정한 값을 가게 수로 나눴습니다.'], '큰 가게가 많으면 평균이 높게 나옵니다. 새로 연 가게는 평균보다 적게 팔 수 있습니다.')); }

  // 4 임대와 매매
  const IX = a => Object.entries(G?.idx[a] || {}).sort().map(p => [p[0], p[1]]), i0 = IX(x.rk), iT = x.rk != x.top ? IX(x.top) : [], AR = Object.keys(ra).filter(a => x.fine(a) && a.includes('>') && a.startsWith(x.top) && a != x.rk).sort((a, b) => Math.abs(ra[a].r - r[6]) - Math.abs(ra[b].r - r[6])).slice(0, 4).sort((a, b) => ra[b].r - ra[a].r), RL = [...(rown ? [[rname, ra[x.rk].r, ra[x.rk].v, 1]] : []), ...AR.map(a => [a.split('>').pop(), ra[a].r, ra[a].v]), ...(x.fine(x.top) ? [[x.top + ' 평균', ra[x.top].r, ra[x.top].v, !rown]] : []), ['전국 평균', AV.r, AV.v]], dv = i0.length > 1 ? (i0.at(-1)[1] / i0[0][1] - 1) * 100 : null;
  add(3, ['§.1 임대료 흐름 · §.2 상권별 임대료와 빈 상가 · §.3 월세 추정'], xh('임대와 매매 분석')
    + (dv != null ? xs(1, '임대료 흐름', `작은 상가 임대료 지수${fn(1)}`) + lines2([...(iT.length > 1 ? [[x.top + ' 평균', iT, '#94a3b8']] : []), [rname, i0, xB]], 686, 176, a => a.slice(4) == '01' ? a.slice(0, 4) + '년' : '') : '')
    + xs(2, '상권별 임대료와 빈 상가', `${DB.q.slice(0, 4)}년 ${+DB.q.slice(4)}분기, 작은 상가 1층${fn(1)}`)
    + two(ct('평당 월세') + hbar(RL.map(a => [a[0].length > 9 ? a[0].slice(0, 8) + '…' : a[0], a[1]]), 330, 104, { u: '만원', f: n => n.toFixed(1), hi: (n, i) => RL[i][3], r: 70 }), ct('빈 상가 비율') + hbar(RL.map(a => [a[0].length > 9 ? a[0].slice(0, 8) + '…' : a[0], a[2]]), 330, 104, { u: '%', f: n => n.toFixed(1), hi: (n, i) => RL[i][3], r: 60 }))
    + xs(3, '월세 추정', `평당 ${r[6].toFixed(1)}만원 × 크기${fn(1)}`)
    + xt(['가게 크기', '이 동네 월세', '전국 평균 월세', '예상 매출에서 차지하는 몫', '부른 월세 적기'], [...new Set([10, 15, 20, 30, py])].sort((a, b) => a - b).map(p => ({ hi: p == py, c: [p + '평' + (p == py ? ' (생각하시는 크기)' : ''), f(r[6] * p) + '만원', f(AV.r * p) + '만원', `<span class="${r[6] * p / x.S > .15 ? 'wn' : ''}">${pc(r[6] * p, x.S)}</span>`, '만원'] })), [25, 17, 17, 23, 18], ['l', 'r', 'r', 'r', 'r'])
    + res(`${rown ? `${esc(rname)} 상권의` : r[12] ? '이 동네만의 조사가 없어 둘레 땅값으로 추정한' : `이 동네만의 조사가 없어 가져온 ${esc(rname)} 평균`} 평당 월세는 전국 평균보다 ${Math.abs((r[6] / AV.r - 1) * 100).toFixed(0)}% ${r[6] >= AV.r ? '높습니다' : '낮습니다'}. ${py}평이면 한 달에 약 ${f(c.rent)}만원이며, 낼 만한 월세는 예상 매출의 10%인 ${f(x.S * .1)}만원까지로 봅니다.`, dv != null ? `임대료 지수는 ${i0[0][0].slice(0, 4)}년 ${+i0[0][0].slice(4)}분기보다 ${Math.abs(dv).toFixed(1)}% ${dv < 0 ? '내렸습니다. 월세를 이야기할 때 이 흐름을 보여 주십시오.' : '올랐습니다. 계약할 때 올리는 비율을 미리 적어 두십시오.'}` : '', r[7] > AV.v ? `빈 상가가 ${r[7]}%로 많은 편이라 집주인도 세입자를 찾고 있습니다. 첫 두세 달 월세를 받지 않는 조건을 먼저 물어보십시오.` : `빈 상가가 ${r[7]}%로 적은 편입니다. 마음에 드는 자리는 빨리 나갈 수 있으니 확인할 것을 미리 준비해 두십시오.`),
    xnote([M2 + `. 작은 상가는 2층 이하 건물이며, 보증금을 월세로 바꿔 더하고 관리비는 뺀 값입니다.${rown ? '' : (x.r[12] ? ' 이 동네만의 조사가 없어 둘레 땅값(표준지 공시지가)으로 추정했습니다.' : ` 이 동네만의 조사가 없어 ${rname} 평균을 썼습니다.`)}`], '상권 평균으로 해석했습니다. 골목 위치와 건물 상태에 따라 실제 월세는 다릅니다.'));
  const lim = capOf(x.key), conv = v('dep') + c.rent * 100, dg = x.reg == '대구';
  add(3, [`§.4 상가 매매가 · §.5 권리금 · §.6 상가건물 임대차보호법`], xs(4, '상가 매매가', `최근 1년 실거래${fn(1)}`)
    + (o.sell ? xt(['지역', '신고 건수', '평당 가운데 값', `${py}평으로 셈하면`], [[esc(o.sell[2]), f(o.sell[1]) + '건', f(o.sell[0]) + '만원', won(o.sell[0] * py)]], [28, 20, 26, 26], ['l', 'r', 'r', 'r']) + res(`같은 크기를 산다면 약 ${won(o.sell[0] * py)}입니다. 지금 월세를 1년 동안 모두 내면 ${won(c.rent * 12)}이니, 사는 값의 ${pc(c.rent * 12, o.sell[0] * py)}입니다. 처음에는 빌려서 장사가 되는지 보는 편이 안전합니다.`) : '<p class="xp">이 지역은 최근 1년 동안 신고된 상가 거래가 적어 가운데 값을 내지 않았습니다.</p>')
    + (o.fl && (o.fl.f1 || o.fl.up || o.fl.b) ? ct(`층별 실거래, 최근 다섯 해${fn(1)}`) + xt(['구분', '신고 건수', '평당 가운데 값', `${py}평으로 셈하면`], [['1층 상가', o.fl.f1], ['2층 이상 상가', o.fl.up], ['건물 통째', o.fl.b]].filter(a => a[1]).map(a => [a[0], f(a[1][1]) + '건', f(a[1][0]) + '만원', won(a[1][0] * py)]), [28, 20, 26, 26], ['l', 'r', 'r', 'r']) + (o.fl.y && (DB.y1?.[x.reg] ?? DB.y1?.['전국']) ? res(`월세 열두 달 치는 1층 값의 ${o.fl.y}%입니다. ${DB.y1[x.reg] ? x.reg : '전국'} 동네의 가운데 값은 ${DB.y1[x.reg] ?? DB.y1['전국']}%입니다.${o.fl.y < (DB.y1[x.reg] ?? DB.y1['전국']) * .85 ? ' 1층은 이 월세보다 비싸게 부를 수 있으니 실제로 부르는 월세를 꼭 확인하십시오.' : ''}`) : '') : '')
    + xs(5, '권리금', dg ? `대구, 2025년 조사${fn(2)}` : '확인할 것' + fn(2))
    + (dg ? two(ct('권리금이 있는 비율') + hbar([['숙박·음식점', 59], ['도매·소매', 40.5], ['예술·여가', 33.7], ['수리·개인', 38.2], ['부동산·임대', 51.6]], 330, 92, { u: '%', f: n => n.toFixed(1), hi: (n, i) => !i, rh: 23 }), ct('권리금 가운데 값') + hbar([['숙박·음식점', 1982], ['도매·소매', 1562], ['예술·여가', 1591], ['수리·개인', 1318], ['부동산·임대', 396]], 330, 92, { u: '만원', hi: (n, i) => !i, rh: 23, r: 78 })) : xt(['권리금의 종류', '무엇에 내는 돈인가', '값을 깎을 수 있는 때'], [['<b>바닥 권리금</b>', '그 자리의 위치 값', '빈 상가가 많거나 앞 가게가 오래 비어 있을 때'], ['<b>영업 권리금</b>', '단골과 매출 값', '카드 매출 기록을 보여 주지 않을 때'], ['<b>시설 권리금</b>', '주방과 인테리어 값', '다시 쓸 수 없거나 다섯 해 넘게 쓴 시설일 때']], [22, 30, 48]))
    + res(v('key') ? `권리금을 ${won(v('key'))}으로 잡으셨습니다. ${dg ? (v('key') > 1982 ? '대구 음식점의 가운데 값보다 많으니 ' : '대구 음식점의 가운데 값 안쪽입니다. ') : ''}넘겨받을 시설을 하나씩 적고, 최근 여섯 달의 카드 매출을 함께 보십시오.` : '권리금을 0원으로 잡으셨습니다. 권리금이 있는 자리라면 드는 돈에 그만큼 더하셔야 합니다.')
    + xs(6, '상가건물 임대차보호법에서 꼭 아실 것' + fn(3))
    + xt(['권리', '내용'], [['<b>10년 계약 연장</b>', '처음 계약부터 모두 더해 10년까지 연장을 요구할 수 있습니다. 끝나기 6개월 전부터 1개월 전 사이에 알려야 하고, 석 달 치 월세가 밀린 적이 있으면 집주인이 거절할 수 있습니다.'], ['<b>보증금 지키기</b>', '가게를 넘겨받고 사업자등록을 신청하면 다음 날부터 새 집주인에게도 계약을 주장할 수 있습니다. 세무서에서 확정일자까지 받으면 경매에서 순서대로 보증금을 돌려받습니다.'], ['<b>인상 한도 5%</b>', `월세와 보증금은 한 번에 5%까지만 올릴 수 있습니다. ${f(c.rent)}만원이면 ${(c.rent * .05).toFixed(1)}만원입니다. 올린 뒤 1년 안에는 다시 올릴 수 없습니다.`], ['<b>권리금 돌려받기</b>', '집주인은 정당한 까닭 없이 다음 세입자에게 권리금 받는 일을 막을 수 없습니다. 계약이 끝나기 6개월 전부터 끝날 때까지 보호됩니다.'], ['<b>적용 범위</b>', `보증금에 월세의 100배를 더하면 ${won(conv)}입니다. 이 지역 기준은 ${lim[0]}이며, ${lim[1] && conv > lim[1] ? '이를 넘으므로 인상 한도 5%와 확정일자의 보호를 받지 못합니다.' : lim[1] ? '그 안쪽이라 위의 권리를 모두 쓸 수 있습니다.' : '시·군에 따라 다르니 계약 전에 확인하십시오.'}`]], [20, 80]),
    xnote(['국토교통부 상업업무용 부동산 실거래가. 거래가 적은 동네는 구 전체 값을 썼습니다.', dg ? '한국부동산원 상가 권리금 조사(2025년, 대구). 이 자리의 권리금이 아닙니다.' : '이 지역의 권리금 조사 값은 넣지 못했습니다.', '상가건물 임대차보호법 제2조, 제3조, 제5조, 제10조, 제10조의4, 제11조와 시행령 제2조, 제4조(국가법령정보센터, 2027년 1월 확인).'], '법률 자문이 아닙니다. 계약서는 공인중개사나 변호사에게 확인하십시오.'));

  // 5 돈과 손익
  const SP = [[fr ? '시설비와 가맹비' : '시설과 집기', c.fac, xN], ['보증금', v('dep'), xB], ['권리금', v('key'), '#5b9be6'], ['홍보와 허가', v('ad'), '#9cc3f2'], ['남겨 둘 돈', v('keep'), '#c9d3df']].filter(a => a[1]);
  const FL = [['매출', x.S, xN], ['재료비', x.S * x.mt, '#94a3b8'], ['배달 수수료', x.S * x.dl, '#b3bfcd'], ['월세', x.rent, '#5b9be6'], ['그 밖의 비용', x.etc, '#9cc3f2'], ['인건비', x.ppl, '#b3bfcd']].filter(a => a[1] > .5);
  add(4, ['§.1 드는 돈 · §.2 한 달 손익'], xh('돈과 손익 분석') + xs(1, '드는 돈', `예산 ${won(v('budget'))} 기준${fn('*')}`) + share(SP.map(a => [a[0], a[1], a[2]]), c.tot, won)
    + xt(['항목', '금액', '몫', '설명'], [...SP.map(a => [`<b>${a[0]}</b>`, won(a[1]), pc(a[1], c.tot, 0), { '시설비와 가맹비': br ? `${nmB(br)}의 창업비${fn(1)}` : `${c.k} 프랜차이즈의 평균 창업비${fn(1)}`, '시설과 집기': '직접 넣으신 금액', 보증금: '나갈 때 돌려받는 돈', 권리금: '앞 가게에 주는 돈', '홍보와 허가': '간판, 개업 홍보, 신고 비용', '남겨 둘 돈': `장사가 덜 될 때 버틸 돈. 월세 ${f(v('keep') / Math.max(1, x.rent))}달 치` }[a[0]]]), { hi: 1, c: ['<b>모두 더하면</b>', `<b>${won(c.tot)}</b>`, '<b>100%</b>', left < 0 ? `<b class="wn">예산보다 ${won(-left)} 많습니다</b>` : `<b class="gd">예산에서 ${won(left)} 남습니다</b>`] }], [24, 20, 10, 46], ['l', 'r', 'r', 'l'])
    + res(v('keep') < x.fx * 3 ? `남겨 둘 돈 ${won(v('keep'))}은 매출이 하나도 없을 때 ${(v('keep') / x.fx).toFixed(1)}달을 버티는 금액입니다. 석 달 치인 ${won(x.fx * 3)}까지 늘리시기를 권합니다.` : `남겨 둘 돈 ${won(v('keep'))}으로 매출이 없어도 ${(v('keep') / x.fx).toFixed(1)}달을 버틸 수 있습니다. 공사가 늦어져도 이 돈은 쓰지 마십시오.`, left > 0 ? `남는 예산 ${won(left)}은 시설에 더 쓰기보다 처음 여섯 달의 운영비로 두는 편이 안전합니다.` : '')
    + xs(2, '한 달 손익', x.mine ? '손익 계산 화면에서 정하신 값' : `${c.k} 평균에서 추정${fn('*')}`)
    + two(hbar([...FL.map(a => [a[0], a[1]]), [x.N < 0 ? '모자라는 돈' : '남는 돈', Math.abs(x.N)]], 350, 92, { u: '만원', hi: (n, i) => i == FL.length, r: 78, rh: 27 }), xt(['항목', '금액', '매출의'], [...FL.map((a, i) => [a[0], (i ? '-' : '') + f(a[1]) + '만원', pc(a[1], x.S)]), { hi: 1, c: ['<b>남는 돈</b>', `<b>${x.N < 0 ? '-' : ''}${f(Math.abs(x.N))}만원</b>`, `<b>${pc(x.N, x.S)}</b>`] }], [40, 35, 25], ['l', 'r', 'r']), '1.1fr 1fr')
    + res(`손해를 보지 않으려면 한 달에 ${f(x.be)}만원을 팔아야 합니다. 예상 매출의 ${pc(x.be, x.S, 0)}입니다.`, x.N > 0 ? `시설비와 홍보비 ${J(won(x.inv0), '을를')} 되찾는 데 약 ${bk(x.pay)}${x.pay > 999 ? '습니다' : '이 걸립니다'}. ${x.pay > 36 ? '3년을 넘기므로 시설비를 줄일 방법을 먼저 찾으십시오.' : '다만 이 기간에는 사장님 생활비가 들어 있지 않습니다.'}` : '평균만큼 팔아도 남지 않습니다. 월세나 크기를 줄인 조건으로 다시 셈해 보십시오.', x.ppl ? '' : '사장님 인건비는 빼지 않았습니다. 생활비로 쓸 돈을 먼저 빼고도 남는지 보십시오.'),
    xnote([SRCN.ftc() + '.', SRCN.mafra() + `: 전국 ${c.k} 평균 매출, 재료비 ${(MAT * 100).toFixed(1)}%, 영업이익률 ${(OPM * 100).toFixed(1)}%.`, M2 + ', 평당 월세.'], '예상 매출은 2)의 평균에서 동네 경쟁에 따라 20%까지 더하거나 뺐습니다. 이 동네 가게의 실제 매출이 아니며, 그 밖의 비용은 평균 영업이익률에 맞춰 거꾸로 구했습니다.'));
  const UP = KW[c.k][1], DY = [22, 26, 30], one = st.sim == c.id ? v('sU') : EAT[c.k], mxS = Math.max(x.S * 1.5, x.be * 1.3, 1), gx = s => 60 + s / mxS * 600, stp = [100, 200, 250, 500, 1000, 2000, 5000].find(a => mxS / a <= 5.5) || 1e4, hiN = mxS * x.m - x.fx, gy = n => 14 + (hiN - n) / (hiN + x.fx) * 172;
  add(4, ['§.3 매출에 따라 남는 돈 · §.4 하루에 와야 하는 손님 · §.5 직접 계산하기'], xs(3, '매출에 따라 남는 돈' + fn('*'))
    + svg(686, 214, `<polygon points="${gx(0)},${gy(0)} ${gx(0)},${gy(-x.fx)} ${gx(x.be)},${gy(0)}" fill="#fbe3ec"/><polygon points="${gx(x.be)},${gy(0)} ${gx(mxS)},${gy(hiN)} ${gx(mxS)},${gy(0)}" fill="#e3eefc"/><line x1="${gx(0)}" x2="${gx(mxS)}" y1="${gy(0)}" y2="${gy(0)}" stroke="#94a3b8"/><line x1="${gx(0)}" y1="${gy(-x.fx)}" x2="${gx(mxS)}" y2="${gy(hiN)}" stroke="${xB}" stroke-width="3"/><circle cx="${gx(x.be)}" cy="${gy(0)}" r="6" fill="#fff" stroke="${xP}" stroke-width="3"/>${T(gx(x.be) + 10, gy(0) + 20, `손해 안 보는 매출 ${f(x.be)}만원`, 13, xP, 700)}<circle cx="${gx(x.S)}" cy="${gy(x.N)}" r="6" fill="${xN}"/>${T(gx(x.S) - 10, gy(x.N) - 10, `예상 매출 ${f(x.S)}만원`, 13, xN, 700, 'end')}${T(54, gy(0) + 4, '0', 11.5, '#64748b', 400, 'end')}${T(54, gy(-x.fx) + 2, '-' + f(x.fx), 11.5, '#64748b', 400, 'end')}${Array.from({ length: Math.floor(mxS / stp) + 1 }, (_, i) => T(gx(stp * i), 208, i ? f(stp * i) + '만원' : '0', 11.5, '#64748b', 400, 'middle')).join('')}`, '매출에 따라 남는 돈')
    + xt(['상황', '한 달 매출', '남는 돈', '한 해로 셈하면', '시설비를 되찾는 기간'], [['절반만 팔릴 때', .5], ['20% 덜 팔릴 때', .8], ['예상대로 팔릴 때', 1], ['20% 더 팔릴 때', 1.2]].map(a => { const n = x.S * a[1] * x.m - x.fx; return { hi: a[1] == 1, c: [a[0], f(x.S * a[1]) + '만원', net(n), net(n * 12), n > 0 ? bk(Math.ceil(x.inv0 / n)) : '<span class="wn">되찾기 어려움</span>'] }; }), [22, 18, 20, 20, 20], ['l', 'r', 'r', 'r', 'r'])
    + xs(4, '하루에 와야 하는 손님', `손해를 보지 않는 ${f(x.be)}만원 기준${fn('*')}`)
    + two(xt(['손님 한 명이 쓰는 돈', ...DY.map(d => `월 ${d}일`)], [...new Set([...UP, one])].sort((a, b) => a - b).slice(0, 5).map(u => ({ hi: u == one, c: [f(u) + '원', ...DY.map(d => f(Math.ceil(x.be * 1e4 / d / u)) + '명')] })), [40, 20, 20, 20], ['l', 'r', 'r', 'r']), `<div class="xw"><b>§.5 직접 계산하기</b><p>한 달에 꼭 나가는 돈<i></i>만원</p><p>÷ 문 여는 날<i></i>일</p><p>÷ 손님 한 명에 남는 돈<i></i>원</p><p>= 하루에 와야 하는 손님<i></i>명</p></div>`, '1.15fr 1fr')
    + res(`손님 한 명이 ${f(one)}원을 쓰고 한 달에 26일 연다면 하루에 ${f(Math.ceil(x.be * 1e4 / 26 / one))}명이 와야 합니다. ${KG(c.k)}가 가장 바쁜 ${KW[c.k][3]}에 그만큼 앉거나 가져갈 수 있는 자리인지 보십시오.`, `${x.N > 0 && x.S * .8 * x.m - x.fx < 0 ? '매출이 20%만 덜 나와도 손해로 바뀝니다. 월세처럼 줄이기 어려운 돈을 처음부터 낮추는 것이 가장 확실한 대비입니다.' : x.N > 0 ? '매출이 20% 덜 나와도 손해는 보지 않는 구조입니다. 그래도 첫 석 달은 평균보다 적게 팔린다고 보고 준비하십시오.' : '지금 조건으로는 평균보다 더 팔아야 남습니다. 평균을 넘길 까닭이 분명하지 않다면 조건을 바꾸십시오.'}`),
    xnote([], `손해 안 보는 매출 = (월세 + 그 밖의 비용${x.ppl ? ' + 인건비' : ''}) ÷ (1 - 재료비 비율${x.dl ? ' - 배달 수수료 비율' : ''}) = ${f(x.fx)}만원 ÷ ${x.m.toFixed(3)}. 손님 수는 이 값을 문 여는 날과 손님 한 명이 쓰는 돈으로 나눠 올림했습니다. 쓰는 돈은 가정한 값입니다.`));

  // 6 비교
  const ind = BR.ind[c.k], pr = BR.rows.filter(b => b[2] == c.k && payb(b) && b[3] >= 20), need = b => b[14] + shopCost(), fit0 = pr.filter(b => need(b) <= v('budget')).sort((a, b) => payb(a) - payb(b) || b[3] - a[3]), fx2 = fit0.slice(0, 7);
  if (ind) add(5, ['§.1 혼자 차리기와 프랜차이즈 · §.2 예산 안의 브랜드'], xh('프랜차이즈와 후보 비교') + xs(1, '혼자 차리기와 프랜차이즈', `${c.k} 평균${fn(1)}`)
    + xt(['항목', '혼자 차리기', '프랜차이즈 평균'], [['시설비와 창업비', won(v('fac')) + ' (넣으신 금액)', won(K[c.k][0])], ['한 달 평균 매출', f(x.c.S) + '만원 (추정)', bySize(c.k, v('py')) + ' (평당 매출로 추정)'], ['한 해 폐점률', '자료 없음', ind[2] + '%'], ['3년 생존율', c.sv + '% (전국 모든 가게)', '자료 없음'], ['메뉴와 가격', '사장님이 정함', '본사가 정함'], ['재료', '직접 고르고 삼', '본사나 정해진 곳에서 삼'], ['처음 배우는 것', '스스로 익힘', '본사가 가르침'], ['그만둘 때', '임대차 계약만 정리', '가맹 계약의 위약금까지 확인']].map(a => [`<b>${a[0]}</b>`, a[1], a[2]]), [26, 37, 37])
    + (br ? brandT(br, c) : '')
    + xs(2, '예산 안의 브랜드', `예산 ${won(v('budget'))}, 본전이 빠른 차례${fn(1)}`)
    + (fx2.length ? xt(['브랜드', '가맹점', '폐점률', '한 달 평균 매출', '창업비', '본전 기간'], fx2.map(b => ({ hi: b == br, c: [nmB(b), f(b[3]) + '곳', clo(b).toFixed(1) + '%', f(b[8] / 12) + '만원', won(b[14]), yr(payb(b))] })), [25, 12, 13, 18, 18, 14], ['l', 'r', 'r', 'r', 'r', 'r']) : `<p class="xp">본사 창업비에 보증금과 남겨 둘 돈까지 더하면 예산 안에 드는 ${c.k} 브랜드가 없습니다.</p>`)
    + res(fit0.length ? `예산 안에서 열 수 있는 ${c.k} 브랜드는 ${fit0.length}개입니다. 본전 기간만 보지 말고 폐점률이 평균 ${ind[2]}%보다 낮은지 함께 보십시오.` : `프랜차이즈로는 예산이 모자랍니다. 혼자 차리거나, 먼저 차린 시설을 넘겨받는 방법을 찾아보십시오.`, '가맹점 평균 매출은 잘되는 큰 가게까지 더한 값입니다. 본사가 알려 주는 가까운 가맹점 열 곳에 직접 전화해 물어보십시오.')
    + `<div class="xcall"><b>가맹 계약 전에 꼭 아실 것${fn(2)}</b> 정보공개서를 받은 날부터 14일(변호사나 가맹거래사의 자문을 받으면 7일)이 지나기 전에는 본사가 계약하거나 가맹금을 받을 수 없습니다. 가까운 가맹점 열 곳의 연락처도 함께 받아야 합니다. 이를 어겼거나 거짓 설명이 있었다면 계약한 날부터 4개월 안에 글로 가맹금 반환을 요구할 수 있습니다.</div>`,
    xnote([SRCN.ftc() + '. 본사가 적어 낸 숫자이며, 가맹점이 20곳보다 적거나 시설비를 적지 않은 브랜드는 뺐습니다.', '가맹사업거래의 공정화에 관한 법률 제7조, 제10조(국가법령정보센터, 2027년 1월 확인).'], '본전 기간은 창업비에서 본사 보증금을 빼고, 평균 매출의 8.7%가 남는다고 보아 나눈 값입니다. 로열티가 높으면 더 오래 걸립니다.'));
  const X = [c, ...cmp.map(find).filter(a => a && a.id != c.id)].slice(0, 3), ab = ['가', '나', '다'];
  if (X.length > 1) { const R = cmpRows().filter(a => a[1] != '프랜차이즈 폐점률'), W = X.map(() => 0), best = [...X].sort((a, b) => b.sc - a.sc)[0], rows = R.map(a => { const V0 = X.map(a[2]), b = a[4] ? Math.max(...V0) : Math.min(...V0), same = V0.every(n => n == V0[0]); return [a[1], ...V0.map((n, i) => { const wi = n == b && !same; W[i] += wi; return `<span class="${wi ? 'bw' : ''}">${n > 999 && a[2] == back ? '되찾기 어려움' : a[3](n)}</span>`; })]; }), bi = X.indexOf(best), mny = [...X].sort((a, b) => b.pf - a.pf)[0], saf = [...X].sort((a, b) => a.cr - b.cr)[0], nm = a => `${ab[X.indexOf(a)]} ${a.d[0].split(' ').pop()} ${a.k}`;
    add(5, ['§.3 후보 비교 · §.4 어디부터 가 볼까'], (ind ? '' : xh('프랜차이즈와 후보 비교')) + xs(3, '후보 비교', `같은 기준으로 견준 ${X.length}곳${fn(1)}`)
      + xt(['항목', ...X.map((a, i) => `<span style="color:${XC[i]}">${ab[i]}</span> ${a.k}<br>${esc(a.d[0])}`)], [{ hi: 1, c: ['<b>점수와 판정</b>', ...X.map(a => `<b>${a.sc}점 ${GO[judge(a)[0]][0]}</b>`)] }, ...rows], X.length > 2 ? [25, 25, 25, 25] : [30, 35, 35], ['l', 'r', 'r', 'r'])
      + xs(4, '어디부터 가 볼까' + fn('*'))
      + two(radar(X, 280) + `<p class="xl">${X.map((a, i) => `<span><i style="background:${XC[i]}"></i>${nm(a)}</span>`).join('')}</p>`, xt(['무엇이 먼저인가', '고를 곳'], [['점수가 가장 높은 곳', `<b>${nm(best)}</b> ${best.sc}점`], ['한 달에 가장 많이 남는 곳', `<b>${nm(mny)}</b> ${net(mny.pf)}`], ['문 닫는 가게가 가장 적은 곳', `<b>${nm(saf)}</b> ${(saf.cr * 100).toFixed(1)}%`], ['가장 나은 항목이 많은 곳', `<b>${nm(X[W.indexOf(Math.max(...W))])}</b> ${Math.max(...W)}개`]], [46, 54]) + res(best == c ? `보고서의 대상인 ${J(nm(c), '이가')} 점수가 가장 높습니다. 먼저 가 보시되, 나머지도 같은 날 둘러보면 차이가 잘 보입니다.` : `점수만 보면 ${J(nm(best), '이가')} 앞섭니다. ${J(nm(c), '을를')} 먼저 생각하셨다면, 점수에 없는 까닭이 무엇인지 적어 보십시오.`), '290px 1fr'),
      xnote([M1 + ', ' + M4 + ', ' + M2 + ', ' + M3 + ', ' + SRCN.nts() + ', ' + SRCN.mafra() + '.'], '파란 숫자가 줄마다 가장 나은 값입니다. 매출과 남는 돈은 모두 같은 방법으로 추정했습니다.')); }

  // 7 진단과 할 일
  const SW = swot(x, V);
  add(6, ['§.1 종합 진단 · §.2 여는 날까지 할 일'], xh('종합 진단과 할 일') + xs(1, '종합 진단 (SWOT)' + fn('*')) + `<div class="xsw">${[['강점', 'Strength', 'g'], ['약점', 'Weakness', 'b'], ['기회', 'Opportunity', 'g'], ['위협', 'Threat', 'b']].map((a, i) => `<div class="${a[2]}"><b>${a[0]} (${a[1]})</b><ul>${SW[i].map(s => `<li>${s}</li>`).join('')}</ul></div>`).join('')}</div>`
    + xs(2, '여는 날까지 할 일' + fn('*')) + `<div class="xar">${[['계약 전', '현장 확인, 서류, 월세와 기간 협상'], ['계약과 공사', '계약서, 시설 공사, 위생교육'], ['여는 주', '영업신고, 사업자등록, 확정일자'], ['연 뒤 석 달', '장부, 메뉴 정리, 단골 만들기']].map(a => `<div><b>${a[0]}</b><span>${a[1]}</span></div>`).join('')}</div>`
    + xt(['확인', '시기', '할 일', '자세한 내용'], [['계약 전', '현장에 세 번 가기', '평일 점심, 평일 저녁, 주말에 한 번씩 가서 가게 앞을 지나는 사람을 셉니다. 뒤쪽 조사표를 쓰십시오.' + fn('*')], ['계약 전', '서류 확인', '등기부등본과 건축물대장을 떼어 집주인, 빚, 용도, 위반 건축물을 확인합니다. 구청 위생과에 그 주소로 음식점 신고가 되는지 물어보십시오.' + fn('*')], ['계약과 공사', '시설 확인', `${KW[c.k][4]}를 공사 전에 확인합니다. 용량이 모자라면 늘리는 비용을 누가 낼지 계약서에 적으십시오.${fn('*')}`], ['계약과 공사', '위생교육 6시간', '음식점을 하려는 사람은 문을 열기 전에 식품위생교육 6시간을 받습니다. 조리사 면허가 있으면 받지 않아도 됩니다. 그 뒤로는 해마다 3시간입니다.' + fn(1)], ['여는 주', '건강진단', '조리하거나 나르는 사람은 사장님과 직원 모두 일을 시작하기 전에 받습니다.' + fn(1)], ['여는 주', '영업신고와 소방 확인', '구청이나 시청에 영업신고를 합니다. 지하층이 66㎡(20평)부터, 2층 위가 100㎡(30평)부터면 소방서의 안전시설 확인도 먼저 받습니다.' + fn(2)], ['여는 주', '사업자등록과 확정일자', '여는 날부터 20일 안에 세무서에 사업자등록을 합니다. 열기 전에도 됩니다. 그때 계약서에 확정일자를 함께 받으십시오.' + fn(3)], ['연 뒤 석 달', '장부와 메뉴 정리', `매일 네 가지를 적고, 한 달 뒤 가장 적게 팔린 메뉴를 뺍니다.${fn('*')}`]].map(a => ['<i class="xck"></i>', a[0], `<b>${a[1]}</b>`, a[2]]), [7, 14, 21, 58], ['c', 'l', 'l', 'l']),
    xnote(['식품위생법 제40조, 제41조와 시행규칙 제49조, 제52조.', '식품위생법 제37조, 다중이용업소의 안전관리에 관한 특별법 시행령 제2조(1층처럼 바깥과 바로 이어진 곳은 제외).', '부가가치세법 제8조, 상가건물 임대차보호법 제5조(모두 국가법령정보센터, 2027년 1월 확인).'], '시기와 순서는 저희가 정했습니다. 지역과 건물에 따라 더 필요한 서류가 있을 수 있으니 구청에 확인하십시오.'));
  const va = vis[x.key] || [], vp = pap[x.key] || [], vs = seen[x.key] || [], ckd = (b, s) => `<li><i class="xck${b ? ' on' : ''}">${b ? '✓' : ''}</i><span>${s}</span></li>`, nck = ready(x.key);
  add(6, ['§.3 계약 전 확인표 · §.4 이 동네에서 꼭 물어볼 것 · §.5 현장 조사표'], xs(3, '계약 전 확인표', `${PCK[0].length + PCK[1].length}가지 가운데 ${nck}가지 확인`)
    + two(ct('가서 볼 것') + `<ul class="xcl">${PCK[0].map((s, i) => ckd(va[i], s)).join('')}</ul>`, ct('서류와 집주인에게 확인할 것') + `<ul class="xcl">${PCK[1].map((s, i) => ckd(vp[i], `<b>${s[0]}</b> ${s[1]}`)).join('')}</ul>`, '.8fr 1.2fr')
    + xs(4, '이 동네에서 꼭 물어볼 것' + fn('*')) + xt(['물어볼 것', '묻는 까닭', '들은 답'], askP(x).map(a => [`<b>${a[0]}</b>`, a[1], '']), [26, 44, 30])
    + xs(5, '현장 조사표', '3분 동안 세고 20을 곱하면 한 시간에 지나는 사람입니다')
    + xt(['때', '지난 사람 (3분)', '한 시간으로', '옆 가게 손님 수', '느낀 점'], ['평일 낮 12시', '평일 오후 3시', '평일 저녁 6시', '주말 낮 12시', '주말 오후 3시', '주말 저녁 6시'].map((s, i) => [s, vs[i] ? esc(vs[i]) + '명' : '명', vs[i] ? f(vs[i] * 20) + '명' : '명', '명', '']), [18, 17, 15, 18, 32], ['l', 'r', 'r', 'r', 'l']).replace('class="xt', 'class="xt ln')
    + xt(['자리', '보증금', '월세', '관리비', '권리금', '크기와 층', '부동산 연락처'], [1, 2, 3].map(n => [n + '번', '', '', '', '', '', '']), [9, 14, 13, 13, 14, 16, 21]).replace('class="xt', 'class="xt ln'),
    xnote([], '물어볼 것은 이 동네의 숫자가 평균과 다른 곳을 골라 적었습니다. 빈칸은 직접 적어 쓰시는 칸입니다.'));

  // 8 맺음말
  const pr2 = (...L) => L.filter(Boolean).map(s => `<p>${s}</p>`).join(''), who = esc(t.R || '') ? esc(t.R) + '께.' : '새 가게를 준비하시는 사장님께.', gN = good.slice(0, 2), bN = bad.slice(0, 2);
  add(7, ['§.1 저희가 본 이 자리부터 §.4 첫 메뉴까지'], xh('맺음말' + fn('*')) + `<div class="xlet">${pr2(who, `앞 장들은 숫자와 표로 적었습니다. 하지만 막상 가게를 낼지 정하실 때는 숫자보다 "그래서 해도 되는가"가 더 궁금하실 것입니다. 그래서 마지막 장은 표를 내려놓고, 옆에 앉아 말씀드린다는 마음으로 적었습니다. 모두 따르실 필요는 없습니다. 지금 사정에 맞는 것부터 골라 쓰시면 됩니다.`)}
${xs(1, '저희가 본 이 자리')}${pr2(gN.length ? `먼저 좋은 점입니다. ${gN.map(a => a[2]).join(' ')} 이것만으로도 한 번 가 볼 까닭은 됩니다.` : '솔직히 말씀드리면 숫자에서 뚜렷하게 앞서는 점은 찾지 못했습니다. 그렇다면 이 동네를 고르신 사장님만의 까닭이 더 중요합니다.', bN.length ? `조심할 점도 있습니다. ${bN.map(a => a[2]).join(' ')} <b>이 부분이 풀리지 않으면 자리가 마음에 들어도 한 번 더 미루시기를 권합니다.</b>` : '크게 걸리는 숫자는 없었습니다. 그러나 숫자가 좋다는 것은 남들도 눈여겨본다는 뜻입니다. 좋은 자리일수록 월세와 권리금이 높게 불릴 수 있으니 서두르지 마십시오.', same500.length ? `500m 안에 ${c.k == '카페' ? '카페가' : J(c.k, '을를') + ' 파는 집이'} ${f(same500.length)}곳 있습니다.${fn(1)} 손님은 새로 생긴 집을 한 번은 와 봅니다. 두 번째로 오게 하려면 그 집들과 다른 한 가지가 있어야 합니다. 맛이 아니어도 됩니다. 빨리 나온다, 혼자 먹기 편하다, 늦게까지 연다처럼 손님이 한마디로 말할 수 있으면 충분합니다.` : `500m 안에 ${c.k == '카페' ? '카페가' : J(c.k, '을를') + ' 파는 집이'} 없습니다.${fn(1)} 기회일 수도 있고, 먼저 열었던 집이 버티지 못했다는 뜻일 수도 있습니다. 부동산에 예전에 어떤 가게가 있었는지 꼭 물어보십시오.`)}
${xs(2, '계약은 세 번 가 본 뒤에 하십시오')}${pr2('마음에 드는 자리를 보면 다른 사람이 먼저 가져갈까 봐 조급해집니다. 그래도 평일 점심, 평일 저녁, 주말에 한 번씩은 꼭 가 보십시오. 같은 길이라도 시간에 따라 전혀 다른 동네가 됩니다. 앞 가게가 왜 나갔는지는 집주인과 옆 가게에 따로 물어보고, 두 사람의 말이 다르면 옆 가게의 말을 더 무겁게 들으십시오.', `월세는 적힌 값이 끝이 아닙니다. ${r[7] > AV.v ? `이 상권은 작은 상가의 ${r[7]}%가 비어 있으니 월세를 깎거나, 공사하는 한두 달은 월세를 받지 않는 조건을 이야기해 볼 만합니다.` : '빈자리가 적은 상권이라 월세를 크게 깎기는 어려울 수 있습니다. 대신 공사하는 동안의 월세와 원상 복구 범위를 이야기해 보십시오.'} 말로 들은 조건은 모두 계약서의 특약에 적어야 남습니다.`)}
${xs(3, '시설비는 나중에 더 쓸 수 있습니다')}${pr2(`처음에는 가게를 예쁘게 꾸미고 싶은 마음이 큽니다. 하지만 시설에 쓴 돈은 그만둘 때 거의 돌려받지 못합니다. 처음에는 손님이 보는 곳과 음식 맛에 바로 닿는 곳에만 쓰시고, 나머지는 장사가 되는 것을 보고 고치셔도 늦지 않습니다. 남겨 둘 돈 ${won(v('keep'))}은 공사비가 넘쳐도 건드리지 마십시오. 이 돈이 첫 겨울을 나게 해 줍니다.`)}
${xs(4, '첫 메뉴는 적게 시작하십시오')}${pr2(`불안하면 메뉴를 늘리기 쉽습니다. 그러나 메뉴가 많으면 재료가 버려지고, 나오는 시간이 길어지고, 손님은 무엇이 맛있는 집인지 알 수 없습니다. ${KW[c.k][0]} 한 달 뒤에 가장 적게 팔린 것을 빼고, 손님이 자주 찾는 것을 넣으시면 됩니다.`)}</div>`,
    xnote([M1 + ' 집계로, 앞의 업종과 경쟁 분석에 있는 값입니다.'], '맺음말의 권고는 모두 저희 의견입니다. 사장님의 경험과 다르면 사장님의 판단이 먼저입니다.'));
  add(7, ['§.5 단골부터 §.10 마지막 말씀까지'], `<div class="xlet">${xs(5, '단골은 두 번째 방문에서 만들어집니다')}${pr2(`처음 온 손님은 새 간판이 궁금해서 올 수 있습니다. 가게를 살리는 것은 두 번째로 오는 손님입니다. 얼굴을 알아보고 "지난번처럼 해 드릴까요?" 하고 한마디 건네 보십시오. 계산대 옆에 작은 공책을 두고 자주 오시는 분이 무엇을 드셨는지 적어 두는 것도 좋습니다. 할인권보다 돈이 덜 들고 오래 기억됩니다.`)}
${xs(6, '배달은 직접 시켜 본 뒤에 여십시오')}${pr2(`배달을 열기 전에 포장한 음식을 30분쯤 두었다가 드셔 보십시오. ${KW[c.k][2]} 확인하시면 됩니다. 그리고 한 건을 팔았을 때 얼마가 남는지 꼭 따로 적어 보십시오. 음식값에서 재료비, 용기값, 중개 수수료, 결제 수수료, 배달비를 차례로 빼면 됩니다. 많이 팔려도 남는 돈이 없다면 할인을 늘리기 전에 묶음 메뉴와 최소 주문 금액부터 고치십시오.`)}
${xs(7, '돈은 매일 네 가지만 적으십시오')}${pr2(`이 보고서에서 가장 기억하셨으면 하는 숫자는 <b>한 달 ${f(x.be)}만원</b>입니다. 이만큼 팔아야 비로소 손해를 보지 않습니다. 26일을 연다면 하루에 ${f(x.be / 26)}만원입니다. 매일 밤 이 숫자와 견줘 보십시오.`)}
${xt(['매일 적을 것', '왜 필요한가', '한 달 뒤 할 일'], [['<b>시간대별 손님 수</b>', '바쁜 시간과 빈 시간이 보입니다.', '문 여는 시간과 쉬는 날을 정합니다.'], ['<b>메뉴별 판매량</b>', '남길 메뉴와 뺄 메뉴가 보입니다.', '가장 적게 팔린 메뉴를 뺍니다.'], ['<b>버린 재료</b>', '새는 돈이 보입니다.', '장 보는 양을 줄입니다.'], ['<b>매장과 배달 매출</b>', '어느 쪽에서 남는지 보입니다.', '힘을 쏟을 쪽을 정합니다.']], [26, 37, 37])}
${xs(8, '첫 석 달은 이렇게 보내 보십시오')}${xt(['시기', '가장 중요한 한 가지', '스스로 물어볼 것'], [['<b>첫 주</b>', '사고 없이 여는 것. 지인보다 모르는 손님의 표정을 보십시오.', '지금 점검을 받아도 괜찮은가?'], ['<b>2~4주</b>', `대표 메뉴의 맛을 고르게 하는 것. ${KW[c.k][3]}의 속도를 재십시오.`, '언제 와도 같은 맛이 나는가?'], ['<b>두 달째</b>', '다시 오는 손님을 만드는 것', '이번 주에 두 번 온 손님이 몇 명인가?'], ['<b>석 달째</b>', `한 달 ${f(x.be)}만원을 넘기는 것`, '가장 많이 남는 메뉴는 무엇인가?']], [14, 50, 36])}
${xs(9, '이 보고서가 답하지 못한 것')}${pr2('솔직하게 말씀드립니다. 저희가 본 것은 공개된 자료입니다. 그 자리 앞을 하루에 몇 명이 지나는지, 부르는 월세와 권리금이 얼마인지, 사장님의 음식이 어떤 맛인지는 알지 못합니다. 직접 보고 세신 것이 이 보고서의 어떤 표보다 값진 자료입니다. 그 결과가 저희 의견과 다르면 사장님이 보신 것을 믿으십시오.')}
${xs(10, '마지막으로 드리는 말씀')}${pr2(`열지 않기로 정하시는 것도 좋은 결정입니다. 지금 미루셔도 자리는 또 나옵니다. 그래도 해 보겠다는 마음이 서시면, 그때는 숫자보다 사장님의 몸을 먼저 챙기십시오. 쉬는 날을 정해 두고 지키는 것도 장사의 일부입니다. ${sh} 사람들이 ${J(c.k, '을를')} 떠올릴 때 가장 먼저 생각나는 집이 되시기를, 온 마음으로 응원합니다.`)}<p class="xsg">${PNOW()}<br><b>상권분석 드림</b></p></div>`,
    xnote([], `시기와 방법은 저희 의견입니다. 한 달 ${f(x.be)}만원은 앞의 돈과 손익 분석에서 구한 값이며, 사장님 인건비는 ${x.ppl ? '들어 있습니다' : '들어 있지 않습니다'}. 세금은 세무서나 세무사에게 확인하십시오.`));

  // 부록
  const rows2 = (L) => xt(null, L.map(a => [a[0], `<b>${a[1]}</b>`]), [58, 42], ['l', 'r']), farr = same1k.slice(0, 44), h1 = farr.slice(0, 22), h2 = farr.slice(22);
  add(8, ['부록 1. 원본 값'], xs0('1. 동네 값', '공식자료에서 받은 값 그대로') + two(rows2([['동네', esc(x.key)], ['음식 가게(상가정보)', f(r[1]) + '곳'], ['영업 중 음식점(인허가)', f(r[3]) + '곳'], ['석 달 동안 폐업', f(r[4]) + '곳'], ['사장이 바뀐 곳', f(r[9]) + '곳'], ['주민등록 인구', f(r[2]) + '명'], ['평당 월세', r[6] + '만원'], ['공실률', r[7] + '%'], ['임대 상권', r[12] ? '땅값으로 추정' : esc(rname)]]), rows2([...KS.map((k, i) => [k + ' 가게', f(r[8][i]) + '곳']), ['상가 매매 평당 가운데 값', o.sell ? f(o.sell[0]) + '만원' : '자료 없음'], ['아파트 세대', o.ppl?.[3] ? f(o.ppl[3]) + '세대' : '자료 없음']]))
    + (farr.length ? xs0(`2. 가까운 ${KG(c.k)} ${farr.length}곳`, '1km 안, 가까운 차례') + two(...[h1, h2].map(L => L.length ? xt(['상호', '거리', '허가', '크기'], L.map(s => [esc(s[3].length > 13 ? s[3].slice(0, 12) + '…' : s[3]), f(s[7]) + 'm', s[4] || '', s[5] ? f(s[5] / PY) + '평' : '']), [49, 18, 17, 16], ['l', 'r', 'r', 'r']).replace('class="xt', 'class="xt sm') : '')) : ''),
    xnote([M1 + ', ' + M3 + ', ' + M4 + ', ' + M2 + '.'], ''));
  add(8, ['부록 2. 숫자를 구한 방법 · 부록 3. 자료를 만든 곳'], xs0('3. 앞쪽 숫자가 나온 방법', '공식자료를 그대로 쓴 값과 저희가 셈한 값') + xt(['항목', '값', '구분', '어떻게 구했나'], [['500m 안 음식 가게', f(N5) + '곳', 1, '동네 음식 가게들의 한가운데에서 직선거리로 셈. 폐업한 곳은 뺌'], [`${c.k} 한 곳에 사람`, f(c.per) + '명', 0, c.z.real ? `점심과 저녁에 있는 사람 ${f(c.z.m)}명${c.z.lab ? '(' + esc(c.z.lab) + ')' : ''} ÷ 그 안의 ${KG(c.k)}` : `1km 안 주민 × ${c.z.t.toFixed(2)}(식사 때 모이는 정도 추정) ÷ 1km 안 동네의 ${KG(c.k)}`], ['석 달 폐업 비율', (c.cr * 100).toFixed(1) + '%', 1, `${r[4]} ÷ (${f(r[3])} + ${r[4]})`], ['예상 월세', f(c.rent) + '만원', 1, `평당 ${r[6]}만원 × ${py}평. 상권 평균이며 실제 계약 금액이 아님`], ['예상 월매출', f(c.S) + '만원', 0, `전국 ${c.k} 평균 ${f(K[c.k][1])}만원 ÷ 12달에 동네 경쟁을 20%까지 더하거나 뺌`], ['재료비 비율', (x.mt * 100).toFixed(1) + '%', x.mine ? 0 : 1, x.mine ? '손익 계산 화면에서 정한 값' : '외식업 전국 평균'], ['그 밖의 비용', f(x.etc) + '만원', 0, '전국 평균 영업이익률 8.7%가 되도록 거꾸로 구함. 대출 이자가 있으면 더함'], ['손해 안 보는 매출', f(x.be) + '만원', 0, `${f(x.fx)} ÷ ${x.m.toFixed(3)}`], ['시설비를 되찾는 기간', bk(x.pay), 0, `${won(x.inv0)} ÷ 한 달에 남는 돈 ${f(x.N)}만원`], ['3년 생존율', c.sv + '%', 1, `국세청이 낸 전국 ${c.k} 값. 이 동네의 값이 아님`], ['점수', c.sc + '점', 0, '손님 25, 경쟁 15, 월세 20, 창업비 15, 생존 15, 현장 10점'], ['Go, Watch, Skip', GO[jd][0], 0, '70점부터 Go, 45점부터 Watch. 예산을 넘거나 월세가 매출의 15%를 넘으면 Skip'], ['환산보증금', won(conv), 1, `보증금 ${won(v('dep'))} + 월세 ${f(c.rent)}만원 × 100`]].map(a => [a[0], `<b>${a[1]}</b>`, a[2] ? '<b class="gd">공식자료 활용</b>' : '<b class="wn">분석</b>', a[3]]), [20, 15, 16, 49], ['l', 'r', 'c', 'l'])
    + xs0('4. 자료를 만든 곳', '') + xt(['자료', '만든 곳', '기준'], [['상가(상권)정보', '소상공인시장진흥공단', DB.gen.slice(0, 4) + '년 ' + +DB.gen.slice(4) + '월'], ['상업용부동산 임대동향조사', '한국부동산원', DB.q.slice(0, 4) + '년 ' + +DB.q.slice(4) + '분기'], ['음식점 인허가와 폐업', '식품의약품안전처 식품안전나라', DB.made.slice(0, 10)], ['주민등록 인구', '행정안전부', o.ppl ? o.ppl[0].slice(0, 4) + '년 ' + +o.ppl[0].slice(4) + '월' : ''], ...(x.pp ? [['시간대별 사람 수', { s4u: '대구광역시', seoul: '서울특별시·KT', busan: '부산광역시' }[x.pp[3]], x.pp[4].slice(0, 4) + '년 ' + +x.pp[4].slice(4) + '월부터 열두 달']] : []), ...(x.sale ? [['상권분석서비스 추정매출', '서울특별시', x.sale[6].at(-1)[0].slice(0, 4) + '년 ' + x.sale[6].at(-1)[0][4] + '분기']] : []), ['상업업무용 부동산 실거래가', '국토교통부', '최근 1년'], ['외식업체 경영실태조사', '농림축산식품부', '2024년'], ['생활업종 생존율', '국세청', '2023년'], ['가맹사업 정보공개서', '공정거래위원회', (BR.yr || 2025) + '년'], ['행정구역 경계', '통계청 SGIS', '2026년 10월'], ['법령', '법제처 국가법령정보센터', '2027년 1월 확인']], [40, 36, 24], ['l', 'l', 'r']).replace('class="xt', 'class="xt sm'),
    xnote([], '이 보고서는 공개된 자료로 만든 참고 자료입니다. 매출과 남는 돈은 평균에서 추정한 값이며 결과를 약속하지 않습니다.'));
  return P;
}
const xs0 = (t, s) => `<h3 class="xs x0">${t}<small>${s}</small></h3>`;
const bestI = (c, hi) => c.pt.map((p, i) => [p / PM[i], i]).slice(0, 5).sort((a, b) => hi ? b[0] - a[0] : a[0] - b[0])[0][1];
// 전체를 100으로 둔 긴 막대와 이름
function share(L, tot, F = n => f(n) + '곳') {
  L = L.filter(a => a[1] > 0); let p = 0;
  return svg(686, 34, L.map(a => { const q = a[1] / tot * 686, s = `<rect x="${p.toFixed(1)}" y="0" width="${Math.max(1, q - 1.5).toFixed(1)}" height="32" fill="${a[2]}"/>` + (q > 44 ? T(p + q / 2, 21, pc(a[1], tot, 0), 13, /^#(c|d|9c)/.test(a[2]) ? xN : '#fff', 700, 'middle') : ''); p += q; return s; }).join(''), L.map(a => a[0] + ' ' + pc(a[1], tot)).join(', ')) + `<p class="xl l">${L.map(a => `<span><i style="background:${a[2]}"></i>${a[0]} <b>${F(a[1])}</b></span>`).join('')}</p>`;
}
// 같은 시·도 안에서 몇 번째인지
function rankT(x) {
  const L = D.filter(d => regOf(d[0]) == x.reg), rk = (g, up) => { const a = g(x.r); return 1 + L.filter(d => up ? g(d) > a : g(d) < a).length; }, n = L.length, W = (g, up) => `${f(rk(g, up))}위`, nr = !x.rk.includes('>') ? `${x.reg} 평균 값` : '';
  return ct(`${x.reg}의 후보 동네 ${f(n)}곳 가운데`) + xt(['항목', '값', '순위'], [['음식 가게 수', f(x.r[1]) + '곳', W(d => d[1], 1) + ' (많은 차례)'], ['주민 수', f(x.r[2]) + '명', W(d => d[2], 1) + ' (많은 차례)'], ['점심·저녁에 있는 사람', f(Math.round(x.c.z.m / 100) * 100) + '명', W(d => Z.get(d).m, 1) + ' (많은 차례)'], ['새벽보다 모이는 정도', x.c.z.t.toFixed(1) + '배', W(d => +Z.get(d).t.toFixed(2), 1) + ' (많은 차례)'], ['평당 월세', x.r[6].toFixed(1) + '만원', nr || W(d => d[6], 0) + ' (싼 차례)'], ['빈 상가', x.r[7] + '%', nr || W(d => d[7], 0) + ' (적은 차례)'], ['석 달 폐업 비율', (x.c.cr * 100).toFixed(1) + '%', W(d => d[4] / (d[3] + d[4]), 0) + ' (적은 차례)']], [42, 24, 34], ['l', 'r', 'r']);
}
function custom(k, yo, ol, kid) {
  const o = ol > .33 ? 1 : 0, y = yo > .3 ? 1 : 0;
  if (o) return { 카페: '어르신이 많은 동네입니다. 앉기 편한 의자와 달지 않은 음료, 쉬운 메뉴판이 도움이 됩니다.', 한식: '어르신이 많은 동네입니다. 싱겁고 부드러운 메뉴와 이른 점심 시간을 함께 준비하십시오.' }[k] || `어르신이 많은 동네입니다. ${J(k, '은는')} 젊은 손님이 더 자주 찾는 업종이라 배달 거리 안에 젊은 동네가 있는지도 보십시오.`;
  if (y) return { 카페: '20대와 30대가 많은 동네입니다. 사진이 잘 나오는 메뉴 하나와 콘센트가 있는 자리가 힘을 냅니다.', 한식: '20대와 30대가 많은 동네입니다. 혼자 먹기 편한 자리와 1인분 주문을 반갑게 받으십시오.' }[k] || '20대와 30대가 많은 동네입니다. 혼자 먹기 편한 자리와 배달앱 사진에 힘을 쓰십시오.';
  return kid > .18 ? '아이가 있는 집이 많은 동네입니다. 맵지 않은 메뉴와 유모차가 들어올 자리를 챙기십시오.' : '어느 한 나이대로 쏠리지 않은 동네입니다. 대표 메뉴를 분명히 하고 시간대마다 오는 손님을 보고 맞추십시오.';
}
// 상가임대차보호법 시행령 제2조의 지역별 기준(보증금 + 월세 100배, 만원)
function capOf(k) {
  const [r, g = ''] = k.split(' '), gun = /군$/.test(g);
  if (r == '서울') return ['9억원', 90000]; if (r == '부산') return ['6억 9천만원', 69000]; if (r == '세종') return ['5억 4천만원', 54000];
  if (r == '대구' || r == '대전' || r == '울산') return gun ? ['3억 7천만원', 37000] : ['5억 4천만원', 54000];
  if (r == '광주·전남') return /^(동구|서구|남구|북구|광산구)$/.test(g) ? ['5억 4천만원', 54000] : ['3억 7천만원', 37000];
  if (r == '경기' || r == '인천') return ['3억 7천만원에서 6억 9천만원 사이', 0];
  return ['3억 7천만원', 37000];
}
function swot(x, V) {
  const { c, r, sh } = x, S = [], W = [], O = [], H = [], g = Object.fromEntries(V.map(a => [a[0], a[1]])), h = x.pp?.[0], A = x.o.ppl?.[1], tA = A ? sum(A, a => a) : 1, same = x.n500.filter(s => s[0] == K[c.k][3]).length;
  g['예산'] > 0 ? S.push(`예산 안에서 열 수 있고 ${won(v('budget') - c.tot)}이 남음`) : W.push(`예산보다 ${won(c.tot - v('budget'))} 더 듦`);
  x.rent / x.S <= .1 ? S.push(`월세가 예상 매출의 ${pc(x.rent, x.S)}로 가벼움`) : W.push(`월세가 예상 매출의 ${pc(x.rent, x.S)}로 무거움`);
  x.N > 0 ? S.push(`평균만큼 팔면 한 달에 ${won(x.N)} 남음`) : W.push('평균만큼 팔아도 남지 않음');
  if (x.N > 0 && x.pay > 24) W.push(`시설비를 되찾는 데 ${bk(x.pay)} 걸림`);
  if (!x.ppl) W.push('남는 돈에서 사장님 인건비를 아직 빼지 않음');
  c.lone ? H.push(`같은 업종이 ${c.n ? f(c.n) + '곳뿐이라' : '없어'} 찾는 손님이 있는지 확인이 필요함`) : c.ix >= 1 ? O.push(`${c.k} 한 곳에 돌아가는 사람이 ${c.z.base}의 ${c.ix.toFixed(1)}배`) : H.push(`${KG(c.k)}가 모이는 사람에 견줘 많음 (한 곳에 평균의 ${c.ix.toFixed(1)}배)`);
  if (h && g['낮 손님'] > 0) O.push('점심에 밖에서 사람이 들어오는 동네'); if (h && g['낮 손님'] < 0) H.push('낮에 사람이 빠져나가는 동네');
  if (A && (A[1] + A[2]) / tA > .28) O.push(`20대와 30대 주민이 ${pc(A[1] + A[2], tA, 0)}`);
  if (x.o.ppl?.[3] > 3000) O.push(`아파트 ${f(x.o.ppl[3])}세대의 가족 손님과 배달`);
  r[7] > AV.v ? O.push(`빈 상가가 ${r[7]}%로 많아 월세를 깎아 볼 여지`) : H.push(`빈 상가가 ${r[7]}%로 적어 좋은 자리를 구하기 어려움`);
  c.cr > mc(c.d) * 1.05 ? H.push(`석 달 폐업 비율 ${(c.cr * 100).toFixed(1)}%로 지역 평균보다 높음`) : c.cr < mc(c.d) * .95 && O.push(`석 달 폐업 비율 ${(c.cr * 100).toFixed(1)}%로 지역 평균보다 낮음`);
  if (same) H.push(`500m 안에 이미 자리 잡은 ${KG(c.k)} ${f(same)}곳`);
  if (few(c)) H.push(`음식 가게가 ${f(r[1])}곳뿐이라 찾아오는 손님이 적을 수 있음`);
  if (H.length < 2) H.push(`전국 ${KG(c.k)}의 ${(100 - c.sv).toFixed(0)}%가 3년 안에 문을 닫음`); if (S.length < 2) S.push('자리와 크기를 아직 고를 수 있음'); if (W.length < 2) W.push('아직 단골과 후기가 없음'); if (O.length < 2) O.push('현장 확인으로 점수를 더 올릴 수 있음');
  return [S, W, O, H].map(a => a.slice(0, 4));
}
function askP(x) {
  const r = x.r, cr = x.c.cr, h = x.pp?.[0], Q = [];
  if (r[7] > AV.v * 1.2) Q.push(['빈 상가가 왜 많은지', `작은 상가의 ${r[7]}%가 비어 있습니다. 전국 평균은 ${AV.v}%입니다.`]);
  if (cr > mc(r) * 1.2) Q.push(['왜 자주 문을 닫는지', `석 달 동안 음식점 ${(cr * 100).toFixed(1)}%가 닫았습니다. ${regOf(r[0])} 평균은 ${(mc(r) * 100).toFixed(1)}%입니다.`]);
  if (r[6] > AV.r * 1.2) Q.push(['월세가 비싼 까닭', `평당 ${r[6].toFixed(1)}만원으로 전국 평균 ${AV.r}만원보다 비쌉니다.`]);
  if (x.c.z.all < x.c.z.aAll * .8) Q.push(['손님을 얼마나 나눠 갖는지', `음식 가게 한 곳에 돌아가는 사람이 ${f(x.c.z.all)}명으로 ${x.c.z.base} ${f(x.c.z.aAll)}명보다 적습니다.`]);
  if (h && Math.max(h[18], h[19], h[20]) < h[12] * .8) Q.push(['저녁에도 손님이 있는지', '점심보다 저녁에 사람이 크게 줄어드는 동네입니다.']);
  for (const a of [['앞 가게가 왜 나갔는지', '집주인의 말과 옆 가게의 말이 같은지 견줍니다.'], ['배달이 얼마나 되는지', '저녁 6시에 배달 오토바이가 얼마나 서는지 봅니다.'], ['곧 생길 가게가 있는지', '공사 중인 상가에 어떤 가게가 들어오는지 묻습니다.'], ['손님이 줄어드는 달', '방학이나 휴가철에 얼마나 주는지 묻습니다.'], ['관리비에 무엇이 드는지', '월세가 싸도 관리비가 비싼 건물이 있습니다.']]) if (Q.length < 5) Q.push(a);
  return Q.slice(0, 5);
}
// 고른 브랜드 한 곳의 숫자
function brandT(b, c) {
  const L = b[16]?.law, s = L && L[0] + L[1] + L[2];
  return ct(`고르신 브랜드 ${nmB(b)}`, esc(b[1])) + xt(['가맹점', '새로 연 곳', '폐점률', '한 달 평균 매출', '창업비', '최근 3년 법 위반'], [[f(b[3]) + '곳', f(b[4]) + '곳', clo(b).toFixed(1) + '%', b[8] ? f(b[8] / 12) + '만원' : '자료 없음', b[14] ? won(b[14]) : '자료 없음', L ? (s ? f(s) + '번' : '없음') : '자료 없음']], [14, 15, 14, 21, 19, 17], ['r', 'r', 'r', 'r', 'r', 'r']);
}

// ── 엮기 ──
function paperCover(x) {
  const t = store.get('ppt') || {}, { c } = x;
  return `<div class="xcv"><div class="xct"><span>LOCATION &amp; STARTUP STRATEGY REPORT</span><span>창업 검토 보고서</span></div><div class="xcm">${EMB(126, xN, '#7db0ee')}<div class="nm">${c.k}, ${esc(x.dn)}</div><h1>${t.T ? esc(t.T) : '상권·입지 및<br>창업 검토 보고서'}</h1><p>${esc(SIDO[x.reg] || x.reg)} ${esc(x.dn)}</p></div>
<div class="xci">${PIC.map(a => `<div><svg width="38" height="38" viewBox="0 0 32 32" fill="none" stroke="${xB}" stroke-width="1.8" stroke-linecap="round" stroke-linejoin="round">${a[1]}</svg><span>${a[0]}</span></div>`).join('')}</div>
<table class="xcb">${[['받는 분', t.R ? esc(t.R) : '창업을 준비하시는 분'], ['검토한 가게', `${c.k}, ${st.how == 'fr' ? '프랜차이즈' : '혼자 차리기'}, ${v('py')}평, 예산 ${won(v('budget'))}`], ['작성일', PNOW()], ['활용 자료', '소상공인시장진흥공단, 한국부동산원, 식품안전나라, 행정안전부, 국토교통부, 국세청, 공정거래위원회, 법제처']].map(a => `<tr><th>${a[0]}</th><td>${a[1]}</td></tr>`).join('')}</table><div class="xcf">${EMB(34, '#fff', '#7db0ee')}<b>상권분석</b></div></div>`;
}
function paperBuild(x) {
  const on = paperOn(), P = pagesOf(x).filter(p => !p.ch || on[p.ch]), CHS = [...new Set(P.map(p => p.ch))], no = h => h == 8 ? '' : CHS.indexOf(h) + 1, N = P.length + 2, title = (store.get('ppt') || {}).T || '상권·입지 및 창업 검토 보고서';
  const line = (a, n, k) => `<button class="${k}" data-ppj="${n}"><span>${a}</span><i></i><b>${n}</b></button>`, pn = P.map((_, i) => i + 3);
  const toc = `<h2 class="xto">목차</h2>${CHS.map(h => { const I = P.map((p, i) => [p, i]).filter(a => a[0].ch == h); return line(h == 8 ? '부록. 원본 값과 산출 근거' : `${no(h)}. ${PCH[h]}`, pn[I[0][1]], 't1') + I.map(([p, i]) => line(p.toc[0].replaceAll('§', no(h)), pn[i], 't2')).join(''); }).join('')}
<h3 class="xs" style="margin-top:22px">보는 방법</h3>${xt(['표시', '구분', '뜻'], [['<b class="gd">1) 2) 3)</b>', '<b class="gd">공식자료 활용</b>', '공공기관이 공개한 값과 안내, 또는 그 값으로 산출한 숫자입니다. 같은 번호의 출처가 쪽 아래에 있습니다.'], ['<b class="wn">*</b>', '<b class="wn">분석</b>', '공식자료를 보고 저희가 해석하거나 권하는 내용입니다. 실제와 다를 수 있습니다.']], [13, 19, 68])}`;
  const ft = n => `<footer><span>${esc(title)} | ${c0(x)}</span><b>${n} / ${N}</b></footer>`;
  const pgs = [`<article class="pg xc0">${paperCover(x)}</article>`, `<article class="pg"><div class="xbody">${toc}</div>${ft(2)}</article>`, ...P.map((p, i) => { const tab = p.ch == 8 ? `<div class="xap"><b>부록</b><span>원본 값과 산출 근거</span></div>` : `<div class="xtb" style="grid-template-columns:repeat(${CHS.filter(h => h < 8).length},1fr)">${CHS.filter(h => h < 8).map(h => `<button class="${h == p.ch ? 'on' : ''}" data-ppj="${pn[P.findIndex(a => a.ch == h)]}">${PTB[h]}</button>`).join('')}</div>`; return `<article class="pg${i + 3 >= DIM ? ' dim' : ''}">${tab}<div class="xbody">${p.b.replaceAll('§', no(p.ch))}</div>${p.n}${i + 3 >= DIM ? '<p class="dmx">흐리게 가려 둔 쪽이에요</p>' : ''}${ft(i + 3)}</article>`; })];
  return shrink(pgs);
}
const DIM = 5;  // 이 쪽부터 화면에서만 흐리게(1/2 사용자). 인쇄와 PDF는 또렷하게
const c0 = x => `${x.c.k}, ${esc(x.dn)}`;
// 글이 아래 설명과 겹치는 쪽은 겹치지 않을 만큼 조금 줄임
function shrink(L) {
  const e = document.createElement('div'); e.className = 'xmz'; e.innerHTML = L.join(''); document.body.append(e);
  st.ppo = []; [...e.children].forEach((g, i) => { const b = g.querySelector('.xbody'); if (!b) return; const end = (g.querySelector('.xn') || g.querySelector('footer')).offsetTop - 8, top = b.offsetTop; let z = 1; while (z > .7 && b.offsetTop + b.getBoundingClientRect().height > end) { z -= .02; b.style.zoom = z.toFixed(2); } st.ppo.push([i + 1, +z.toFixed(2), Math.round(end - top - b.getBoundingClientRect().height)]); });
  const o = [...e.children].map(g => g.outerHTML); e.remove(); return o;
}

// ── 화면 ──
function paperPick() { return find(st.pp) || find(st.cur) || st.best || find(cmp[0]); }
function paper() {
  const c = paperPick(), on = paperOn();
  if (!c) { $('pcol').innerHTML = ''; $('pv').innerHTML = '<div class="empty"><b>보고서로 만들 가게가 없어요</b>조건 정하기에서 지역이나 업종을 넓혀 보세요.</div>'; return; }
  st.pp = c.id;
  const O = [...new Set([c.id, st.cur, ...cmp, ...(st.topL || [])])].map(find).filter(Boolean).slice(0, 12), t = store.get('ppt') || {};
  $('pcol').innerHTML = `<label class="pf">보고서로 만들 가게<select id="ppc">${O.map(o => `<option value="${esc(o.id)}"${o.id == c.id ? ' selected' : ''}>${o.k}, ${o.d[0]}</option>`).join('')}</select></label>
<div class="pf">넣을 내용<div class="pcs">${PCH.map((x, i) => `<label class="pck"><input type="checkbox" class="ppk" data-i="${i}"${on[i] || !i ? ' checked' : ''}${i ? '' : ' disabled'}><span>${x}</span></label>`).join('')}</div></div>
<label class="pf">받는 분<input id="ppR" maxlength="20" value="${esc(t.R || '')}" placeholder="창업을 준비하시는 분"></label>
<label class="pf">제목<input id="ppT" maxlength="30" value="${esc(t.T || '')}" placeholder="상권·입지 및 창업 검토 보고서"></label>
<label class="pf">메모<textarea id="ppM" maxlength="220" rows="2" placeholder="판정과 점수 쪽에 함께 실려요">${esc(t.M || '')}</textarea></label>
<button class="btn btn-point" id="ppP">인쇄하거나 PDF로 저장</button><p class="note">인쇄 창의 프린터 칸에서 "PDF로 저장"을 고르면 파일로 남아요.</p>`;
  paperDraw();
}
async function paperDraw() {
  const c = paperPick(); if (!c) return;
  const q = st.ppq = {}; if (!st.ppL || st.ppX != c.id) { st.ppL = null; $('pv').innerHTML = '<div class="empty"><b>보고서를 만드는 중이에요</b>둘레 가게와 월세, 폐업 기록을 모으고 있어요.</div>'; }
  let L; try { const x = await paperData(c); if (q != st.ppq) return; L = paperBuild(x); } catch (e) { if (q == st.ppq) $('pv').innerHTML = `<div class="empty"><b>보고서를 만들지 못했어요</b>${e.code ? why(e) : '잠시 뒤 다시 열어 주세요.'}</div>`; if (!e.code) setTimeout(() => { throw e; }); return; }
  st.ppX = c.id; st.ppL = L; st.ppn = L.length; st.ppi = Math.min(st.ppi || 0, L.length - 1);
  if (cur == 'paper') { paperFit(); side(); }
}
// 미리 보기 크기: 칸에 들어가는 만큼 한 장이나 두 장씩 나란히
function paperFit() {
  const col = $('pcol'), pv = $('pv'); if (!col.firstChild) return;
  const ph = phone(), vb = pv.closest('.vb'), W = 794, H = 1123;
  col.style.zoom = 1;
  const room = vb.parentNode.getBoundingClientRect().bottom - vb.getBoundingClientRect().top - 4;
  if (!ph) { let z = Math.min(1.15, Math.max(1, innerHeight / 700)); for (; z > .7; z -= .04) { col.style.zoom = z; if (col.getBoundingClientRect().height <= room) break; } }
  if (!st.ppL) return;
  const bw = pv.clientWidth, bh = ph ? 1e4 : room - 46;
  const two2 = !ph && st.ppn > 1 && (bw - 18) / 2 >= W * bh / H * .8, s = Math.min(bh / H, (two2 ? (bw - 18) / 2 : bw) / W), n = two2 ? 2 : 1;
  st.pps = n; st.ppi = Math.floor((st.ppi || 0) / n) * n;
  const B = (d, l, off) => `<button class="btn" data-ppi="${d}"${off ? ' disabled' : ''}>${l}</button>`;
  pv.innerHTML = `<div class="pvs">${st.ppL.slice(st.ppi, st.ppi + n).map(h => `<div class="pw" style="width:${Math.floor(W * s)}px;height:${Math.floor(H * s)}px"><div style="transform:scale(${s})">${h}</div></div>`).join('')}</div>${st.ppn > n ? `<div class="pgr">${B(-n, '앞 쪽', !st.ppi)}<span class="num">${st.ppi + 1}${n > 1 && st.ppi + 2 <= st.ppn ? '~' + (st.ppi + 2) : ''} / ${st.ppn}쪽</span>${B(n, '다음 쪽', st.ppi + n >= st.ppn)}</div>` : ''}`;
}
function paperPrint(on) {
  let e = $('prn'); if (!on) { e?.remove(); document.documentElement.classList.remove('prp'); return; }
  if (cur != 'paper' || !st.ppL) return;
  if (!e) { e = document.createElement('div'); e.id = 'prn'; document.body.append(e); }
  e.innerHTML = st.ppL.join(''); document.documentElement.classList.add('prp');
}
// 미리 보기의 쪽을 누르면 크게 보여 줌
addEventListener('click', e => {
  const w0 = e.target.closest?.('.pvs .pw'); if (!w0 || e.target.closest('button')) return;
  const n = st.ppi + [...w0.parentNode.children].indexOf(w0); $('hpT').textContent = `${n + 1}쪽 크게 보기`; $('hp').classList.add('wide');
  $('hpS').innerHTML = `<div class="xbg">${st.ppL[n]}</div>`; $('hpS').querySelectorAll('button').forEach(b => b.disabled = true); $('hp').showModal(); $('hpS').scrollTop = 0;
  const g = $('hpS').querySelector('.xbg'); g.style.zoom = Math.min(1.3, g.parentNode.clientWidth / 800);
});
addEventListener('beforeprint', () => paperPrint(1)); addEventListener('afterprint', () => paperPrint(0));
function paperClick(b) {
  if (b.dataset.ppj) { st.ppi = +b.dataset.ppj - 1; paperFit(); return 1; }
  if (b.dataset.ppi) { st.ppi = Math.max(0, (st.ppi || 0) + +b.dataset.ppi); paperFit(); return 1; }
  if (b.id == 'ppP') { if (st.ppL) print(); return 1; }
}
let ppt = 0;
function paperInput(t) {
  if (t.id == 'ppc') { st.pp = t.value; st.ppi = 0; paper(); return 1; }
  if (t.classList.contains('ppk')) { const a = [...paperOn()]; a[+t.dataset.i] = +t.checked; store.set('pps2', a); paperDraw(); return 1; }
  if (t.id == 'ppT' || t.id == 'ppM' || t.id == 'ppR') { store.set('ppt', { T: $('ppT').value, M: $('ppM').value, R: $('ppR').value }); clearTimeout(ppt); ppt = setTimeout(paperDraw, 400); return 1; }
}
