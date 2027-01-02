'use strict';
// 프랜차이즈 메뉴(공정위 정보공개서). app.js의 함수와 값을 함께 씀
// 한 줄 = [브랜드, 본사, 업종, 가맹점, 새로 연, 계약 끝난, 해지, 주인 바뀐, 한 해 매출, 평당 매출, 가맹비, 교육비, 보증금, 그 밖, 합계, 해마다, 본사 자료, 같은 본사]
const clo = x => (x[5] + x[6]) / Math.max(1, x[3] + x[5] + x[6]) * 100;
const grow = x => { const n = x[4] - x[5] - x[6]; return n / Math.max(1, x[3] - n) * 100; };
const swap = x => x[7] / Math.max(1, x[3]) * 100;
// 본전 기간(달): 돌려받는 보증금을 뺀 창업비 ÷ (한 달 매출 × 이익률)
// 인테리어와 설비가 거의 안 적힌 브랜드는 실제로 더 들므로 본전 기간과 예산 셈에서 뺌
const thin = x => x[14] && x[13] < 1000, costB = x => x[14] ? w(x[14]) + (thin(x) ? '<small class="thn">시설비 빠짐</small>' : '') : NO;
const payb = (x, m = OPM) => x[8] && x[14] && !thin(x) ? Math.ceil((x[14] - x[12]) / (x[8] / 12 * m)) : null;
const years = x => (x[15] || []).filter(h => h[1] > 0); // 본사가 숫자를 안 적어 낸 해는 뺌
const nmB = x => esc(x[0].replace(/\s*\(.*\)$/, '') || x[0]);
const NO = '<span class="un">없음</span>', won1 = n => n ? w(n) : NO, mon1 = n => n == null ? NO : mon(n);
const shopCost = () => v('dep') + v('key') + v('ad') + v('keep');
const peers = k => BR.rows.filter(x => x[2] == k && x[3] >= 20), med = L => { L = L.filter(x => x != null && isFinite(x)).sort((a, b) => a - b); return L.length ? L[L.length >> 1] : null; };
const inK = k => st.fk == null || st.fk == 'all' || st.fk == k;
const fkSel = id => `<select class="fk" id="${id}" aria-label="업종"><option value="all">모든 업종</option>${[...new Set(BR.rows.map(x => x[2]))].map(k => `<option${st.fk == k ? ' selected' : ''}>${k}</option>`).join('')}</select>`;
const bb = x => `<button class="bb" data-br="${BR.rows.indexOf(x)}">${nmB(x)}</button>`;
const pgr = (key, n) => n > 1 ? `<button class="btn" data-fp="${key}:-1"${st.fp[key] ? '' : ' disabled'}>앞 쪽</button><span class="num">${st.fp[key] + 1} / ${n}쪽</span><button class="btn" data-fp="${key}:1"${st.fp[key] < n - 1 ? '' : ' disabled'}>다음 쪽</button>` : '';
const pageOf = (key, L, PN) => { st.fp ||= {}; const n = Math.ceil(L.length / PN); st.fp[key] = cl(st.fp[key] || 0, 0, Math.max(0, n - 1)); return [L.slice(st.fp[key] * PN, st.fp[key] * PN + PN), n]; };
const lines = (a, b, c, d) => phone() ? (innerHeight < 700 ? a : b) : innerHeight < 700 ? c : innerHeight > 1000 ? d + 2 : d;

