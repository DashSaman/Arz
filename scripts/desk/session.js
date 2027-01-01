(() => {
'use strict';
const $=q=>document.querySelector(q);
const d=JSON.parse($('#snapshot').textContent), frames=d.frames, symbols=d.symbols;
const last=frames.length-1, times=frames.map(x=>x.utc.slice(11,19));
const gold='#ecc98b',rose='#e6848e',cream='#fff0d6',ash='#a398ab';
let fa=document.documentElement.lang==='fa', step=last, replica=0, timer, period=3;
let picked=symbols.slice(0,2);
const tr=(a,b)=>fa?b:a;
const name=s=>s.slice(0,-4);
const n=(x,k=2)=>x==null?'—':Number(x).toLocaleString('en-US',{maximumFractionDigits:k,minimumFractionDigits:k});
const sig=(x,k=2)=>`${x>0?'+':''}${n(x,k)}`;
const pct=x=>x==null?'—':sig(x)+'%';
const tone=x=>x<0?'down':'up';
const price=v=>n(v,v<.1?5:v<1?4:v<100?3:2);
const q=(sym,i=step)=>frames[i].quotes[symbols.indexOf(sym)];
const mid=([b,a])=>(b+a)/2;
const gap=x=>(x[1]-x[0])/mid(x)*10000;
const change=(v,u)=>100*(v/u-1);
const series=(s,fn=mid)=>frames.slice(0,step+1).map(f=>fn(f.quotes[symbols.indexOf(s)]));
const state=()=>frames[step].states[replica];
const scenario=()=>d.scenarios[replica];
const entries=()=>scenario().events.filter(e=>e.step<=step);
const heldValue=()=>Number(state().net_mark);
const progress=()=>frames.slice(0,step+1).map(f=>Number(f.states[replica].net_mark));
const sizeText=x=>x<.01?'‹0.01':n(x,x<10?2:0);
const button=(key,value,label,active=false)=>`<button data-${key}="${value}" aria-pressed="${active}" class="${active?'active':''}">${label}</button>`;
const line=(x,y,u,v,c,o=1,w=1)=>`<line x1="${x}" y1="${y}" x2="${u}" y2="${v}" stroke="${c}" opacity="${o}" stroke-width="${w}"/>`;
const svg=(body,w=160,h=50,attr='')=>`<svg viewBox="0 0 ${w} ${h}" ${attr} aria-hidden="true">${body}</svg>`;
const txt=(x,y,label,c=ash,k=11,anchor='middle')=>`<text x="${x}" y="${y}" text-anchor="${anchor}" fill="${c}" font-size="${k}">${label}</text>`;
const dot=(x,y,r,c)=>`<circle cx="${x}" cy="${y}" r="${r}" fill="${c}"/>`;
const linePath=(points,c,sw=1.5)=>`<polyline points="${points.join(' ')}" fill="none" stroke="${c}" stroke-width="${sw}" stroke-linejoin="round" stroke-linecap="round"/>`;
const between=(a,b,x,y)=>v=>a===b?(x+y)/2:x+(v-a)*(y-x)/(b-a);
const average=values=>values.reduce((a,b)=>a+b,0)/values.length;
const className=x=>({'volume_expansion':tr('Volume expansion','جهش حجم'),'relative_recovery':tr('Relative recovery','بازگشت نسبی'),'trend_pullback':tr('Trend pullback','اصلاح در روند')})[x];

function linePlot(a,c,w=150,h=50,area=false) {
  const x=between(0,a.length-1,2,w-3),y=between(Math.min(...a),Math.max(...a),h-4,4);
  const pts=a.map((v,i)=>[x(i),y(v)]);
  const fill=area?`<polygon points="2,${h} ${pts.join(' ')} ${w-3},${h}" fill="${c}" opacity=".085"/>`:'';
  return svg(fill+linePath(pts,c,w>=400?2.1:1.55)+dot(...pts.at(-1),w>=400?3:1.7,c),w,h,'preserveAspectRatio="none"');
}

function histogram(a,c) {
  const values=a.slice(-40), width=150/Math.max(14,values.length), m=Math.max(...values.map(Math.abs),1e-14);
  return svg(values.map((v,i)=>line(i*width+2,46,i*width+2,45-42*Math.abs(v)/m,v<0?rose:c,.4+.58*(i+1)/values.length,width*.62)).join(''));
}

function rankData() {
  return symbols.map(s=>{
    const v=q(s), p=mid(v), risk=gap(v);
    const move=step>=3?change(p,mid(q(s,step-3))):null;
    const minSide=Math.min(v[0]*v[2],v[1]*v[3]);
    const good=step>=3&&move>=.3-1e-9&&p>mid(q(s,step-1))&&risk<=20&&minSide>=50;
    return {s,p,move,risk,minSide,good,delta:change(p,mid(q(s,0)))};
  }).sort((a,b)=>b.move-a.move||a.s.localeCompare(b.s));
}

function tiles(s,rows) {
  const [b,a,bq,aq]=q(s),p=(b+a)/2, bid=b*bq, ask=a*aq, frac=bid/(bid+ask);
  const path=series(s), moves=path.slice(1).map((v,i)=>change(v,path[i]));
  const hist=series(s,gap), span=Math.max(...path)/Math.min(...path)-1;
  const z=rows.find(x=>x.s===s);
  const v=progress(),dd=100*(1-heldValue()/Math.max(...v,10));
  const depth=series(s,x=>Math.min(x[0]*x[2],x[1]*x[3]));
  const fill=(f,m=gold)=>svg(`<rect x="5" y="21" width="150" height="10" rx="3" fill="#593b40"/><rect x="5" y="21" width="${f*150}" height="10" rx="3" fill="${m}"/>`+line(80,16,80,36,cream,.8));
  const bullets=svg(rows.map((r,j)=>dot(17+18*j,24,5,r.good?gold:'#403e42')).join(''));
  const r=state().stopped;
  const checks=[
    [tr('Bid support','سهم خرید'),n(frac*100,1)+'%',fill(frac),tr('Share of displayed USDT value on the best bid versus the best ask.','سهم ارزش سفارش خرید اول از مجموع ارزش بهترین سفارش‌های دو سمت.')],
    [tr('Touch size','عمق دو سمت'),sizeText(z.minSide),histogram(depth,gold),tr('Smaller displayed side at the best quotes in USDT. The model requires 50 at entry.','ارزش سمت کوچک‌تر بهترین سفارش‌ها به تتر. حداقل ورود در مدل ۵۰ است.')],
    [tr('Momentum','شتاب قیمت'),pct(z.move),linePlot(path.slice(-20),z.move<0?rose:gold),tr('Three-step change of the bid and ask midpoint, entry threshold +0.30%.','تغییر میانگین بهترین قیمت‌های دو سمت در سه گام. آستانهٔ ورود مثبت ۰٫۳۰٪ است.')],
    [tr('Spread','اسپرد'),n(gap(q(s)),1)+' bp',linePlot(hist.slice(-25),cream),tr('Difference between top quotes divided by the midpoint. Entry ceiling 20 basis points.','اختلاف قیمت دو سمت نسبت به میانه، با سقف ورود ۲۰ واحد پایه.')],
    [tr('Price range','دامنه'),n(span*100)+'%',linePlot(path,gold,150,49,true),tr('Highest divided by lowest sampled midpoint minus one since the start.','بیشترین میانهٔ مشاهده‌شده از ابتدا تقسیم بر کمترین و منهای یک.')],
    [tr('1m moves','تغییر دقیقه‌ای'),moves.length?pct(moves.at(-1)):'—',histogram(moves,cream),tr('Height shows the absolute move between successive samples. Rose means a fall.','ارتفاع هر ستون اندازهٔ تغییر میان دو مشاهده است. رنگ سرخ یعنی افت.')],
    [tr('Qualifying','واجد شرط'),rows.filter(x=>x.good).length+' / '+rows.length,bullets,tr('Pairs passing the price, momentum, spread and depth checks now. A signal can be blocked by position or risk.','تعداد جفت‌های دارای شرایط قیمت، شتاب، اسپرد و عمق در این لحظه. موقعیت باز یا ریسک ممکن است ورود را مسدود کند.')],
    [tr('Ask size','ارزش فروش'),sizeText(ask),histogram(series(s,x=>x[1]*x[3]),rose),tr('Displayed quantity times ask, in USDT. This does not measure total volume.','مقدار عرضه در بهترین قیمت ضربدر آن قیمت به تتر. حجم کل معامله را نشان نمی‌دهد.')],
    [tr('Drawdown','افت از اوج'),r?tr('LOCKED','توقف'):n(dd)+'%',linePlot(v,dd>0?rose:gold,150,50,true),tr('Current net decline from the high. Entries lock at a loss of 3% of the starting balance or 8% from peak.','افت فعلی از اوج خالص. افت ۳٪ نسبت به آغاز یا ۸٪ از اوج ورودهای بعدی را می‌بندد.')]
  ];
  return checks;
}

function top(rows,checks) {
  const x=state(),gain=heldValue()-10;
  const logo=svg('<path d="M25 5h10l23 41-5 9H8l-5-9Zm0 0 23 41H26l-5-9h12L20 14M8 55l17-30m-2 21H13l7-12M35 5l-5 9" fill="none" stroke="#eaca8c" stroke-width="3.3" stroke-linejoin="round"/>',60,60,'class="brand-icon"');
  return `<header class="top">
    <div class="id">${logo}<div><h1><strong>Arz</strong><span>${tr('Trading Desk','میز معاملات')}</span></h1>
    <div class="meta"><b><span class="light"></span>${d.incomplete?tr('PARTIAL REPLAY','بازپخش ناقص'):tr('4H REPLAY','بازپخش چهار ساعته')}</b><i></i>BINANCE SPOT<i></i><span class="net">31 DEC 2026 · ${times[step]} UTC</span></div></div></div>
    <div class="tools">${button('action','source',tr('Evidence','شواهد'))}${d.grid?button('action','study',tr('Backtests','بک‌تست‌ها')):''}${button('action','lang',fa?'English':'فارسی')}</div>
    <div class="balance"><small>${tr('VIRTUAL NET P&L','سود و زیان مجازی')} · USDT</small>
    <div class="big ${tone(gain)}" dir="ltr">${sig(gain,4)}</div>
    <p>${tr('Net equity','ارزش خالص')} <b>${n(heldValue(),4)}</b> · <b>${x.closed}</b> ${tr('closed','بسته')}</p></div></header>
    <div class="row"><section class="panel check-panel"><div class="title"><h2>${tr('Market checks','پایش بازار')}</h2><small>${name(picked[0])}/USDT</small>
    <div class="group" aria-label="${tr('Costs','هزینه')}">${[0,1].map(i=>button('cost',i,(i+1)+'×',i===replica)).join('')}</div></div>
    <div class="matrix">${checks.map(([l,v,art],j)=>`<button class="tile" data-tile="${j}"><span class="tile-top">${l}<span>↗</span></span><span class="art">${art}</span>
    <strong dir="ltr" class="${j===8&&x.stopped||v.startsWith('-')?'down':'up'}">${v}</strong></button>`).join('')}</div></section>
    <div class="rightcol"><section class="panel rank"><div class="title"><h2>${tr('Token ranking','رتبه‌بندی ارزها')}</h2><small>${tr('3m momentum · 8 pairs','شتاب سه‌دقیقه‌ای · ۸ جفت')}</small></div>
    <table class="rtable"><thead><tr>${[tr('Pair','ارز'),'3m',tr('Session','از آغاز'),tr('Spread','اسپرد'),tr('Depth','عمق'),tr('Trend','روند')].map(t=>'<th>'+t+'</th>').join('')}</tr></thead>
    <tbody>${rows.map((r,i)=>`<tr data-sym="${r.s}" class="${r.s===picked[0]?'current':''}"><td><button><span class="idx">0${i+1}</span>${name(r.s)}</button></td>
     <td class="${tone(r.move)}"><bdi>${pct(r.move)}</bdi></td><td class="${tone(r.delta)}"><bdi>${pct(r.delta)}</bdi></td>
     <td><bdi>${n(r.risk,1)} bp</bdi></td><td>${sizeText(r.minSide)}</td><td><span class="spark">${linePlot(series(r.s).slice(-40),r.delta>=0?gold:rose,110,24)}</span></td></tr>`).join('')}</tbody></table>
    </section>${flow()}</div></div>`;
}

function flow(){
  const s=state(),act=s.pending?(s.held?tr('Sell','فروش'):tr('Buy','خرید'))+' '+name(s.pending):s.stopped?tr('Locked','توقف'):s.held?tr('Hold','نگهداری'):tr('Scan','بررسی');
  const heights=frames.slice(Math.max(0,step-89),step+1).map((f,i)=>{
    const j=i+Math.max(0,step-89);
    return j===0?0:average(f.quotes.map((p,k)=>change(mid(p),mid(frames[j-1].quotes[k]))));
  });
  const hi=Math.max(.01,...heights.map(Math.abs)),w=330/Math.max(30,heights.length);
  const wave=svg(line(0,20,332,20,ash,.36)+heights.map((v,i)=>line(i*w+1.5,20-Math.abs(v)*18/hi,i*w+1.5,20+Math.abs(v)*18/hi,v<0?rose:gold,.87,Math.max(1,w*.62))).join(''),334,40,'preserveAspectRatio="none"');
  return `<section class="panel flow"><div class="flow-left"><div><h3>${tr('Market pulse','ضربان بازار')}</h3><small>${tr('Mean 1m move','میانگین تغییر یک دقیقه')}</small></div>${wave}
    <div><small>${tr('Position','موقعیت')}</small><strong>${s.held?name(s.held):tr('Cash','نقد')}</strong></div></div><dl>
    ${[[tr('Observations','مشاهده'),step+1],[tr('Closed','بسته'),s.closed],[tr('Cash','وجه نقد'),n(s.cash,4)],[tr('Next step','گام بعد'),step===240?tr('End','پایان'):act]].map(([k,v])=>`<div><dt>${k}</dt><dd>${v}</dd></div>`).join('')}</dl></section>`;
}

function candles(s){
  const values=series(s), bars=[];
  for(let i=0;i<values.length;i+=period){
    const p=values.slice(i,i+period);
    bars.push([p[0],Math.max(...p),Math.min(...p),p.at(-1),i]);
  }
  const lo=Math.min(...values), hi=Math.max(...values);
  const y=between(lo,hi,181,31), width=520/Math.max(12,bars.length), x=i=>14+width*(i+.5);
  let body=Array.from({length:5},(_,i)=>{
    const v=lo+(hi-lo)*i/4;
    return line(10,y(v),538,y(v),'#8f8c90',.11)+txt(609,y(v)+4,price(v),ash,11,'end');
  }).join('');
  const curve=k=>bars.map((r,i)=>[x(i),y(average(bars.slice(Math.max(0,i-k+1),i+1).map(b=>b[3])))]);
  body+=linePath(curve(16),'#806675',1.25)+linePath(curve(6),'#b29869',1.35);
  for(const [i,[o,h,l,c,t]] of bars.entries()){
    const color=c>=o?cream:rose;
    const marks=entries().filter(e=>e.filled&&e.symbol===s&&e.step>=t&&e.step<t+period);
    const label=`${times[t]} UTC   O ${price(o)}   H ${price(h)}   L ${price(l)}   C ${price(c)}`;
    body+=`<g><title>${label}</title>${line(x(i),y(h),x(i),y(l),color,.9)}${line(x(i),y(o),x(i),y(c)+(c===o?1.4:0),color,.96,Math.max(1.6,width*.58))}
      <rect x="${x(i)-width/2}" y="0" width="${width}" height="195" fill="transparent"/></g>`;
    if(i%Math.max(1,Math.ceil(bars.length/5))===0)body+=txt(Math.max(25,x(i)),210,times[t].slice(0,5),ash,11);
    for(const e of marks){
      const buy=e.side==='buy',cy=buy?y(l)+14:y(h)-14,c=buy?gold:rose;
      body+=dot(x(i),cy,8,c)+txt(x(i),cy+3.3,buy?'B':'S','#201922',10);
    }
  }
  const final=values.at(-1),cy=y(final),tone=final>=values[0]?gold:rose;
  body+=line(8,cy,540,cy,tone,.27)+`<rect x="540" y="${cy-10}" width="73" height="20" rx="4" fill="${tone}"/>`+txt(576,cy+4,price(final),'#21191a',12);
  return svg(body,620,224,'class="midplot"');
}

function chart(s,i){
  const quotes=q(s),v=mid(quotes),r=change(v,mid(q(s,0)));
  return `<section class="panel candles"><div class="pricehead"><div class="symbol"><span class="token">${s[0]}</span>
    <select data-pair="${i}" aria-label="${tr('Chart','نمودار')} ${i+1}">${symbols.map(k=>`<option value="${k}" ${k===s?'selected':''}>${name(k)}/USDT</option>`).join('')}</select>
    <span class="price">${price(v)}</span><span class="percent ${tone(r)}">${pct(r)}</span></div>
    <div class="chart-options"><div class="group">${[3,5,15].map(k=>button('period',k,k+'m',period===k)).join('')}</div></div></div>
    <div class="legend"><span>${tr('Sampled midpoints','میانهٔ نمونه‌های قیمت')}</span><bdi>MA 6</bdi><bdi>MA 16</bdi><bdi>${times[step]} UTC</bdi></div>
    <div class="graph" dir="ltr">${candles(s)}</div>
    <div class="chartfoot"><bdi>Bid ${price(quotes[0])}</bdi><bdi>Ask ${price(quotes[1])}</bdi>
    <span class="end">${tr('B buy · S sell','B خرید · S فروش')}</span></div></section>`;
}

function ledger(){
  const events=entries(), net=scenario().pnl;
  let closed=0,fees=0;
  const rows=events.map(e=>{
    const buy=e.side==='buy';
    const result=e.filled&&!buy?Number(net[closed++]):null;
    if(e.filled)fees+=Number(e.fee_if_filled);
    return `<tr data-step="${e.step}"><td><button>${times[e.step]}</button></td><td>${name(e.symbol)}</td>
    <td>${buy?tr('Buy','خرید'):tr('Sell','فروش')}</td><td>${e.filled?n(e.units,4):'—'}</td>
    <td class="${!e.filled?'down':result==null?'':tone(result)}"><bdi>${!e.filled?tr('Blocked','رد شد'):result==null?'—':sig(result,4)}</bdi></td></tr>`;
  });
  const wins=net.slice(0,closed).filter(x=>Number(x)>0).length;
  const losses=net.slice(0,closed).filter(x=>Number(x)<0).length;
  return `<section class="panel trades"><div class="title"><h2>${tr('Trade log','دفتر معاملات')}</h2><small>${tr('Simulated','شبیه‌سازی')} · ${closed} ${tr('closed','بسته')}</small></div>
    <div class="ledger-wrap"><table class="trade-table"><thead><tr>${['UTC',tr('Pair','ارز'),tr('Side','سمت'),tr('Size','مقدار'),tr('Net','خالص')].map(t=>'<th>'+t+'</th>').join('')}</tr></thead>
    <tbody>${rows.reverse().join('')}</tbody></table>${rows.length?'':`<p class="empty">${tr('No orders at this step.','تا اینجا سفارشی ثبت نشده است.')}</p>`}</div>
    <div class="logfooter"><span>${tr('Model fees','کارمزد مدل')} <bdi>${n(fees,5)} USDT</bdi></span><button data-action="csv">${tr('Export log','دریافت دفتر')} ↓ CSV</button></div></section>
    <section class="panel account"><div class="title"><h2>${tr('Account equity','ارزش کل حساب')}</h2><small>${tr('Net mark','ارزش‌گذاری خالص')} · USDT</small></div>
    <div class="acctval"><strong dir="ltr" class="${tone(heldValue()-10)}">${n(heldValue(),4)}</strong><span class="sub">${tr('Start','آغاز')} 10.0000</span></div>
    <div class="graph" dir="ltr">${linePlot(progress(),heldValue()<10?rose:gold,550,80,true)}</div>
    <div class="stat">${[[tr('Wins','برد'),wins,'up'],[tr('Losses','باخت'),losses,'down'],[tr('Win rate','نرخ برد'),closed?n(100*wins/closed,1)+'%':'—',''],[tr('Return','بازده'),pct(change(heldValue(),10)),tone(heldValue()-10)]].map(([l,v,c])=>`<div><p>${l}</p><b class="${c}">${v}</b></div>`).join('')}</div></section>`;
}

let cards;
const app=$('#app'),modal=$('#detail');
function render(){
  document.documentElement.lang=fa?'fa':'en';
  const ranking=rankData();
  cards=tiles(picked[0],ranking);
  if(!$('#display'))app.innerHTML=`<div id="display"></div><div class="player"></div><footer class="foot"></footer>`;
  $('#display').innerHTML=top(ranking,cards)+`<div class="row">${picked.map(chart).join('')}</div><div class="row">${ledger()}</div>`;
  if(!$('#scrub'))$('.player').innerHTML=`<button data-action="play"></button><label for="scrub"></label><span>${times[0]}</span><input id="scrub" type="range" min="0" max="${last}" value="${step}"><span>${times[last]}</span><button data-action="end"></button>`;
  $('#scrub').value=step;
  $('.player label').textContent=tr('Replay','بازپخش')+' · '+step+'/'+last;
  $('[data-action="play"]').textContent=timer?tr('Ⅱ Pause','Ⅱ مکث'):tr('▶ Play','▶ پخش');
  $('[data-action="end"]').textContent=tr('Latest','آخرین');
  $('.foot').innerHTML=`<strong>NO-GO · 0 USDT</strong><span>${tr('Live trading disabled · No real funds · Assumed costs','معاملهٔ واقعی غیرفعال · بدون پول واقعی · هزینه‌ها فرضی')}</span>
    <button data-action="source">${d.incomplete?tr('Partial record · no final result','ثبت ناقص · بدون نتیجهٔ نهایی'):tr('Verified receipt chain','زنجیرهٔ رسیدها بررسی شد')} ↗</button>`;
}
function modalOpen(title,body){
  modal.innerHTML=`<div class="title"><h2>${title}</h2><button class="pill" data-action="close">${tr('Close','بستن')} ×</button></div>${body}`;
  if(!modal.open)modal.showModal();
}
function source(){
  const bound=d.incomplete?tr('Only the observed prefix is shown. No terminal balance or four-hour claim.','فقط بخش ثبت‌شده نمایش داده می‌شود. ماندهٔ نهایی چهار ساعت هنوز مشخص نیست.'):
    tr('Full grid. Even costless, all-in rotation with perfect foresight at the recorded midpoints is bounded by ','روی این شبکهٔ کامل، حتی با اطلاع از آینده، جابه‌جایی کل موجودی در قیمت میانه و هزینهٔ صفر، سقف محاسبه‌شده برابر است با ')+n(d.grid_only_clairvoyant_upper,4)+' USDT.';
  modalOpen(tr('Session evidence','شواهد جلسه'),`<code>${d.id}</code>
   <p>${tr('Binance Spot · public best quotes sampled about once per minute. Charts group observed midpoints. No exchange candles or real fills.','اسپات بایننس · نمونه‌های عمومی بهترین قیمت‌ها تقریباً هر دقیقه. نمودارها از گروه‌بندی میانهٔ قیمت‌های مشاهده‌شده ساخته شده‌اند و کندل رسمی صرافی یا اجرای واقعی نیستند.')}</p>
   <p>${tr('10 virtual USDT. One position, up to 90% of cash. Next quote after each signal. Buy at ask, sell at bid. Add 10 bp quote fee and 5 bp slippage per side. 2× doubles these assumptions. Actual settlement unknown.','۱۰ تتر مجازی، یک موقعیت و حداکثر ۹۰٪ وجه نقد. اجرا در مشاهدهٔ بعد از سیگنال، خرید در قیمت فروشنده و فروش در قیمت خریدار. هر سمت ۱۰ واحد پایه کارمزد و ۵ واحد لغزش دارد. حالت ۲× هر دو را دوبرابر می‌کند. تسویهٔ واقعی نامعلوم است.')}</p>
   <p>${bound}</p><p>${tr('First and last receipts in UTC','زمان اولین و آخرین دریافت به وقت UTC')}</p>
   <code>${frames[0].utc}<br>${frames.at(-1).utc}</code>
   <p>${d.incomplete?tr('Last decision digest','هش آخرین تصمیم'):tr('Completion digest','هش رسید پایان')}</p>
   <code>${d.prefix_head||d.completion_sha256}</code>`);
}
function study(path='holdout'){
  const group=d.history[path],g=d.grid[replica];
  modalOpen(tr('Historical checks','آزمون‌های تاریخی'),`<div class="group">${[0,1].map(i=>button('review',i,(i+1)+'×',i===replica)).join('')}</div>
    <p>${tr('10 USDT · Jul–Dec 2023 · four different pairs · four-hour challenges. No continuous return was available.','۱۰ تتر · ژوئیه تا دسامبر ۲۰۲۳ · چهار جفت متفاوت · آزمون‌های چهارساعته. بازده پیوسته در دسترس نبود.')}</p>
    <div class="evidence-grid">${[[tr('Complete','کامل'),g.available],[tr('Flat','بدون موقعیت'),g.flat_ends],[tr('Above cash','بهتر از نقد'),g.wins],[tr('Median','میانه'),n(g.median,4)],[tr('Best','بهترین'),n(g.best,4)]].map(([l,x])=>`<div>${l}<strong>${x}</strong></div>`).join('')}</div>
    <p>${tr('Frictionless hindsight upper on complete grids','سقف فرضی با اطلاع از آینده و هزینهٔ صفر در شبکه‌های کامل')} <bdi>${n(d.upper.max_upper,4)} USDT · ${n(d.upper.available,0)}</bdi></p>
    <div class="group">${['holdout','continuous'].map(p=>button('range',p,p==='holdout'?tr('488d holdout','آزمون ۴۸۸ روزه'):tr('1004d continuous','۱۰۰۴ روز پیوسته'),p===path)).join('')}</div>
    <p>${tr('100 USDT · separate hourly study. All three rules rejected.','۱۰۰ تتر · مطالعهٔ جداگانهٔ ساعتی. هر سه قاعده رد شدند.')}</p>
    ${Object.entries(group).map(([m,cases])=>{
     const x=cases[replica];
     return `<div class="reviewline"><b>${className(m)}</b><span>${linePlot([100,...x.daily_equity],x.end>=100?gold:rose,210,44)}</span>
       <bdi class="${tone(x.end-100)}">${n(x.end,3)}</bdi></div>
       <div class="reviewsub"><bdi>PF ${n(x.profit_factor)} · DD ${n(x.drawdown*100)}% · ${x.closed}</bdi> ${tr('closed','بسته')}</div>`;
    }).join('')}`);
  modal.dataset.interval=path;
}
function tradeInfo(e){
  const buy=e.side==='buy',v=q(e.symbol);
  const fields=[
    [tr('Decision','تصمیم'),times[e.step-1]+' UTC'],
    [tr('Next sample','نمونهٔ بعدی'),times[e.step]+' UTC'],
    [buy?'Ask':'Bid',n(v[buy?1:0],8)],
    [tr('Displayed units','مقدار قابل مشاهده'),n(v[buy?3:2],5)],
    [tr('Model quantity','مقدار مدل'),e.filled?n(e.units,5):'—'],
    [tr('Model price','قیمت مدل'),e.filled?n(e.gross/e.units,8):'—'],
    [tr('Quote fee','کارمزد مظنه'),e.filled?n(e.fee_if_filled,8):'—'],
    [tr('Cash after','موجودی نقد پس از تصمیم'),n(state().cash,6)+' USDT']
  ];
  modalOpen(name(e.symbol)+'/USDT · '+(buy?tr('Buy','خرید'):tr('Sell','فروش')),
    '<p>'+(e.filled?tr('Simulated fill','اجرای شبیه‌سازی‌شده'):tr('Blocked by the execution checks','رد شده در کنترل‌های اجرا'))+'</p>'+
    '<dl>'+fields.map(([l,v])=>`<div class="title"><dt>${l}</dt><dd><bdi>${v}</bdi></dd></div>`).join('')+'</dl>');
}
function download(){
  let i=0;
  const rows=entries().map(e=>[frames[e.step].utc,replica+1,e.symbol,e.side,e.filled,
    e.filled?e.units:'',e.filled?e.gross:'',e.filled?e.fee_if_filled:'',
    e.filled&&e.side==='sell'?scenario().pnl[i++]:'',frames[e.step].states[replica].net_mark]);
  const headings='utc,cost_multiple,symbol,simulated_side,filled,quantity,gross_usdt,fee_usdt,closed_pnl_usdt,net_mark_usdt';
  const blob=new Blob([[headings,...rows.map(row=>row.join(','))].join('\r\n')],{type:'text/csv'});
  const a=document.createElement('a');
  a.href=URL.createObjectURL(blob);
  a.download=`Arz-virtual-${replica+1}x-${step}.csv`;
  a.click();setTimeout(()=>URL.revokeObjectURL(a.href),1000);
}
function stop(){clearInterval(timer);timer=null}
function choose(s,i=0){
  if(picked[1-i]===s)picked.reverse();
  else picked[i]=s;
}
document.addEventListener('input',e=>{
  if(e.target.id==='scrub'){stop();step=Number(e.target.value);render()}
});
document.addEventListener('change',e=>{
  if(e.target.hasAttribute('data-pair')){stop();choose(e.target.value,Number(e.target.dataset.pair));render()}
});
document.addEventListener('click',ev=>{
  const el=ev.target.closest('button,tr[data-step],tr[data-sym]');
  if(!el)return;
  const k=el.closest('tr')?.dataset||el.dataset,a=k.action;
  if(a==='play'){
    if(timer)stop();
    else{
      if(step===last)step=0;
      timer=setInterval(()=>{if(step<last)step++;if(step===last)stop();render()},155);
    }
    render();return;
  }
  stop();
  if(a==='end')step=last;
  if(a==='lang')fa=!fa;
  if(k.cost!=null)replica=Number(k.cost);
  if(k.period)period=Number(k.period);
  if(k.sym)choose(k.sym);
  if(k.step!=null){
    step=Number(k.step);
    const e=entries().at(-1);
    choose(e.symbol);
    tradeInfo(e);
  }
  if(k.tile!=null){
    const [label,value,art,desc]=cards[k.tile];
    modalOpen(label,`<div class="inspect">${art}</div><bdi>${value}</bdi><p>${desc}</p>`);
  }
  if(a==='close')modal.close();
  if(a==='source')source();
  if(a==='csv')download();
  if(a==='study')study();
  if(k.range)study(k.range);
  if(k.review!=null){replica=Number(k.review);study(modal.dataset.interval)}
  render();
});
render();
})();
