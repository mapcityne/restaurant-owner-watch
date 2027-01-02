'use strict';
// 동네 알아보기: 동네 하나를 고르면 가게를 열기 전에 알아야 할 것을 한자리에 모아 보여 줌. app.js의 함수와 값을 함께 씀
// 자료: dongview.py가 만든 v/*.json(기록과 경쟁), r/*.json(주민, 실거래), t/*.json(건물), c/*.json(가게 자리), people.json(시간대별 사람)
// 가게가 적은 동네도 빼지 않음. 없는 자료는 없다고 적고, 점수를 매기지 않음
const DVT = ['한눈에', '어떤 업종', '어느 길', '손님', '돈', '열고 닫은 기록', '직접 확인할 것'], ZCO = ['#1a4fbc', '#c2570c', '#5b21b6'];
const DVC = ['한식', '고기구이', '횟집·해산물', '국수·냉면', '중식', '일식', '분식', '치킨', '피자', '빵·디저트', '카페', '주점'];
const AGES = ['19세까지', '20대', '30대', '40대', '50대', '60대부터'];
let DV = null, dvRun = 0, dchk = null;
const v1 = i => v(i); // 아래 함수들에서는 v를 동네 자료 이름으로 써서, 입력 칸은 v1로 읽음
const pill = (n, t) => `<span class="dp p${n}">${t}</span>`, say = t => `<p class="say2">${t}</p>`;
const dbar = (p, c) => `<u class="db"><i style="width:${cl(p, 0, 100)}%${c ? ';background:' + c : ''}"></i></u>`;
const wonr = n => f(Math.round(n * 1e4 / 100) * 100) + '원'; // 만원/평을 원으로
const per3 = p => p[0] >= 28 && p[0] <= 38 ? '세 곳 가운데 한 곳' : p[0] < 9 ? '열 곳 가운데 한 곳이 안 되게' : `열 곳 가운데 ${['', '한', '두', '세', '네', '다섯', '여섯', '일곱', '여덟', '아홉', '열'][Math.round(p[0] / 10)]} 곳`;

// ── 고르는 칸 ──
const dvKeys = async r => Object.keys((await load1(`r/${regNo(r)}.json`)).dong).sort((a, b) => a.localeCompare(b, 'ko'));
async function dvPick(r, k) {
  const L = await dvKeys(r), gu = x => x.split(' ').slice(0, -1).join(' '), G = [...new Set(L.map(gu))];
  $('dvr').innerHTML = DB.regs.filter(x => x[1]).map(x => `<option value="${x[0]}"${x[0] == r ? ' selected' : ''}>${SIDO[x[0]] || x[0]}</option>`).join('');
  $('dvd').innerHTML = G.map(g => { const o = L.filter(x => gu(x) == g).map(x => `<option value="${r} ${x}"${r + ' ' + x == k ? ' selected' : ''}>${x}</option>`).join(''); return g ? `<optgroup label="${g}">${o}</optgroup>` : o; }).join('');
}
// 이름으로 찾기. 같은 이름이 여럿이면 모두 보여 주고 고르게 함
async function dvFind(t) {
  t = t.trim().replace(/\s+/g, ' '); if (!t) return;
  const A = (await load1('v/all.json')).nm, H = [];
  for (const r in A) for (const k of A[r]) { const full = r + ' ' + k; if (full.replace(/ /g, '').includes(t.replace(/ /g, ''))) H.push(full); }
  const last = H.filter(x => x.split(' ').pop() == t.split(' ').pop()), L = last.length ? last : H;
  if (L.length == 1) return dvGo(L[0]);
  hpB = $('dvq'); hpK = [];
  hpShow(L.length ? `${esc(t)}, 어느 동네인가요` : '동네를 찾지 못했어요', L.length ? `<p class="dvl">${L.slice(0, 40).map(x => `<button class="btn" data-dv="${esc(x)}">${esc(x)}</button>`).join('')}</p>${L.length > 40 ? `<p class="note">${f(L.length)}곳이나 있어요. 구나 군 이름을 함께 적어 주세요.</p>` : ''}` : '<p>동이나 읍, 면 이름을 적어 주세요. 예를 들면 국우동이나 부계면이에요. 법정동 이름으로 찾아요.</p>');
}
function dvGo(k) { if ($('hp').open) { hpB = null; $('hp').close(); } st.dv = k; st.tab.dv = 0; store.set('dv', k); if (cur == 'dong') return dong(); go('dong'); }
const dvNow = () => { const rg = $('region').value, c = find(st.cur); return st.dv || (D.some(d => d[0] == rg) ? rg : '') || c?.d[0] || st.best?.d[0] || D[0][0]; };

// ── 자료 모으기 ──
async function dong() {
  const run = ++dvRun, k = st.dv = dvNow(), r = regOf(k), s = k.slice(r.length + 1), n = regNo(r);
  $('dvb').classList.add('wait');
  try {
    const [A, R, T] = await Promise.all([load1('v/all.json'), load1(`r/${n}.json`), load1(`t/${n}.json`).catch(() => ({}))]);
    const g = R.gu.findIndex(x => s.startsWith(x + ' ')), V = await load1(`v/${n}-${g}.json`), v = V[s], o = R.dong[s];
    if (!o) throw Object.assign(new Error(), { code: 404 });
    // 가게 자리: 이 동네 한가운데 둘레 칸에서 이 동네 것만 고름
    const [cx, cy] = [Math.floor(o.xy[0] / .04), Math.floor(o.xy[1] / .05)], d = D.find(x => x[0] == k), cells = new Set(d ? d[10] : []);
    for (const a of [-1, 0, 1]) for (const b of [-1, 0, 1]) cells.add(`${cx + a}_${cy + b}`);
    const S = (await Promise.all([...cells].map(c => cellGet(c).catch(() => ({ d: [], s: [] }))))).flatMap(x => { const i = x.d.indexOf(k); return i < 0 ? [] : x.s.filter(y => y[6] == i); });
    const sale = r == '서울' ? await load1('sale.json').then(x => x.d[k]).catch(() => null) : null;
    if (run != dvRun) return;
    DVH.dv3[1][0] = `${A.coh[0]}년부터 ${A.coh[1]}년까지 문을 연 음식점 가운데 3년을 못 채우고 닫은 비율이에요.`; DVH.dv3[1][1] = `${+A.coh[1] + 1}년 뒤에 연 가게는 ${+A.coh[1] < y4of(A) - 4 ? '폐업 신고에 주소가 빠진 것이 많아' : '아직 3년이 지나지 않아'} 넣지 않았어요.`;
    DV = { k, r, s, o, v: v || { n: 0, old: 0, p1: 0, y: [[], []], ct: [], rd: [], em: [] }, A, R, T: T[s], S, d, sale, nm: k.split(' ').pop(), top: R.area[r] || {}, ow: o.rent?.includes('>') ? R.area[o.rent] : null, h: PP[k]?.[0], hs: PP[k]?.[3], hl: PP[k]?.[5], sch: R.school.map(x => [x[0], dist(x[1], x[2], ...o.xy)]).filter(x => x[1] <= 1200).sort((a, b) => a[1] - b[1]) };
    await dvPick(r, k); dvDraw();
  } catch (e) { if (run == dvRun) { console.error(e); DV = null; await dvPick(r, k).catch(() => {}); $('dvb').innerHTML = `<p class="empty"><b>이 동네 자료를 받지 못했어요</b>${e.code == 404 ? '다른 동네를 골라 보세요.' : why(e)}</p>`; } }
  $('dvb').classList.remove('wait'); side(); fit();
}
function dvDraw() {
  const { k, r, s, v } = DV, i = st.tab.dv || 0;
  $('dvt').textContent = `${SIDO[r] || r} ${s}`;
  $('dvs').textContent = v.n >= 10 ? '여기서 가게를 열기 전에 알아야 할 것을 모았어요. 물음표를 누르면 기준과 출처가 나와요.' : '가게가 적은 동네라 있는 자료와 없는 자료를 나눠서 보여 드려요.';
  $('dvn').innerHTML = DVT.map((t, n) => `<button role="tab" data-t="dv:${n}" class="${n == i ? 'on' : ''}" aria-selected="${n == i}">${t}</button>`).join('');
  $('dvb').innerHTML = [dv0, dv1, dv2, dv3, dv4, dv5, dv6][i]();
  q('#dvb canvas').forEach(dvMap);
  if (i == 4) dvRent();
}

