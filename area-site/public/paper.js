// 7단계 보고서 출력: 고른 가게 한 곳을 A4 여러 장으로 모아 인쇄하거나 PDF로 저장. app.js보다 먼저 읽히므로 app.js의 이름은 함수 안에서만 씀
const PPS = [['한눈에 보기', '점수, 예상 매출, 드는 돈'], ['손익과 동네', '매출에 따라 남는 돈, 동네 숫자'], ['후보 비교', '고른 세 곳을 같은 기준으로'], ['계약 전 확인', '확인표, 물어볼 것, 메모']];
const paperOn = () => { const a = store.get('pps'); return Array.isArray(a) && a.length == 4 ? a : [1, 1, 1, 1]; };
const pday = () => { const d = new Date(); return `${d.getFullYear()}년 ${d.getMonth() + 1}월 ${d.getDate()}일`; };
const row2 = L => `<table class="pt num"><tbody>${L.map(x => `<tr><th>${x[0]}</th><td>${x[1]}</td></tr>`).join('')}</tbody></table>`;
const money = n => n < 0 ? f(-n) + '만원 모자라요' : f(n) + '만원';

function paperPick() { return find(st.pp) || find(st.cur) || st.best || find(cmp[0]); }
function paper() {
  const c = paperPick(), on = paperOn();
  if (!c) { $('pcol').innerHTML = ''; $('pv').innerHTML = '<div class="empty"><b>보고서로 만들 가게가 없어요</b>조건 정하기에서 지역이나 업종을 넓혀 보세요.</div>'; return; }
  st.pp = c.id;
  const O = [...new Set([c.id, st.cur, ...cmp, ...(st.topL || [])])].map(find).filter(Boolean).slice(0, 12), t = store.get('ppt') || {};
  $('pcol').innerHTML = `<label class="pf">보고서로 만들 가게<select id="ppc">${O.map(o => `<option value="${esc(o.id)}"${o.id == c.id ? ' selected' : ''}>${o.k}, ${o.d[0]}</option>`).join('')}</select></label>
<div class="pf">넣을 내용${PPS.map((x, i) => `<label class="ck pck"><input type="checkbox" class="ppk" data-i="${i}"${on[i] ? ' checked' : ''}${i ? '' : ' disabled'}><span><b>${x[0]}</b>${x[1]}</span></label>`).join('')}</div>
<label class="pf">제목<input id="ppT" maxlength="40" value="${esc(t.T || '')}" placeholder="${c.k} 창업 검토 보고서"></label>
<label class="pf">메모<textarea id="ppM" maxlength="220" rows="3" placeholder="함께 볼 사람에게 남길 말을 적어요">${esc(t.M || '')}</textarea></label>
<button class="btn btn-point" id="ppP">인쇄하거나 PDF로 저장</button><p class="note">인쇄 창의 프린터 칸에서 "PDF로 저장"을 고르면 파일로 남아요.</p>`;
  paperDraw();
}
function paperDraw() {
  const c = paperPick(); if (!c) return;
  const on = paperOn(), L = [page1, page2, page3, page4].filter((_, i) => !i || on[i]);
  st.ppn = L.length; st.ppL = L.map((g, i) => `<article class="pg"><header><span>상권분석</span><span>${pday()}</span></header>${g(c)}<footer><span>자료는 ${+DB.made.slice(0, 4)}년 ${+DB.made.slice(5, 7)}월 ${+DB.made.slice(8, 10)}일에 모았어요. 매출과 남는 돈은 평균으로 어림한 값이고 결과를 약속하지 않아요.</span><b>${i + 1} / ${L.length}</b></footer></article>`);
  st.ppi = Math.min(st.ppi || 0, L.length - 1);
  paperFit(); side();
}
// 미리 보기 크기: 칸에 들어가는 만큼 한 장이나 두 장씩 나란히
function paperFit() {
  const col = $('pcol'), pv = $('pv'); if (!st.ppL || !col.firstChild) return;
  const ph = phone(), vb = pv.closest('.vb'), W = 794, H = 1123;
  col.style.zoom = 1;
  const room = vb.parentNode.getBoundingClientRect().bottom - vb.getBoundingClientRect().top - 4;
  if (!ph) { let z = Math.min(1.15, Math.max(1, innerHeight / 700)); for (; z > .7; z -= .04) { col.style.zoom = z; if (col.getBoundingClientRect().height <= room) break; } }
  const bw = pv.clientWidth, bh = ph ? 1e4 : room - 46;
  const two = !ph && st.ppn > 1 && (bw - 18) / 2 >= W * bh / H * .8, s = Math.min(bh / H, (two ? (bw - 18) / 2 : bw) / W), n = two ? 2 : 1;
  st.pps = n; st.ppi = Math.floor((st.ppi || 0) / n) * n;
  pv.innerHTML = `<div class="pvs">${st.ppL.slice(st.ppi, st.ppi + n).map(h => `<div class="pw" style="width:${Math.floor(W * s)}px;height:${Math.floor(H * s)}px"><div style="transform:scale(${s})">${h}</div></div>`).join('')}</div>${st.ppn > n ? `<div class="pgr"><button class="btn" data-ppi="${-n}"${st.ppi ? '' : ' disabled'}>앞 쪽</button><span class="num">${st.ppi + 1}${n > 1 && st.ppi + 2 <= st.ppn ? '~' + (st.ppi + 2) : ''} / ${st.ppn}쪽</span><button class="btn" data-ppi="${n}"${st.ppi + n < st.ppn ? '' : ' disabled'}>다음 쪽</button></div>` : ''}`;
}

