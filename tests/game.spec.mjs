import { test, expect } from '@playwright/test';
// A made-up page, longer than nearly all the real ones, played against a stand-in for the database.
const TEXT = [
  'The lamp had been burning since four, and nobody in the house could say who had lit it. Mrs. Pell thought it was the boy, and the boy was quite certain it was the cat.',
  '"A cat," said my uncle, putting down his spoon, "has never in the history of this family lit a lamp." He looked round the table as if somebody might like to argue, and nobody did, because the soup was still hot and there was very little of it.',
  'I went up the stairs by myself, counting them as I always did, and found that there was one more than there had been that morning. I sat down upon it to think. It was a perfectly ordinary stair, only a little warmer than the others, and it hummed.',
];
const WORDS = [[0, 'nobody', 1], [0, 'boy,', 0], [1, 'never', 0], [1, 'argue,', 0], [2, 'always', 0], [2, 'morning.', 0], [2, 'warmer', 0]];
const BETS = WORDS.map(([p, w, skip], i) => { const word = w.replace(/\W/g, ''), a = TEXT[p].indexOf(word, skip ? 30 : 0), t = i % 5, wrong = ['uncomfortable', 'of', 'extraordinary', 'lamp']; const five = wrong.slice(); five.splice(t, 0, word); return { p, a, b: a + word.length, w: five, t, m: Array(4).fill([1, 1, 1, 1, 1]) }; });
const view = mine => { const k = mine.length, x = BETS[k]; return { title: 'The Humming Stair', author: 'Nobody in Particular', year: 1901, mine, text: k > 6 ? TEXT : [...TEXT.slice(0, x.p), TEXT[x.p].slice(0, x.a)], bets: k > 6 ? BETS : [...BETS.slice(0, k), { p: x.p, a: x.a, w: x.w }] }; };

test.beforeEach(async ({ page }) => {
  const mine = [], errors = []; page.on('pageerror', e => errors.push(e.message)); page.errors = errors;
  await page.route('**/fonts.g*/**', r => r.abort()); await page.route('**/cloud.umami.is/**', r => r.abort());
  await page.route('**/rest/v1/rpc/**', async r => {
    const f = r.request().url().split('/').pop(), headers = { 'access-control-allow-origin': '*', 'access-control-allow-headers': '*' }; if (r.request().method() === 'OPTIONS') return r.fulfill({ headers });
    const b = r.request().postDataJSON() ?? {}; if (f === 'nw_bet' && b.p_word === mine.length) mine.push(b.p_chips);
    await r.fulfill({ headers, json: { nw_today: { day: 3, start: '2026-12-28', next_in: 40000 }, nw_open: view(mine), nw_bet: view(mine), nw_standing: { others: 40, below: 30, average: 350 } }[f] ?? null });
  });
  await page.goto('/'); await expect(page.locator('#play')).toBeEnabled();
});
test.afterEach(({ page }) => expect(page.errors).toEqual([]));
const start = async page => { await page.locator('#play').click(); await expect(page.locator('.w')).toHaveCount(5); };
const settle = page => page.evaluate(() => new Promise(done => { let last = scrollY, same = 0; const f = () => { same = scrollY === last ? same + 1 : 0; last = scrollY; same > 12 ? done() : requestAnimationFrame(f); }; f(); }));
const box = (page, s) => page.locator(s).first().evaluate(e => { const r = e.getBoundingClientRect(); return { top: r.top, bottom: r.bottom, left: r.left, right: r.right, width: r.width, height: r.height }; });
const inside = (b, vp, what) => { expect(b.top, what + ' is above the screen').toBeGreaterThanOrEqual(-1); expect(b.bottom, what + ' is below the screen').toBeLessThanOrEqual(vp.height + 1); expect(b.left, what).toBeGreaterThanOrEqual(-1); expect(b.right, what).toBeLessThanOrEqual(vp.width + 1); };

/* play word k: all five chips on the right one, then skip the payout */
async function play(page, k) { await page.locator('.w').nth(BETS[k].t).locator('.side').click(); await page.locator('#lock').click(); await expect(page.locator('#win')).toBeVisible(); await page.waitForTimeout(350); if (await page.locator('#win').isVisible()) await page.locator('#win').click(); await expect(page.locator('#win')).toBeHidden(); await page.waitForTimeout(350); }

test('the start screen fits without scrolling', async ({ page }) => {
  const vp = page.viewportSize(); expect(await page.evaluate(() => document.documentElement.scrollHeight - innerHeight)).toBeLessThanOrEqual(0); inside(await box(page, '#play'), vp, 'Start');
});

