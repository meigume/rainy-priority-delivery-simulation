'use strict';

// 可选浏览器检查。环境需提供 Playwright 和 Chrome，模拟网页本身不依赖它们。
const {chromium} = require('playwright');
const assert = require('node:assert/strict');
const {pathToFileURL} = require('node:url');
const path = require('node:path');

const base = new URL(process.argv[2] || pathToFileURL(path.join(__dirname,'../website/index.html')));
const widths = [320,360,390,414,520,561,650,720,760,761,850,960,961,1152,1366,1536];

async function checkLayout(page) {
  for (const width of widths) {
    await page.setViewportSize({width,height:820});
    const issues = await page.evaluate(() => {
      const nodes = document.querySelectorAll('html, .topbar, .view-switch, .transport, .display, .lab-controls, .lab-compare, .time-chart, #settings, #fleet-chart, .weather, button, .results');
      return [...nodes].filter(el => el.clientWidth && el.scrollWidth > el.clientWidth + 1)
        .map(el => [el.id || el.className || el.tagName, el.scrollWidth, el.clientWidth]);
    });
    assert.deepEqual(issues,[], 'Overflow at '+width+'px '+JSON.stringify(issues));
  }
}

async function checkEnglish(page) {
  const leftovers = await page.evaluate(() => {
    const labels = [document.title,document.querySelector('meta[name=description]').content];
    for (const el of document.querySelectorAll('body *:not(#language):not(noscript)')) {
      for (const n of el.childNodes) if (n.nodeType === Node.TEXT_NODE) labels.push(n.textContent);
      for (const key of ['title','aria-label','aria-valuetext']) labels.push(el.getAttribute(key));
    }
    return labels.filter(s => s && /\p{Script=Han}/u.test(s));
  });
  assert.deepEqual(leftovers,[]);
}

// 直接与网页读取的配对结果核对，不只验证两个界面的数字彼此相等。
async function checkLab(page) {
  const count = await page.evaluate(() => {
    const id = key => document.getElementById(key);
    const signed = n => n == null ? '—' : Math.abs(n)<0.005 ? '0.00' : (n>0?'+':'−')+Math.abs(n).toFixed(2);
    for (const row of window.FRONTIER) {
      id('scenario').value=row.scenario;
      id('dispatch').value=row.dispatch;
      id('fleet').value=row.riders;
      id('service').value=row.policy;
      id('service').dispatchEvent(new Event('change'));
      const bars = Array.from(document.querySelectorAll('#bars b'),el=>el.textContent);
      const amounts = Array.from(document.querySelectorAll('#ledger dd'),el=>el.textContent.replace(/¥| 元/g,''));
      if (bars.join()!==[row.app,row.other,row.all,row.buyer].map(signed).join() ||
          amounts.join()!==[row.fees,row.refunds,row.comp,row.share,row.cash,row.after_km].map(n=>n.toFixed(2)).join() ||
          id('hit').textContent!==(row.hit==null?'—':(100*row.hit).toFixed(1)+'%') ||
          document.querySelector('.lab-cancel').hidden!==(row.scenario!=='cancel')) {
        throw Error([row.scenario,row.riders,row.dispatch,row.policy].join('/'));
      }
    }
    return window.FRONTIER.length;
  });
  assert.equal(count,735);
}

async function main() {
  const browser = await chromium.launch({channel:'chrome',headless:true});
  try {
    const p = await browser.newPage();
    const errors = [];
    p.on('pageerror', err=>errors.push(err.message));
    const el = selector => p.locator(selector);
    const toggle = () => el('#language').click();
    const snapshot = () => p.evaluate(() => ({
      fields:[...document.querySelectorAll('input,select')].map(e=>[e.value,e.checked]),
      details:[...document.querySelectorAll('details')].map(e=>e.open),
      results:[...document.querySelectorAll('#rows td,#services td,#bars b')].map(e=>e.textContent),
      orderTime:document.getElementById('now').textContent,
      hash:location.hash
    }));
    await p.goto(base.href);
    assert.equal(await el('html').getAttribute('lang'),'zh-CN');
    await el('#advanced summary').click();
    await el('#refuse').check();
    await el('#longTail').check();
    await el('#speed').selectOption('6');
    await el('#track').selectOption('17');
    await el('#jump').click();
    for (const rule of ['priority','protect','quota','dynamic','refund']) {
      await el('#policy').selectOption(rule);
      const before = await snapshot();
      await toggle();
      assert.equal(await el('html').getAttribute('lang'),'en');
      assert.deepEqual(await snapshot(),before);
      await checkEnglish(p);
      await toggle();
      assert.deepEqual(await snapshot(),before);
    }
    await checkLayout(p);
    await el('#restart').click();
    await el('#play').click();
    await toggle();
    assert.equal(await el('#play').getAttribute('title'),'Pause');
    await p.waitForFunction(()=>+document.querySelector('#timeline').value>0.5);
    await el('#play').click();
    await checkLayout(p);
    await el('#seed').fill('-1');
    assert.match(await el('#seed').evaluate(e=>e.validationMessage),/whole number/);
    await el('#seed').fill('43');
    await el('#seed').press('Enter');
    await el('#shuffle').click();
    assert.equal(await el('#seed').inputValue(),'44');
    await el('a[href="#dedicated"]').click();
    await el('#lab-body').waitFor();
    await el('#scenario').selectOption('cancel');
    await el('#services button').nth(2).click();
    await el('#fleet-chart button').first().click();
    await el('#dispatch').selectOption('reroute');
    await el('#lab-body summary').click();
    await checkEnglish(p);
    await checkLayout(p);
    const selected = await snapshot();
    await toggle();
    assert.deepEqual(await snapshot(),selected);
    await checkLayout(p);
    await checkLab(p);
    await toggle();
    await checkEnglish(p);
    await checkLab(p);
    await el('#lab-reset').click();
    assert.equal(await el('#fleet').inputValue(),'24');
    await el('a[href="#simulation"]').click();
    assert.equal(await el('#policy').inputValue(),'refund');
    await p.reload();
    assert.equal(await el('html').getAttribute('lang'),'en');
    for (const lang of ['zh','en']) {
      const direct = new URL(base);
      direct.searchParams.set('lang',lang);
      direct.hash = 'dedicated';
      await p.goto(direct.href);
      await el('#lab-body').waitFor();
      assert.equal(await el('html').getAttribute('lang'),lang==='zh'?'zh-CN':'en');
    }
    assert.deepEqual(errors,[]);
    console.log('OK · 5 policies, 735 lab rows per language, 16 widths, playback, controls, language links');
  } finally {
    await browser.close();
  }
}
main().catch(e=>{ console.error(e); process.exitCode=1; });
