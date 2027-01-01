// 올린 뒤 실제 주소에서 PC와 휴대폰 크기로 한 바퀴 눌러 봄. 비밀번호는 찍지 않음
import { chromium } from 'playwright';
const U = 'https://store.k-apts.co.kr/', b = await chromium.launch();
let bad = 0;
const say = (...a) => console.log('[확인]', ...a), fail = (...a) => { bad++; say('문제', ...a); };
// 화면에 있는 물음표와 자료 이름을 종류마다 한 번씩 눌러 설명 창이 뜨는지 봄
const helps = async (p, n, v) => {
  const K = await p.evaluate(v => [...new Set([...document.querySelectorAll(v + ' [data-h]')].map(x => x.dataset.h))], v);
  for (const k of K) {
    await p.locator(`${v} [data-h="${k}"]`).first().click();
    const t = await p.evaluate(() => document.querySelector('#hp').open && document.querySelector('#hpS').innerText);
    if (!t || t.length < 30 || /undefined/.test(t)) fail(n, v, k, '설명 창이 안 뜸');
    await p.click('#hpX');
  }
  return K.length;
};
for (const [n, o] of [['PC', { viewport: { width: 1280, height: 720 } }], ['휴대폰', { viewport: { width: 360, height: 740 }, isMobile: true, hasTouch: true }]]) {
  const p = await (await b.newContext(o)).newPage();
  p.on('pageerror', e => fail(n, e.message));
  const wide = async k => { const x = await p.evaluate(() => document.documentElement.scrollWidth - innerWidth); if (x > 0) fail(n, k, '옆으로 넘침', x); };
  await p.goto(U); await p.fill('#pw', process.env.APP_PASSWORD); await p.click('#gf button');
  await p.waitForSelector('#app:not([hidden])', { timeout: 30000 });
  await p.evaluate(() => document.fonts.ready);
  say(n, '글꼴', await p.evaluate(() => document.fonts.check('16px "Pretendard Variable"')), (await p.textContent('#flt')).trim());
  if (n == 'PC') say((await p.locator('.pick').allTextContents()).map(x => x.replace('자세히 보기', '')).join(' / '));
  await wide('추천');
  const N = await p.locator('.pick').count(); if (!N) fail(n, '카드 없음');
  for (let i = 0; i < Math.min(N, 3); i++) {
    await p.locator('.pick').nth(i).click(); await p.waitForSelector('#v-detail:not([hidden])'); await p.waitForSelector('#nr .nrt', { timeout: 30000 }).catch(() => fail(n, '근처 가게 안 나옴'));
    const t = await p.textContent('#dt'); if (/NaN|undefined|Infinity/.test(t)) fail(n, '자세히', t.match(/.{30}(NaN|undefined|Infinity).{10}/s)?.[0]);
    if (!i) say(n, '설명 창', await helps(p, n, '#dt'), '개'); if (!/매출 추이\s*자료 없음/.test(t)) fail(n, '카드 매출 칸 없음');
    if (n == 'PC' && !i) say(t.replace(/\s+/g, ' ').slice(0, 420));
    await wide('자세히'); await p.goBack(); await p.waitForSelector('#v-home:not([hidden])');
  }
  await p.click('nav [data-go=report]');
  for (const a of n == '휴대폰' ? ['서울 강남구 테헤란로 152'] : ['중구 달구벌대로 2077', '중구 동성로2길 50', '수성구 들안로 50', '대구 달서구 상인동 1502', '서울 강남구 테헤란로 152', '경기 수원시 팔달구 인계로 100', '부산 해운대구 구남로 20', '광주 동구 충장로 50', '전남 순천시 중앙로 100', '강원 춘천시 명동길 20', '전북 전주시 완산구 전주객사3길 30', '세종 한누리대로 411', '제주 제주시 중앙로 50']) {
    await p.fill('#addr', a); await p.click('#af button'); await p.waitForFunction(() => !/찾는 중|기다려/.test(document.querySelector('#rp').textContent), null, { timeout: 30000 });
    const t = (await p.textContent('#rp')).replace(/\s+/g, ' '); if (/NaN|undefined|Infinity/.test(t)) fail(n, a, t.match(/.{30}(NaN|undefined|Infinity).{10}/s)?.[0]);
    if (/이 건물의 음식점 기록이 없어요/.test(t)) say(n, '주소를 못 찾음', a);
    if (n == 'PC') say(a, '→', t.slice(0, 330)); await wide('자리 이력 ' + a);
  }
  await helps(p, n, '#rp');
  for (const k of ['sim', 'compare', 'visit', 'data']) { await p.click(`nav [data-go=${k}]`); await p.waitForSelector(`#v-${k}:not([hidden])`); await wide(k); if (/NaN|undefined/.test(await p.innerText('#v-' + k))) fail(n, k, '숫자 깨짐'); }
}
// 관리자 페이지: 위에서 들어온 기록이 보이는지. 기록에는 IP가 있어 내용은 찍지 않음
if (process.env.ADMIN_PASSWORD) {
  const p = await (await b.newContext({ viewport: { width: 1280, height: 720 } })).newPage(); p.on('pageerror', e => fail('관리자', e.message));
  await p.goto(U + 'ljh.html'); await p.fill('#pw', process.env.ADMIN_PASSWORD); await p.click('#lbtn');
  await p.waitForFunction(() => +document.querySelector('#tot').textContent.replace(/,/g, '') > 0, null, { timeout: 20000 }).catch(() => fail('관리자', '기록이 안 보임'));
  const n = await p.evaluate(() => [document.querySelector('#tot').textContent, [...document.querySelectorAll('.tile')].filter(x => x.offsetParent).map(x => x.innerText.replace(/\s+/g, ' ')).join(' / '), document.querySelector('nav.menu').offsetParent === null]);
  say('관리자 페이지: 기록', n[0] + '건,', n[1], '숨긴 메뉴', n[2]);
  const r = await fetch(U + 'admin/logs'); if (r.status != 401) fail('관리자', '비밀번호 없이 열림', r.status);
}
await b.close(); say(bad ? `문제 ${bad}개` : '모두 괜찮음'); process.exit(bad ? 1 : 0);