// ── 셈 ──
const dvW = () => { const { v, ow } = DV; return ow?.r ? [ow.r, 0] : v.w ? [v.w, 1] : DV.top.r ? [DV.top.r, 2] : null; }; // [평당 월세, 0 조사한 상권, 1 땅값으로 추정, 2 지역 평균]
const dvAge = () => { const a = DV.o.ppl?.[1]; if (!a) return null; const t = sum(a, x => x), P = a.map(x => t ? Math.round(x / t * 100) : 0); return { a, t, P, m: P.indexOf(Math.max(...P)), old: P[4] + P[5] }; };
const cts = () => (DV.A.cats || DVC).map((c, i) => [c, ...(DV.v.ct[i] || [0, 0])]); // [업종, 동네 수, 1km 수, 한 곳에 주민, 지역 가운데, 위에서 몇 %]
const roomy = p => p <= 15 ? '많이 비어 있어요' : p <= 30 ? '비어 있어요' : p <= 50 ? '조금 비어 있어요' : p <= 75 ? '가게가 많은 편이에요' : '가게가 아주 많아요';
const y4of = a => +a.made.slice(0, 4);
const y4 = () => +DV.A.made.slice(0, 4), fullY = () => { const n = y4() - DV.A.y0; return DV.A.made.slice(5, 7) == '01' ? n - 1 : n; }; // 해가 막 바뀌었으면 지난해까지만 봄
// 구역이나 길이 어떤 곳인지 [여닫은 수에서 읽은 한 줄, 걸리는 점]
function zsay([n, old, cls, yr]) {
  const o = old / n, c = cls / n, late = yr >= y4() - 5;
  return [late ? `새로 생긴 상권이에요. 가게 절반이 ${yr}년이나 그 뒤에 열었어요.` : o >= .4 ? `오래 버틴 가게가 많아요. ${n}곳 가운데 ${old}곳이 10년을 넘겼어요.` : c >= .9 ? `들고 나는 가게가 많아요. 2016년 뒤로 ${cls}곳이 닫았어요.` : `새 가게와 오래된 가게가 섞여 있어요. 10년 넘은 곳은 ${old}곳이에요.`,
    late ? '아직 오래 지켜본 가게가 적어 버티는 힘은 확인되지 않았어요. 빈 점포가 있는지 먼저 보세요.' : c >= .9 ? '앞 가게가 왜 나갔는지 건물마다 물어보세요.' : o >= .4 ? '단골이 굳은 곳이에요. 옆 가게와 다른 점이 있어야 해요.' : '건물마다 사정이 다르니 자리를 가려서 보세요.'];
}
const znm = (z, i) => z[0] ? z[0] + ' 둘레' : `구역 ${i + 1}`;
const zof = p => { const Z = DV.v.z || [], kx = Math.cos(p[0] * Math.PI / 180); let b = 0, m = 9; Z.forEach((z, i) => { const d = Math.hypot(p[0] - z[1], (p[1] - z[2]) * kx); if (d < m) { m = d; b = i; } }); return b; };
function dvBest() { // 둘레에 가게가 적으면서, 전국에서 3년 안에 닫은 비율이 낮은 업종
  const L = cts().filter(x => x[5] <= 40 && x[2] > 1), K3 = DV.A.k, rate = x => K3[x[0]]?.[4], ok = L.filter(x => rate(x) && rate(x) <= DV.A.all * .9).sort((a, b) => a[5] - b[5]), no = L.filter(x => rate(x) > DV.A.all * 1.1).sort((a, b) => rate(b) - rate(a));
  return [ok.slice(0, 2), no.slice(0, 2), rate];
}
const and = L => { const a = L[0], b = L[1]; if (!b) return a; const c = (a.charCodeAt(a.length - 1) - 44032) % 28; return a + (c ? '과 ' : '와 ') + b; };
const jo = (t, a, b) => { const c = (t.charCodeAt(t.length - 1) - 44032) % 28; return t + (c > 0 ? a : b); };
const dvEmpty = (t, s) => `<p class="empty"><b>${t}</b>${s}</p>`;

// 가게 자리 지도. 점은 음식 가게, 색은 구역
function dvMap(e) {
  const { S, v, o } = DV, W = e.clientWidth || 480, H = e.clientHeight || 380, Z = 2, g = e.getContext('2d'); e.width = W * Z; e.height = H * Z; g.scale(Z, Z);
  const P = S.map(x => [x[1], x[2]]), M = P.length ? [mid(P.map(p => p[0])), mid(P.map(p => p[1]))] : o.xy, kx = Math.cos(M[0] * Math.PI / 180), near = P.filter(p => dist(...p, ...M) < 2600), F = near.length > 2 ? near : [[M[0] - .004, M[1] - .004], [M[0] + .004, M[1] + .004]];
  let [a, b, c, d] = [Math.min(...F.map(p => p[0])), Math.max(...F.map(p => p[0])), Math.min(...F.map(p => p[1])), Math.max(...F.map(p => p[1]))];
  const s = Math.min((W - 60) / Math.max(.004, (d - c) * kx), (H - 64) / Math.max(.004, b - a)), X = y => W / 2 + (y - (c + d) / 2) * kx * s, Y = x => H / 2 - 4 - (x - (a + b) / 2) * s;
  g.fillStyle = '#f4f6f9'; g.fillRect(0, 0, W, H);
  g.textAlign = 'center';
  const big14 = '700 14px Pretendard, sans-serif', small = '12px Pretendard, sans-serif', box = []; g.font = big14;
  const Lz = (v.z || []).map((z, i) => { const t = znm(z, i), w2 = g.measureText(t).width / 2 + 6, x = cl(X(z[2]), w2, W - w2); let y = cl(Y(z[1]) - 12, 18, H - 30); while (box.some(u => Math.abs(u[0] - x) < w2 * 2 && Math.abs(u[1] - y) < 19)) y += 19; box.push([x, y, w2]); return [t, x, y]; });
  g.font = small; g.textAlign = 'center';
  DV.R.school.forEach(x => { const [p, r] = [X(x[2]), Y(x[1])]; if (p < 20 || p > W - 20 || r < 14 || r > H - 20 || dist(x[1], x[2], ...M) > 2600) return; g.fillStyle = '#c9d0da'; g.fillRect(p - 4, r - 4, 8, 8); g.fillStyle = '#7b8492'; const t = x[0].replace(/초등학교$/, '초').replace(/중학교$/, '중').replace(/고등학교$/, '고'), w2 = g.measureText(t).width / 2, q = cl(p, w2 + 4, W - w2 - 4); if ((r > H - 56 && q - w2 < 130) || box.some(b => Math.abs(b[0] - q) < b[2] + w2 && Math.abs(b[1] - r - 17) < 17)) return; box.push([q, r + 17, w2]); g.fillText(t, q, r + 17); });
  g.lineWidth = 1; P.forEach(p => { g.beginPath(); g.arc(X(p[1]), Y(p[0]), 4.6, 0, 7); g.fillStyle = ZCO[v.z ? zof(p) : 0] + 'b8'; g.fill(); g.strokeStyle = '#fff'; g.stroke(); });
  g.font = big14; g.lineWidth = 4; g.strokeStyle = '#fff'; g.lineJoin = 'round'; Lz.forEach(([t, x, y], i) => { g.strokeText(t, x, y); g.fillStyle = ZCO[i]; g.fillText(t, x, y); });
  const km = (b - a) * 111 > 3 ? 1000 : 500, l = km / 110950 * s; g.fillStyle = '#4c5562'; g.fillRect(14, H - 12, l, 2); g.font = '12px Pretendard, sans-serif'; g.textAlign = 'left'; g.fillText(km == 1000 ? '1km' : '500m', 14, H - 18);
}
const pct = x => (x * 100).toFixed(1) + '%';
const mapc = h => `<canvas class="dvm" style="height:${h}px" role="img" aria-label="${esc(DV.nm)} 음식 가게 지도"></canvas>`;
const big = () => innerHeight > 800;