test('the gap, the five words and the button are always on screen together', async ({ page }) => {
  const vp = page.viewportSize(); await start(page);
  for (let k = 0; k < 7; k++) {
    await settle(page); const gap = await box(page, '.gap'), bar = await box(page, '#bar'), bet = await box(page, '#bet'), what = `word ${k + 1}: `;
    inside(gap, vp, what + 'the gap'); expect(gap.top, what + 'the gap is under the top bar').toBeGreaterThanOrEqual(vp.width > 820 && vp.height > 520 ? 0 : bar.bottom - 1);
    if (bet.left < 40 && bet.width > vp.width * .8) expect(gap.bottom, what + 'the gap is behind the betting panel').toBeLessThanOrEqual(bet.top + 1);
    for (let j = 1; j < 6; j++) inside(await box(page, `.w:nth-child(${j})`), vp, what + 'choice ' + j); inside(await box(page, '#lock'), vp, what + 'the lock button');
    expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth), what + 'sideways scrolling').toBeLessThanOrEqual(0);
    await play(page, k); await page.locator('#nextw').click();
  }
  await expect(page.locator('#stand')).toContainText('75%'); await expect(page.locator('#score')).toContainText('700', { timeout: 8000 }); inside(await box(page, '#share'), { ...vp, height: 1e4 }, 'Share');
});

test('the quote is never trapped in a box of its own', async ({ page }) => {
  await start(page); await play(page, 0); await page.locator('#nextw').click();
  expect(await page.evaluate(() => [...document.querySelectorAll('#game, #game *')].filter(e => /auto|scroll/.test(getComputedStyle(e).overflowY) && e.scrollHeight > e.clientHeight + 1).map(e => e.id || e.className))).toEqual([]);
});

test('the opening of the quote is all visible on the first word', async ({ page }) => {
  await start(page); await settle(page); const text = await box(page, '#text'), bar = await box(page, '#bar'); expect(text.top).toBeGreaterThanOrEqual(page.viewportSize().width > 820 ? 0 : bar.bottom - 1);
});

test('when the start has scrolled away, one tap brings it back', async ({ page }) => {
  await start(page); for (let k = 0; k < 6; k++) { await play(page, k); await page.locator('#nextw').click(); } await settle(page);
  test.skip(!await page.locator('#jump.see').count(), 'the whole quote fits here');
  await expect(page.locator('#up')).toContainText('Start'); await page.locator('#up').click(); await settle(page); const bar = await box(page, '#bar'); expect((await box(page, '#text')).top).toBeGreaterThanOrEqual(bar.bottom - 1);
  if (await page.locator('#jump.see').count()) { await expect(page.locator('#up')).toContainText('gap'); await page.locator('#up').click(); await settle(page); inside(await box(page, '.gap'), page.viewportSize(), 'the gap'); }
});

test('everything you tap is big enough, and the quote is big enough to read', async ({ page }) => {
  await start(page); for (const s of ['.add', '.side', '#lock', '#back', '#snd']) { const b = await box(page, s); expect(b.height, s).toBeGreaterThanOrEqual(38); expect(b.width, s).toBeGreaterThanOrEqual(24); }
  expect(await page.locator('#text').evaluate(e => parseFloat(getComputedStyle(e).fontSize))).toBeGreaterThanOrEqual(18);
  const cut = await page.locator('.add span:first-child').evaluateAll(all => all.filter(e => e.scrollWidth > e.clientWidth + 1 || e.scrollHeight > e.parentNode.clientHeight).map(e => e.textContent)); expect(cut, 'words that don’t fit').toEqual([]);
});

test('a reload carries on where you were', async ({ page }) => {
  await start(page); await play(page, 0); await page.reload(); await expect(page.locator('#play')).toHaveText('Carry on from word 2'); await start(page); await settle(page); inside(await box(page, '.gap'), page.viewportSize(), 'the gap');
});

test('Start, Finish and Share are each counted once', async ({ page }) => {
  // a slow tracker: it arrives after the game has started, and the early Start must still get through
  let send; const wait = new Promise(r => send = r), seen = []; await page.exposeFunction('counted', n => seen.push(n));
  await page.route('**/cloud.umami.is/script.js', async r => { await wait; await r.fulfill({ contentType: 'text/javascript', body: 'window.umami = { track: n => counted(n) }' }); });
  await page.reload({ waitUntil: 'commit' }); await expect(page.locator('#play')).toBeEnabled(); await start(page); send(); await expect.poll(() => seen).toEqual(['Start']);
  await play(page, 0); await page.locator('#back').click(); await start(page);
  for (let k = 1; k < 7; k++) { await play(page, k); await page.locator('#nextw').click(); }
  await page.evaluate(() => { Object.defineProperty(navigator, 'share', { value: async () => {}, configurable: true }); Object.defineProperty(navigator, 'clipboard', { value: { writeText: async () => {} }, configurable: true }); });
  await page.locator('#share').click(); await expect.poll(() => seen).toEqual(['Start', 'Finish', 'Share']);
});

test('the page about the AI fits, works and leads back', async ({ page }) => {
  await page.locator('#home a[href="/ai"]').click(); await expect(page.locator('h1')).toHaveText('Meet the first AI');
  for (let line = 0; line < 3; line++) { for (let s = 0; s < 5; s++) { await page.locator(`.pick button[data-s="${s}"]`).click(); await expect(page.locator('#bets .chip')).toHaveCount(5); expect(await page.evaluate(() => document.documentElement.scrollWidth - innerWidth)).toBeLessThanOrEqual(0); } await page.locator('#other').click(); }
  for (const b of await page.locator('.pick button, #other').all()) expect((await b.boundingBox()).height).toBeGreaterThanOrEqual(44);
  await page.locator('.go').click(); await expect(page.locator('#play')).toBeEnabled();
});
