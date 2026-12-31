'use strict';
(() => {
const $ = s => document.querySelector(s);
const d = JSON.parse($('#snapshot').textContent);
const {bars, coverage: c, journal: j} = d;
const gold = '#eaca8c', red = '#dd8293', pale = '#f6e5c4';
const modal = $('#detail');
let fa = document.documentElement.lang === 'fa';
let group = 'final', asset = 1, count = bars.length, selected, cursor, timer;
let marketCursor = bars.length, marketTimer, calendar = false;
const tr = (en, persian) => fa ? persian : en;
const num = (x, n=2) => x == null ? '—' : x.toLocaleString('en-US', {minimumFractionDigits:n, maximumFractionDigits:n});
const sign = x => x > 0 ? '+' : x < 0 ? '−' : '';
const pct = (x, n=2) => sign(x) + num(Math.abs(x),n) + '%';
const money = x => sign(x) + '$' + num(Math.abs(x));
const color = x => x >= 0 ? 'up' : 'down';
const iso = t => new Date(t*1000).toISOString().replace('T',' ').slice(0,16);
const date = t => iso(t).slice(5,10);
const stamp = t => iso(t).slice(5);
const last = xs => xs[xs.length-1];
const icon = name => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.7" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="${{
  lock:'M6 10h12q2 0 2 2v8H4v-8q0-2 2-2m1 0V7a5 5 0 0 1 10 0v3m-5 4v2',
  info:'M12 3a9 9 0 1 1 0 18 9 9 0 1 1 0-18m0 8v5m0-9v.4',
  expand:'M4 10V4h6m4 0h6v6m0 4v6h-6m-4 0H4v-6',
  arrow:'M5 19 18 6M6 6h12v12', close:'M5 5l14 14M19 5 5 19',
  play:'M7 4v16l13-8Z',pause:'M8 5v14m8-14v14'
}[name]}"/></svg>`;
const logo = `<svg viewBox="0 0 60 60" class="brand-icon" aria-hidden="true"><defs><linearGradient id="brand" x2="1" y2="1"><stop stop-color="#fff1d2"/><stop offset="1" stop-color="#bc8d52"/></linearGradient></defs>
<g fill="none" stroke="url(#brand)" stroke-width="3.3" stroke-linejoin="round" stroke-linecap="round">
<path d="M25 5h10l23 41-5 9H8l-5-9Zm0 0 23 41H26l-5-9h12L20 14M8 55l17-30m-2 21H13l7-12M35 5l-5 9"/></g></svg>`;
const coin = a => `<svg class="coin" viewBox="0 0 28 28"><circle cx="14" cy="14" r="13" fill="${a===1?'#beb7dc':'#efbd76'}"/>${a===1?
  '<path fill="#433f58" d="M14 3 7 15l7 4 7-4zM7 16.8 14 25l7-8.2-7 4z"/><path fill="#716b89" d="M14 3v16l7-4zM14 20.8V25l7-8.2z"/>':
  '<text x="14" y="21" font-size="19" text-anchor="middle" fill="#513817" font-weight="bold">₿</text>'}</svg>`;
const label = a => a===1?'WETH':'cbBTC';
const groupName = k => ({
 final:tr('Final window','پنجرهٔ پایانی'), full_exploratory:tr('Full history','کل دوره'),
 development:tr('Development','دورهٔ توسعه'), walk_forward_1:tr('Walk-forward 1','آزمون غلتان ۱'),
 walk_forward_2:tr('Walk-forward 2','آزمون غلتان ۲'), gas:tr('Gas sensitivity','فشار هزینهٔ شبکه')
}[k]);
const strategy = r => ({
  trend:tr('Trend','روند'), mean_reversion:tr('Reversion','بازگشت به میانگین'),
  momentum:tr('Momentum','مومنتوم'), confirmed:tr('Trend filter','تأیید روند')
}[r.strategy]);
const cost = r => r.case==='holdout_gas_010'?'$0.10':r.case==='holdout_gas_100_rejected'?'$1.00':
    r.multiplier===2||r.case==='holdout_double_cost'?'2×':'1×';
const accounts = [...d.accounts];
for (const p of d.screen.paths) {
  const match = accounts.find(x => x.strategy==='mean_reversion' &&
    x.case===(p.multiplier===2?'holdout_double_cost':p.window) && x.start===p.start);
  if (!p.filtered && match) {
    match.study = p;
  } else {
    accounts.push({...p, case:p.window, strategy:p.filtered?'confirmed':'mean_reversion', study:p});
  }
}
function ranking() {
  const cases = group==='final'?['final_holdout','holdout_double_cost']:
    group==='gas'?['holdout_gas_010','holdout_gas_100_rejected']:[group];
  return accounts.filter(x=>cases.includes(x.case)).sort((a,b)=>b.net_account_return_pct-a.net_account_return_pct);
}
function choose(acc) {
  stop();
  selected = acc;
  cursor = acc.curve.length;
}
choose(accounts.find(a=>a.case==='final_holdout' && a.strategy==='mean_reversion'));
const svg = (body,w=160,h=52,attrs='') => `<svg viewBox="0 0 ${w} ${h}" ${attrs}>${body}</svg>`;
const line = (x,y,u,v,stroke,opacity=1,width=1) =>
  `<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${stroke}" opacity="${opacity}" stroke-width="${width}"/>`;
const dot = (x,y,r,fill,opacity=1)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${fill}" opacity="${opacity}"/>`;
const rect = (x,y,w,h,fill,opacity=1)=>`<rect x="${x}" y="${y}" width="${w}" height="${h}" fill="${fill}" opacity="${opacity}"/>`;
const mapN = (n,fn) => Array.from({length:n},(_,i)=>fn(i)).join('');
const scale = (lo,hi,a,b) => x=>hi===lo?(a+b)/2:a+(b-a)*(x-lo)/(hi-lo);
function points(values,w,h,margin=2) {
  const y=scale(Math.min(...values),Math.max(...values),h-margin,margin);
  return values.map((v,i)=>[i*w/Math.max(1,values.length-1),y(v)]);
}
function poly(ps,stroke,sw=1.2) {
  return `<polyline points="${ps.map(([x,y])=>x.toFixed(2)+','+y.toFixed(2)).join(' ')}" fill="none" stroke="${stroke}" stroke-linejoin="round" stroke-width="${sw}" vector-effect="non-scaling-stroke"/>`;
}
const from=Date.parse(c.first_preregistered_bar_start_utc)/1000;
const seen=new Map(bars.map(x=>[x[0],x]));
const requests=new Set(d.requested);
const slots=Array.from({length:c.expected_4h_slots},(_,i)=>from+i*14400);
const slotsPerBin = 6;
const byDay = Array.from({length:Math.ceil(slots.length/slotsPerBin)},(_,i)=>slots.slice(i*6,i*6+6));
const ring = (cx,cy,r,col,opacity=1)=>`<circle cx="${cx}" cy="${cy}" r="${r}" stroke="${col}" fill="none" opacity="${opacity}"/>`;
const xy = (r,a,x=80,y=26)=>[x+r*Math.cos(a),y+r*Math.sin(a)];
function tiles(){
  const vs=bars.map(x=>x[asset]), [o,h,l,close,volume,lag]=last(vs);
  const delta=100*(close/o-1), daily=byDay.map(bucket=>bucket.filter(t=>seen.has(t)).length);
  const maxVol=Math.max(...vs.map(x=>x[4]));
  const grid=mapN(5,i=>line(2,6+i*10,158,6+i*10,'#343234',.55));
  const recent=vs.slice(-43);
  const changes=recent.map(x=>100*(x[3]/x[0]-1));
  const range=recent.map(x=>100*(x[1]-x[2])/x[0]);
  const maximum=Math.max(...range);
  const prefix=label(asset)+' · '+iso(last(bars)[0]+14400)+' UTC';
  return [
   [tr('Captures','فایل منبع'),c.source_capture_files,
    svg(mapN(3,i=>ring(80,26,8+i*8,'#8c8171',.3))+mapN(32,i=>{
      const a=i/32*Math.PI*2, r=13+daily[i]*2;
      const x=80+r*Math.cos(a)*2.62, y=26+r*Math.sin(a);
      return line(80,26,x,y,'#b3a78a',.19)+dot(x,y,1+daily[i]*.32,i%3?gold:pale,.78);
    })+dot(80,26,4,pale)),
    tr('Valid saved Base files, including repeated requests. The spokes show complete pairs on each of the first 32 UTC dates.','تعداد فایل‌های معتبر بیس با احتساب درخواست‌های تکراری. هر پره تعداد جفت‌های کامل در یکی از ۳۲ روز اول را نشان می‌دهد.')],
   [tr('Coverage','پوشش'),bars.length+' / '+slots.length,
    svg(mapN(slots.length,i=>rect(3+(i%35)*4.45,3+Math.floor(i/35)*4.25,3.3,3.1,
      seen.has(slots[i])?gold:requests.has(slots[i])?red:'#393639',.8))),
    tr('One cell per 4h slot. Gold is complete, pink is requested but incomplete, grey has no request. No forward fill.','هر خانه یک بازهٔ ۴ساعته است. طلایی کامل، صورتی درخواست ناقص، خاکستری بدون درخواست. قیمت جایگزین نشده است.')],
   [tr('Momentum','تغییر کندل'),pct(delta),
    svg(grid+poly(points(changes,158,52,5),delta>=0?gold:red,1.35)),
    prefix+' · '+tr('Close versus open of the latest complete candle. Trace shows 43 individual moves, with gaps compressed.','تغییر بسته‌شدن نسبت به بازشدن آخرین کندل کامل. نمودار تغییر ۴۳ مشاهده را با فواصل فشرده نشان می‌دهد.')],
   [tr('Volume','حجم'),num(volume/1000,1)+'K',
    svg(grid+mapN(43,i=>{const x=recent[i],v=43*Math.sqrt(x[4]/maxVol);return rect(2+i*3.65,49-v,2.7,v,x[3]>=x[0]?gold:red,.76)})),
    prefix+' · '+tr('Reported volume, provider units. Heights use a square-root scale. This is not executable depth.','حجم گزارش‌شده در واحد منبع با مقیاس ریشهٔ دوم. عمق قابل معامله نامعلوم است.')],
   [tr('Timely pairs','دریافت به‌موقع'),c.both_assets_operationally_timely_1h_bars+' / '+bars.length,
    svg(mapN(3,i=>ring(80,26,8+i*8,'#9b8359',.48))+line(30,26,130,26,gold,.25)+line(80,1,80,51,gold,.25)+
     mapN(bars.length,i=>dot(...xy(3+20*vs[i][5]/14400,i*2*Math.PI/bars.length),bars[i][3]?1.7:1,bars[i][3]?gold:'#a08a7b',.74))+
     '<path d="M80 26L84 2A24 24 0 0 1 103 20Z" fill="#e9c07c" opacity=".17"/>'+line(80,26,103,20,gold,.8)),
    tr('Both assets observed within one hour after the close. Radius shows observation delay for the selected asset.','هر دو دارایی حداکثر یک ساعت پس از بسته‌شدن مشاهده شده‌اند. شعاع بر اساس تأخیر دارایی منتخب است.')],
   [tr('Range','دامنه'),num(100*(h-l)/o)+'%',
    svg(grid+mapN(range.length,i=>{const v=21*range[i]/maximum;return line(2+i*3.68,26-v,2+i*3.68,26+v,i%3?pale:red,.7,1.8)})),
    prefix+' · '+tr('High minus low, divided by open. Each bar is one observation.','اختلاف بیشینه و کمینه تقسیم بر قیمت بازشدن. هر ستون یک مشاهده است.')],
   [tr('S0 warm-up','آمادگی S0'),c.longest_complete_consecutive_bars+' / '+c.required_contiguous_warmup_bars,
    svg(mapN(40,i=>line(...xy(18,i*Math.PI/20),...xy(23,i*Math.PI/20),i<40*c.longest_complete_consecutive_bars/c.required_contiguous_warmup_bars?gold:'#76595d',.94,1.7))+
    ring(80,26,14,red,.4)+'<path d="M80 16l8 3v7q0 6-8 10-8-4-8-10v-7zM80 21v6m0 2v2" stroke="#ef9a9f" fill="none"/>'),
    tr('Longest uninterrupted paired run versus required 4h warm-up. Isolated candles do not accumulate.','طولانی‌ترین زنجیرهٔ کامل در برابر نیاز راهبرد. کندل‌های پراکنده جمع نمی‌شوند.')],
   [tr('Gaps','شکاف‌ها'),c.missing_expected_slots,
    svg(mapN(daily.length,i=>{const v=(byDay[i].length-daily[i])*3.6;return rect(2+2.42*i,26-v,1.6,v*2,i%4?red:gold,.7)})),
    tr('Missing pairs per UTC date. An empty response cannot establish inactivity or an outage.','جفت‌ کندل‌های ناقص در هر روز UTC. پاسخ خالی علت شکاف را مشخص نمی‌کند.')],
   [tr('Latency','تأخیر دریافت'),num(lag/60,1)+' min',
    svg(mapN(33,i=>line(...xy(31,Math.PI+i*Math.PI/32,80,44),...xy(38,Math.PI+i*Math.PI/32,80,44),i<9?gold:red,.76,2))+
     line(80,44,...xy(31,Math.PI+Math.PI*lag/14400,80,44),pale,1,1.6)+dot(80,44,3.3,gold)),
    prefix+' · '+tr('First observation after close, on a 0–4 hour scale. No exchange execution timing is available.','تأخیر نخستین مشاهده پس از بسته‌شدن در مقیاس صفر تا چهار ساعت. تأخیر اجرای سفارش نامعلوم است.')]
  ];
}

const actions = (values, active, key) => '<div class="group">'+values.map(x=>
  `<button data-${key}="${x}" aria-pressed="${x===active}" class="${x===active?'active':''}">${key==='asset'?label(x):x}</button>`).join('')+'</div>';
function headline() {
  const end=cursor?selected.curve[cursor-1]:100;
  const closed=settled().length;
  return `<div class="id">${logo}<div><h1><strong>Arz</strong><span>${tr('Trading Desk','میز معاملات')}</span></h1>
   <div class="meta"><b><span class="light"></span>${tr('OFFLINE REPLAY','بازپخش آفلاین')}</b><i></i>BASE · SPOT<i></i>
    <span class="net">${iso(selected.start+cursor*14400)} UTC</span></div></div></div>
   <div class="tools"><button class="tag" data-action="readiness">${icon('lock')}${tr('Live disabled','اجرای واقعی غیرفعال')}</button>
    <button data-action="sources">${icon('info')}${tr('Sources','منابع')}</button>
    <button data-action="lang">${fa?'English':'فارسی'}</button></div>
   <div class="balance"><small>${tr('SIMULATED NET P&L · USD','سود خالص شبیه‌سازی‌ شده · دلار')}</small>
   <div class="big ${color(end-100)}">${money(end-100)}</div>
   <p>${tr('Equity','ارزش حساب')} <b>$${num(end)}</b>　·　<b>${closed}</b> ${tr('closed','معامله بسته')}</p></div>`;
}
function checks(){
  return `<div class="title"><h2>${tr('Market checks','پایش بازار')}</h2><small>${tr('Base archive','آرشیو بیس')}</small>
    ${actions([1,2],asset,'asset')}</div>
    <div class="matrix">${tiles().map(([name,value,art],i)=>`<button class="tile" data-tile="${i}">
    <span class="tile-top">${name}${icon('arrow')}</span><span class="art">${art}</span>
    <strong class="${[6,7].includes(i)?'down':i===2?color(parseFloat(value.replace('−','-'))):'up'}">${value}</strong></button>`).join('')}</div>`;
}
function rank(){
  const rows=ranking();
  return `<div class="title"><h2>${tr('Strategy ranking','رتبه‌بندی راهبردها')}</h2>
   <small><bdi>${date(selected.start)} — ${date(selected.end)}</bdi></small>
   <select id="window" aria-label="${tr('Simulation window','بازه شبیه‌سازی')}">${['final','full_exploratory','development','walk_forward_1','walk_forward_2','gas'].map(k=>
     `<option value="${k}" ${k===group?'selected':''}>${groupName(k)}</option>`).join('')}</select></div>
   <table class="rtable ${rows.length<5?'short':''}"><thead><tr>
   ${[tr('Strategy','راهبرد'),group==='gas'?tr('Gas','شبکه'):tr('Cost','هزینه'),tr('Net','خالص'),'PF',tr('DD','افت'),tr('Equity','حساب')].map(t=>'<th>'+t+'</th>').join('')}</tr></thead>
   <tbody>${rows.map((r,i)=>{
     const net=r.net_account_return_pct;
     return `<tr data-row="${i}" class="${selected===r?'current':''}"><td><button aria-pressed="${r===selected}" aria-label="${strategy(r)} ${cost(r)}">
       <span class="idx">${String(i+1).padStart(2,'0')}</span>${strategy(r)}</button></td>
       <td><bdi>${cost(r)}</bdi></td><td class="${color(net)}"><bdi>${pct(net)}</bdi></td><td>${num(r.profit_factor)}</td>
       <td><bdi>${num(r.max_close_mark_drawdown_pct??r.max_observed_drawdown_pct)}%</bdi></td>
       <td>${svg(poly(points(r.curve,100,18),net>=0?gold:red,1),100,18,'class="spark" preserveAspectRatio="none"')}</td></tr>`;
   }).join('')}</tbody></table>
   <div class="rank-note"><span>${tr('Full window · WETH/USDC','کل بازه · WETH/USDC')}</span>
    <button data-action="study">${tr('Filter results','نتیجهٔ فیلتر')} ${icon('arrow')}</button></div>`;
}
function flow(){
  return `<div class="flow-left"><div><h3>${tr('Source activity','فعالیت منبع')}</h3><small>4H · UTC</small></div>
    ${svg(mapN(slots.length,i=>{
      const b=seen.get(slots[i]), y=b?4+Math.max(b[1][5],b[2][5])/980:requests.has(slots[i])?3:1;
      return line(i,20-y,i,20+y,b?(b[3]?gold:'#b89970'):requests.has(slots[i])?red:'#555259',.93,.78);
    }),slots.length,40,'preserveAspectRatio="none"')}
    <div class="dates"><small>${date(from)}</small><small>${tr('Observation lag · gaps visible','تأخیر دریافت و شکاف‌ها')}</small><small>${date(last(slots)+14400)}</small></div></div>
    <dl>${pairs([[tr('Source events','رخداد منبع'),j.observed_diagnostic_slots],[tr('Paper days','روز معتبر'),j.paper_qualified_days+'/90'],
    [tr('Actual P&L','سود واقعی'),tr('Unknown','نامعلوم')],[tr('Decision','تصمیم'),'<button data-action="readiness" class="bad">NO-GO ↗</button>']])}</dl>`;
}
const pairs = rows => rows.map(([l,v])=>`<div><dt>${l}</dt><dd><bdi>${v}</bdi></dd></div>`).join('');
function graph(n) {
  return `<div class="graph" tabindex="0" role="group" data-chart="${n}" aria-label="${n?label(n):tr('Account','حساب')} · ${tr('Arrow keys to inspect','کلیدهای جهت‌نما برای بررسی')}">
   <svg class="${n?'chart':'equity'}"></svg><div class="tip"></div></div>`;
}
function candlePanel(n,wide=false){
  const bar=bars[marketCursor-1], [o,,,close]=bar[n], change=100*(close/o-1);
  return `<div class="pricehead"><div class="symbol">${coin(n)}<h2>${label(n)}/USDC</h2>
    <span class="price">${num(close)}</span><span class="percent ${color(change)}">${pct(change)}</span></div>
    <div class="chart-options">${actions([30,60,bars.length],count,'count')}
    <button class="mini" aria-label="${tr(wide?'Close':'Expand',wide?'بستن':'بزرگ‌نمایی')}" data-action="${wide?'close':'zoom'+n}">${icon(wide?'close':'expand')}</button></div></div>
    <div class="legend"><bdi>4H</bdi><span>${tr('Observed close','بسته‌شدن ثبت‌شده')}</span>
     <bdi>${iso(bar[0]+14400)} UTC</bdi></div>${graph(n)}
    <div class="chartfoot"><button class="marketplay mini" data-action="market" aria-label="${tr('Play or pause candles','پخش یا مکث کندل‌ها')}">${icon(marketTimer?'pause':'play')}</button>
    <bdi>${marketCursor}/${bars.length}</bdi><button data-action="latest">${tr('Last','آخرین')}</button>
    <button class="end scale" data-action="calendar" aria-pressed="${calendar}">${calendar?tr('UTC spacing · show observations','فاصلهٔ واقعی · فشرده کن'):tr('Gaps compressed · show UTC','فاصلهٔ فشرده · نمایش واقعی')}</button></div>`;
}
function redrawMarket(){
  document.querySelectorAll('.candles').forEach(p=>p.innerHTML=candlePanel(+p.dataset.assetId));
  if(modal.open && modal.querySelector('.graph')){
    modal.innerHTML=candlePanel(+modal.querySelector('.graph').dataset.chart,true);
  }
  document.querySelectorAll('.candles .graph,dialog .graph').forEach(draw);
}
function pauseMarket(){
  clearInterval(marketTimer);
  marketTimer=null;
  document.querySelectorAll('.marketplay').forEach(b=>b.innerHTML=icon('play'));
}
function settled(){
  return selected.trades.filter(x=>x[1] < selected.start+cursor*14400);
}
function ledger(){
  const trades=settled().reverse();
  const r=selected;
  return `<div class="title"><h2>${tr('Trade log','دفتر معاملات')}</h2>
    <small>${strategy(r)} · <bdi>${cost(r)}</bdi> · ${tr('Closed','بسته')} <bdi>${trades.length}</bdi></small></div>
   <div class="ledger-wrap">${trades.length?`<table class="trade-table"><thead><tr>
   ${[tr('Exit UTC','خروج UTC'),tr('Pair','جفت‌ارز'),tr('Held','زمان'),tr('Debit','پرداخت'),tr('Net','خالص')].map(t=>'<th>'+t+'</th>').join('')}</tr></thead>
   <tbody>${trades.map(([entry,exit,size,pnl],i)=>`<tr data-trade="${i}"><td><button><bdi>${stamp(exit)}</bdi></button></td>
    <td>WETH/USDC</td><td><bdi>${(exit-entry)/3600}h</bdi></td><td><bdi>$${num(size)}</bdi></td>
    <td class="${color(pnl)}"><bdi>${money(pnl)}</bdi></td></tr>`).join('')}</tbody></table>`:
    `<p class="empty">${tr('No completed cycle at this time.','در این زمان معاملهٔ بسته‌ای ثبت نشده است.')}</p>`}</div>
   <div class="logfooter"><span>${tr('Full window','کل دوره')}</span>${[[tr('Fee','کارمزد'),r.saved_commission_usd],[tr('Gas','شبکه'),r.saved_network_fees_usd],
    [tr('Slippage','لغزش'),r.saved_slippage_cost_usd]].map(([k,v])=>`<span>${k} <b><bdi>$${num(v,3)}</bdi></b></span>`).join('')}</div>`;
}
function equityPanel(){
  const trades=settled(), wins=trades.filter(x=>x[3]>0).length, losses=trades.filter(x=>x[3]<0).length;
  const a=selected;
  const v=cursor?a.curve[cursor-1]:100;
  return `<div class="title"><h2>${tr('Account equity','ارزش کل حساب')}</h2><small><bdi>${iso(a.start+cursor*14400)} UTC</bdi></small>
    <button class="mini" data-action="metrics" aria-label="${tr('Account details','جزئیات حساب')}">${icon('info')}</button></div>
    <div class="acctval"><strong><bdi>$${num(v)}</bdi></strong><span class="${color(v-100)}"><bdi>${pct(v-100)}</bdi></span>
    <span class="sub">${tr('Start','آغاز')} <bdi>$100.00</bdi></span></div>${graph(0)}
    <div class="stat">${[[tr('Wins','برد'),wins,'up'],[tr('Losses','باخت'),losses,'down'],
      [tr('Win rate','نرخ برد'),trades.length?num(100*wins/trades.length,1)+'%':'—',''],
      [tr('Closed','بسته'),trades.length,'']].map(([k,x,cls])=>`<div><p>${k}</p><b class="${cls}">${x}</b></div>`).join('')}</div>`;
}
function render(){
  document.documentElement.lang=fa?'fa':'en';
  $('#app').innerHTML=`<header class="top">${headline()}</header>
    <div class="row"><section class="panel check-panel">${checks()}</section><div class="rightcol">
     <section class="panel rank">${rank()}</section><section class="panel flow">${flow()}</section></div></div>
    <div class="row">${[1,2].map(n=>`<section class="panel candles" data-asset-id="${n}">${candlePanel(n)}</section>`).join('')}</div>
    <div class="row"><section class="panel trades">${ledger()}</section><section class="panel account">${equityPanel()}</section></div>
    <div class="player"><button data-action="play"></button><label for="scrub">${tr('Account replay','بازپخش حساب')}</label>
      <span>${date(selected.start)}</span><input id="scrub" type="range" min="0" max="${selected.curve.length}" value="${cursor}"><span>${date(selected.end)}</span>
      <button data-action="end">${tr('End','پایان')}</button></div>
    <footer class="foot"><strong>NO-GO · $0</strong><i class="sep"></i>
     <span>${tr('Simulated Base account · archive is a different period · Toobit costs unknown','حساب شبیه‌سازی‌شدهٔ بیس · دورهٔ آرشیو مجزاست · هزینهٔ توبیت نامعلوم')}</span>
     <button data-action="legacy">${tr('Original monitor · V5','پایشگر قدیمی · V5')} ${icon('arrow')}</button></footer>`;
  playLabel();
  drawAll();
}

function draw(node){
  const n=+node.dataset.chart, s=node.querySelector('svg');
  const w=s.clientWidth, h=s.clientHeight;
  if (!w || !h) return;
  s.setAttribute('viewBox',`0 0 ${w} ${h}`);
  let body='', xs, tip, k=0, span;
  if(n){
    const series=bars.slice(Math.max(0,marketCursor-count),marketCursor);
    const first=calendar && count===bars.length?from:series[0][0];
    const end=calendar && marketCursor===bars.length?last(slots):last(series)[0];
    span=calendar?(end-first)/14400+1:series.length;
    const right=w-66, top=13, bottom=h-56, bw=(right-4)/span;
    const hi=Math.max(...series.map(b=>b[n][1])), lo=Math.min(...series.map(b=>b[n][2]));
    const y=scale(lo,hi,bottom,top), maxVol=Math.max(...series.map(b=>b[n][4]));
    xs=series.map((b,i)=>4+((calendar?(b[0]-first)/14400:i)+.5)*bw);
    const close=last(series)[n][3], tint=close>=last(series)[n][0]?gold:red;
    body+=mapN(5,i=>{
      const v=hi-i*(hi-lo)/4, a=y(v);
      return `<path class="axis" d="M3 ${a}H${right}"/>`+
        (Math.abs(a-y(close))>14?`<text x="${right+7}" y="${a+3}">${num(v,0)}</text>`:'');
    });
    const dates=Math.min(span,Math.max(2,Math.floor(right/86)));
    body+=mapN(dates,i=>{
      const m=Math.round(i*(span-1)/Math.max(dates-1,1)), x=4+(m+.5)*bw;
      return `<path class="axis" d="M${x} 9V${h-21}"/><text x="${x}" text-anchor="${i===0?'start':i===dates-1?'end':'middle'}" y="${h-4}">${date(calendar?first+m*14400:series[m][0])}</text>`;
    });
    series.forEach((b,i)=>{
      const [o,high,low,z,vol]=b[n], x=xs[i], col=z>=o?pale:red;
      const width=Math.max(1,bw*.67), v=vol/maxVol*29;
      body+=line(x,y(high),x,y(low),col,.95,Math.min(1.2,bw*.44))+
       rect(x-width/2,Math.min(y(o),y(z)),width,Math.max(1,Math.abs(y(z)-y(o))),col)+
       rect(x-width/2,h-21-v,width,Math.max(v,.65),col,.52);
      if (i && b[0]-series[i-1][0]>14400) body+=line(x-bw/2,h-19,x-bw/2,h-16,'#82675a',.9);
    });
    body+=`<path stroke="${tint}" opacity=".6" stroke-dasharray="3 4" d="M2 ${y(close)}H${calendar?last(xs):right}"/>
      <rect x="${right+1}" y="${y(close)-9}" width="64" height="18" rx="3" fill="${tint}"/>
      <text class="badge" text-anchor="middle" x="${right+33}" y="${y(close)+3.5}">${num(close)}</text>`;
    tip=i=>{
      const bar=series[i], b=bar[n];
      return `<strong>${label(n)} · ${stamp(bar[0])} UTC</strong>`+
       ['Open','High','Low','Close','Vol','Lag'].map((key,j)=>`<div>${key}<bdi>${j===5?b[j]+' s':num(b[j],j===4?0:2)}</bdi></div>`).join('');
    };
  } else {
    const values=[100,...selected.curve.slice(0,cursor)];
    const p=points(values,w-7,h,11);
    const col=last(values)>=100?gold:red;
    const [ex,ey]=last(p);
    xs=p.map(q=>q[0]);
    body+=`<defs><linearGradient id="wash" x1="0" x2="0" y1="0" y2="1">
      <stop stop-color="${col}" stop-opacity=".28"/><stop offset="1" stop-color="${col}" stop-opacity="0"/>
      </linearGradient></defs>`+line(0,p[0][1],w,p[0][1],'#665740',.47)+
      `<polygon fill="url(#wash)" points="0,${h} ${p.map(pt=>pt.join(',')).join(' ')} ${ex},${h}"/>`+poly(p,col,1.7);
    for(const [a,b,,pnl] of selected.trades) {
      for(const t of [a,b]){
        const i=(t-selected.start)/14400;
        if(i>=cursor)continue;
        const [x,y]=p[i];
        body+=t===a?ring(x,y,2.4,pale):dot(x,y,2.6,pnl>=0?gold:red);
      }
    }
    body+=dot(ex,ey,7,col,.15)+dot(ex,ey,3,pale);
    tip=i=>`<strong>${stamp(selected.start+i*14400)} UTC</strong>USD <bdi>${num(values[i],4)}</bdi>`;
  }
  s.innerHTML=body+'<path class="hair" visibility="hidden"/>';
  const hair=s.querySelector('.hair'), box=node.querySelector('.tip');
  function inspect(i) {
    k=Math.max(0,Math.min(xs.length-1,i));
    const x=xs[k];
    hair.setAttribute('d',`M${x} 3V${h-5}`);
    hair.setAttribute('visibility','visible');
    box.innerHTML=tip(k);
    box.style.display='block';
    box.style.left=(x>w/2?9:Math.max(9,w-box.offsetWidth))+'px';
  }
  function hide(){box.style.display='none';hair.setAttribute('visibility','hidden')}
  node.inspect=inspect;
  node.hide=hide;
  function sync(i){
    (n&&!modal.open?document.querySelectorAll('.candles .graph'):[node]).forEach(el=>i==null?el.hide():el.inspect(i));
  }
  node.onpointermove=node.onpointerdown=e=>{
    const v=e.clientX-s.getBoundingClientRect().left;
    if(n && calendar){
      const idx=xs.findIndex(x=>Math.abs(x-v)<=Math.max(1,(w-70)/span/2));
      sync(idx<0?null:idx);
    }else sync(Math.round((v-xs[0])/(xs[1]-xs[0]||1)));
  };
  node.onpointerleave=node.onblur=()=>sync(null);
  node.onkeydown=e=>{
    if(e.key==='Escape')sync(null);
    if(['ArrowRight','ArrowLeft','Home','End'].includes(e.key)){
      e.preventDefault();
      sync(e.key==='Home'?0:e.key==='End'?xs.length-1:k+(e.key==='ArrowRight'?1:-1));
    }
  };
}
function drawAll(){document.querySelectorAll('.graph').forEach(draw)}
function playLabel(){
  const b=$('[data-action="play"]');
  if(!b)return;
  b.innerHTML=icon(timer?'pause':'play');
  b.setAttribute('aria-label',timer?tr('Pause','مکث'):tr('Play account','پخش حساب'));
}
function stop(){clearInterval(timer);timer=null;playLabel()}
function seek(i){
  cursor=i;
  $('#scrub').value=cursor;
  $('.top .balance').outerHTML=balanceNode();
  $('.top .net').textContent=iso(selected.start+cursor*14400)+' UTC';
  $('.trades').innerHTML=ledger();
  $('.account').innerHTML=equityPanel();
  draw($('.account .graph'));
}
function balanceNode(){
  const box=document.createElement('div');
  box.innerHTML=headline();
  return box.querySelector('.balance').outerHTML;
}
function popup(title,body,wide=false){
  pauseMarket();
  stop();
  modal.className=wide?'wide':'';
  modal.innerHTML=(title?`<div class="title"><h2>${title}</h2><button class="mini" aria-label="${tr('Close','بستن')}" data-action="close">${icon('close')}</button></div>`:'')+body;
  if(!modal.open)modal.showModal();
  modal.scrollTop=0;
  const g=modal.querySelector('.graph');
  if(g)draw(g);
}
function details(r){
  const p=r.study;
  let rows=[
    [tr('Model','مدل'),strategy(r)+' · '+cost(r)],
    [tr('Start UTC','شروع UTC'),iso(r.start)],[tr('End UTC','پایان UTC'),iso(r.end)],
    [tr('Ending cash','وجه نقد پایانی'),'$'+num(r.cash,4)],
    [tr('Marked inventory','ارزش موجودی باز'),'$'+num(r.position,4)],
    [tr('Account return','بازده حساب'),pct(r.net_account_return_pct,5)],
    [tr('Closed cycles','معامله بسته'),r.closed_cycles],['PF',num(r.profit_factor,3)],
    [tr('Marked drawdown','افت بر مبنای مشاهدات'),num(r.max_close_mark_drawdown_pct??r.max_observed_drawdown_pct,4)+'%']
  ];
  if(p) rows.push([tr('Complete UTC days','روز کامل UTC'),p.days],[tr('Geometric / day','رشد هندسی روزانه'),pct(p.daily_pct,6)],
   [tr('Sharpe · 365 days','شارپ سالانه · ۳۶۵ روز'),num(p.sharpe,3)],
   [tr('Lower bound · 7 days','کران پایین · ۷ روز'),pct(p.bounds_pct['7'],5)],
   [tr('Lower bound · 30 days','کران پایین · ۳۰ روز'),p.bounds_pct['30']==null?'—':pct(p.bounds_pct['30'],5)],
   [tr('Hold $20','نگهداری ۲۰ دلار'),pct(p.hold_pct,4)],[tr('Skipped entries','ورودهای حذف‌شده'),p.vetoes]);
  popup(tr('Full-window account','حساب در کل بازه'),'<dl>'+pairs(rows)+'</dl><p>'+tr('Recorded fills are simulated. Entry prices include slippage. Closing marks exclude hypothetical future exits. A dash means not estimable.','اجراها شبیه‌سازی‌اند. قیمت خرید شامل لغزش است. هزینهٔ فروش فرضی آینده از ارزش موجودی باز کسر نشده است. خط تیره یعنی برآورد ممکن نیست.')+'</p>');
}
function study(){
  popup(tr('Trend confirmation · exploratory','تأیید روند · اکتشافی'),
   '<p>'+tr('Allow a reversion entry only if the trend account held at least $5 four hours earlier. The two windows start independently. Select a row to inspect the account.','ورود بازگشت به میانگین فقط وقتی مجاز است که حساب روند چهار ساعت قبل دست‌کم ۵ دلار دارایی داشته باشد. دو پنجره جداگانه شروع می‌شوند. هر سطر را برای دیدن حساب انتخاب کن.')+'</p>'+
   d.screen.paths.map((r,i)=>`<button class="studyrow" data-path="${i}"><span>${groupName(r.window==='final_holdout'?'final':r.window)} · ${r.filtered?tr('Filtered','فیلترشده'):tr('Original','اصلی')}</span>
    <bdi>${r.multiplier}×</bdi><bdi class="${color(r.net_account_return_pct)}">${pct(r.net_account_return_pct,3)}</bdi><bdi>${r.closed_cycles} ${tr('closed','بسته')}</bdi></button>`).join('')+
   '<p>'+tr('Rejected. The full trend account was stuck below the minimum order in the final 200 marks. The independently started filter lost money. No untouched period or actual cost confirmation.','رد شد. موجودی باز حساب روند پیوسته در ۲۰۰ مشاهدهٔ آخر زیر حداقل سفارش ماند. فیلتر با شروع جداگانه زیان داد. دورهٔ دست‌نخورده یا سند هزینهٔ واقعی نداریم.')+'</p>');
}
function readiness(){
  const e=d.fourHour;
  const stats=[
    [tr('No saved request','بدون درخواست ثبت‌شده'),e.no_capture,'#837b75'],
    [tr('Request without a complete pair','درخواست بدون جفت کامل'),e.unpaired,red],
    [tr('Complete, outside one hour','کامل، پس از مهلت یک ساعت'),e.late,'#bc9358'],
    [tr('Both received within one hour','هر دو در مهلت یک ساعت'),c.both_assets_operationally_timely_1h_bars,gold]
  ];
  let x=0;
  const strip=stats.map(([,n,col])=>{
    const piece=`<rect x="${x}" y="0" height="9" width="${n}" fill="${col}"/>`;
    x+=n;
    return piece;
  }).join('');
  const controls=[
    [tr('Longest sequence / S0 warm-up','بلندترین زنجیره / نیاز S0'),c.longest_complete_consecutive_bars+' / '+c.required_contiguous_warmup_bars],
    [tr('Qualified days · general minimum','روز معتبر · حداقل عمومی'),j.paper_qualified_days+' / 90'],
    [tr('Qualified closed trades · general minimum','معاملات بستهٔ معتبر · حداقل عمومی'),'0 / 100'],
    [tr('Toobit Spot · verified all-in cost','هزینهٔ کامل و مستند توبیت اسپات'),tr('Unknown','نامعلوم')],
    [tr('Authorized capital','سرمایهٔ مجاز'),'$'+num(j.real_capital_authorized_usd)]
  ];
  popup(tr('Why execution is disabled','چرا اجرا غیرفعال است؟'),`
    <h3>Base · ${c.expected_4h_slots} × 4H</h3>
    <svg class="coverage-strip" aria-hidden="true" viewBox="0 0 ${x} 9" preserveAspectRatio="none">${strip}</svg>
    <dl>${pairs(stats.map(([k,n,col])=>[`<span style="color:${col}">●</span> ${k}`,n]))}</dl>
    <p>${tr('A missing capture gives no price. An empty response cannot establish inactivity or an outage. Only source diagnostics were logged.','از شکاف نمی‌توان قیمت استخراج کرد. پاسخ خالی علت را مشخص نمی‌کند. دفتر فقط مشاهدات منبع را ثبت کرده است.')}</p>
    <dl>${pairs(controls)}</dl>
    <p>${tr('H3 requires 200 closes and H4 requires 180 days. Independent same-venue history, settlements, technical review and a new prospective journal are missing. Replays earn no paper days.','حداقل H3 برابر ۲۰۰ معاملهٔ بسته و حداقل H4 برابر ۱۸۰ روز است. تاریخچهٔ مستقل و تسویه‌های همان بازار، بازبینی فنی و دفتر آینده‌نگر تازه لازم است. بازپخش روز معتبر تولید نمی‌کند.')}</p>
    <h3>${tr('Four-hour range · WETH/USDC','دامنهٔ چهارساعته · WETH/USDC')}</h3>
    <p>${tr('Most optimistic single trip in this sample. Buying the low and selling the high assumes an unknown sequence and perfect fills.','خوش‌بینانه‌ترین رفت‌وبرگشت در نمونه. ترتیب کف و سقف معلوم نیست و فرض اجرای کامل در این دو قیمت قابل اتکا نیست.')}</p>
    <dl>${pairs([
      [tr('Start UTC','شروع UTC'),iso(e.best_start)],
      [tr('Full balance · zero cost','کل موجودی · بدون هزینه'),pct(100*(e.gross_multiple-1),3)],
      [tr('$20 of $100 · modeled 1× / 2×','۲۰ دلار از ۱۰۰ دلار · هزینهٔ ۱ و ۲ برابر'),e.oracle_account_pct.map(v=>pct(v,3)).join(' / ')],
      [tr('Cash reserve','ذخیرهٔ نقدی'),'$'+num(e.reserve)],
      [tr('Daily fills before entry lock','تعداد اجرا تا توقف ورود روزانه'),e.fills_before_entry_lock]
    ])}</dl>
    <p>${tr('A $10 balance leaves nothing to trade. This range says nothing about missing intervals, repeated trades or other venues.','از ۱۰ دلار موجودی چیزی برای معامله نمی‌ماند. این دامنه دربارهٔ بازه‌های مفقود، معاملات متوالی یا بازارهای دیگر نتیجه‌ای نمی‌دهد.')}</p>
    ${e.matches_frozen_sample?'':'<p>'+tr('Archive changed. Descriptive only.','آرشیو تغییر کرده است. فقط توصیفی.')+'</p>'}
    <h3>${tr('Four-hour target · arithmetic only','هدف چهارساعته · فقط محاسبه')}</h3>
    <div class="goal">
      <label>${tr('Start ($)','شروع ($)')}<input id="principal" type="number" min="0.01" max="1000000000" step="0.01" value="10"></label>
      <label>${tr('End ($)','پایان ($)')}<input id="target" type="number" min="0.01" max="1000000000" step="0.01" value="1000"></label>
      <label>${tr('Round trips','رفت‌وبرگشت')}<input id="cycles" type="number" min="1" max="1000000" step="1" value="360"></label>
    </div>
    <dl id="required" aria-live="polite"></dl>
    <p>${tr('Assumes sequential trips and reinvestment of the entire balance after costs. Changing these inputs cannot change the strategy or authorize orders.','این حساب فرض می‌کند همهٔ معاملات پشت سر هم انجام شوند و کل مانده پس از هزینه‌ها دوباره سرمایه‌گذاری شود. تغییر اعداد بر استراتژی یا مجوز سفارش اثری ندارد.')}</p>
    <button class="pill" data-action="sources">${tr('Evidence & limits','شواهد و محدودیت‌ها')}</button>`);
  const fields=Array.from(modal.querySelectorAll('.goal input'));
  function calculate(){
    const [start,end,n]=fields.map(x=>x.valueAsNumber);
    if(fields.some(x=>!x.validity.valid || !Number.isFinite(x.valueAsNumber))){
      $('#required').textContent=tr('Enter positive amounts and a whole number of trips.','مبلغ‌های مثبت و تعداد صحیح رفت‌وبرگشت لازم است.');
      return;
    }
    $('#required').innerHTML=pairs([
      [tr('Required multiple','ضریب لازم'),num(end/start,2)+'×'],
      [tr('Net per trip · whole account','خالص هر بار · کل حساب'),pct(100*Math.expm1(Math.log(end/start)/n),4)],
      [tr('Mean seconds per trip','میانگین ثانیه برای هر بار'),num(14400/n,2)]
    ]);
  }
  fields.forEach(x=>x.addEventListener('input',calculate));
  calculate();
}
function sources(){
  popup(tr('Evidence & limits','شواهد و محدودیت‌ها'),`<p>${tr('Research only. Retained 4h Uniswap V3 observations on Base are distinct from the earlier WETH/USDC simulations. No executable quotes, live orders, wallet or verified Toobit fees.','فقط پژوهش. کندل‌های ذخیره‌شدهٔ چهارساعتهٔ یونی‌سواپ روی بیس متعلق به دوره‌ای پس از شبیه‌سازی WETH/USDC هستند. قیمت قابل اجرا، سفارش واقعی، کیف پول و کارمزد تأییدشدهٔ توبیت نداریم.')}</p>
   <p>${tr('1× models 5 bps commission, 10 bps slippage and $0.01 gas per leg. 2× doubles all three. Gas scenarios vary gas only. Actual equity and P&L are unknown.','فرض پایه در هر اجرا ۰٫۰۵٪ کارمزد، ۰٫۱٪ لغزش و ۰٫۰۱ دلار شبکه است. در حالت دوبرابر هر سه هزینه دو برابر می‌شوند. سناریوی شبکه فقط هزینهٔ شبکه را تغییر می‌دهد. ارزش و سود حساب واقعی نامعلوم‌اند.')}</p>
   <p>${tr('Rankings cover the entire selected period. DD is measured on closing marks, with available fill references also checked for the filter. Account playback shows completed closes only. Circles mark simulated entries and dots mark exits.','رتبه‌بندی برای کل بازه است. افت روی ارزش پایان کندل محاسبه شده و برای فیلتر قیمت‌های اجرای در دسترس هم بررسی می‌شوند. پخش حساب تا پایان هر کندل پیش می‌رود. حلقه‌ها ورود و نقطه‌ها خروج شبیه‌سازی‌شده‌اند.')}</p>
   <details><summary>SHA-256</summary>${[['Base archive',c.source_manifest_canonical_filename_and_sha256_list_sha256],['Ledger',d.ledgerHash],['Protocol',d.screen.protocol_sha256],['4H',d.fourHour.protocol_sha256],['Journal',j.chain_tip_sha256]].map(([k,v])=>'<p>'+k+'</p><code>'+v+'</code>').join('')}</details>
   <button class="pill" data-action="study">${tr('Review filter','نتیجهٔ فیلتر')}</button> <button class="pill" data-action="legacy">V5</button>`);
}

document.addEventListener('click',e=>{
  const target=e.target.closest('button');
  const row=e.target.closest('[data-row]'), trade=e.target.closest('[data-trade]');
  if(row){
    const i=+row.dataset.row;
    choose(ranking()[i]); render();
    $('#app [data-row="'+i+'"] button').focus({preventScroll:true});
  }
  if(trade){
    const [a,b,size,pnl,price]=settled().reverse()[+trade.dataset.trade];
    popup('WETH / USDC · '+tr('Simulation','شبیه‌سازی'),'<dl>'+pairs([
      [tr('Entry UTC','ورود UTC'),iso(a)],[tr('Exit UTC','خروج UTC'),iso(b)],
      [tr('Entry price','قیمت ورود'),num(price,4)],[tr('Entry debit','پرداخت ورود'),'$'+num(size,4)],
      [tr('Net P&L','سود خالص'),money(pnl)]
    ])+'</dl>');
  }
  if(!target)return;
  const {action,asset:next,count:windowSize,tile,path}=target.dataset;
  if(next){
    asset=+next;
    $('.check-panel').innerHTML=checks();
    $('[data-asset="'+next+'"]').focus({preventScroll:true});
  }
  if(tile!=null){
    const [name,value,art,desc]=tiles()[+tile];
    popup(name,`<div class="art enlarged">${art}</div><h2 class="up"><bdi>${value}</bdi></h2><p>${desc}</p>`);
  }
  if(windowSize){
    count=+windowSize;
    redrawMarket();
  }
  if(action==='calendar'){calendar=!calendar;redrawMarket()}
  if(action==='latest'){pauseMarket();marketCursor=bars.length;redrawMarket()}
  if(action==='market'){
    if(marketTimer){pauseMarket();return}
    if(marketCursor===bars.length)marketCursor=Math.min(10,bars.length);
    marketTimer=setInterval(()=>{
      if(++marketCursor>=bars.length){marketCursor=bars.length;pauseMarket()}
      redrawMarket();
    },160);
    redrawMarket();
  }
  if(path!=null){
    const p=d.screen.paths[+path];
    group=p.window==='final_holdout'?'final':p.window;
    choose(accounts.find(a=>a.study===p));
    modal.close();render();details(selected);
  }
  if(action==='lang'){fa=!fa;render()}
  if(action==='sources')sources();
  if(action==='readiness')readiness();
  if(action==='study')study();
  if(action==='metrics')details(selected);
  if(action==='legacy'){
    popup(tr('V5 · saved monitor · 2026-11-05','پایشگر قدیمی · ۲۰۲۶/۱۱/۰۵'),'<iframe title="V5" sandbox=""></iframe>',true);
    modal.querySelector('iframe').srcdoc=d.previous;
  }
  if(action==='close')modal.close();
  if(action?.startsWith('zoom'))popup('',candlePanel(+action.slice(-1),true),true);
  if(action==='end'){stop();seek(selected.curve.length)}
  if(action==='play'){
    if(timer){stop();return}
    if(cursor===selected.curve.length)seek(0);
    timer=setInterval(()=>{
      seek(Math.min(cursor+Math.ceil(selected.curve.length/240),selected.curve.length));
      if(cursor===selected.curve.length)stop();
    },85);
    playLabel();
  }
});
document.addEventListener('change',e=>{
  if(e.target.id!=='window')return;
  group=e.target.value;
  choose(ranking().find(a=>a.strategy===selected.strategy && cost(a)===cost(selected))||ranking()[0]);
  render();
  $('#window').focus({preventScroll:true});
});
document.addEventListener('input',e=>{if(e.target.id==='scrub'){stop();seek(+e.target.value)}});
window.addEventListener('resize',()=>requestAnimationFrame(drawAll));
modal.addEventListener('close',pauseMarket);
document.addEventListener('visibilitychange',()=>{if(document.hidden){stop();pauseMarket()}});
render();
})();