// ── 1. 한눈에 ──
function dv0() {
  const { v, k, r, o, nm, h, hl, sale, A, top, S } = DV, a = dvAge(), W = dvW(), ct = cts().filter(x => x[5] != null), nice = ct.filter(x => x[5] <= 50).length, c3 = v.c3, b3 = v.g3 || v.s3, fy = fullY(), yo = v.y[0], rec = yo.length ? Math.max(0, fy - 2) : 0, py = Math.max(5, v1('py')), R = [];
  const un = (t, n, w2, q2) => R.push([t, n, w2, pill(4, '없어요'), '', q2]);
  a ? R.push(['사는 사람', f(a.t) + '명', v.whole ? `음식 가게 ${f(v.n)}곳` : `1km 안 ${f(v.p1)}명`, v.p1 >= 15e3 ? pill(0, '좋아요') : v.p1 >= 4e3 ? pill(3, '보통') : pill(2, '주의'), v.p1 >= 15e3 ? '걸어올 손님이 넉넉해요' : v.p1 >= 4e3 ? '걸어올 손님이 아주 많지는 않아요' : '밖에서 오는 손님이 있어야 해요', 'dvppl']) : un('사는 사람', '자료 없음', '', 'dvppl');
  if (a) R.push(['나이', `50대부터 ${a.old}%`, `19세까지 ${a.P[0]}%`, pill(3, '참고'), a.old >= 55 ? '어르신 입맛과 편한 자리를 보세요' : a.P[0] + a.P[3] >= 38 ? '아이를 둔 가족이 많아요' : a.P[1] + a.P[2] >= 38 ? '20대와 30대가 많아요' : '나이가 고루 섞여 있어요', 'dvppl']);
  if (h) { const t = av3(h, 11) / av3(h, 2), e = av3(h, 18) / av3(h, 2); R.push(['시간대별 사람', `${f(Math.min(...h) * 1000)}~${f(Math.max(...h) * 1000)}명`, `점심에 새벽의 ${t.toFixed(1)}배`, t >= 1.05 ? pill(0, '좋아요') : t > .95 ? pill(3, '보통') : pill(1, '살펴요'), t >= 1.5 ? '밖에서 오는 손님이 많아요' : t >= 1.05 ? '일하러 오는 손님도 있어요' : '사는 사람이 주된 손님이에요', 'dvflow']); } else un('시간대별 사람', '자료 없음', '대구, 서울, 부산만', 'dvflow');
  ct.length ? R.push(['같은 업종 경쟁', `${ct.length}개 업종 중 ${nice}개 여유`, r + ' 동네들과 견줌', nice >= 8 ? pill(0, '좋아요') : nice >= 4 ? pill(1, '살펴요') : pill(2, '주의'), nice >= 8 ? '둘레에 가게가 적은 편이에요' : nice >= 4 ? '업종을 가려서 골라야 해요' : '둘레에 가게가 많은 동네예요', 'dvnear']) : un('같은 업종 경쟁', '셈 못 함', '주민이나 가게가 너무 적어요', 'dvnear');
  W ? R.push(['한 평 월세', wonr(W[0]), W[1] == 2 ? `${r} 평균이에요` : `${r} 평균 ${wonr(top.r)}`, W[1] == 2 ? pill(3, '참고') : W[0] <= top.r * .9 ? pill(0, '좋아요') : W[0] <= top.r * 1.15 ? pill(3, '보통') : pill(1, '살펴요'), `${py}평이면 한 달 ${f(W[0] * py)}만원쯤${W[1] == 1 ? '으로 추정해요' : '이에요'}`, 'dvrent']) : un('한 평 월세', '자료 없음', '', 'dvrent');
  if (v.n) R.push(['10년 넘은 가게', `${f(v.n)}곳 가운데 ${f(v.old)}곳`, `${Math.round(v.old / v.n * 100)}%, 전국 ${A.old}%`, v.n < 10 ? pill(3, '참고') : v.old / v.n * 100 >= A.old + 4 ? pill(0, '좋아요') : v.old / v.n * 100 > A.old - 4 ? pill(3, '보통') : pill(1, '살펴요'), v.old / v.n * 100 >= A.old + 4 ? '자리를 잡으면 오래 가요' : v.old / v.n * 100 > A.old - 4 ? '전국과 비슷하게 버텨요' : '오래 버틴 가게가 적은 편이에요', 'dvhist']);
  c3 ? R.push(['3년 안 폐업', c3[0] + '%', b3 ? `${v.g3 ? k.split(' ').slice(1, -1).join(' ') || r : r} ${b3[0]}%` : '', c3[1] < 30 ? pill(3, '참고') : c3[0] > (b3?.[0] || A.all) * 1.25 ? pill(2, '주의') : c3[0] > (b3?.[0] || A.all) * 1.1 ? pill(1, '살펴요') : c3[0] < (b3?.[0] || A.all) * .85 ? pill(0, '좋아요') : pill(3, '보통'), `${per3(c3)}이 닫았어요${c3[1] < 50 ? `, ${c3[1]}곳뿐` : ''}`, 'dv3']) : un('3년 안 폐업', '셈 못 함', b3 ? `${v.g3 ? k.split(' ').slice(1, -1).join(' ') || r : r} ${b3[0]}%` : '', 'dv3');
  const M3 = D.filter(x => x[0].startsWith(r + ' ')), av = sum(M3, x => x[4]) / (sum(M3, x => x[3] + x[4]) || 1), cr = o.closed / (o.open + o.closed || 1);
  const hot = o.open >= 50 && o.closed >= 3 && av && cr > av * 1.5;
  if (o.open >= 10) R.push(['석 달 폐업', `${f(o.closed)}곳, ${pct(cr)}`, av ? `${r} 평균 ${pct(av)}` : '', o.open < 50 || !av ? pill(3, '참고') : cr > av * 1.5 && o.closed >= 3 ? pill(2, '주의') : cr > av * 1.2 ? pill(1, '살펴요') : cr < av * .7 ? pill(0, '좋아요') : pill(3, '보통'), `${f(o.open + o.closed)}곳 가운데 ${o.closed ? f(o.closed) + '곳이 닫았어요' : '닫은 곳이 없어요'}`, 'dv90']);
  if (yo.length && v.n) { const q = i => sum(v.y[i].slice(rec, fy + 1), z => z), a = q(0), b = q(1); R.push(['최근 세 해', `${f(a)}곳 열고 ${f(b)}곳 닫음`, '', a > b * 1.2 ? pill(0, '좋아요') : a < b ? pill(1, '살펴요') : pill(3, '보통'), a > b * 1.2 ? '가게가 늘고 있어요' : a < b ? '가게가 줄고 있어요' : '가게 수가 비슷해요', 'dvhist']); }
  sale ? R.push(['업종별 매출', `${KS.filter(x => sale[x]).length}개 업종 있음`, '돈 화면에서 보여 드려요', pill(0, '있어요'), '서울은 동네 평균이 공개돼요', 'dvsale']) : un('가게별 매출', '자료 없음', '서울만 공개돼요', 'dvsale');
  const [ok, no, rate] = v.n >= 10 ? dvBest() : [[], []], Z = v.z || [], t = h ? av3(h, 11) / av3(h, 2) : 0;
  const head = v.n < 1 ? `${esc(nm)}에서는 지금 영업하는 음식점을 찾지 못했어요. <b>사는 사람과 둘레 가게부터 확인하세요.</b>` : `${jo(esc(nm), '은', '는')} ${t >= 1.5 ? '<b>밖에서 사람이 모이는 동네</b>예요' : t >= 1.05 ? '<b>사는 사람에 일하는 사람이 더해지는 동네</b>예요' : t ? '<b>사는 사람이 주된 손님인 동네</b>예요' : v.p1 && S.length > a?.t / 50 ? '<b>주민보다 찾아오는 손님으로 움직이는 곳</b>으로 보여요' : '<b>사는 사람이 주된 손님으로 보이는 동네</b>예요'}. ${hot ? `요즘 <b>닫는 가게가 많아요.</b> 석 달 동안 ${f(o.closed)}곳이 닫았어요.` : c3 && c3[1] >= 30 ? `새 가게 ${per3(c3)}이 3년을 못 채웠어요.` : ''} ${ok.length ? `업종은 <b>${and(ok.map(x => x[0]))}</b>부터 보세요.` : ''}`;
  return say(head) + `<div class="dvg a"><div><h3>음식 가게 ${f(S.length)}곳의 자리 ${qm('dvshop')}</h3>${S.length ? mapc(big() ? 400 : 285) : '<p class="bx">지도에 찍을 음식 가게가 없어요. 둘레 동네를 함께 골라 보세요.</p>'}${ok.length ? `<p class="bx"><b class="gd">먼저 볼 업종은 ${jo(and(ok.map(x => x[0])), '이에요', '예요')}.</b> 둘레에 가게가 적고, 전국에서 3년 안에 닫은 비율도 ${and(ok.map(x => rate(x) + '%')).replace('%과', '%와')}로 낮은 편이에요.</p>` : ''}${no.length ? `<p class="bx"><b class="bd">${jo(and(no.map(x => x[0])), '은', '는')} 더 따져 보세요.</b> 비어 보이지만 전국에서 3년 안에 닫은 비율이 ${no.map(x => rate(x) + '%').join(', ')}로 높아요.</p>` : ''}</div>
<div><h3>${esc(nm)}을 숫자로 보면</h3><table class="plain dvt num"><thead><tr><th>알아볼 것</th><th class="r">${esc(nm)}</th><th class="r">견줄 값</th><th>뜻</th></tr></thead><tbody>${R.map(x => `<tr><td><b>${x[0]}</b> ${qm(x[5]) /* 기준과 출처 */}</td><td class="r"><b>${x[1]}</b></td><td class="r g">${x[2]}</td><td>${x[3]} ${x[4]}</td></tr>`).join('')}</tbody></table>${Z.length > 1 ? `<div class="dg3 zz">${Z.map((z, i) => `<div style="border-color:${ZCO[i]}"><h4>${znm(z, i)} <small>영업 ${z[3]}곳</small></h4><p>${zsay(z.slice(3))[0]}</p></div>`).join('')}</div>` : ''}</div></div>`.replace(`${esc(nm)}을 숫자로`, jo(esc(nm), '을', '를') + ' 숫자로');
}

