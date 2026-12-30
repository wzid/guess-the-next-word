import { test, expect } from '@playwright/test';

const CARDS = Array.from({ length: 7 }, (_, i) => ({
  kind: i % 2 ? 'review-style joke' : 'poem', title: `Card ${i + 1}`,
  author: 'Next Word', year: 2026, source: i === 0 ? 'https://example.org/poem' : null,
  ...(i === 1 ? {license:'https://creativecommons.org/licenses/by/4.0/'} : {}),
}));
const TEXT = Array.from({ length: 7 }, (_, i) => `Card ${i + 1} starts here. The surprising word is lantern.`);
const BETS = TEXT.map((t, p) => ({p, a:t.indexOf('lantern'), b:t.indexOf('lantern')+7,
  w:['lantern','garden','pocket','jacket','window'], t:0,
  m:[[1,1,1,1,1]]}));
const view = mine => {
  const k=mine.length, next=BETS[k];
  return {kind:'mixed', ai:'Test model', title:'Mixed day', author:'Next Word', year:2026,
    cards:CARDS.slice(0,Math.min(k+1,7)), mine,
    text:k===7 ? TEXT : [...TEXT.slice(0,k),TEXT[k].slice(0,next.a)],
    bets:k===7 ? BETS : [...BETS.slice(0,k),{p:next.p,a:next.a,w:next.w}]};
};

test('mixed cards reveal one at a time, retain credits, and preserve the seven-card result', async ({page}) => {
  const mine=[];
  await page.route('**/fonts.g*/**', r=>r.abort());
  await page.route('**/cloud.umami.is/**', r=>r.abort());
  await page.route('**/rest/v1/rpc/**', async r=>{
    const f=r.request().url().split('/').pop();
    const headers={'access-control-allow-origin':'*','access-control-allow-headers':'*'};
    if(r.request().method()==='OPTIONS') return r.fulfill({headers});
    const body=r.request().postDataJSON()??{};
    if(f==='nw_bet' && body.p_word===mine.length) mine.push(body.p_chips);
    return r.fulfill({headers,json:({
      nw_today:{day:3,start:'2026-12-28',next_in:40000},
      nw_open:view(mine),nw_bet:view(mine),
      nw_standing:{others:0,below:0,average:null}
    })[f]??null});
  });
  await page.goto('/'); await expect(page.locator('#play')).toBeEnabled();
  await page.locator('#play').click();
  for(let i=0;i<7;i++){
    await expect(page.locator('#src')).toContainText(`Card ${i+1}`);
    await expect(page.locator('#text')).toContainText(`Card ${i+1} starts here.`);
    await expect(page.locator('#text')).not.toContainText('lantern');
    await expect(page.locator('#text')).not.toContainText(`Card ${i+2} starts here.`);
    if(i===0) await expect(page.locator('#src a')).toHaveCount(0);
    await page.locator('.w').first().locator('.side').click();
    await page.locator('#lock').click();
    await expect(page.locator('#text')).toContainText('lantern');
    if(i===0) await expect(page.locator('#src a')).toHaveAttribute('href','https://example.org/poem');
    await page.waitForTimeout(350);
    if(await page.locator('#win').isVisible()) await page.locator('#win').click();
    await expect(page.locator('#win')).toBeHidden();
    await page.waitForTimeout(350);
    await page.locator('#nextw').click();
  }
  await expect(page.locator('#full h2')).toHaveText('Today’s seven cards');
  await expect(page.locator('#whole p')).toHaveCount(8);
  await expect(page.locator('#whole a[href="https://example.org/poem"]')).toHaveCount(1);
  await expect(page.locator('#whole a[href="https://creativecommons.org/licenses/by/4.0/"]')).toHaveCount(1);
  await expect(page.locator('#learncap')).toContainText('Test model');
});
