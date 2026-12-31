// Optional, offline browser regression. Usage: node tests/desk_smoke.cjs <private-fa.html> [screenshot-dir]
const {chromium}=require("playwright");
const {pathToFileURL}=require('url'),path=require('path'), assert=require('node:assert/strict');
(async()=>{
 const b=await chromium.launch({headless:true,executablePath:process.env.CHROMIUM_PATH});
 try {
 const p=await b.newPage({viewport:{width:1366,height:900}});
 p.setDefaultTimeout(4000);
 const errors=[],net=[];
 p.on('pageerror',e=>{errors.push(e.message);console.log(e.message)});
 p.on('console',m=>{if(m.type()==='error')errors.push(m.text())});
 p.on('request',req=>{if(/^https?:/.test(req.url()))net.push(req.url())});
 const go=async file=>p.goto(pathToFileURL(path.resolve(__dirname,file)).href);
 assert.ok(process.argv[2], 'Expected the path of a Persian desk export');
 await go(path.resolve(process.argv[2]));
 const snap=async (file,w,h)=>{
   await p.setViewportSize({width:w,height:h});
   await p.evaluate(()=>new Promise(r=>requestAnimationFrame(()=>requestAnimationFrame(()=>r()))));
   if(process.argv[3]) await p.screenshot({path:path.resolve(process.argv[3],file+'.png'),fullPage:true});
   const overflow=await p.evaluate(()=>[...document.querySelectorAll('body,.panel,.rtable,.top,.tile,.pricehead,.logfooter,.studyrow')].filter(e=>e.scrollWidth>e.clientWidth+1).map(e=>[e.className,e.scrollWidth,e.clientWidth]));
   console.log(file,overflow);
   assert.deepEqual(overflow,[]);
 };
 await snap('fa',1366,900);
 await snap('phone',390,850);
 await snap('tiny',320,700);
 await p.locator('.flow [data-action=readiness]').click();
 await snap('fa-readiness',320,700);
 assert.match(await p.locator('dialog').innerText(),/15\.096%/);
 assert.ok(await p.locator('dialog').evaluate(e=>e.scrollWidth<=e.clientWidth));
 await p.keyboard.press('Escape');
 await snap('tablet',912,930);
 await p.locator('[data-action=lang]').click();
 await snap('en',1340,1040);
 await p.locator('.tools [data-action=readiness]').click();
 await snap('en-readiness',1340,1040);
 assert.equal(await p.locator('dialog .coverage-strip rect').count(),4);
 assert.match(await p.locator('dialog').innerText(),/Unknown/);
 await p.locator('#target').fill('18642');
 const required=p.locator('#required');
 assert.match(await required.innerText(),/1,864\.20×/);
 assert.ok((await required.innerText()).includes((100*((18642/10)**(1/360)-1)).toFixed(4)+'%'));
 await p.locator('#cycles').fill('0');
 assert.match(await required.innerText(),/Enter positive/);
 await p.locator('#cycles').fill('360');
 assert.match(await required.innerText(),/40\.00/);
 await p.locator('#required').scrollIntoViewIfNeeded();
 await snap('en-target',1340,1040);
 await p.locator('dialog [data-action=sources]').click();
 await p.keyboard.press('Escape');
 await snap('english-mobile',412,820);
 await p.setViewportSize({width:1320,height:940});
 assert.equal(await p.locator('tbody tr[data-row]').count(),8);
 await p.locator('[data-asset="2"]').click();
 for(let i=0;i<9;i++){
   await p.locator('[data-tile="'+i+'"]').click();assert.ok(await p.locator('dialog').isVisible());await p.keyboard.press('Escape');
 }
 for(const v of ['development','walk_forward_1','walk_forward_2','full_exploratory','gas','final']){
   await p.selectOption('#window',v);
   const rows=p.locator('tr[data-row]');
   for(let i=0;i<await rows.count();i++){
    await rows.nth(i).locator('button').click();
    assert.equal(await rows.nth(i).getAttribute('class'),'current');
    assert.ok(!/NaN|undefined|Infinity/.test(await p.locator('#app').innerText()));
   }
 }
 await p.locator('[data-row="0"] button').click();
 await p.locator('[data-trade="0"] button').click();await p.keyboard.press('Escape');
 await p.locator('[data-action="calendar"]').first().click();
 await p.locator('.candles .graph').first().hover();
 assert.equal(await p.locator('[data-action="calendar"][aria-pressed=true]').count(),2);
 await p.locator('[data-action="market"]').first().click();
 await p.waitForFunction(()=>Number(document.querySelector('.chartfoot bdi').textContent.split('/')[0])>10);
 await p.locator('[data-action="market"]').first().click();
 await p.locator('[data-action="latest"]').first().click();
 await p.locator('[data-action="calendar"]').first().click();
 await p.locator('[data-count="30"]').first().click();
 await p.locator('.candles .graph').first().hover();
 assert.equal(await p.locator('.candles .tip:visible').count(),2);
 await p.locator('[data-action=zoom1]').click();await p.locator('#detail [data-count="60"]').click();
 await p.locator('dialog .graph').press('ArrowLeft');assert.ok(await p.locator('dialog .tip').isVisible());await p.keyboard.press('Escape');
 await p.locator('[data-action=play]').click();
 await p.waitForFunction(()=>+document.querySelector('#scrub').value>0 && +document.querySelector('#scrub').value<200);
 await p.locator('[data-action=play]').click();
 await p.locator('#scrub').press('Home');assert.equal(await p.locator('.balance .big').innerText(),'$0.00');
 await p.locator('[data-action=end]').click();assert.equal(await p.locator('.balance .big').innerText(),'+$0.14');
 await p.locator('[data-action=study]').click();await p.locator('[data-path="3"]').click();await p.keyboard.press('Escape');
 assert.equal(await p.locator('.balance .big').innerText(),'+$1.28');
 await p.locator('[data-action=sources]').click();await p.locator('dialog [data-action=legacy]').click();
 await p.frameLocator('iframe').locator('body').getByText(/NO.GO/).first().waitFor({state:'visible'});
 await p.keyboard.press('Escape');console.log({errors,net});assert.deepEqual(errors,[]);assert.deepEqual(net,[]);
 console.log('PASS');
 }finally{await b.close()}
})().catch(err=>{console.error(err);process.exitCode=1});