// ── 2. 어떤 업종 ──
function dv1() {
  const { A, r, nm, sale } = DV, L = cts().filter(x => x[5] != null).sort((a, b) => a[5] - b[5]), ch = A.k;
  if (!L.length) return dvEmpty('업종마다 견줄 만큼 자료가 모이지 않았어요', `1km 안에 사는 사람이 없거나 ${r}에 견줄 동네가 적어요. 아래 직접 확인할 것을 먼저 보세요.`);
  const pc = (x, n) => x == null ? '<span class="g">못 셈</span>' : `${x}%${n < 200 ? `<small class="g"> ${n}곳</small>` : ''}`, top = L.filter(x => x[5] <= 30).slice(0, 4);
  const ar = DV.v.whole ? nm.slice(-1) + ' 전체' : '1km 안'; return say(`${ar}에서 같은 업종 한 곳이 나눠 갖는 주민을 셌어요. ${top.length ? `<b>${top.map(x => x[0]).join(', ')}</b> 차례로 비어 있어요.` : '<b>눈에 띄게 비어 있는 업종이 없어요.</b>'} 어느 업종이든 <b>이름난 체인이 혼자 차린 가게보다 3년을 더 잘 버텼어요.</b>`) + `<table class="plain dvt num"><thead><tr><th>업종</th><th class="r">${esc(nm)} 가게</th><th class="r">${ar} 가게</th><th class="r">가게 한 곳에 주민 ${qm('dvnear')}</th><th class="r">${r} 가운데 값</th><th class="wd">${r}에서 여유로운 정도</th><th class="r">3년 안 폐업, 체인 ${qm('dvch')}</th><th class="r">3년 안 폐업, 혼자</th><th>읽는 법</th></tr></thead><tbody>${L.map(x => { const c = ch[x[0]]; return `<tr><td><b>${x[0]}</b></td><td class="r">${f(x[1])}곳</td><td class="r">${f(x[2])}곳</td><td class="r"><b>${f(x[3])}명</b></td><td class="r g">${f(x[4])}명</td><td><span class="dbw">${dbar(100 - x[5], x[5] <= 15 ? '#2f8f5b' : '')}<span>위에서 ${Math.max(1, x[5])}%</span></span></td><td class="r">${pc(c?.[0], c?.[1])}</td><td class="r">${pc(c?.[2], c?.[3])}</td><td>${x[2] ? roomy(x[5]) : ar + '에 없어요'}</td></tr>`; }).join('')}</tbody></table><p class="note">가게가 적은 것은 기회일 수도 있고, 찾는 사람이 적다는 뜻일 수도 있어요. 배달 앱에서 이 동네로 오는 가게 수를 함께 보세요.${sale ? ' 서울은 돈 화면에 동네 평균 매출이 있어요.' : ''}</p>`;
}

