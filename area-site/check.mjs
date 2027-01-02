// 올린 뒤 실제 주소에서 PC와 휴대폰 크기로 한 바퀴 눌러 봄. 비밀번호는 찍지 않음
import { chromium } from 'playwright';
const U = 'https://store.k-apts.co.kr/', b = await chromium.launch();
let bad = 0;
const say = (...a) => console.log('[확인]', ...a), fail = (...a) => { bad++; say('문제', ...a); };
// 지금 보이는 화면의 물음표와 자료 이름을 종류마다 한 번씩 눌러 설명 창이 뜨는지 봄
const seen = new Set();
const helps = async (p, n, v) => {
  const K = await p.evaluate(v => [...new Set([...document.querySelectorAll(v + ' [data-h]')].filter(x => x.offsetParent).map(x => x.dataset.h))], v);
  for (const k of K) {
    if (seen.has(n + k)) continue; seen.add(n + k);
    await p.locator(`${v} [data-h="${k}"] >> visible=true`).first().click();
    const t = await p.evaluate(() => document.querySelector('#hp').open && document.querySelector('#hpS').innerText);
    if (!t || t.length < 30 || /undefined/.test(t)) fail(n, v, k, '설명 창이 안 뜸');
    await p.click('#hpX');
  }
};
// 숫자가 깨졌는지, 한 화면을 넘는지. 휴대폰은 조금 넘쳐도 내용 칸만 밀리므로 알리기만 함
const look = async (p, n, k) => {
  await p.waitForTimeout(150); await p.evaluate(() => document.fonts.ready);
  const r = await p.evaluate(() => { const v = document.querySelector('.view:not([hidden])'), b = v.querySelector('.vb'); return { t: v.innerText, down: v.scrollHeight - v.clientHeight, side: Math.max(document.documentElement.scrollWidth - innerWidth, b.scrollWidth - b.clientWidth), z: b.style.zoom }; });
  const m = r.t.match(/.{0,30}(NaN|undefined|Infinity).{0,10}/s); if (m) fail(n, k, '숫자 깨짐', m[0]);
  if (/어림/.test(r.t)) fail(n, k, "'어림' 대신 '추정'이라고 쓰기로 함");
  if (r.side > 1) fail(n, k, '옆으로 넘침', r.side);
  if (r.down > 2) n == '휴대폰' ? say(n, k, '아래로', r.down, '넘침') : fail(n, k, '한 화면을 넘침', r.down);
  return r.t.replace(/\s+/g, ' ');
};
for (const [n, o] of [['PC', { viewport: { width: 1280, height: 590 } }], ['큰 PC', { viewport: { width: 1920, height: 945 } }], ['휴대폰', { viewport: { width: 360, height: 740 }, isMobile: true, hasTouch: true }]]) {
  if (n == '휴대폰') await new Promise(r => setTimeout(r, 61000)); // 보고서 32곳을 만들며 1분 240번 한도를 다 쓴 뒤라 한도가 풀릴 때까지 기다림
  const p = await (await b.newContext(o)).newPage();
  p.on('pageerror', e => fail(n, e.message));
  await p.route('**/log', r => r.fulfill({ status: 204 })); // 점검이 방문 기록에 섞이지 않게
  const go = async k => { await p.locator(`#steps [data-go=${k}], #top [data-m=${k}]`).locator('visible=true').last().click(); await p.waitForSelector(`#v-${k}:not([hidden])`); }, tabs = async (v, f) => { const T = await p.locator(`${v} [data-t]`).evaluateAll(L => L.filter(x => x.offsetParent).map(x => x.dataset.t)); for (const t of T) { await p.click(`[data-t="${t}"]`); await f(t); } };
  await p.goto(U); await p.fill('#pw', process.env.APP_PASSWORD); await p.click('#gf button');
  await p.waitForSelector('#app:not([hidden])', { timeout: 30000 });
  await p.evaluate(() => document.fonts.ready); await p.evaluate(() => fit());
  say(n, '글꼴', await p.evaluate(() => document.fonts.check('16px "Pretendard Variable"')), await look(p, n, '조건'));
  if (n != '휴대폰') { await p.selectOption('#sido', '대구'); await p.waitForTimeout(800); await p.click('#hmap [data-zm="1"]'); await p.waitForTimeout(200); const k = await p.evaluate(() => ZM.cv1.k); await p.click('#hmap [data-zm=x]'); await p.waitForTimeout(500); if (!(k > 1.5) || !await p.evaluate(() => TIP.cv9?.length)) fail(n, '지도 키우기가 안 됨'); await p.click('#hpX'); await p.click('#hmap [data-zm="0"]'); }
  for (const s of n == '큰 PC' ? ['서울'] : ['all', '서울', '부산', '대구', '경기']) {
    await go('home'); await p.selectOption('#sido', s); await go('list');
    say(n, s, await look(p, n, '추천 ' + s));
    await p.locator('.pick, .rkn').first().click(); await p.waitForSelector('#v-detail:not([hidden])'); await p.waitForSelector('#nr .nrt', { state: 'attached', timeout: 30000 }).catch(() => fail(n, s, '근처 가게 안 나옴'));
    await p.waitForFunction(() => !/찾는 중/.test(document.querySelector('#sl').textContent), null, { timeout: 30000 }).catch(() => fail(n, s, '매출 안 나옴'));
    await tabs('#v-detail', async t => { const x = await look(p, n, s + ' ' + t); if (n == 'PC' && (s == '서울' || t == 'dt:3')) say(s, t, x.slice(0, 430)); if (t == 'dt:3' && ['서울', '부산'].includes(s) && /자료 없음/.test(x)) fail(s, '유동인구가 비었음'); await helps(p, n, '#v-detail'); });
  }
  // 동네 알아보기: 큰 동네, 아파트 동네, 작은 면, 도심에서 일곱 화면이 모두 나오는지
  await go('dong');
  for (const k of n == 'PC' ? ['대구 북구 국우동', '대구 군위군 부계면', '대구 중구 동성로2가', '경기 화성시 동탄구 신동', '서울 마포구 서교동', '세종 나성동', '강원 강릉시 교동'] : ['대구 북구 국우동', '서울 마포구 서교동']) {
    await p.evaluate(k => dvGo(k), k); const ok = await p.waitForFunction(k => DV?.k == k && document.querySelector('#dvb > *') && !document.querySelector('#dvb.wait'), k, { timeout: 30000 }).catch(() => 0);
    if (!ok) { fail(n, k, '동네 알아보기가 안 나옴'); continue; }
    await tabs('#v-dong', async t => { const x = await look(p, n, k + ' ' + t); if (n == 'PC') say(k, t, x.slice(0, 600)); if (k.endsWith('국우동')) await helps(p, n, '#v-dong'); });
  }
  await go('brand'); await tabs('#blv', async t => { if (t == 'br:5') await p.waitForTimeout(1500); const x = await look(p, n, t); if (n == 'PC') say('프랜차이즈', t, x.slice(0, 500)); await helps(p, n, '#v-brand'); });
  await p.click('[data-t="br:0"]'); if (!await p.locator('#bt tbody tr').count()) fail(n, '프랜차이즈가 비었음');
  await p.locator('#bt .bb').nth(1).click(); await p.waitForSelector('#bdv .k6');
  await tabs('#bdv', async t => { if (t == 'bd:3') await p.waitForFunction(() => document.querySelector('#bd3n')?.innerText && !/찾는 중/.test(document.querySelector('#bd3').innerText), null, { timeout: 25000 }).catch(() => fail(n, '가까운 브랜드 가게가 안 나옴')); const x = await look(p, n, '브랜드 ' + t); if (n == 'PC') say('브랜드 한 곳', t, x.slice(0, 700)); await helps(p, n, '#bdv'); if (/자료가 아직 없어요|숫자가 아직 없어요/.test(x)) fail(n, t, '자료가 비었음'); });
  await p.click('[data-bd]');
  await go('report');
  for (const s of n == 'PC' ? ['대구', '경기', '서울', '부산', '세종'] : ['대구']) {
    await p.selectOption('#rs', s); await p.waitForFunction(s => document.querySelector('#rl h3')?.textContent.startsWith(s), s, { timeout: 30000 }).catch(() => fail(n, s, '자리 이력 첫 화면 안 나옴'));
    const x = await look(p, n, '자리 이력 첫 화면 ' + s); if (n == 'PC') say('자리 이력 첫 화면', s, x.slice(150, 700));
  }
  await helps(p, n, '#v-report'); await p.selectOption('#rs', '대구'); await p.waitForFunction(() => document.querySelector('#rl h3').textContent.startsWith('대구')); await p.locator('#rl .bb').first().click(); await p.waitForSelector('[data-tb=rp]', { timeout: 30000 }).catch(() => fail(n, '목록에서 누른 건물이 안 나옴'));
  for (const a of n != 'PC' ? ['서울 강남구 테헤란로 152'] : ['중구 달구벌대로 2077', '중구 동성로2길 50', '대구 달서구 상인동 1502', '서울 강남구 테헤란로 152', '경기 수원시 팔달구 인계로 100', '부산 해운대구 구남로 20', '광주 동구 충장로 50', '전남 순천시 중앙로 100', '강원 춘천시 명동길 20', '세종 한누리대로 411', '제주 제주시 중앙로 50']) {
    await p.fill('#addr', a); await p.click('#af button'); await p.waitForFunction(() => !/찾는 중|기다려/.test(document.querySelector('#rp').textContent), null, { timeout: 30000 });
    if (!await p.locator('[data-tb=rp]').count()) { say(n, '주소를 못 찾음', a); continue; }
    await p.click('[data-t="rp:0"]'); const t = await look(p, n, a); if (n == 'PC') say(a, '→', t.slice(0, 260));
    if (/테헤란로/.test(a)) await tabs('#v-report', async t => { if (t == 'rp:2') await p.waitForSelector('#nr2 .nrt', { timeout: 30000 }); await look(p, n, '자리 이력 ' + t); await helps(p, n, '#v-report'); });
  }
  // 의견 게시판: 한 줄 쓰고, 답글을 달고, 바로 지움
  await go('talk'); await p.waitForSelector('#tl .tll, #tl .tle', { timeout: 20000 }).catch(() => fail(n, '의견 게시판이 안 열림')); say(n, (await look(p, n, '의견 게시판')).slice(0, 200));
  if (n == 'PC') try {
    await p.selectOption('#tr', '세종'); await p.fill('#tw0 textarea', '올린 뒤 자동 점검 글이에요. 곧 지워져요.'); await p.click('#tw0 .btn-point');
    await p.locator('#tl .tc', { hasText: '자동 점검 글' }).first().locator('[data-to]').click(); await p.fill('#hpS textarea', '점검 답글이에요'); await p.click('#hpS .btn-point'); await p.waitForSelector('#hpS .re');
    for (let i = 0; i < 2; i++) await p.locator('#hpS .tone > .tc').first().locator('.tdl').click();
    await p.waitForFunction(() => !document.querySelector('#hp').open && !/자동 점검 글/.test(document.querySelector('#tl').innerText), null, { timeout: 15000 }); say('의견 쓰기, 답글, 지우기 됨');
  } catch (e) { fail('의견 게시판', e.message.split('\n')[0]); await p.evaluate(() => document.querySelector('#hp').close()); }
  for (const k of ['compare', 'sim', 'visit', 'paper', 'data']) { await go(k); await look(p, n, k); await tabs('#v-' + k, async t => { await look(p, n, t); await helps(p, n, '#v-' + k); }); }
  // 보고서: 지역과 업종을 바꿔 가며 겹치는 쪽이나 깨진 숫자가 없는지
  if (n == '큰 PC') {
    // 대구에서 사람이 가장 몰리는 동성로의 손님 점수가 낮게 나오면 유동인구가 안 이어진 것
    const dn = await p.evaluate(() => C.filter(c => /^대구 중구 (동성로2가|공평동)$/.test(c.d[0])).map(c => [c.d[0], c.k, c.pt[0], c.sc, Math.round(c.z.m), +c.z.t.toFixed(2)]));
    say('동성로', JSON.stringify(dn.slice(0, 4))); if (!dn.length || dn.some(x => x[2] < 15)) fail('동성로 손님 점수가 낮음', JSON.stringify(dn[0] || ''));
    const gone = await p.evaluate(() => [D.filter(d => /^(서울 중구 명동|부산 중구 (남포동|광복동))/.test(d[0])).map(d => { const z = Z.get(d); return [d[0], z.real || 0, Math.round(z.m), +z.t.toFixed(2), C.find(c => c.d == d)?.pt[0]]; }), D.filter(d => /^(대구|서울|부산) /.test(d[0]) && !Z.get(d).real).map(d => d[0])]);
    say('명동·남포동', JSON.stringify(gone[0]), '유동인구가 안 이어진 동', gone[1].length, gone[1].join(', ')); if (gone[0].some(x => !x[1])) fail('중심 상권에 유동인구가 안 이어짐', JSON.stringify(gone[0]));
    say('국우동', JSON.stringify(await p.evaluate(() => C.filter(c => c.d[0] == '대구 북구 국우동').map(c => [c.k, c.n, c.z.k[KS.indexOf(c.k)], c.sc, c.over, judge(c)[1]]))));
    for (const r of ['대구 북구 국우동', '대구 중구 삼덕동1가', '서울 강남구 역삼동', '경기 수원시 팔달구 인계동']) {
      const x = await p.evaluate(async r => { const d = D.find(x => x[0] == r); if (!d) return null; const G = await load1(`r/${regNo(regOf(r))}.json`); return [d[5], d[6], d[12] || 0, ...dealCmp(G.dong[r.split(' ').slice(1).join(' ')], d)]; }, r);
      say('월세와 실거래가', r, JSON.stringify(x)); if (x && !x[4]) fail('월세와 실거래가 비교가 안 나옴', r);
    }
    say('1층 값에 견준 월세', JSON.stringify(await p.evaluate(() => [DB.y1, DB.fit, D.filter(d => d[12]).length, D.length])));
    if (!await p.evaluate(() => D.some(d => d[12]))) fail('땅값으로 추정한 월세가 없음');
    await go('paper');
    const ids = await p.evaluate(() => { const a = []; DB.regs.forEach((r, i) => { const L = C.filter(c => regOf(c.d[0]) == r[0]).sort((x, y) => late(x) - late(y) || y.sc - x.sc); if (L.length) a.push(L[0].id, L[(i * 37 + 11) % L.length].id); }); return a; });
    let w = 1;
    for (const id of ids) {
      const make = () => p.evaluate(async i => { st.ppL = null; st.pp = i; st.ppX = ''; paper(); for (let t = 0; t < 250 && !st.ppL; t++) await new Promise(r => setTimeout(r, 100)); if (!st.ppL) return null; const e = document.createElement('div'); e.innerHTML = st.ppL.join(''); document.body.append(e); const t = [...e.children].map(x => x.innerText); e.remove(); return { n: st.ppn, o: st.ppo, t }; }, id);
      const r = await make() || (say('보고서 다시', id), await make());
      if (!r) { fail('보고서', id, '안 만들어짐'); continue; }
      const m = r.t.join(' ').match(/.{0,30}(NaN|undefined|Infinity|§|\[object).{0,10}/s), z = Math.min(...r.o.map(x => x[1])), ov = r.o.filter(x => x[2] < 0 || x[1] < .86); w = Math.min(w, z);
      if (m) fail('보고서', id, '숫자 깨짐', m[0]); if (ov.length) fail('보고서', id, '넘치는 쪽', JSON.stringify(ov)); if (r.n < 17) fail('보고서', id, '쪽이 적음', r.n);
      if (id == ids[0]) { say('보고서', id, r.n + '쪽, 쪽마다 남은 높이', r.o.map(x => x[2]).join(',')); r.t.forEach((x, i) => { if (i > 1 && i < 20) say('보고서', i + 1, x.replace(/\s+/g, ' ').slice(0, 2200)); }); }
    }
    // 5쪽부터 화면에서만 흐리고 인쇄에서는 또렷한지
    const dim = () => p.evaluate(() => { paperPrint(1); const e = document.querySelectorAll('#prn .pg')[5]?.querySelector('.xbody'), f = e && getComputedStyle(e).filter; paperPrint(0); return f; });
    const d1 = await dim(); await p.emulateMedia({ media: 'print' }); const d2 = await dim(); await p.emulateMedia({ media: null });
    if (!/blur/.test(d1) || d2 != 'none') fail('보고서', '흐림이 잘못됨', d1, d2);
    say('보고서', ids.length + '곳 만들어 봄, 가장 많이 줄인 비율', w);
  }
}
// 관리자 페이지: 기록이 보이는지. 기록에는 IP가 있어 내용은 찍지 않음
if (process.env.ADMIN_PASSWORD) {
  const p = await (await b.newContext({ viewport: { width: 1280, height: 720 } })).newPage(); p.on('pageerror', e => fail('관리자', e.message));
  await p.goto(U + 'ljh.html'); await p.fill('#pw', process.env.ADMIN_PASSWORD); await p.click('#lbtn');
  await p.waitForFunction(() => +document.querySelector('#tot').textContent.replace(/,/g, '') > 0, null, { timeout: 20000 }).catch(() => fail('관리자', '기록이 안 보임'));
  const n = await p.evaluate(() => [document.querySelector('#tot').textContent, [...document.querySelectorAll('.tile')].filter(x => x.offsetParent).map(x => x.innerText.replace(/\s+/g, ' ')).join(' / '), document.querySelector('nav.menu').offsetParent === null]);
  say('관리자 페이지: 기록', n[0] + '건,', n[1], '숨긴 메뉴', n[2]);
  const r = await fetch(U + 'admin/logs'); if (r.status != 401) fail('관리자', '비밀번호 없이 열림', r.status);
}
await b.close(); say(bad ? `문제 ${bad}개` : '모두 괜찮음'); process.exit(bad ? 1 : 0);