function brands() {
  const on = st.bd != null && BR.rows[st.bd]; $('bdv').hidden = !on; $('blv').hidden = !!on;
  if (!BR.rows.length) $('bn').textContent = '프랜차이즈 자료를 아직 받지 못했어요.';
  else if (on) $('bn').textContent = `${BR.yr}년 정보공개서에 본사가 적어 낸 숫자예요.`;
  else $('bn').textContent = `${BR.yr}년 공정거래위원회 가맹정보에서 가맹점이 많은 음식 브랜드 ${BR.rows.length}개를 골랐어요. 브랜드를 누르면 자세히 나와요.`;
  if (on) brOne(on); else [find1, mine, rise, versus, solo, town, kinds, pen][st.tab.br || 0]();
  side(); fit();
}
const SORT = { n: ['가맹점 많은 순', (a, b) => b[3] - a[3]], cl: ['폐점률 낮은 순', (a, b) => clo(a) - clo(b) || b[3] - a[3]], sal: ['매출 높은 순', (a, b) => b[8] - a[8]], cost: ['창업비 적은 순', (a, b) => (thin(a) ? 1e8 : a[14] || 1e9) - (thin(b) ? 1e8 : b[14] || 1e9)], pay: ['본전 빠른 순', (a, b) => (payb(a) ?? 1e9) - (payb(b) ?? 1e9)] };
const sorts = (cur, L) => `<span class="bsr">${L.map(k => `<button data-bs="${k}" class="${cur == k ? 'on' : ''}">${SORT[k][0]}</button>`).join('')}</span>`;
// 1. 브랜드 찾기
function find1() {
  const s = st.bs || 'n', t = (st.bq || '').toUpperCase().replace(/\s/g, ''), L = BR.rows.filter(x => inK(x[2]) && (!t || x[0].toUpperCase().replace(/\s/g, '').includes(t) || x[1].toUpperCase().includes(t))).sort(SORT[s][1]), [T, n] = pageOf('f', L, lines(6, 9, 9, 12));
  if (!$('bq')) $('bl0').innerHTML = `<div class="lbar"><span class="fl2">${fkSel('fk0')}<input id="bq" type="search" placeholder="브랜드나 본사 이름" aria-label="브랜드나 본사 이름" maxlength="30"></span><span id="bs0"></span></div><div class="tbl" id="bt"></div><div class="pgr" id="bp"></div>`;
  $('fk0').value = st.fk || 'all'; $('bs0').innerHTML = sorts(s, ['n', 'cl', 'sal', 'cost', 'pay']);
  $('bt').innerHTML = T.length ? `<table class="plain num brt"><thead><tr><th>브랜드</th><th class="pc">업종</th><th>가맹점</th><th class="pc">새로 연 곳</th><th>폐점률 ${qm('bclose')}</th><th>한 달 매출</th><th>창업비 ${qm('bcost')}</th><th class="pc">본전 기간 ${qm('bpay')}</th><th class="pc">비교</th></tr></thead><tbody>${T.map(x => { const c = clo(x), i = BR.rows.indexOf(x); return `<tr><td>${bb(x)}</td><td class="pc">${x[2]}</td><td>${f(x[3])}곳</td><td class="pc">${f(x[4])}곳</td><td class="${c > 15 ? 'bad' : ''}">${c.toFixed(1)}%</td><td>${x[8] ? f(x[8] / 12) + '만원' : NO}</td><td>${costB(x)}</td><td class="pc">${mon1(payb(x))}</td><td class="pc"><button class="chk${(st.bc || []).includes(i) ? ' on' : ''}" data-bc="${i}">${(st.bc || []).includes(i) ? '담음' : '담기'}</button></td></tr>`; }).join('')}</tbody></table>` : '<p class="note">찾는 브랜드가 없어요. 가맹점이 많은 브랜드만 모았어요.</p>';
  $('bp').innerHTML = pgr('f', n) + `<span>${src('ftcb')}</span>`;
}
// 2. 내 예산으로 되는 브랜드
function mine() {
  const B = v('budget'), E = shopCost(), R = B - E, s = ['pay', 'sal', 'cost', 'n', 'cl'].includes(st.bs) ? st.bs : 'pay', A = BR.rows.filter(x => x[14] && !thin(x) && inK(x[2])), L = A.filter(x => x[14] <= R).sort(SORT[s][1]), near = A.filter(x => x[14] > R && x[14] <= R + 2000).sort((a, b) => a[14] - b[14]), [T, n] = pageOf('m', L, lines(5, 7, 7, 10));
  $('bl1').innerHTML = `<div class="eq num"><span>내 예산<b>${w(B)}</b></span><i>빼기</i><span>점포 보증금<b>${w(v('dep'))}</b></span>${v('key') ? `<i>빼기</i><span>권리금<b>${w(v('key'))}</b></span>` : ''}<i>빼기</i><span>홍보와 허가<b>${w(v('ad'))}</b></span><i>빼기</i><span>남겨 둘 돈<b>${w(v('keep'))}</b></span><i>같음</i><span class="eqr">본사에 낼 수 있는 돈<b>${w(R)}</b></span></div>
<div class="lbar">${fkSel('fk1')}<p class="say">이 돈으로 <b>${L.length}개 브랜드</b>를 열 수 있어요.${near.length ? ` 2,000만원까지 더 있으면 ${near.length}개가 늘어요.` : ''} 본사가 시설비를 적지 않은 브랜드는 뺐어요.</p>${sorts(s, ['pay', 'sal', 'cost'])}</div>
${T.length ? `<div class="tbl"><table class="plain num brt"><thead><tr><th>브랜드</th><th class="pc">업종</th><th>창업비</th><th class="pc">점포 얻는 돈까지</th><th>남는 예산</th><th>한 달 매출</th><th>본전 기간 ${qm('bpay')}</th><th class="pc">폐점률</th></tr></thead><tbody>${T.map(x => `<tr><td>${bb(x)}</td><td class="pc">${x[2]}</td><td>${w(x[14])}</td><td class="pc">${w(x[14] + E)}</td><td class="good">${w(R - x[14])}</td><td>${x[8] ? f(x[8] / 12) + '만원' : NO}</td><td>${mon1(payb(x))}</td><td class="pc${clo(x) > 15 ? ' bad' : ''}">${clo(x).toFixed(1)}%</td></tr>`).join('')}</tbody></table></div><div class="pgr">${pgr('m', n)}<button class="btn" data-go="home">예산 바꾸기</button></div>` : `<div class="empty">지금 예산으로 열 수 있는 브랜드가 없어요.${near.length ? ` 가장 가까운 곳은 ${nmB(near[0])}(${w(near[0][14])})예요.` : ''}<br><br><button class="btn btn-point" data-go="home">예산 바꾸기</button></div>`}`;
}
// 3. 뜨는 브랜드, 지는 브랜드
function rise() {
  const L = BR.rows.filter(x => inK(x[2]) && x[3] - x[4] + x[5] + x[6] >= 30), PN = lines(5, 8, 7, 11), up = [...L].sort((a, b) => grow(b) - grow(a)).slice(0, PN), dn = [...L].sort((a, b) => grow(a) - grow(b)).slice(0, PN), mx = Math.max(1, ...up.concat(dn).map(x => Math.min(100, Math.abs(grow(x)))));
  const t = (T, h, c, ok) => `<div><h4>${h}</h4><table class="plain num brt rz"><thead><tr><th>브랜드</th><th class="pc">업종</th><th>연 곳</th><th>닫은 곳</th><th>늘고 준 비율</th></tr></thead><tbody>${T.filter(ok).map(x => { const g = grow(x); return `<tr><td>${bb(x)}</td><td class="pc">${x[2]}</td><td>${f(x[4])}</td><td>${f(x[5] + x[6])}</td><td><u><i class="${c}" style="width:${Math.min(100, Math.abs(g)) / mx * 100}%"></i></u><b class="${g < 0 ? 'bad' : 'good'}">${g < 0 ? '-' : '+'}${Math.abs(g).toFixed(0)}%</b></td></tr>`; }).join('') || '<tr><td colspan="5">해당하는 브랜드가 없어요.</td></tr>'}</tbody></table></div>`;
  $('bl2').innerHTML = `<div class="lbar">${fkSel('fk2')}<p class="say">한 해 동안 새로 연 가맹점에서 문 닫은 가맹점을 빼고, 해가 시작될 때 가맹점 수로 나눴어요. 해가 시작될 때 30곳이 넘던 브랜드만 견줬어요. ${src('ftcb')}</p></div><div class="two rzz">${t(up, '뜨는 브랜드', 'up', x => grow(x) > 0)}${t(dn, '지는 브랜드', 'dn', x => grow(x) < 0)}</div><p class="note">빠르게 늘어난 브랜드는 문 연 지 얼마 안 된 가게가 많아 매출과 폐점률이 좋아 보일 수 있어요. 해마다 변화도 함께 보세요.</p>`;
}
// 4. 브랜드 비교
const BCO = ['#1a4fbc', '#d9480f', '#2b8a3e'];
const ROWS = [['규모', '가맹점', x => x[3], x => f(x) + '곳', 1], ['규모', '한 해에 새로 연 곳', x => x[4], x => f(x) + '곳', 1], ['규모', '늘고 준 비율', grow, x => x.toFixed(1) + '%', 1], ['장사', '한 달 매출', x => x[8] / 12 || null, x => f(x) + '만원', 1], ['장사', '평당 한 해 매출', x => x[9] || null, x => f(x) + '만원', 1], ['위험', '폐점률', clo, x => x.toFixed(1) + '%', 0], ['위험', '주인이 바뀐 비율', swap, x => x.toFixed(1) + '%', 0], ['돈', '창업비 합계', x => thin(x) ? null : x[14] || null, n => w(n), 0], ['돈', '가맹비와 교육비', x => x[14] ? x[10] + x[11] : null, n => w(n), 0], ['돈', '본전 기간', payb, n => mon(n), 0]];
function picks() { const P = (st.bc || []).filter(i => BR.rows[i]), L = BR.rows.map((x, i) => i).filter(i => BR.rows[i][2] == (P.length ? BR.rows[P[0]][2] : st.fk && st.fk != 'all' ? st.fk : st.kind != 'all' ? st.kind : '카페') && BR.rows[i][8] && BR.rows[i][14] && !thin(BR.rows[i])); for (const i of L) { if (P.length >= 3) break; if (!P.includes(i)) P.push(i); } return P.slice(0, 3); }
function versus() {
  const P = picks(), X = P.map(i => BR.rows[i]), G = [...new Set(ROWS.map(r => r[0]))], win = P.map(() => 0), by = {}; BR.rows.forEach((x, i) => (by[x[2]] ||= []).push(i));
  const body = ROWS.map((r, n) => { const V = X.map(x => r[2](x)), ok = V.filter(a => a != null), best = ok.length > 1 && new Set(ok.map(a => r[3](a))).size > 1 ? (r[4] ? Math.max : Math.min)(...ok) : null, mx = Math.max(...ok.map(Math.abs), .01); V.forEach((a, i) => { if (a === best) win[i]++; }); return `<tr>${n == 0 || ROWS[n - 1][0] != r[0] ? `<th class="gp" rowspan="${ROWS.filter(y => y[0] == r[0]).length}">${r[0]}</th>` : ''}<th>${r[1]}</th>${V.map(a => `<td class="${a === best ? 'bst' : ''}">${a == null ? NO : `<b>${r[3](a)}</b><u><i style="width:${Math.abs(a) / mx * 100}%"></i></u>`}</td>`).join('')}</tr>`; }).join('');
  const top = win.indexOf(Math.max(...win));
  $('bl3').innerHTML = `<div class="bcg"><div class="tbl"><table class="plain num bcm"><thead><tr><th colspan="2">비교할 브랜드<small>목록을 눌러 바꿀 수 있어요</small></th>${P.map((i, n) => `<th style="border-top:3px solid ${BCO[n]}"><select data-bi="${n}" aria-label="비교할 브랜드 ${n + 1}">${Object.entries(by).map(([k, L]) => `<optgroup label="${k}">${L.map(j => `<option value="${j}"${j == i ? ' selected' : ''}>${nmB(BR.rows[j])}</option>`).join('')}</optgroup>`).join('')}</select><small>${X[n][2]}, 나은 항목 ${win[n]}개</small></th>`).join('')}</tr></thead><tbody>${body}</tbody></table></div>
<aside class="opn"><h4>가맹점 수가 어떻게 변했나</h4>${chart(X.map(x => years(x).map(h => [h[0], h[1]])), BCO, n => f(n) + '곳')}<p class="mlg">${X.map((x, n) => `<span><i style="background:${BCO[n]}"></i>${nmB(x)}</span>`).join('')}</p><h4>한눈에</h4><ul class="why-list"><li>나은 항목이 가장 많은 곳은 <b>${nmB(X[top])}</b>예요. ${ROWS.length}개 가운데 ${win[top]}개예요.</li>${X.every(x => x[2] == X[0][2]) ? '' : '<li>업종이 서로 달라요. 매출과 창업비는 같은 업종끼리 견줘야 정확해요.</li>'}</ul><div class="bbt">${X.map(x => `<button class="btn" data-br="${BR.rows.indexOf(x)}">${nmB(x)} 자세히</button>`).join('')}</div></aside></div>`;
}
// 해마다 선 그림. L = [[해, 값] ...] 여러 줄
function chart(L, CO, fmt) {
  const A = L.flat(), Y = [...new Set(A.map(a => a[0]))].sort(); if (Y.length < 2) return '<p class="note">해마다의 숫자가 아직 없어요.</p>';
  const mx = Math.max(...A.map(a => a[1]), 1), X = y => 14 + (y - Y[0]) / (Y[Y.length - 1] - Y[0]) * 232, H = a => 108 - a / mx * 88;
  return `<svg class="lch" viewBox="0 0 260 130" role="img" aria-label="해마다 변화"><path d="M8 108H252" stroke="#d7dbe0"/>${Y.map(y => `<text x="${X(y)}" y="124" text-anchor="middle">${y}</text>`).join('')}${L.map((r, n) => r.length ? `<polyline points="${r.map(a => X(a[0]).toFixed(1) + ',' + H(a[1]).toFixed(1)).join(' ')}" fill="none" stroke="${CO[n]}" stroke-width="2.4"/>${r.map(a => `<circle cx="${X(a[0]).toFixed(1)}" cy="${H(a[1]).toFixed(1)}" r="3" fill="${CO[n]}"><title>${a[0]}년 ${fmt(a[1])}</title></circle>`).join('')}` : '').join('')}<text x="8" y="12">가장 많을 때 ${fmt(mx)}</text></svg>`;
}
// 5. 혼자 차리기와 비교
function solo() {
  const A = BR.rows.map((x, i) => [x, i]).filter(([x]) => KS.includes(x[2]) && x[8] && x[14] && !thin(x)); if (!A.length) { $('bl4').innerHTML = '<p class="note">견줄 브랜드가 없어요.</p>'; return; }
  if (!A.some(a => a[1] == st.so)) st.so = (A.find(a => a[0][2] == st.kind) || A[0])[1];
  const x = BR.rows[st.so], k = x[2], j = KS.indexOf(k), [c0, s0, sv] = K[k], sd = $('sido').value, rg = $('region').value;
  const Z = C.filter(c => c.k == k && (sd == 'all' || regOf(c.d[0]) == sd) && (rg == 'all' || c.d[0].startsWith(rg))).sort((a, b) => b.sc - a.sc), c = (st.cur && find(st.cur)?.k == k && find(st.cur)) || Z[0] || C.filter(c => c.k == k)[0];
  const my = v('fac'), r = c ? c.S / (s0 / 12) : 1, S = [s0 / 12 * r, x[8] / 12 * r], F = [my, x[14]], N = S.map(s => s * OPM), pb = [Math.ceil(my / N[0]), Math.ceil((x[14] - x[12]) / N[1])], rent = c ? c.rent : 0, W = (a, b, hi) => a == b ? ['', ''] : (hi ? a > b : a < b) ? ['bst', ''] : ['', 'bst'];
  const R = [['시설비나 본사에 내는 돈', F.map(w), W(...F)], ['점포 얻는 돈까지 더하면', F.map(a => w(a + shopCost())), W(...F)], ['예상 한 달 매출', S.map(a => f(a) + '만원'), W(...S, 1)], ['한 달 월세', [f(rent) + '만원', f(rent) + '만원'], ['', '']], ['월세가 매출에서 차지하는 비율', S.map(a => (rent / a * 100).toFixed(1) + '%'), W(...S, 1)], ['한 달에 남는 돈', N.map(a => f(a) + '만원'), W(...N, 1)], ['본전 기간', pb.map(mon), W(...pb)]];
  const by = {}; A.forEach(([b, i]) => (by[b[2]] ||= []).push([b, i]));
  $('bl4').innerHTML = `<div class="lbar"><span class="fl2"><select id="so" aria-label="견줄 브랜드">${Object.entries(by).map(([g, L]) => `<optgroup label="${g}">${L.map(([b, i]) => `<option value="${i}"${i == st.so ? ' selected' : ''}>${nmB(b)}</option>`).join('')}</optgroup>`).join('')}</select></span><p class="say">${c ? `<b>${esc(c.d[0])}</b>에서 ${k} 가게를 연다고 보고 견줬어요. 월세는 ${v('py')}평 기준이에요.` : ''}</p></div>
<div class="sog"><div class="tbl"><table class="plain num som"><thead><tr><th></th><th>혼자 차리기<small>${k} 가게 전국 평균</small></th><th>${nmB(x)}<small>가맹점 평균</small></th></tr></thead><tbody>${R.map(a => `<tr><th>${a[0]}</th><td class="${a[2][0]}">${a[1][0]}</td><td class="${a[2][1]}">${a[1][1]}</td></tr>`).join('')}<tr><th>얼마나 오래가나</th><td>3년 생존율 ${sv}%</td><td>한 해 폐점률 ${clo(x).toFixed(1)}%</td></tr></tbody></table><p class="note">매출은 전국 평균에 이 동네 경쟁 정도를 더하거나 뺀 추정이에요. 남는 돈은 두 쪽 모두 외식업 평균 이익률 ${(OPM * 100).toFixed(1)}%로 셈했고, 브랜드마다 다른 로열티와 물건값은 아직 빼지 않았어요. 생존율과 폐점률은 재는 방법이 달라 그대로 견줄 수 없어요.</p></div>
<div class="soc"><section><h4>혼자 차리면</h4><ul class="why-list"><li class="plus">메뉴, 가격, 물건 사는 곳을 내가 정해요.</li><li class="plus">로열티와 가맹비가 없어요.</li><li class="minus">메뉴 개발과 홍보를 혼자 해야 해요.</li><li class="minus">이름이 알려질 때까지 버틸 돈이 더 필요해요.</li></ul></section><section><h4>${nmB(x)} 가맹점이면</h4><ul class="why-list"><li class="plus">가맹점 ${f(x[3])}곳의 이름값으로 시작해요.</li><li class="plus">메뉴와 교육을 본사가 줘요. 교육비는 ${w(x[11])}이에요.</li><li class="minus">도중에 그만두면 위약금을 낼 수 있어요.</li><li class="minus">로열티와 본사 물건값이 달마다 나가요. 정보공개서에서 꼭 확인하세요.</li></ul></section><div class="bbt"><button class="btn" data-br="${st.so}">${nmB(x)} 자세히</button>${c ? `<button class="btn" data-open="${esc(c.id)}">${esc(c.d[0].split(' ').pop())} 자세히</button>` : ''}</div></div></div>`;
}
// 6. 우리 동네 프랜차이즈. bs/<지역>.json = {d: [동], b: {브랜드: [동 번호, 몇 곳, ...]}}
const tReg = () => st.tg || ($('sido').value == 'all' ? '대구' : $('sido').value);
const regSel = id => `<select id="${id}" class="tg1" aria-label="지역">${DB.regs.filter(r => r[1]).map(r => `<option value="${r[0]}"${r[0] == tReg() ? ' selected' : ''}>${SIDO[r[0]] || r[0]}</option>`).join('')}</select>`;
const bestAt = (d, k) => C.filter(c => c.d[0] == d && (!k || c.k == k)).sort((a, b) => b.sc - a.sc)[0];
const pts = (reg, N, tx) => { const X = new Map(D.filter(d => regOf(d[0]) == reg).map(d => [d[0].slice(reg.length + 1), d])), mx = Math.max(1, ...Object.values(N)); return Object.entries(N).map(([d, n]) => [X.get(d), d, n]).filter(a => a[0]).sort((a, b) => a[2] - b[2]).map(([r, d, n]) => [...posOf(r), heat(n / mx), .88, { d: r, id: bestAt(r[0])?.id, t: `${d}, ${tx} ${n}곳` }]); };
const heat = t => t > .6 ? '#b3261e' : t > .35 ? '#e0701c' : t > .15 ? '#efb13f' : '#7fa3dd';
function bmap(id, W, H, reg, P) { TIP[id] = []; const o = { n: regNo(reg), gu: '', P, T: [] }; if ($(id)) { $(id).o0 = o; atlas(id, W, H, o); } }
async function town() {
  const reg = tReg(), box = $('bl5'), key = st.tk = {}; let B;
  if (!box.innerHTML) box.innerHTML = '<p class="note">가게를 세는 중이에요.</p>';
  try { B = await load1(`bs/${regNo(reg)}.json`); } catch (e) { box.innerHTML = `<p class="note">${e.code == 404 ? '동네마다 센 자료가 아직 없어요. 다음에 자료를 새로 받을 때 나와요.' : why(e)}</p>`; return fit(); }
  if (key != st.tk) return;
  const all = {}, L = Object.entries(B.b).map(([i, a]) => { const x = BR.rows[i], m = {}; for (let n = 0; n < a.length; n += 2) { m[B.d[a[n]]] = a[n + 1]; if (inK(x[2])) all[B.d[a[n]]] = (all[B.d[a[n]]] || 0) + a[n + 1]; } return [x, m]; }).filter(a => inK(a[0][2])), dg = B.d.includes(st.td) ? st.td : '', T0 = L.map(([x, m]) => [x, dg ? m[dg] || 0 : sum(Object.values(m), n => n)]).filter(a => a[1]).sort((a, b) => b[1] - a[1]), [T, n] = pageOf('t', T0, lines(5, 8, 7, 11)), mx = T0[0]?.[1] || 1, tot = sum(T0, a => a[1]), top = Object.entries(all).sort((a, b) => b[1] - a[1]).slice(0, lines(0, 3, 4, 7)), row = dg && D.find(d => d[0] == reg + ' ' + dg);
  box.innerHTML = `<div class="lbar"><span class="fl2">${regSel('tg1')}<select id="td1" aria-label="동네"><option value="">${SIDO[reg] || reg} 전체</option>${[...B.d].sort((a, b) => a.localeCompare(b, 'ko')).map(d => `<option${d == dg ? ' selected' : ''}>${esc(d)}</option>`).join('')}</select>${fkSel('fk5')}</span><p class="say">${esc(dg || SIDO[reg] || reg)}에 프랜차이즈 가게가 <b>${f(tot)}곳</b> 있어요.${row ? ` 음식 가게 ${f(row[1])}곳 가운데 ${(tot / row[1] * 100).toFixed(0)}%예요.` : ''} ${qm('bcount')}</p></div>
<div class="tng"><div class="tnm">${mapBox('cv6', 330, 300)}<p class="mlg"><span><i style="background:#b3261e"></i>많음</span><span><i style="background:#efb13f"></i>보통</span><span><i style="background:#7fa3dd"></i>적음</span></p></div><div><h4>${esc(dg ? dg.split(' ').pop() : reg)}에 많은 브랜드</h4><div class="tbl"><table class="plain num brt rz"><thead><tr><th>브랜드</th><th class="pc">업종</th><th>${esc(dg ? '이 동네' : '이 지역')}</th></tr></thead><tbody>${T.map(([x, c]) => `<tr><td>${bb(x)}</td><td class="pc">${x[2]}</td><td><u><i style="width:${c / mx * 100}%"></i></u><b>${f(c)}곳</b></td></tr>`).join('') || '<tr><td colspan="3">찾은 가게가 없어요.</td></tr>'}</tbody></table></div><div class="pgr">${pgr('t', n)}</div></div>
<div class="tnt"><h4>프랜차이즈가 많은 동네</h4>${top.map(([d, c]) => `<button data-td1="${esc(d)}"><span>${esc(d)}</span><b class="num">${f(c)}곳</b></button>`).join('')}<p class="note">동네를 누르면 그 동네 브랜드만 나와요.</p></div></div>`;
  bmap('cv6', 330, 300, reg, pts(reg, all, '프랜차이즈')); fit();
}
// 7. 업종별 폐점률
function kinds() {
  const I = Object.entries(BR.ind).filter(x => x[1][1] >= 300).sort((a, b) => b[1][2] - a[1][2]), mx = Math.max(1, ...I.map(x => x[1][2]));
  $('bi').innerHTML = `<h4>업종별 폐점률 ${qm('bclose')} ${src('ftcb')}</h4><div class="ibr num">${I.map(([k, x]) => `<span>${k}</span><u><i style="width:${x[2] / mx * 100}%"></i></u><b>${x[2]}%</b><small>가맹점 ${f(x[1])}곳</small>`).join('')}</div><p class="note">혼자 차리는 가게는 이 숫자 대신 "자세히 보기"의 동네 폐업 비율을 보세요.</p>`;
}
function pen() { $('pO').textContent = w(v('pR') * v('pM') + v('pF') + v('pW')); }