// ── 3. 어느 길 ──
function dv2() {
  const { v, nm } = DV, Z = v.z || [], R = v.rd, W = dvW();
  if (!R.length) return dvEmpty('길로 나눌 가게가 없어요', '영업 중인 음식점의 주소를 찾지 못했어요.');
  const old = [...R].filter(x => x[2] >= 3).sort((a, b) => b[2] / b[1] - a[2] / a[1])[0], neu = [...R].filter(x => x[1] >= 5 && x[5] >= y4() - 5).sort((a, b) => b[5] - a[5])[0], churn = [...R].filter(x => x[3] >= 4).sort((a, b) => b[3] / b[1] - a[3] / a[1])[0];
  const is = x => x[2] / x[1] >= .45 ? '오래 버틴 가게가 많아요' : x[5] >= y4() - 4 && x[1] >= 4 ? '새로 생긴 길이에요' : x[3] >= x[1] ? '들고 남이 잦아요' : x[4] >= 2 && x[4] / x[1] > .2 ? '최근에 닫은 곳이 있어요' : x[3] == 0 ? '닫은 기록이 없어요' : '오래된 집과 새 집이 섞였어요';
  return say([old && `<b>오래 버틴 가게는 ${old[0]}</b>에 많아요.`, neu && `<b>새 가게는 ${neu[0]}</b>에 모여 있어요.`, churn && churn != old && `<b>${churn[0]}</b>에서는 2016년 뒤로 ${churn[3]}곳이 닫았고 지금 ${churn[1]}곳이 영업해요.`].filter(Boolean).join(' ') || `${esc(nm)}에는 음식점이 있는 길이 ${f(v.rn)}개 있어요. <b>길마다 가게 수와 닫은 수를 견줘 보세요.</b>`) + `<div class="dvg b"><div><h3>${Z.length > 1 ? ['', '', '두', '세'][Z.length] + ' 구역' : '가게 자리'} ${qm('dvroad')}</h3>${mapc(big() ? 440 : 270)}</div><div><h3>길마다 견주기 ${qm('dvhist')}</h3><table class="plain dvt num"><thead><tr><th>길</th><th class="r">영업</th><th class="r">10년 넘음</th><th class="r">2016년 뒤 닫음</th><th class="r">그중 ${y4() - 3}년 뒤</th><th class="r">문 연 해 가운데</th><th>이 길은</th></tr></thead><tbody>${R.slice(0, big() ? 8 : 5).map(x => `<tr><td><b class="rn" style="border-color:${Z.length && x[6] ? ZCO[zof([x[6], x[7]])] : '#aab3bf'}">${esc(x[0])}</b></td><td class="r"><b>${x[1]}곳</b></td><td class="r">${x[2]}곳</td><td class="r">${x[3]}곳</td><td class="r">${x[4]}곳</td><td class="r">${x[5]}년</td><td>${is(x)}</td></tr>`).join('')}</tbody></table>${v.rn > (big() ? 8 : 5) ? `<p class="note">가게가 많은 길 ${big() ? 8 : 5}개예요. 모두 ${f(v.rn)}개 길에 음식점이 있어요.</p>` : ''}${Z.length > 1 ? `<div class="dg3 zz">${Z.map((z, i) => `<div style="border-color:${ZCO[i]}"><h4>${znm(z, i)} <small>${z[7] ? `한 평 월세 추정 ${z[7].toFixed(1)}만원` : ''}</small></h4><p>${zsay(z.slice(3))[1]}</p></div>`).join('')}</div>` : ''}</div></div>`;
}

// ── 4. 손님 ──
function dv3() {
  const { h, hs, hl, sch, nm, v, o, r } = DV, a = dvAge(), W = h ? flowIs(h) : null, H = big() ? 150 : 90;
  const tip = [];
  if (h) { const t = av3(h, 11) / av3(h, 2), e = av3(h, 18) / av3(h, 11); tip.push(['점심', t >= 1.05 ? '일하거나 놀러 온 사람이 더해져요. 빨리 나오는 차림을 준비하세요.' : '직장인보다 집에 있는 어른과 아이를 둔 부모가 손님이에요. 낮 모임 자리를 함께 보세요.'], ['저녁', e > 1.05 ? '점심보다 사람이 늘어요. 저녁 장사에 힘을 주세요.' : e < .9 ? '점심보다 사람이 줄어요. 저녁 매출을 크게 잡지 마세요.' : '점심과 비슷해요. 가족 자리와 포장을 함께 준비하세요.']); }
  else tip.push(['점심과 저녁', '시간대별 사람 자료가 없는 동네예요. 평일 낮 12시와 저녁 6시에 3분씩 직접 세어 보세요.']);
  if (a) tip.push(['나이', a.old >= 50 ? `50대부터가 ${a.old}%예요. 글씨가 큰 차림표와 편한 의자가 도움이 돼요.` : a.P[1] + a.P[2] >= 35 ? `20대와 30대가 ${a.P[1] + a.P[2]}%예요. 혼자 먹기 좋은 자리를 함께 보세요.` : `${AGES[a.m]}가 ${a.P[a.m]}%로 가장 많아요.`]);
  tip.push(sch.length ? ['학교 둘레', '학교 가까이는 술을 파는 업종에 제한이 있을 수 있어요. 계약 전에 교육지원청에 물어보세요.'] : ['학교', '1.2km 안에 학교가 없어요. 아이와 학생 손님은 적게 잡으세요.']);
  return say(W ? `${W[0]} <b>${W[1]}</b>` : a ? `${v.whole ? nm.slice(-1) + ' 전체' : '1km 안'}에 <b>${f(v.p1)}명</b>이 살아요. 시간대별 유동인구는 대구, 서울, 부산만 공개돼 있어 이 동네는 <b>직접 세어 보셔야 해요.</b>` : '이 동네는 손님 자료가 없어요. <b>직접 세어 보셔야 해요.</b>') + `${h ? `<h3>시간대별로 ${esc(hl || nm)}에 있는 사람 ${qm('dvflow')} <small>단위 천 명</small></h3>${bars(h, h.map((_, i) => i + '시'), { h: H, hi: i => fz(h).includes(i), lab: i => !phone() || fz(h).includes(i), tick: i => !phone() || i % 6 == 0 })}` : ''}<div class="dg3 dvk"><div><h3>사는 사람의 나이 ${qm('dvppl')} <small>${a ? f(a.t) + '명' : ''}</small></h3>${a ? a.a.map((x, i) => `<p class="ab"><span>${AGES[i]}</span>${dbar(x / Math.max(...a.a) * 100)}<b>${f(x)}명 <i>${a.P[i]}%</i></b></p>`).join('') + (o.ppl[3] ? `<p class="note">아파트는 ${f(o.ppl[3])}세대예요.</p>` : '') : '<p class="note">주민등록 인구 자료가 없어요.</p>'}</div><div><h3>가까운 학교 ${qm('dvsch')}</h3>${sch.length ? sch.slice(0, big() ? 7 : 4).map(x => `<p class="kv"><span>${esc(x[0])}</span><b>${f(x[1])}m</b></p>`).join('') : '<p class="note">1.2km 안에 학교가 없어요.</p>'}</div><div><h3>이렇게 쓰세요</h3>${tip.map(x => `<p class="tp4"><b>${x[0]}</b><br>${x[1]}</p>`).join('')}</div></div>`;
}