function page1(c) {
  const t = store.get('ppt') || {}, LB = ['손님', '경쟁', '월세', '창업비', '생존', '현장'], MX = [25, 15, 20, 15, 15, 10], j = judge(c), left = v('budget') - c.tot, pb = back(c);
  const SP = [[st.how == 'fr' ? '시설비와 가맹비' : '시설과 집기', c.fac], ['보증금', v('dep')], ['권리금', v('key')], ['홍보와 허가', v('ad')], ['남겨 둘 돈', v('keep')]].filter(x => x[1]);
  return `<h1>${esc(t.T || c.k + ' 창업 검토 보고서')}</h1><p class="ps1">${c.d[0]}, ${c.k}, ${st.how == 'fr' ? '프랜차이즈' + (st.br?.k == c.k ? '(' + esc(st.br.nm) + ')' : '') : '혼자 차리기'}, ${v('py')}평 기준</p>
<section class="pj t${j[0]}"><b>${GO[j[0]][0]}</b><div><strong>${GO[j[0]][1]}</strong><span>${j[1]}</span></div><em>${c.sc}<small>점</small></em></section>
<div class="pk4 num">${[['예상 월매출', f(c.S * .8) + '~' + f(c.S * 1.2) + '만원'], ['한 달에 남는 돈', money(c.pf)], ['손해 안 보는 매출', f(c.be) + '만원'], ['시설비를 되찾는 기간', mon(pb)]].map(x => `<div><span>${x[0]}</span><b>${x[1]}</b></div>`).join('')}</div>
<div class="p2"><section><h2>항목별 점수</h2><div class="ppsc num">${LB.map((l, i) => `<span>${l}</span><u><i style="width:${c.pt[i] / MX[i] * 100}%"></i></u><b>${c.pt[i]} / ${MX[i]}</b>`).join('')}</div></section>
<section><h2>드는 돈</h2><table class="pt num"><tbody>${SP.map(x => `<tr><th>${x[0]}</th><td>${w(x[1])}</td></tr>`).join('')}<tr class="ts"><th>모두 더하면</th><td>${w(c.tot)}</td></tr><tr><th>내 예산 ${w(v('budget'))}</th><td class="${left < 0 ? 'bad' : 'good'}">${left < 0 ? w(-left) + ' 모자라요' : w(left) + ' 남아요'}</td></tr></tbody></table></section></div>
<section><h2>좋은 점과 살펴볼 점</h2><ul class="why-list">${pros(c)}</ul></section>
${t.M ? `<section><h2>메모</h2><p class="pmm pm0">${esc(t.M).replace(/\n/g, '<br>')}</p></section>` : ''}`;
}
function page2(c) {
  const mine = st.sim == c.id, S = mine ? v('sS') : Math.round(c.S), mt = mine ? v('sC') / 100 : MAT, dl = mine ? v('sD') / 1000 : 0, rent = mine ? v('sR') : c.rent, etc = mine ? v('sF') : Math.round(c.F), ppl = mine ? v('sM') + v('sW') : 0, m = 1 - mt - dl, fx = rent + etc + ppl, be = m > 0 ? fx / m : 0, r = c.d, p = PP[r[0]], h = p?.[0], one = v('sU') || 15000, br = st.how == 'fr' && st.br?.k == c.k && BR.rows[st.br.i];
  return `<h1>손익과 동네</h1><p class="ps1">${c.k}, ${r[0]}${mine ? '. 손익 계산 화면에서 정한 값으로 셈했어요' : ''}</p>
<div class="p2"><section><h2>한 달 손익</h2><table class="pt num"><tbody>${[['매출', S], ['재료비', -S * mt], ['배달 수수료', -S * dl], ['월세', -rent], ['그 밖의 비용', -etc], ['인건비', -ppl]].filter(x => Math.round(x[1])).map(x => `<tr><th>${x[0]}</th><td>${x[1] < 0 ? '-' : ''}${f(Math.abs(x[1]))}만원</td></tr>`).join('')}<tr class="ts"><th>남는 돈</th><td class="${S * m < fx ? 'bad' : 'good'}">${money(S * m - fx)}</td></tr></tbody></table></section>
<section><h2>매출이 달라지면</h2><table class="pt num"><tbody>${[['절반만 팔리면', .5], ['20% 덜 팔리면', .8], ['그대로 팔리면', 1], ['20% 더 팔리면', 1.2]].map(x => { const n = S * x[1] * m - fx; return `<tr><th>${x[0]}</th><td class="${n < 0 ? 'bad' : ''}">${money(n)}</td></tr>`; }).join('')}<tr class="ts"><th>손해 안 보는 매출</th><td>${f(be)}만원</td></tr></tbody></table><p class="pn">손님 한 명이 ${f(one)}원을 쓰면 하루에 ${f(Math.ceil(be * 1e4 / 26 / one))}명이 와야 해요. 한 달에 26일 연다고 봤어요.</p></section></div>
<section><h2>${r[0].split(' ').slice(1).join(' ')} 숫자</h2><div class="p2">${row2([['주민', f(r[2]) + '명'], ['음식 가게', f(r[1]) + '곳'], [c.k + ' 가게', f(c.n) + '곳'], [c.k + ' 한 곳에 주민', f(r[2] / c.n) + '명']])}${row2([['1층 평당 월세', r[6].toFixed(1) + '만원'], ['빈 상가', r[7] + '%'], ['석 달 동안 문 닫은 비율', (c.cr * 100).toFixed(1) + '%'], ['3년 생존율(전국 ' + c.k + ')', c.sv + '%']])}</div></section>
${h ? `<section><h2>시간대별 사람 수</h2>${bars(h, h.map((_, i) => i + '시'), { u: '천', hi: i => (i > 10 && i < 14) || (i > 17 && i < 21), lab: i => i == 3 || i == 12 || i == 19, tick: i => i % 3 == 0 })}<p class="pn">진한 막대는 점심과 저녁이에요. 단위는 천 명이고, 집에 있는 주민도 들어 있어요. 출처: ${SRC[p[3]][1]}</p></section>` : ''}
${br ? `<section><h2>${esc(nmB(br))}</h2><div class="p2">${row2([['본사에 내는 창업비', br[14] ? w(br[14]) : '자료 없음'], ['가맹점', f(br[3]) + '곳']])}${row2([['가맹점 평균 한 달 매출', br[8] ? f(br[8] / 12) + '만원' : '자료 없음'], ['한 해에 새로 연 곳', f(br[4]) + '곳']])}</div></section>` : ''}
<p class="pn">출처: 소상공인시장진흥공단 상가정보, 행정안전부 주민등록 인구, 한국부동산원 상업용부동산 임대동향, 식품안전나라, 국세청, 농림축산식품부, 공정거래위원회</p>`;
}
function page3(c) {
  const X = [c, ...cmp.map(find).filter(x => x && x.id != c.id)].slice(0, 3), R = cmpRows(), best = [...X].sort((a, b) => b.sc - a.sc)[0];
  return `<h1>후보 비교</h1><p class="ps1">파란 숫자가 줄마다 가장 나은 값이에요</p>
<table class="pt pc num"><thead><tr><th></th>${X.map(x => `<th>${x.k}<br>${x.d[0]}</th>`).join('')}</tr></thead><tbody><tr><th>점수</th>${X.map(x => `<td class="${x.sc == best.sc ? 'win' : ''}">${x.sc}점 ${GO[judge(x)[0]][0]}</td>`).join('')}</tr>${R.map(r => { const a = X.map(r[2]), b = r[4] ? Math.max(...a) : Math.min(...a), same = a.every(x => x == a[0]); return `<tr><th>${r[1]}</th>${a.map(x => `<td class="${x == b && !same ? 'win' : ''}">${r[3](x)}</td>`).join('')}</tr>`; }).join('')}</tbody></table>
<section><h2>먼저 가 볼 곳</h2><p class="pmm"><b>${best.k}, ${best.d[0]}</b> 점수가 ${best.sc}점으로 가장 높아요. ${judge(best)[1]}.</p></section>`;
}
function page4(c) {
  const d = c.d[0], a = vis[d] || [], p = pap[d] || [], s = seen[d] || [], bx = (x, t) => `<li class="${x ? 'ok' : ''}"><i>${x ? '✓' : ''}</i><span>${t}</span></li>`, N = CHK.length + DOCS.length;
  return `<h1>계약 전 확인</h1><p class="ps1">${d}. ${N}가지 가운데 ${ready(d)}가지를 확인했어요</p>
<div class="p2"><section><h2>가서 보기</h2><ul class="pch">${CHK.map((x, i) => bx(a[i], x)).join('')}</ul></section><section><h2>3분 동안 지나간 사람</h2><table class="pt num"><thead><tr><th></th><th>낮 12시</th><th>오후 3시</th><th>저녁 6시</th></tr></thead><tbody>${['평일', '주말'].map((x, i) => `<tr><th>${x}</th>${[0, 1, 2].map(j => `<td>${s[i * 3 + j] ? esc(s[i * 3 + j]) + '명' : ''}</td>`).join('')}</tr>`).join('')}</tbody></table><p class="pn">빈칸은 가서 세어 적으세요. 20을 곱하면 한 시간에 지나가는 사람이에요.</p></section></div>
<section><h2>서류와 집주인에게 확인하기</h2><ul class="pch p2">${DOCS.map((x, i) => bx(p[i], `<b>${x[0]}</b> ${x[1]}`)).join('')}</ul></section>
<section><h2>이 동네에서 꼭 물어볼 것</h2><ol class="pq">${asks(d).map(x => `<li><b>${x[0]}</b>${x[1]}</li>`).join('')}</ol></section>
<section class="ppw"><h2>적어 두기</h2><p>주소</p><p>보증금과 월세</p><p>권리금</p><p>부동산 연락처</p><p></p></section>`;
}
function paperPrint(on) {
  let e = $('prn'); if (!on) { e?.remove(); document.documentElement.classList.remove('prp'); return; }
  if (cur != 'paper' || !st.ppL) return;
  if (!e) { e = document.createElement('div'); e.id = 'prn'; document.body.append(e); }
  e.innerHTML = st.ppL.join(''); document.documentElement.classList.add('prp');
}
addEventListener('beforeprint', () => paperPrint(1)); addEventListener('afterprint', () => paperPrint(0));
function paperClick(b) {
  if (b.dataset.ppi) { st.ppi = Math.max(0, (st.ppi || 0) + +b.dataset.ppi); paperFit(); return 1; }
  if (b.id == 'ppP') { print(); return 1; }
}
function paperInput(t) {
  if (t.id == 'ppc') { st.pp = t.value; st.ppi = 0; paper(); return 1; }
  if (t.classList.contains('ppk')) { const a = [...paperOn()]; a[+t.dataset.i] = +t.checked; store.set('pps', a); paperDraw(); return 1; }
  if (t.id == 'ppT' || t.id == 'ppM') { store.set('ppt', { T: $('ppT').value, M: $('ppM').value }); paperDraw(); return 1; }
}
