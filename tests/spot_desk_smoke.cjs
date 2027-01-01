// Optional headless check of the private, pinned spot export.
const {chromium}=require('playwright');
const assert=require('node:assert/strict');
const path=require('node:path');
const {pathToFileURL}=require('node:url');
(async()=>{
 const browser=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH});
 try{
  const p=await browser.newPage({viewport:{width:1180,height:940}});
  const failures=[];
  p.setDefaultTimeout(4500);
  p.on('pageerror',e=>failures.push(e.message));
  p.on('request',r=>{if(/^https?:/.test(r.url())) failures.push(r.url())});
  await p.goto(pathToFileURL(path.resolve(process.argv[2])).href);
  await p.waitForSelector('#metrics .card');
  if(process.argv[3])await p.screenshot({path:path.join(process.argv[3],'spot-fa.png'),fullPage:true});
  for(const lang of ['fa','en']){
   if(lang==='en')await p.click('#lang');
   for(const period of ['recent','month']){
    await p.selectOption('#period',period);
    for(const asset of ['btc','eth']){
     await p.click('#'+asset);
     for(const cost of [1,2]){
      for(const what of ['last','best']){
       await p.click('#'+what);
       const e=await p.evaluate(({what,cost})=>{
        const expected=sample().outcomes['sma_'+cost+'x'][what+'_end'];
        return [document.querySelector('#metrics bdi').textContent,expected.toFixed(4)];
       },{what,cost});
       assert.equal(e[0],e[1]);
      }
      await p.click('#cost');
     }
    }
   }
   for(const width of [320,390,1180]){
    await p.setViewportSize({width,height:820});
    assert.ok(await p.evaluate(()=>document.documentElement.scrollWidth<=innerWidth+1));
    await p.locator('#move').press('Home');
    assert.match(await p.locator('#count').innerText(),/^1 \/ 42,961/);
   }
  }
  assert.deepEqual(failures,[]);console.log('PASS · 32 balances, 2 languages, 3 widths, no network');
 }finally{await browser.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