// ── 5. 돈 ──
function dv4() {
  const { r, v, o, nm, top, ow, sale } = DV, W = dvW(), py = Math.max(5, v1('py')), Z = (v.z || []).filter(z => z[7]), mx = Math.max(...Z.map(z => z[7]), top.r || 0, W?.[0] || 0) || 1, vac = ow?.v ?? top.v, fr = st.how == 'fr';
  const ln = [...Z.map((z, i) => [znm(z, v.z.indexOf(z)), z[7], ZCO[v.z.indexOf(z)]]), ...(Z.length ? [] : W ? [[nm, W[0], ZCO[0]]] : []), [r + ' 평균', top.r, '#9aa5b6']].filter(x => x[1]);
  return say(W ? `${jo(esc(nm), '은', '는')} <b>${py}평에 한 달 ${f(W[0] * py)}만원쯤</b>${W[1] == 0 ? '이에요. 가까운 상권을 한국부동산원이 조사한 값이에요.' : W[1] == 1 ? `으로 추정돼요. ${r} 평균은 ${f(top.r * py)}만원이에요.` : `으로 잡았어요. 이 동네 값이 없어 ${r} 평균을 썼어요.`} <b>부동산에서 부른 월세를 넣으면 바로 다시 셈해요.</b>` : '이 동네는 월세 자료가 없어요. <b>부동산에서 부른 월세를 넣어 보세요.</b>') + `<div class="dvg c"><div><h3>${fr ? '프랜차이즈로' : '내가 정한 시설비로'} 차릴 때 드는 돈과 남는 돈 ${qm('dvcost')} <small>${py}평, 단위 만원</small></h3><p class="dvi">부동산에서 부른 한 달 월세 <input type="number" id="dvw" min="0" max="5000" step="5" value="${st.dvw?.[DV.k] ?? ''}" placeholder="${W ? Math.round(W[0] * py) : ''}" aria-label="한 달 월세(만원)"> 만원 <button class="btn" data-dvfr="${fr ? 'my' : 'fr'}">${fr ? '혼자 차리는 셈으로' : '프랜차이즈 셈으로'} 보기</button></p><div id="dvc"></div><p class="note">모두 더한 값은 시설비에 내 조건의 보증금 ${f(v1('dep'))}만원, 권리금 ${f(v1('key'))}만원, 홍보와 허가 ${f(v1('ad'))}만원, 남겨 둘 돈 ${f(v1('keep'))}만원을 더했어요. 남는 돈에서 사장 인건비는 빼지 않았어요.</p></div><div><h3>${Z.length ? '구역마다 ' : ''}${py}평 한 달 월세 ${qm('dvrent')}</h3>${ln.map(x => `<p class="ab"><span>${esc(x[0])}</span>${dbar(x[1] / mx * 100, x[2])}<b>${f(x[1] * py)}만원</b></p>`).join('')}<h3 class="m2">사거나 넘겨받을 때 ${qm('dvsell')}</h3>${o.sell ? `<p class="kv"><span>${esc(o.sell[2])} 상가 실거래 평당 가운데 값</span><b>${f(o.sell[0])}만원 <i>${f(o.sell[1])}건</i></b></p>` : '<p class="kv"><span>상가 실거래</span><b>셀 만큼 없어요</b></p>'}${W && o.sell?.[2] == DV.k.split(" ").pop() ? `<p class="kv"><span>한 해 월세 ÷ 실거래가 (전국 7.3%)</span><b>${(W[0] * 1200 / o.sell[0]).toFixed(1)}%</b></p>` : ''}<p class="kv"><span>${ow?.v != null ? '둘레 상권' : r} 작은 상가 빈자리</span><b>${vac != null ? vac + '%' : '자료 없음'}</b></p><p class="kv"><span>${esc(nm)} 권리금</span><b>자료 없음</b></p>${vac >= 7 ? `<p class="bx am">빈 상가가 ${vac >= 9 ? '열 곳 가운데 한 곳꼴' : vac + '%'}이에요. 월세를 깎거나 첫 두세 달을 받지 않는 조건을 먼저 물어보세요.</p>` : ''}</div></div>`;
}
function dvRent() {
  const W = dvW(), py = Math.max(5, v1('py')), put = st.dvw?.[DV.k], rent = put ?? (W ? Math.round(W[0] * py) : null), fr = st.how == 'fr', I = v1('loan') * v1('rate') / 1200, B = v1('budget'), s0 = DV.sale;
  $('dvc').innerHTML = `<table class="plain dvt num"><thead><tr><th>업종</th><th class="r">시설비${fr ? '와 가맹비' : ''}</th><th class="r">모두 더하면</th><th class="r">${s0 ? '이 동네' : '전국'} 평균 월 매출</th><th class="r">월세</th><th class="r">평균만큼 팔면 남는 돈</th><th class="r">낼 만한 월세</th></tr></thead><tbody>${KS.map(k => { const S = Math.round(s0?.[k]?.[1] || K[k][1] / 12), a = Math.round(K[k][1] / 12), F = Math.round(a * (1 - MAT - OPM) - AV.r * 15 + I), fac = fr ? K[k][0] : v1('fac'), tot = fac + v1('dep') + v1('key') + v1('ad') + v1('keep'), N = rent == null ? null : Math.round(S * (1 - MAT) - rent - F); return `<tr><td><b>${k}</b></td><td class="r">${f(fac)}</td><td class="r${tot > B ? ' bd' : ''}"><b>${f(tot)}</b>${tot > B ? '<small> 예산 넘음</small>' : ''}</td><td class="r">${f(S)}${s0 && !s0[k] ? '<small> 전국</small>' : ''}</td><td class="r">${rent == null ? '넣어 주세요' : f(rent)}</td><td class="r${N < 0 ? ' bd' : ''}"><b>${N == null ? '' : f(N)}</b></td><td class="r">${f(S * .1)}까지</td></tr>`; }).join('')}</tbody></table>`;
}