// ── 브랜드 한 곳 ──
const rankOf = (x, L, g, hi) => { const a = g(x); return a == null ? null : 1 + L.filter(y => { const b = g(y); return b != null && (hi ? b > a : b < a); }).length; };
const QK = [['가맹점 수', x => x[3], 1], ['한 달 매출', x => x[8] || null, 1], ['평당 매출', x => x[9] || null, 1], ['늘어난 비율', grow, 1], ['낮은 폐점률', clo, 0], ['주인이 덜 바뀐 정도', swap, 0], ['적은 창업비', x => thin(x) ? null : x[14] || null, 0], ['빠른 본전', payb, 0]];
function brOne(x) {
  const P = peers(x[2]), i = st.bd, pb = payb(x), m = g => med(P.map(y => g(y))), sub = (g, fm) => { const a = m(g); return a == null || P.length < 4 ? '' : `<small>${x[2]} 가운데 값 ${fm(a)}</small>`; }, inC = (st.bc || []).includes(i);
  $('bdv').innerHTML = `<div class="dh"><div><button class="bkb" data-bd="x">목록으로</button><h1>${esc(x[0])}</h1><p>${esc(x[1])}, ${x[2]}${x[16]?.st ? `, ${x[16].st.slice(0, 4)}년에 가맹사업 시작` : ''}. ${x[2]} 브랜드 가운데 가맹점 수 ${rankOf(x, BR.rows.filter(y => y[2] == x[2]), y => y[3], 1)}위예요.</p></div><button class="btn" data-bc="${i}">${inC ? '비교에서 빼기' : '비교에 담기'}</button>${KS.includes(x[2]) && x[14] && !thin(x) ? `<button class="btn btn-point" data-bu="${i}">이 브랜드로 추천 보기</button>` : ''}</div>
<div class="kp num k6"><div><span>가맹점</span><b>${f(x[3])}곳</b>${sub(y => y[3], a => f(a) + '곳')}</div><div><span>한 달 매출</span><b>${x[8] ? f(x[8] / 12) + '만원' : NO}</b>${sub(y => y[8] || null, a => f(a / 12) + '만원')}</div><div><span>폐점률 ${qm('bclose')}</span><b class="${clo(x) > 15 ? 'bad' : ''}">${clo(x).toFixed(1)}%</b>${sub(clo, a => a.toFixed(1) + '%')}</div><div><span>창업비 ${qm('bcost')}</span><b>${costB(x)}</b>${sub(y => thin(y) ? null : y[14] || null, w)}</div><div><span>본전 기간 ${qm('bpay')}</span><b>${mon1(pb)}</b>${sub(payb, mon)}</div><div><span>주인이 바뀐 비율</span><b class="${swap(x) > 15 ? 'bad' : ''}">${swap(x).toFixed(1)}%</b>${sub(swap, a => a.toFixed(1) + '%')}</div></div>
${tabs('bd', ['한눈에', '창업비와 본전', '해마다 변화', '우리 동네', '본사'])}${tp('bd', 0, one0(x, P))}${tp('bd', 1, one1(x, P))}${tp('bd', 2, one2(x))}${tp('bd', 3, '<div id="bd3"></div>')}${tp('bd', 4, one4(x))}`;
  if (st.tab.bd == 3) near3(x);
}
function one0(x, P) {
  const L = P.includes(x) ? P : [...P, x], n = L.length, out = x[5] + x[6], s = x[3] - x[4] + out, mx = Math.max(s, x[3]), I = [];
  const g = grow(x), c = clo(x), cm = med(P.map(y => clo(y))), sm = med(P.map(y => y[8] || null)), pb = payb(x), pm = med(P.map(y => payb(y))), sw = swap(x);
  I.push(g > 10 ? ['plus', `한 해 동안 가맹점이 ${g.toFixed(0)}% 늘었어요.`] : g < -3 ? ['minus', `한 해 동안 가맹점이 ${(-g).toFixed(0)}% 줄었어요.`] : ['plus', '가맹점 수가 크게 변하지 않았어요.']);
  if (cm != null) I.push(c <= cm ? ['plus', `폐점률 ${c.toFixed(1)}%는 같은 업종 가운데 값보다 낮거나 같아요.`] : ['minus', `폐점률 ${c.toFixed(1)}%가 같은 업종 가운데 값 ${cm.toFixed(1)}%보다 높아요.`]);
  if (x[8] && sm) I.push(x[8] >= sm ? ['plus', `한 달 매출이 같은 업종 가운데 값보다 ${f((x[8] - sm) / 12)}만원 많아요.`] : ['minus', `한 달 매출이 같은 업종 가운데 값보다 ${f((sm - x[8]) / 12)}만원 적어요.`]); else if (!x[8]) I.push(['minus', '본사가 평균 매출을 적어 내지 않았어요. 계약 전에 꼭 물어보세요.']);
  if (pb && pm) I.push(pb <= pm ? ['plus', `본전 기간이 ${mon(pb)}로 같은 업종보다 짧은 편이에요.`] : ['minus', `본전 기간이 ${mon(pb)}로 같은 업종보다 긴 편이에요.`]);
  if (sw > 10) I.push(['minus', `한 해에 가게 ${f(x[7])}곳의 주인이 바뀌었어요. 왜 넘기는지 가맹점에 물어보세요.`]);
  const over = x[14] + shopCost() - v('budget'); if (thin(x)) I.push(['minus', '창업비에 인테리어와 설비 값이 거의 들어 있지 않아요. 실제로 드는 돈을 본사에 물어보세요.']); else if (x[14]) I.push(over > 0 ? ['minus', `점포 얻는 돈까지 더하면 내 예산보다 ${w(over)} 많아요.`] : ['plus', `점포 얻는 돈까지 더해도 내 예산에서 ${w(-over)} 남아요.`]);
  const bar = (l, a, co, t) => `<span>${l}</span><u><i style="width:${Math.max(a ? 1 : 0, a / mx * 100)}%;background:${co}"></i></u><b>${t}</b>`;
  return `<div class="g3 bo"><div><h4>좋은 점과 걸리는 점</h4><ul class="why-list">${I.map(a => `<li class="${a[0]}">${a[1]}</li>`).join('')}</ul></div>
<div><h4>${x[2]} 브랜드 ${n}개 가운데 몇 번째</h4><div class="kav">${QK.map(([l, g1, hi]) => { const r = rankOf(x, L, g1, hi); return `<span>${l}</span><u><i class="${r && r <= n / 3 ? 'me' : ''}" style="width:${r ? (n - r + 1) / n * 100 : 0}%"></i></u><b>${r ? r + '위' : '없음'}</b>`; }).join('')}</div><p class="note">막대가 길수록 같은 업종에서 앞선 쪽이에요.</p></div>
<div><h4>${BR.yr - 1}년 한 해 동안 가맹점</h4><div class="kav">${bar('해가 시작될 때', s, '#c3cad4', f(s) + '곳')}${bar('새로 연 곳', x[4], '#2b8a3e', '+' + f(x[4]))}${bar('계약이 끝난 곳', x[5], '#e0701c', (x[5] ? '-' : '') + f(x[5]))}${bar('도중에 해지한 곳', x[6], '#b3261e', (x[6] ? '-' : '') + f(x[6]))}${bar('해가 끝날 때', x[3], '#1a4fbc', f(x[3]) + '곳')}</div><p class="note">주인만 바뀐 곳은 ${f(x[7])}곳이에요. 100곳 가운데 ${sw.toFixed(0)}곳꼴이에요. ${src('ftcb')}</p></div></div>`;
}
function one1(x, P) {
  if (!x[14]) return '<p class="note">본사가 창업비를 적어 내지 않았어요. 계약 전에 받는 정보공개서에서 확인하세요.</p>';
  const X = [['가맹비', x[10], '#1a4fbc', '돌려받지 못하는 돈'], ['교육비', x[11], '#4c78c9', '돌려받지 못하는 돈'], ['본사 보증금', x[12], '#3f7f78', '계약이 끝나면 돌려받는 돈'], ['인테리어와 그 밖', x[13], '#8a5a00', '인테리어, 간판, 주방 기구 같은 돈']], T = x[14], E = [['점포 보증금', v('dep')], ['권리금', v('key')], ['홍보와 허가', v('ad')], ['남겨 둘 돈', v('keep')]].filter(a => a[1]), all = T + shopCost(), s = x[8] / 12, M = [['이익률이 낮을 때', .05], ['외식업 평균', OPM], ['이익률이 높을 때', .15]];
  const P1 = thin(x) ? '<p class="say bad">인테리어와 설비 값이 거의 들어 있지 않아요. 실제로는 더 들어요.</p>' : '';
  return `<div class="g3 bo"><div><h4>본사에 내는 창업비 <b class="num">${w(T)}</b></h4><div class="fbar">${X.map(a => `<i style="width:${a[1] / T * 100}%;background:${a[2]}"></i>`).join('')}</div><table class="plain num cst"><tbody>${X.map(a => `<tr><td><i style="background:${a[2]}"></i>${a[0]}<small>${a[3]}</small></td><td>${w(a[1])}</td><td>${(a[1] / T * 100).toFixed(0)}%</td></tr>`).join('')}</tbody></table>${P1}</div>
<div><h4>가게를 여는 데 드는 돈 모두</h4><table class="plain num cst"><tbody><tr><td>본사에 내는 창업비</td><td>${w(T)}</td></tr>${E.map(a => `<tr><td>${a[0]}</td><td>${w(a[1])}</td></tr>`).join('')}<tr class="tt"><td>합계</td><td>${w(all)}</td></tr></tbody></table><p class="say ${all > v('budget') ? 'bad' : 'good'}">내 예산 ${w(v('budget'))}${all > v('budget') ? `보다 ${w(all - v('budget'))} 많아요.` : `에서 ${w(v('budget') - all)} 남아요.`}</p><p class="note">점포 보증금과 남겨 둘 돈은 첫 화면에서 넣은 값이에요.</p></div>
<div><h4>본전 뽑는 기간 ${qm('bpay')}</h4>${thin(x) ? '<p class="note">시설비가 빠져 있어 본전 기간을 셈할 수 없어요.</p>' : s ? `<table class="plain num cst"><thead><tr><th>이익률</th><th>한 달에 남는 돈</th><th>본전 기간</th></tr></thead><tbody>${M.map(([l, m]) => `<tr class="${m == OPM ? 'tt' : ''}"><td>${l}<small>${(m * 100).toFixed(1).replace('.0', '')}%</small></td><td>${f(s * m)}만원</td><td>${mon(payb(x, m))}</td></tr>`).join('')}</tbody></table><p class="note">가맹점 평균 매출 ${f(s)}만원에서 추정했어요. 본사 보증금은 돌려받으니 빼고 셈했어요. 브랜드마다 남는 비율은 공개되지 않아요.</p>` : '<p class="note">본사가 평균 매출을 적어 내지 않아 셈할 수 없어요.</p>'}</div></div>`;
}
function one2(x) {
  const H = years(x); if (H.length < 2) return '<p class="note">이 브랜드는 지난해들의 숫자가 아직 없어요.</p>';
  const g = (t, i, fm, hi) => { const V = H.map(h => [h[0], i(h)]), mx = Math.max(...V.map(a => a[1] || 0), .01); return `<div><h4>${t}</h4><div class="bars num">${V.map((a, n) => `<span class="${n == V.length - 1 ? 'hi' : ''}"><em>${a[1] ? fm(a[1]) : a[1] === 0 && hi ? '0' : '없음'}</em><i style="height:${((a[1] || 0) / mx * (phone() ? 50 : 112)).toFixed(0)}px"></i><small>${a[0]}</small></span>`).join('')}</div></div>`; }, a = H[0], z = H[H.length - 1], up = z[1] - a[1];
  return `<p class="say">${a[0]}년 정보공개서부터 가맹점이 <b>${f(a[1])}곳에서 ${f(z[1])}곳</b>으로 ${up > 0 ? f(up) + '곳 늘었어요' : up < 0 ? f(-up) + '곳 줄었어요' : '그대로예요'}.${a[5] && z[5] ? ` 한 달 매출은 ${f(a[5] / 12)}만원에서 ${f(z[5] / 12)}만원이 됐어요.` : ''} ${src('ftcb')}</p><div class="g4 b5">${g('가맹점 수', h => h[1], f)}${g('한 달 매출(만원)', h => h[5] / 12, f)}${g('폐점률(%)', h => h[3] / Math.max(1, h[1] + h[3]) * 100, n => n.toFixed(1), 1)}${g('주인이 바뀐 곳', h => h[4], f, 1)}${g('창업비(만원)', h => h[6], f)}</div><p class="note">해는 정보공개서를 낸 해예요. 담긴 숫자는 대개 그 앞 해의 것이고, 본사가 적어 내지 않은 해는 빠져 있어요.</p>`;
}
async function near3(x) {
  const box = $('bd3'), reg = tReg(), i = st.bd; if (!box) return; if (!box.innerHTML) box.innerHTML = '<p class="note">가게를 세는 중이에요.</p>';
  let B, A; try { [B, A] = await Promise.all([load1(`bs/${regNo(reg)}.json`), load1('bs/all.json')]); } catch (e) { if (box.isConnected) box.innerHTML = `<p class="note">${e.code == 404 ? '동네마다 센 자료가 아직 없어요. 다음에 자료를 새로 받을 때 나와요.' : why(e)}</p>`; return fit(); }
  if (!box.isConnected) return;
  const no = !A[i], a = B.b[i] || [], N = {}; for (let n = 0; n < a.length; n += 2) N[B.d[a[n]]] = a[n + 1];
  const L = Object.entries(N), tot = sum(L, y => y[1]), PN = lines(3, 4, 4, 8), k = KS.includes(x[2]) ? x[2] : null, gap = C.filter(c => regOf(c.d[0]) == reg && (!k || c.k == k) && !N[c.d[0].slice(reg.length + 1)] && !judge(c)[0]).sort((p, q1) => q1.sc - p.sc), seen1 = new Set(), G = gap.filter(c => !seen1.has(c.d[0]) && seen1.add(c.d[0])).slice(0, PN);
  box.innerHTML = `<div class="lbar"><span class="fl2">${regSel('tg2')}</span><p class="say">${no ? '이 브랜드는 간판 이름이 정보공개서와 달라 정확히 셀 수 없어요.' : `${SIDO[reg] || reg}에 <b>${f(tot)}곳</b>, 전국에서 ${f(A[i][0])}곳을 찾았어요. 본사가 적어 낸 수는 ${f(x[3])}곳이에요.`} ${qm('bcount')}</p></div>${no ? '' : `<div class="tng"><div class="tnm">${mapBox('cv7', 330, innerHeight < 700 ? 215 : 300)}</div><div><h4>많은 동네</h4>${L.sort((p, q1) => q1[1] - p[1]).slice(0, PN).map(([d, c]) => `<p class="tr1"><span>${esc(d)}</span><b class="num">${c}곳</b></p>`).join('') || '<p class="note">이 지역에는 아직 없어요.</p>'}<h4 class="h4b">아직 없는 동네 가운데 점수 높은 곳</h4><div class="tnt">${G.map(c => `<button data-open="${esc(c.id)}"><span>${esc(c.d[0].split(' ').slice(1).join(' '))}, ${c.k}</span><b class="num">${c.sc}점</b></button>`).join('') || '<p class="note">Go를 받은 동네가 없어요.</p>'}</div></div><div id="bd3n"><p class="note">가까운 가게를 찾는 중이에요.</p></div></div>`}`;
  fit(); if (no) return;
  bmap('cv7', 330, innerHeight < 700 ? 215 : 300, reg, pts(reg, N, x[0].replace(/\(.*/, '')));
  // 내 후보 동네 가운데에서 가까운 같은 브랜드
  const c = (find(st.cur) && regOf(st.cur.split('|')[1]) == reg && find(st.cur)) || C.filter(y => regOf(y.d[0]) == reg && (!k || y.k == k)).sort((p, q1) => q1.sc - p.sc)[0], E = $('bd3n'); if (!c) { E.innerHTML = ''; return; }
  const nz = s => s.toUpperCase().replace(/&/g, '앤').replace(/[^0-9A-Z가-힣]/g, ''), W = A[i][1].filter(y => y.length > 1);
  try {
    const S = (await within(...posOf(c.d), 3000)).filter(s => { const t = nz(s[3]); return W.some(y => t.startsWith(y)); });
    if (!E.isConnected) return;
    E.innerHTML = `<h4>${esc(c.d[0].split(' ').pop())}에서 가까운 ${nmB(x)}</h4>${S.slice(0, PN + 2).map(s => `<p class="tr1"><span>${esc(s[3])}</span><b class="num">${s[7] < 1000 ? f(s[7]) + 'm' : (s[7] / 1000).toFixed(1) + 'km'}</b></p>`).join('') || '<p class="note">3km 안에 한 곳도 없어요.</p>'}<p class="note">${S.length ? `3km 안에 ${S.length}곳이 있어요. ` : ''}동네 음식 가게들의 한가운데에서 잰 곧은 거리예요. 본사가 지켜 주는 영업 구역은 계약서에서 확인하세요.</p>`;
  } catch (e) { if (E.isConnected) E.innerHTML = `<p class="note">${why(e)}</p>`; }
  fit();
}
function one4(x) {
  const o = x[16] || {}, g = x[17] || [1, x[3], []], F = o.fin, L = o.law, num = s => { const m = String(s ?? '').replace(/,/g, '').match(/-?\d+(\.\d+)?/g); return m ? sum(m, Number) / m.length : null; };
  const fin = F ? [['한 해 매출', 4], ['영업이익', 5], ['당기순이익', 6], ['자산', 1], ['빚', 3], ['내 돈(자본)', 2]].map(([l, n]) => [l, num(F[n])]).filter(a => a[1]) : [], u = .1;  // 천원 단위로 적혀 있음
  const bad = [], cap = F && num(F[2]), debt = F && num(F[3]), op = F && num(F[5]); if (F) { if (cap < 0) bad.push(['minus', '빚이 가진 것보다 많아요.']); else if (cap && debt / cap > 2) bad.push(['minus', `빚이 자본의 ${(debt / cap).toFixed(1)}배예요.`]); else if (cap) bad.push(['plus', '빚이 자본의 두 배를 넘지 않아요.']); if (op < 0) bad.push(['minus', '본업에서 손해를 봤어요.']); else if (op) bad.push(['plus', '본업에서 이익을 냈어요.']); } if (L) bad.push(L[0] + L[1] + L[2] ? ['minus', [L[0] && `공정위 시정조치를 ${L[0]}번 받았어요.`, L[1] && `가맹 소송에서 ${L[1]}번 졌어요.`, L[2] && `형벌을 ${L[2]}번 받았어요.`].filter(Boolean).join(' ')] : ['plus', '정보공개서에 적힌 시정조치, 소송 패소, 형벌이 없어요.']);
  return `<div class="g3 bo"><div><h4>${esc(x[1])}</h4><p class="say">음식 브랜드 <b>${g[0]}개</b>, 가맹점 <b>${f(g[1])}곳</b>을 거느려요.</p>${g[2].length ? `<p class="note">다른 브랜드: ${g[2].map(esc).join(', ')}${g[0] - 1 > g[2].length ? ' 등' : ''}</p>` : '<p class="note">다른 음식 브랜드는 없어요.</p>'}${o.st ? `<p class="note">${esc(x[0])} 가맹사업은 ${+o.st.slice(0, 4)}년에 시작했어요.</p>` : ''}${bad.length ? `<ul class="why-list">${bad.map(a => `<li class="${a[0]}">${a[1]}</li>`).join('')}</ul>` : ''}</div>
<div><h4>본사 살림과 법 위반</h4>${fin.length || L ? `<table class="plain num cst"><tbody>${fin.map(a => `<tr><td>${a[0]}</td><td class="${a[1] < 0 ? 'bad' : ''}">${w(Math.round(a[1] * u))}</td></tr>`).join('')}${L ? `<tr><td>공정위 시정조치</td><td>${L[0]}번</td></tr><tr><td>가맹 소송에서 진 횟수</td><td>${L[1]}번</td></tr><tr><td>형벌 선고</td><td>${L[2]}번</td></tr>` : ''}</tbody></table>${fin.length ? `<p class="note">${esc(F[0] || '')}년 숫자이고, 공정위가 5% 안팎으로 묶어서 공개해요.</p>` : ''}` : `<p class="say">본사의 재무와 법 위반 횟수는 아직 이 화면에 없어요.</p><p class="note">공정위 정보공개서에서 바로 볼 수 있어요. 본사 이름으로 찾으세요.</p><a class="btn btn-point" href="https://franchise.ftc.go.kr/" target="_blank" rel="noopener noreferrer">정보공개서 열기</a>`}</div>
<div><h4>본사에 꼭 물어볼 것</h4><ul class="docs"><li><b>로열티와 광고비</b> 매출이 줄어도 그대로 내는지 물어봐요.</li><li><b>본사 물건</b> 꼭 본사에서 사야 하는 것과 값을 받아 봐요.</li><li><b>영업 구역</b> 같은 브랜드를 얼마나 가까이 낼 수 있는지 봐요.</li><li><b>점주 이야기</b> 가까운 가맹점 두 곳은 직접 가서 물어봐요.</li></ul></div></div>`;
}
// 이 메뉴의 단추와 고르는 칸
function brandClick(d) {
  if (d.br) { st.bd = +d.br; st.tab.bd = 0; if (cur != 'brand') go('brand'); else brands(); return 1; }
  if (d.bd) { st.bd = null; brands(); return 1; }
  if (d.bu) { const x = BR.rows[d.bu]; st.br = { i: +d.bu, nm: nmB(x), k: x[2], cost: x[14] }; st.how = 'fr'; st.kind = x[2]; for (const i of ['kind', 'how']) [...$(i).children].forEach(y => y.classList.toggle('on', y.dataset.v == st[i])); st.pg = 0; draw(); go('list'); return 1; }
  if (d.bc) { const i = +d.bc, L = st.bc || []; st.bc = L.includes(i) ? L.filter(y => y != i) : [i, ...L].slice(0, 3); brands(); return 1; }
  if (d.bs) { st.bs = d.bs; st.fp = {}; brands(); return 1; }
  if (d.fp) { const [k, n] = d.fp.split(':'); st.fp[k] += +n; brands(); return 1; }
  if (d.td1) { st.td = d.td1; st.fp = {}; brands(); return 1; }
}
function brandInput(t) {
  if (t.id == 'bq') { st.bq = t.value; (st.fp ||= {}).f = 0; find1(); fit(); return 1; }
  if (t.classList.contains('fk')) { st.fk = t.value; st.fp = {}; st.bc = st.bc?.length ? st.bc : undefined; brands(); return 1; }
  if (t.dataset.bi) { const P = picks(); P[+t.dataset.bi] = +t.value; st.bc = [...new Set(P)]; brands(); return 1; }
  if (t.id == 'so') { st.so = +t.value; brands(); return 1; }
  if (t.classList.contains('tg1')) { st.tg = t.value; st.td = ''; st.fp = {}; brands(); return 1; }
  if (t.id == 'td1') { st.td = t.selectedIndex ? t.value : ''; st.fp = {}; brands(); return 1; }
}
