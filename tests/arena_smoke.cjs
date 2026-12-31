// Optional local check against the original private study. No remote pages.
const { chromium } = require('playwright');
const assert = require('node:assert/strict');
const fs = require('node:fs');
const path = require('node:path');
const { pathToFileURL } = require('node:url');

(async () => {
  const report = JSON.parse(fs.readFileSync(process.argv[3], 'utf8'));
  const browser = await chromium.launch({headless:true, executablePath:process.env.CHROMIUM_PATH});
  try {
    const p = await browser.newPage();
    const failures = [];
    p.setDefaultTimeout(5000);
    p.on('pageerror', e => failures.push(e.message));
    p.on('request', r => { if (!r.url().startsWith('file:')) failures.push(r.url()); });
    await p.goto(pathToFileURL(path.resolve(process.argv[2])).href);
    const copy = await p.locator('#data').textContent().then(JSON.parse);
    let windows=0, events=0, views=0;
    for (const [i,run] of report.results.entries()) {
      for (const period of ['four','day']) {
        const snapshot=copy.cases[i][period];
        for (const [j,w] of run[period].windows.entries()) {
          windows++;
          const s=snapshot.windows[j];
          assert.equal(s.start,w.start);
          if(w.untraded_minute) {
            assert.deepEqual(s.missing,w.untraded_minute.map(v=>v.slice(0,-4)));
            assert(!('end' in s || 'events' in s));
            continue;
          }
          assert.equal(+s.end,+w.end_if_flat);
          assert.equal(s.events.length,w.events.length);
          let closed=0;
          for (const [k,e] of w.events.entries()) {
            const v=s.events[k];
            assert.deepEqual(v.slice(0,3),[240*e.block+e.step,e.symbol.slice(0,-4),e.side]);
            if(!e.filled) assert.deepEqual(v.slice(3,7),[null,null,null,null]);
            else {
              assert.equal(+v[5],+e.fee_if_filled);
              if(e.side==='sell') assert.equal(+v[6],+w.pnl[closed++]);
            }
            events++;
          }
          assert.equal(closed,w.closed);
        }
      }
    }
    const click = id=>p.locator('#'+id).click();
    const fit = async()=>assert(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    for (const width of [360,920,1440]) {
      await p.setViewportSize({width,height:940});
      for (const lang of ['fa','en']) {
        if(await p.locator('html').getAttribute('lang')!==lang)await click('lang');
        if(copy.bounds) {
          if(!await p.locator('#test details').evaluate(d=>d.open))await p.locator('#test summary').click();
          assert.equal(await p.locator('#test tbody tr').count(),8);
          assert.match(await p.locator('#test').innerText(),/59\.440770/);
          assert.match(await p.locator('#test').innerText(),/51\.914740/);
          await fit();
        }
        for (const period of ['four','day']) {
          await click(period);
          for (const [i,run] of report.results.entries()) {
            const g=run[period];
            const before=await p.locator('#window').inputValue();
            await click(i?'stress':'base');
            assert.equal(await p.locator('#window').inputValue(),before);
            await click('arena');
            await fit();
            assert.equal(await p.locator('[data-node]').count(),g.scheduled);
            await p.locator('[data-node="0"]').dispatchEvent('click');
            assert.equal(await p.locator('#balance').count(),0);
            assert.match(await p.locator('#detail').innerText(),/XLM/);
            for(const id of ['best','worst']) {
              await click(id);
              assert.equal(await p.locator('#balance').innerText(),Number(g[id]).toFixed(6));
            }
            await click('network');
            await fit();
            const nodes=await p.locator('[data-node]').evaluateAll(nodes=>nodes.map(n=>[+n.dataset.node,+n.dataset.event]));
            const sales=g.windows.flatMap((w,j)=>(w.events||[]).flatMap((e,k)=>e.filled&&e.side==='sell'?[[j,k]]:[]));
            assert.equal(nodes.length,g.closed);
            assert.deepEqual(nodes.sort(),sales.sort());
            const [j,k]=nodes[Math.floor(nodes.length/2)];
            await p.locator(`[data-node="${j}"][data-event="${k}"]`).dispatchEvent('click');
            assert.equal(await p.locator('#window').inputValue(),String(j));
            assert.equal(await p.locator('tr.picked button').getAttribute('data-order'),String(k));
            assert.equal(await p.locator('#balance').innerText(),Number(g.windows[j].cash).toFixed(6));
            await click('method');
            assert.match(await p.locator('dialog').innerText(),/769d172f5a15/);
            await click('close');
            views+=2;
          }
        }
      }
    }
    await click('arena');
    await p.locator('#range').press('Home');
    assert.equal(await p.locator('#window').inputValue(),'0');
    await click('play');
    await p.waitForFunction(()=>document.querySelector('#range').value==='1');
    await click('play');
    await p.locator('#range').press('End');
    assert.equal(await p.locator('#window').inputValue(),'89');
    await p.selectOption('#window','17');
    await p.locator('[data-order="0"]').click();
    assert.equal(await p.locator('tr.picked button').getAttribute('data-order'),'0');
    assert.deepEqual(failures,[]);
    console.log({windows,events,views,failures});
  } finally { await browser.close(); }
})().catch(e=>{console.error(e);process.exitCode=1});