// ── 6. 열고 닫은 기록 ──
function dv5() {
  const { v, T, S, nm, A } = DV, n = fullY() + 1, O = v.y[0].slice(0, n), C2 = v.y[1].slice(0, n); if (!O.length || !(sum(O, x => x) + sum(C2, x => x))) return dvEmpty('열고 닫은 기록이 없어요', '2016년 뒤로 주소가 이 동네인 음식점 신고를 찾지 못했어요.');
  const mx = Math.max(...O, ...C2, 1), mi = O.indexOf(Math.max(...O)), H = big() ? 190 : 105, mv = T?.[3] || [], E = v.em || [], old = S.filter(x => x[4] && x[4] <= y4() - 10).sort((a, b) => a[4] - b[4]).slice(0, big() ? 7 : 3), net = sum(O.slice(-3), x => x) - sum(C2.slice(-3), x => x), c = y => `${Math.floor(y / 12) ? Math.floor(y / 12) + '년 ' : ''}${y % 12 ? y % 12 + '개월' : ''}`.trim() || '한 달 안';
  return say(`${A.y0 + mi}년에 ${O[mi]}곳이 열어 가장 많았어요. 최근 세 해에는 <b>${net > 0 ? `연 곳이 닫은 곳보다 ${net}곳 많아요` : net < 0 ? `닫은 곳이 연 곳보다 ${-net}곳 많아요` : '연 곳과 닫은 곳이 같아요'}.</b> 닫은 곳은 주소를 아는 것만 셌어요.`) + `<div class="dvg d"><div><h3>해마다 연 곳과 닫은 곳 ${qm('dvhist')} <small><b style="color:#1a4fbc">■</b> 연 곳 <b style="color:#c2570c">■</b> 닫은 곳</small></h3><div class="yr" role="img" aria-label="${O.map((x, i) => `${A.y0 + i}년 연 곳 ${x}, 닫은 곳 ${C2[i]}`).join(', ')}">${O.map((x, i) => `<span><span><em>${x}</em><i style="height:${x / mx * H}px"></i></span><span><em>${C2[i]}</em><i class="c" style="height:${C2[i] / mx * H}px"></i></span><small>${A.y0 + i}년</small></span>`).join('')}</div><h3 class="m2">자주 바뀐 건물 ${qm('dvmove')} <small>2016년 뒤로 음식점이 세 번 넘게 닫은 곳</small></h3>${mv.length ? `<table class="plain dvt num"><thead><tr><th>주소</th><th class="r">닫은 수</th><th class="r">버틴 기간 평균</th><th>마지막에 닫은 가게</th></tr></thead><tbody>${mv.slice(0, big() ? 5 : 3).map(x => `<tr><td><button class="bb" data-dva="${esc(x[0])}">${esc(x[0])}</button></td><td class="r"><b class="bd">${x[1]}번</b></td><td class="r">${span(x[2])}</td><td>${esc(x[5])}</td></tr>`).join('')}</tbody></table>` : '<p class="note">세 번 넘게 닫은 건물을 찾지 못했어요.</p>'}</div><div><h3>최근에 비었을 수 있는 자리 ${qm('dvmove')} <small>${v.en ? f(v.en) + '곳' : ''}</small></h3>${E.length ? `<table class="plain dvt num"><thead><tr><th>있던 가게</th><th>길</th><th>닫은 때</th><th class="r">버틴 기간</th></tr></thead><tbody>${E.slice(0, big() ? 5 : 3).map(x => `<tr><td><b>${esc(x[0])}</b></td><td>${esc(x[1])}</td><td>${x[2].slice(0, 4)}년 ${+x[2].slice(4)}월</td><td class="r">${x[3] == null ? '모름' : c(x[3])}</td></tr>`).join('')}</tbody></table><p class="note">닫은 뒤 그 자리에 새 신고가 없는 곳이에요. 이미 계약됐을 수 있으니 가서 확인하세요.</p>` : '<p class="note">최근 1년 안에 닫고 비어 있는 자리를 찾지 못했어요.</p>'}<h3 class="m2">오래 버틴 가게 ${qm('dvold')}</h3>${old.length ? `<table class="plain dvt num"><thead><tr><th>가게</th><th>업종</th><th class="r">문 연 해</th></tr></thead><tbody>${old.map(x => `<tr><td><b>${esc(x[3])}</b></td><td>${CATN[x[0]] || ''}</td><td class="r">${x[4]}년</td></tr>`).join('')}</tbody></table>` : '<p class="note">10년 넘은 가게를 찾지 못했어요.</p>'}</div></div>`;
}
const CATN = ['한식', '고기구이', '족발·보쌈', '횟집·해산물', '국수·냉면', '중식', '일식', '양식', '아시아 음식', '분식', '치킨', '피자', '버거·샌드위치', '빵·디저트', '카페', '주점', '기타'];

// ── 7. 직접 확인할 것 ──
function dv6() {
  const { v, T, nm, h, k } = DV, W = dvW(), py = Math.max(5, v1('py')), R = v.rd, mv = T?.[3]?.[0], spot = [mv && mv[0].split(' ').slice(-2).join(' ') + ' 앞', ...R.slice(0, 3).map(x => x[0])].filter((x, i, a) => x && a.indexOf(x) == i).slice(0, 3).join(', '), neu = R.find(x => x[5] >= y4() - 4 && x[1] >= 4), on = (dchk ||= store.get('dchk') || {})[k] || [], city = (k.split(' ').slice(1, -1).pop() || '시') + '청';
  const G = [[`${nm}에 가서 볼 것`, [['평일 낮 12시, 저녁 6시, 주말 저녁에 3분씩 세기', spot || '가게를 열 자리 앞에서 세어 보세요'], ['1층인지, 간판이 길에서 보이는지', '안쪽 점포는 지나는 사람이 적어요'], ['차를 댈 곳', h ? '아파트 손님은 차로 오는 일이 많아요' : '걸어올 주민이 적으면 꼭 있어야 해요'], ['가게마다 배달 오토바이가 서는 수', '배달 매출은 공개된 자료가 없어요'], ['빈 점포 수', neu ? `새로 생긴 ${neu[0]}부터 보세요` : '빈 점포가 이어지면 까닭을 물어보세요']]], ['집주인과 부동산에 물을 것', [['실제 보증금과 월세, 관리비', W ? `${W[1] ? '추정은' : '조사한 값은'} ${py}평에 ${f(W[0] * py)}만원이에요` : '이 동네는 월세 자료가 없어요'], ['권리금과 그 안에 든 시설', '동네마다 공개된 자료가 없어요'], ['앞 가게가 나간 까닭', mv ? `${mv[0].split(' ').slice(-2).join(' ')}은 ${mv[1]}번 바뀌었어요` : '옆 가게에도 똑같이 물어보세요'], ['월세를 받지 않는 기간', '빈 상가일수록 들어줄 수 있어요'], ['같은 건물에 같은 업종을 안 받는 약속', '계약서에 적어 달라고 하세요']]], [`${city}에 확인할 것`, [['건축물대장의 쓰임새', '음식점은 근린생활시설이어야 해요'], ['위반 건축물인지', '위반이면 영업 신고가 막힐 수 있어요'], ['정화조 크기와 하수', '위생과와 환경과에 물어보세요'], ['소방 완비증명', '지하 66㎡, 2층부터 100㎡가 넘으면 필요해요'], ['위생교육 6시간과 건강진단', '영업 신고 전에 마쳐야 해요']]]];
  return say('공개 자료로 알 수 있는 것은 앞의 여섯 화면에 모두 넣었어요. <b>아래는 어떤 자료에도 없어서 직접 보셔야 하는 것</b>이에요. 지운 것은 이 기기에만 남아요.') + `<div class="dg3 zz dvz">${G.map((g, i) => `<div style="border-color:#1e2430"><h4>${esc(g[0])}</h4>${g[1].map((x, j) => `<label><input type="checkbox" class="dvx" data-i="${i * 5 + j}"${on[i * 5 + j] ? ' checked' : ''}><span><b>${x[0]}</b><small>${esc(x[1])}</small></span></label>`).join('')}</div>`).join('')}</div>`;
}

function dongClick(d, b) {
  if (d.dv) { dvGo(d.dv); return true; }
  if (d.dva) { $('rs').value = DV.r; $('addr').value = d.dva; go('report'); setTimeout(() => report()); return true; }
  if (d.dvfr) { st.how = d.dvfr; [...$('how').children].forEach(x => x.classList.toggle('on', x.dataset.v == st.how)); draw(); dvDraw(); fit(); return true; }
}
function dongInput(t) {
  if (t.id == 'dvr') { dvKeys(t.value).then(L => { const g = L.find(x => D.some(d => d[0] == t.value + ' ' + x)) || L[0]; dvGo(t.value + ' ' + g); }); return true; }
  if (t.id == 'dvd') { dvGo(t.value); return true; }
  if (t.id == 'dvw') { (st.dvw ||= {})[DV.k] = t.value === '' ? undefined : Math.max(0, +t.value || 0); dvRent(); return true; }
  if (t.classList.contains('dvx')) { ((dchk ||= {})[DV.k] ||= [])[+t.dataset.i] = +t.checked; store.set('dchk', dchk); return true; }
  return t.id == 'dvq';
}
// 설명 창. 기준, 셈한 방법, 쓴 자료
const DVH = {
  dvshop: ['음식 가게 자리', ['소상공인시장진흥공단 상가(상권)정보에서 이 법정동의 음식 가게를 셌어요. 식약처 명부의 영업 중인 음식점과는 기준일이 달라 수가 조금 달라요.', '색은 가게가 모인 자리를 거리로 나눈 구역이에요. 행정에서 정한 구역이 아니에요.'], ['sbiz']],
  dvppl: ['사는 사람', ['행정안전부 주민등록 인구예요. 법정동으로 셌어요.', '1km 안 주민은 동네 음식 가게들의 한가운데에서 1km 안에 한가운데가 드는 동네들의 주민을 더한 값이에요.', '15,000명이 넘으면 좋아요, 4,000명이 안 되면 주의로 적었어요. 이 기준은 저희가 정했어요.'], ['jumin']],
  dvflow: ['시간대별 사람', ['길에 지나간 사람 수가 아니라 그 시간에 동네에 머문 사람 수예요.', '행정동 값이라 둘레 법정동이 함께 들어 있을 수 있어요. 대구, 서울, 부산만 쓸 수 있게 공개돼 있어요.'], ['s4u', 'seoul', 'busan']],
  dvnear: ['가게 한 곳에 주민', ['1km 안에 사는 사람을 1km 안의 같은 업종 가게 수로 나눴어요. 읍과 면은 넓어서 읍이나 면 전체로 셌어요. 수가 클수록 경쟁이 적어요.', '같은 지역에서 음식 가게가 30곳 넘는 동네들을 같은 셈으로 줄 세워 위에서 몇 %인지 적었어요.', '일하러 오거나 놀러 온 사람은 들어 있지 않아요. 도심 상권은 실제보다 경쟁이 심해 보여요.'], ['sbiz', 'jumin']],
  dvrent: ['한 평 월세', ['한국부동산원이 조사한 상권 안이면 그 값을, 아니면 땅값으로 추정한 값을 써요.', '추정은 한국부동산원 조사 상권의 월세와 둘레 표준지 공시지가의 관계로 해요. 조사 상권을 한 곳씩 빼고 시험하면 오차의 가운데 값이 16%쯤이에요.', '1층 작은 상가 기준이에요. 실제 월세는 층과 자리에 따라 크게 다르니 부동산에서 꼭 확인하세요.'], ['rone', 'land']],
  dvhist: ['연 곳과 닫은 곳', ['식약처 인허가와 폐업 기록에서 주소가 이 동네인 일반음식점, 휴게음식점, 제과점이에요.', '행사 때 잠깐 연 석 달 안 되는 가게는 뺐어요.', '폐업 기록 가운데 주소가 빠진 것이 많아요. 그래서 실제로 닫은 곳은 여기 적힌 수보다 많아요.'], ['closed']],
  dv3: ['3년 안 폐업', ['2016년부터 2020년까지 문을 연 음식점 가운데 3년을 못 채우고 닫은 비율이에요.', '2021년 뒤에 연 가게는 폐업 신고에 주소가 빠진 것이 많아 넣지 않았어요.', '10곳이 안 되면 셈하지 않아요. 50곳이 안 되면 두세 곳만 달라져도 크게 바뀌니 참고만 하세요.'], ['closed']],
  dv90: ['석 달 폐업', ['최근 90일 동안 폐업 신고한 음식점을, 영업 중인 곳과 닫은 곳을 더한 수로 나눴어요. 음식점은 일반음식점, 휴게음식점, 제과점이에요.', '견준 값은 이 지역 추천 동네들의 평균이에요. 평균의 1.5배가 넘고 세 곳 넘게 닫았으면 주의로 적었어요.', '몇 곳만 닫아도 크게 흔들리는 숫자예요. 3년 안 폐업과 함께 보세요.'], ['closed']],
  dvch: ['체인과 혼자', ['전국에서 문을 연 가게를 이름으로 나눠 3년을 못 채우고 닫은 비율을 셌어요. 같은 이름이 200곳 넘으면 체인으로 봤어요.', '이 동네 값이 아니라 전국 값이에요. 200곳이 안 되면 수를 함께 적었어요.', '한식과 횟집은 이름만으로 업종을 가리기 어려워 못 셌어요.', '체인은 가맹비와 본사에 내는 돈이 따로 들어요.'], ['closed']],
  dvroad: ['길과 구역', ['도로명 주소의 길 이름으로 나눴어요. 영업 중인 곳은 식약처 명부예요.', '구역은 가게가 모인 자리를 거리로 세 덩이까지 나눈 것이고, 이름은 그 안에서 가게가 가장 많은 길이에요.'], ['closed', 'sbiz']],
  dvcost: ['드는 돈과 남는 돈', ['프랜차이즈의 시설비는 공정거래위원회 가맹사업 자료의 업종 평균이고, 혼자 차리면 1번 조건 정하기에서 넣은 값을 써요.', '월 매출은 농식품부 외식업체 경영실태조사의 전국 평균이에요. 서울은 그 동네 평균 매출이 있으면 그 값을 써요.', '남는 돈은 매출에서 재료비, 월세, 그 밖의 비용을 뺀 값이에요. 그 밖의 비용은 외식업 평균 영업이익률에 맞춰 거꾸로 구했어요.', '낼 만한 월세는 매출의 10%예요.'], ['mafra', 'ftc', 'rone']],
  dvsell: ['실거래, 빈 상가, 권리금', ['실거래는 국토교통부에 신고된 최근 1년 상업업무용 부동산의 평당 가운데 값이에요. 동네 거래가 적으면 시·군·구 값을 써요.', '한 해 월세 ÷ 실거래가는 월세 추정이 그 동네 상가 값과 맞는지 보는 칸이에요. 전국 1,202개 동의 가운데 값은 7.3%예요. 이보다 많이 낮으면 월세를 추정보다 비싸게 부를 수 있고, 거래가 적으면 크게 흔들려요. 월세는 함께 쓰는 면적까지 넣은 평, 실거래는 전용면적 평이라 견주는 용도로만 보세요.', '빈 상가는 한국부동산원이 조사한 작은 상가 공실률이에요.', '동네마다 권리금을 공개한 자료는 없어요.'], ['rone', 'deal']],
  dvsch: ['학교까지 거리', ['동네 음식 가게들의 한가운데에서 잰 직선거리예요. 1.2km 안의 초등학교, 중학교, 고등학교를 적었어요.'], ['neis']],
  dvmove: ['자주 바뀐 건물과 빈자리', ['2016년부터 폐업 신고한 음식점을 건물 주소로 묶었어요. 여러 가게가 든 큰 건물은 뺐어요.', '빈자리는 최근 1년 안에 닫은 뒤 같은 자리에 새 영업 신고가 없는 곳이에요. 신고가 늦으면 이미 가게가 들어와 있을 수 있어요.'], ['closed']],
  dvold: ['오래 버틴 가게', ['식약처 명부의 허가 연도예요. 허가를 이어받은 가게는 앞 가게가 허가받은 해로 나와요.'], ['closed', 'sbiz']],
  dvsale: ['가게별 매출', ['가게마다 번 돈은 국세청이 공개하지 않아요. 동네와 업종 평균이 쓸 수 있게 공개된 곳은 서울뿐이에요.', '옆 가게 손님 수를 세고 한 사람이 쓰는 돈을 곱해 보세요.'], ['ssale']],
};
