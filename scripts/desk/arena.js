'use strict';
const $ = id => document.getElementById(id);
const data = JSON.parse($('data').textContent);
let fa = document.documentElement.lang === 'fa';
let network = false, horizon = 'four', cost = 0, index = 0, eventId = -1;
const t = (en, persian) => fa ? persian : en;
const direction = () => fa ? 'rtl' : 'ltr';
const group = () => data.cases[cost][horizon];
const rows = () => group().windows;
const number = (x, k = 4) => Number(x).toFixed(k);
const signed = (x, k = 4) => (x > 0 ? '+' : '') + number(x, k);
const tone = v => v > 0 ? 'pos' : v < 0 ? 'neg' : 'zero';
const stamp = (row, minute = 0) => new Date(Date.parse(row.start) + minute * 60000)
  .toISOString().slice(0, 16).replace('T', ' ');
const color = {pos:'#15bb98', neg:'#f16c81', zero:'#6e9cd8', missing:'#adbec5'};
const kind = row => row.missing ? 'missing' : tone(row.end - 10);
const logo = '<path d="M12 45 28 13Q31 7 34 13L52 48H32L27 39H38L31 25 20 48H10Z" fill="currentColor"/>';
const glyph = {
  ring:'<ellipse cx="12" cy="12" rx="10" ry="6"/><circle cx="12" cy="12" r="3"/>',
  net:'<path d="m6 6 12 5-9 7z"/><circle cx="5" cy="5" r="3"/><circle cx="19" cy="11" r="3"/><circle cx="9" cy="19" r="3"/>',
  info:'<circle cx="12" cy="12" r="9"/><path d="M12 11v6m0-11v2"/>'
};
const icon = name => `<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="1.8" aria-hidden="true">${glyph[name]}</svg>`;
const btn = (id, label, active) => `<button id="${id}" ${active == null ? '' : `aria-pressed="${active}"`}>${label}</button>`;
const key = (k, title, count) => `<span class="key"><i style="background:${color[k]}"></i>${title} <bdi>${count}</bdi></span>`;
const info = (label, value) => `<div><small>${label}</small><bdi>${value}</bdi></div>`;
function nearMedian() {
  const dist = r => r.missing ? Infinity : Math.abs(r.end - group().median);
  return rows().reduce((best, r, i) => dist(r) < dist(rows()[best]) ? i : best, 0);
}
function toolbar() {
  $('bar').innerHTML = `<div class="brand">
    <svg viewBox="0 0 62 62" aria-hidden="true" style="color:#95ffe3"><rect width="62" height="62" rx="17" fill="#0c3033"/>${logo}</svg>
    <div><h1>Arz <strong>Arena</strong></h1><small>SPOT / BINANCE</small></div></div>
    <div id="views" class="group">
      ${btn('arena',icon('ring')+t('Window arena','میدان بازه‌ها'),!network)}
      ${btn('network',icon('net')+t('Trade network','شبکهٔ معاملات'),network)}</div>
    <div class="flex">${btn('method',icon('info')+t('Evidence','شواهد'))}${btn('lang',fa?'EN':'فارسی')}</div>`;
  $('tools').innerHTML = `<div class="flex"><span class="label">${t('Horizon','مدت')}</span>
     <div class="group">${btn('four','4h',horizon==='four')}${btn('day','24h',horizon==='day')}</div></div>
    <div class="flex"><span class="label">${t('Model costs','هزینهٔ فرضی')}</span>
    <div class="group">${btn('base','1×',cost===0)}${btn('stress','2×',cost===1)}</div></div>
    <div class="flex right"><span class="micro">SEP – NOV 2026 · UTC</span>
    <span class="tag">${t('Offline replay','بازپخش آفلاین')}</span></div>`;
}
function stageHeading(title, caption, value, unit) {
  $('heading').innerHTML = `<div class="line"><div><h2>${title}</h2><p class="sub">${caption}</p></div>
    <div class="head-num"><bdi class="num">${value}</bdi><br><small>${unit}</small></div></div>`;
}
function arena() {
  const g = group(), total = rows().length;
  stageHeading(t('Outcomes from 10 USDT','نتیجهٔ شروع با ۱۰ تتر'),
    t('Each seat is one trial. Select a seat to inspect it.','هر جایگاه یک آزمایش است. برای جزئیات آن را انتخاب کنید.'),
    `${g.wins} / ${g.flat}`,t('Profitable / complete','سودده از کل بازه‌های کامل'));
  $('legend').innerHTML = key('pos',t('Profit','سود'),g.wins)+key('neg',t('Loss','زیان'),g.losses)
    +key('zero',t('Flat','برابر'),g.ties)+key('missing',t('Unavailable','ناقص'),total-g.flat);
  const rings = horizon === 'four' ? [42,49,56,63,70,79,88,98] : [21,30,39];
  const x0=420, y0=226;
  const ellipse = (r, y, fill, stroke, width = 1) =>
    `<ellipse cx="${x0}" cy="${y}" rx="${r}" ry="${r*.522}" fill="${fill}" stroke="${stroke}" stroke-width="${width}"/>`;
  let base = `<defs>
    <linearGradient id="rim"><stop stop-color="#26494e"/><stop offset=".16" stop-color="#6a9694"/><stop offset=".4" stop-color="#154444"/><stop offset=".75" stop-color="#86b5ae"/><stop offset="1" stop-color="#27464c"/></linearGradient>
    <radialGradient id="plate"><stop stop-color="#d1fff2"/><stop offset=".53" stop-color="#dff4f1"/><stop offset="1" stop-color="#f5fafb"/></radialGradient>
    <radialGradient id="core" cx=".3" cy=".12" r=".98"><stop stop-color="#427b76"/><stop offset=".68" stop-color="#153337"/><stop offset="1" stop-color="#061e22"/></radialGradient>
    <filter id="shadow" x="-30%" y="-60%" width="160%" height="240%"><feGaussianBlur stdDeviation="10"/></filter>
    </defs><g filter="url(#shadow)" opacity=".25">${ellipse(367,252,'#163238','none')}</g>
    ${ellipse(381,243,'url(#rim)','#2d5350',2)}${ellipse(381,237,'url(#rim)','#66e4c4',3)}
    ${ellipse(382,y0,'url(#plate)','#194342',3)}${ellipse(375,y0,'none','#99dad0',3)}`;
  let seats = '', pointer = '', count = 0;
  for (const [ring, size] of rings.entries()) {
    const radius = 130 + (ring * 225 / (rings.length-1));
    base += ellipse(radius,y0,'none','#b2d3d1',1);
    for (let j=0;j<size;j++) {
      const i=count++, row=rows()[i], k=kind(row);
      const angle=j*2*Math.PI/size-Math.PI/2+ring*.19;
      const x=x0+radius*Math.cos(angle), y=y0+radius*.522*Math.sin(angle);
      const scale=(horizon==='four'?.95:1.47)*(1+.12*Math.sin(angle));
      const dark={pos:'#0d705c',neg:'#a13551',zero:'#385f99',missing:'#839da4'}[k];
      seats+=`<g transform="translate(${x},${y}) scale(${scale})" data-node="${i}">
        <ellipse cy="3" rx="8.8" ry="5" fill="#0c292a" opacity=".12"/>
        <rect x="-7.3" y="-6" width="14.6" height="11.5" rx="4" fill="${dark}"/>
        <rect x="-7.3" y="-8" width="14.6" height="10.2" rx="4" fill="${color[k]}" stroke="#fff" stroke-width=".9"/>
        <path d="M-4 -5h8" stroke="#fff" stroke-width="1.6" opacity=".7"/></g>`;
      if (i===index) pointer=`<g transform="translate(${x},${y-3})" pointer-events="none">
        <circle r="14" stroke="#102b31" fill="none" stroke-width="3"/><circle r="11" stroke="white" fill="none" stroke-width="2"/>
        <circle r="19" class="beacon" stroke="#102b31" fill="none" stroke-width="1.6"/></g>`;
    }
  }
  const center=`${ellipse(110,231,'#8dcac0','#98d4c6')}${ellipse(105,224,'#34ad97','#eafffa',3)}
    ${ellipse(98,219,'url(#core)','#061d24',2)}
    <g transform="translate(398,170) scale(.7)" style="color:#97ffe0">${logo}</g>
    <text text-anchor="middle" x="420" y="234" fill="white" font-size="28" font-weight="700">${total}</text>
    <text text-anchor="middle" x="420" y="251" fill="#91e7d4" font-size="11" letter-spacing="2">WINDOWS</text>`;
  return base+seats+center+pointer;
}

function graph() {
  // Each edge joins a simulated close to its pair. Distance carries no price information.
  const clusters = {DOGE:[], ADA:[], BNB:[], XLM:[]};
  rows().forEach((row,i) => (row.events||[]).forEach((e,j) => {
    if(e[6]!==null) clusters[e[1]].push([i,j,e]);
  }));
  const g=group();
  stageHeading(t('Closed trades by pair','معاملات بسته به تفکیک ارز'),
    t('Select a point to locate its sale in the ledger.','هر نقطه یک معاملهٔ بسته است. با انتخاب آن، فروش را در دفتر ببینید.'),
    g.closed,t('Simulated closes','معاملهٔ بستهٔ مجازی'));
  const centers=[[216,226,181],[615,130,105],[535,350,92],[730,334,75]];
  let lines='',nodes='',labels='',highlight='',wins=0,losses=0;
  for(const [k,[sym,items]] of Object.entries(clusters).entries()) {
    const [cx,cy,radius]=centers[k];
    const hue=['#64c8fc','#a496ff','#efbc68','#74dec9'][k];
    lines+=`<circle cx="${cx}" cy="${cy}" r="${radius}" fill="${hue}" opacity=".034"/>
      <circle cx="${cx}" cy="${cy}" r="${radius+9}" fill="none" stroke="${hue}" opacity=".28" stroke-dasharray="2 7"/>`;
    items.forEach(([i,j,e],n) => {
      const a=2.39996*n+k;
      const r=Math.sqrt(37**2+(radius**2-37**2)*(n+1)/items.length);
      const x=cx+r*Math.cos(a), y=cy+r*Math.sin(a);
      const selected = i===index && (eventId===-1 || eventId===j);
      const gain=Number(e[6]);
      wins+=Number(gain>0); losses+=Number(gain<0);
      const c=gain>0?'#54e4be':gain<0?'#ff8fa3':'#8bb1e1';
      lines+=`<path d="M${cx} ${cy} Q${cx+(x-cx)*.4+12} ${cy+(y-cy)*.6} ${x} ${y}" fill="none" stroke="${selected?'#fff':hue}" stroke-width="${selected?2:1}" opacity="${selected?.9:.25}"/>`;
      nodes+=`<g data-node="${i}" data-event="${j}"><circle cx="${x}" cy="${y}" r="6.8" fill="${c}" opacity=".13"/>
        <circle cx="${x}" cy="${y}" r="${Math.min(5,2.9+Math.abs(gain)*15)}" fill="${c}"/></g>`;
      if(selected)highlight+=`<circle cx="${x}" cy="${y}" r="8" fill="none" stroke="#fff" stroke-width="2" pointer-events="none"/>`;
    });
    labels+=`<g transform="translate(${cx},${cy})" text-anchor="middle">
      <circle r="33" fill="#142639" stroke="${hue}" stroke-width="2"/>
      <text y="-2" fill="white" font-size="15" font-weight="700">${sym}</text>
      <text y="17" fill="${hue}" font-size="16" font-weight="600">${items.length}</text></g>`;
  }
  $('legend').innerHTML=key('pos',t('Wins','برد'),wins)+key('neg',t('Losses','باخت'),losses)
    +key('zero',t('Flat','برابر'),g.closed-wins-losses)+`<small>${t('Simulated trades only','فقط معاملات شبیه‌سازی‌شده')}</small>`;
  return lines+nodes+labels+highlight;
}
function drawField() {
  const body=network?graph():arena();
  $('field').innerHTML=`<svg viewBox="0 0 840 465" role="img" aria-label="${$('heading').innerText.replaceAll('\n',' ')}">${body}</svg><output id="tip" hidden></output>`;
}
function curve(row) {
  const points = [[0,10],...row.events.filter(e=>e[6]!=null).map(e=>[e[0],Number(e[7])])];
  const values=points.map(p=>p[1]);
  const lo=Math.min(...values)-.008, hi=Math.max(...values)+.008;
  const y=v=>95-(v-lo)/(hi-lo)*87;
  const x=m=>8+310*m/(horizon==='four'?240:1440);
  const stroke='var(--'+(row.end<10?'red':'mint')+')';
  const path=`M8 ${y(10)}`+points.slice(1).map(([m,v])=>`H${x(m)}V${y(v)}`).join('')+`H318`;
  return `<div id="curve"><div class="line"><small>${t('Balance after each close','مانده پس از هر فروش')}</small><small>USDT</small></div>
    <svg viewBox="0 0 326 120" role="img" aria-label="${t('Closed balance','ماندهٔ پس از فروش')}">
    <defs><linearGradient id="fade" x1="0" x2="0" y1="0" y2="1"><stop stop-color="${stroke}" stop-opacity=".2"/><stop offset="1" stop-color="${stroke}" stop-opacity="0"/></linearGradient></defs>
    <path d="M8 ${y(10)}H318" stroke="var(--muted)" stroke-dasharray="3 4" opacity=".6"/>
    <path d="${path}V99H8Z" fill="url(#fade)"/><path d="${path}" stroke="${stroke}" stroke-width="2" stroke-linejoin="round" fill="none"/>
    ${points.map(([m,v])=>`<circle cx="${x(m)}" cy="${y(v)}" r="3.3" fill="${stroke}" stroke="var(--card)"><title>${stamp(row,m)} UTC · ${number(v,6)}</title></circle>`).join('')}
    <g fill="var(--muted)" font-family="Segoe UI,Arial" font-size="11.5">
    <text x="8" y="115">${stamp(row).slice(5)}</text><text x="318" y="115" text-anchor="end">${stamp(row,horizon==='four'?240:1440).slice(5)}</text>
    <text x="163" y="115" text-anchor="middle">UTC</text></g></svg></div>`;
}
function inspector() {
  const row=rows()[index], alt=data.cases[1-cost][horizon].windows[index];
  const select=`<div class="line"><h2>${t('Window','بازه')} <bdi>#${index+1}</bdi></h2>
    <select id="window" aria-label="${t('Start in UTC','شروع به وقت UTC')}">${rows().map((r,i)=>
      `<option value="${i}" ${i===index?'selected':''}>${stamp(r)} UTC</option>`).join('')}</select></div>`;
  const controls=`<div class="controls">
    ${btn('median',t('Near median','نزدیک میانه'))}${btn('best',t('Best','بهترین'))}${btn('worst',t('Worst','بدترین'))}${btn('gap',t('First gap','اولین شکاف'))}</div>`;
  if(row.missing) {
    $('detail').innerHTML=select+`<div class="amount missing">${t('Unavailable','نامعلوم')}</div>
      <p>${t('At least one minute had no trades in the archive for','در آرشیو، دست‌کم یک دقیقه بدون معامله برای این ارزها ثبت شده است')}</p>
      <bdi class="num">${row.missing.join(' · ')}</bdi>
      <p class="sub">${t('This window has no result. It is excluded from win, loss and flat counts.','این بازه نتیجه ندارد و در شمارش سود، زیان یا بازده صفر وارد نمی‌شود.')}</p>`+controls;
    return;
  }
  const delta=row.end-10, wins=row.events.filter(e=>Number(e[6])>0).length;
  const event=row.events[eventId];
  $('detail').innerHTML = select+`<div><small>${t('Virtual closing balance','ماندهٔ مجازی پایان بازه')} · USDT</small>
    <div class="hero"><bdi class="amount" id="balance">${number(row.end,6)}</bdi>
      <bdi class="delta ${tone(delta)}">${signed(delta*10,2)}%</bdi></div></div>
    ${curve(row)}
    <div class="stats">${info(t('Net P&L','سود و زیان خالص'),signed(delta,5))}
      ${info(t('Max drawdown','بیشترین افت'),number(row.dd*100,2)+'%')}
      ${info(t('Wins / closes','برد از کل بسته‌ها'),wins+' / '+row.closed)}
      ${info(t('Fees paid in model','کارمزد فرضی'),number(row.fees,5))}
      ${info(t('Same window','همین بازه با هزینهٔ')+' <bdi>'+(2-cost)+'×</bdi>',number(alt.end,6))}
      <div><small>${t('Risk lock','توقف ریسک')}</small><strong class="${row.lock?'neg':''}">${row.lock?t('Triggered','فعال شد'):t('Clear','فعال نشد')}</strong></div></div>
    <div id="selection">${event?`<div class="line"><bdi>${stamp(row,event[0])} UTC</bdi><bdi>${event[1]}/USDT</bdi></div>
      <div class="line">${event[3]===null?t('Rejected','رد شد'):event[6]===null?t('Buy','خرید'):t('Sale · net','فروش · خالص')}
      <bdi>${event[6]!==null?signed(+event[6],6)+' USDT':event[3]??'—'}</bdi></div>`:
      t('Select a time in the ledger to inspect an attempt.','برای بررسی هر سفارش، زمان آن را در دفتر انتخاب کنید.')}</div>`+controls;
}

function timeline() {
  const g=group(), steps=rows().length, dx=1100/steps;
  const bars=rows().map((r,i)=>{
    const h=r.missing?10:Math.max(2,Math.min(41,Math.abs(r.end-10)*100));
    const y=r.missing?14:r.end>10?19-h:19;
    return `<rect x="${i*dx}" y="${y}" width="${dx*.84}" height="${h}" fill="${color[kind(r)]}"/>`;
  }).join('');
  $('history').innerHTML=`<div class="line"><div class="flex"><h2>${t('All windows in time order','بازه‌ها به ترتیب زمان')}</h2>${btn('play',t('▶ Replay','▶ بازپخش'))}</div>
    <div class="flex">${[[t('Worst','کمینه'),g.worst],[t('Median','میانه'),g.median],[t('Best','بیشینه'),g.best]]
      .map(([label,v])=>`<small>${label} <bdi>${number(v,4)}</bdi></small>`).join('')}</div></div>
    <svg id="strip" viewBox="0 0 1100 64" preserveAspectRatio="none" aria-hidden="true">
    <path d="M0 19H1100" stroke="var(--line)"/>${bars}
    <path d="M${(index+.5)*dx} 0v64" stroke="var(--ink)" stroke-width="2.4"/></svg>
    <input id="range" type="range" min="0" max="${steps-1}" value="${index}" aria-label="${t('Select trial','انتخاب آزمایش')}">
    <div class="months"><span>01 SEP</span><span>01 OCT</span><span>01 NOV</span><span>30 NOV</span></div>`;
}
function ledger() {
  const row=rows()[index], events=row.events||[];
  const head=['UTC',t('Pair','جفت'),t('Side','سمت'),t('Status','وضعیت'),t('Units','تعداد'),t('Gross','ناخالص'),t('Fee','کارمزد'),t('Net on sale','خالص فروش'),t('Cash after','نقد پس از اجرا')];
  $('ledger').innerHTML=`<div class="line"><h2>${t('Simulated order log','دفتر سفارش‌های مجازی')} <bdi>#${index+1}</bdi></h2>
    <small>${row.missing?t('Unavailable','نامعلوم'):`${events.length} ${t('attempts','تلاش')} · ${events.filter(e=>e[3]===null).length} ${t('rejected','ردشده')} · USDT`}</small></div>`+
    (events.length?`<div class="tablebox"><table><thead><tr>${head.map(h=>`<th>${h}</th>`).join('')}</tr></thead>
    <tbody>${events.map(([m,s,side,qty,gross,fee,pnl,cash],j)=>`<tr class="${j===eventId?'picked':''}">
      <td><button data-order="${j}">${stamp(row,m).slice(5)}</button></td>
      <td><bdi>${s}/USDT</bdi></td><td>${side==='buy'?t('Buy','خرید'):t('Sell','فروش')}</td>
      <td>${qty===null?t('Rejected','رد شد'):t('Filled','اجرا شد')}</td>
      <td><bdi>${qty===null?'—':+qty}</bdi></td><td><bdi>${gross===null?'—':number(gross,6)}</bdi></td>
      <td><bdi>${fee===null?'—':number(fee,8)}</bdi></td>
      <td class="${pnl===null?'':tone(+pnl)}"><bdi>${pnl===null?'—':signed(+pnl,6)}</bdi></td>
      <td><bdi>${number(cash,6)}</bdi></td></tr>`).join('')}</tbody></table></div>`:
      `<p class="sub">${row.missing?t('No result for this window.','برای این بازه نتیجه‌ای وجود ندارد.'):t('No orders in this window.','در این بازه سفارشی ثبت نشد.')}</p>`);
  const selected=$('ledger').querySelector('.picked');
  if(selected) {
    const box=selected.closest('.tablebox');
    box.scrollTop=selected.getBoundingClientRect().top-box.getBoundingClientRect().top-48;
  }
}
function shortTrade() {
  if(!data.bounds)return;
  const el=$('test'), open=el.querySelector('details')?.open;
  el.hidden=false;
  const table=Object.entries(data.bounds).flatMap(([year,sample]) =>
    Object.entries(sample.pairs).map(([pair,b])=>{
      const low=BigInt(b.LowTicks),high=BigInt(b.HighTicks);
      const upper=(50000000n*high+low-1n)/low;
      return `<tr><td><bdi>${year}</bdi></td><td><bdi>${pair}</bdi></td>
        <td><bdi>${b.BuyMinuteUTC.slice(5,16).replace('T',' ')}</bdi></td>
        <td><bdi>${b.SellMinuteUTC.slice(5,16).replace('T',' ')}</bdi></td>
        <td><bdi>${number(Number(upper)/1e6,6)}</bdi></td></tr>`;
    })).join('');
  el.innerHTML=`<details ${open?'open':''}><summary>${t('Could one 40-second trade turn 50 into 165 USDT?','آیا با یک معاملهٔ ۴۰ ثانیه‌ای، ۵۰ تتر به ۱۶۵ تتر می‌رسید؟')}</summary>
    <p>${t('No in these archives. A purchase and sale 40 seconds apart fall in one minute or two adjacent minutes. Even buying the low and selling the high with zero costs falls short. The exact sequence, fill sizes and elapsed seconds are unknown. These ceilings ignore the strategy, risk limits and cost switches.','در این آرشیوها خیر. خرید و فروش با فاصلهٔ ۴۰ ثانیه در یک دقیقه یا دو دقیقهٔ مجاور رخ می‌دهد. حتی خرید در کف و فروش در سقف با هزینهٔ صفر کافی نبود. ترتیب دقیق قیمت‌ها، حجم قابل اجرا و فاصلهٔ ثانیه‌ای نامعلوم‌اند. این سقف‌ها مستقل از استراتژی، محدودیت ریسک و گزینهٔ هزینه محاسبه شده‌اند.')}</p>
    <div class="tablebox"><table><thead><tr>${[t('Year','سال'),t('Pair','جفت'),t('Low minute','دقیقهٔ کف')+' UTC',t('High minute','دقیقهٔ سقف')+' UTC',t('Upper limit','سقف فرضی')+' USDT'].map(x=>`<th>${x}</th>`).join('')}</tr></thead>
    <tbody>${table}</tbody></table></div>
    <small>${t('Jul–Dec 2023 and Sep–Nov 2026 · Binance Spot · rounded up','ژوئیه تا دسامبر ۲۰۲۳ و سپتامبر تا نوامبر ۲۰۲۶ · اسپات بایننس · گرد شده به بالا')}</small></details>`;
}
function evidence() {
  $('sources').innerHTML=`<div class="line"><h2>${t('Evidence and limits','شواهد و محدودیت‌ها')}</h2>${btn('close',t('Close','بستن')+' ×')}</div>
    <p>${t('Binance Spot, September through November 2026. Archived one-minute trades for ADA, BNB, DOGE and XLM against USDT. The circles represent windows and simulated trades. No wallet links or AI agents were observed.','آرشیو یک‌دقیقه‌ای اسپات بایننس از سپتامبر تا نوامبر ۲۰۲۶ برای آدا، بی‌ان‌بی، دوج و استلار در برابر تتر. نقطه‌ها بازه و معاملهٔ شبیه‌سازی‌شده‌اند. داده‌ای از ارتباط کیف‌پول‌ها یا عامل‌های هوش مصنوعی نداریم.')}</p>
    <p>${t('Every trial starts with 10 virtual USDT. Four-hour and daily trials overlap. Each day carries cash, positions and risk locks through six blocks. Missing data prevents a continuous return. The chart steps only after sales. Drawdown uses the full marked path.','هر آزمایش با ۱۰ تتر مجازی آغاز می‌شود. بازه‌های چهارساعته و روزانه هم‌پوشانی دارند. در هر آزمون روزانه موجودی، موقعیت و توقف ریسک در شش بخش حفظ شده‌اند. شکاف داده مانع محاسبهٔ بازده پیوسته است. نمودار فقط پس از فروش تغییر می‌کند. افت از کل مسیر ارزش حساب محاسبه می‌شود.')}</p>
    <p>${t('Three-minute momentum of at least 0.30%, execution one sample later. Per side, assume 2 bp half-spread, 3 bp impact, 5 bp slippage and 10 bp commission. Stress doubles all four. Actual costs are unknown. No Toobit prices or fills.','شتاب حداقل ۰٫۳۰٪ در سه دقیقه، اجرا در نمونهٔ بعدی. هر سمت ۲ واحد پایه نیم‌اسپرد، ۳ اثر بازار، ۵ لغزش و ۱۰ کارمزد فرض شده است. در فشار هر چهار هزینه دوبرابر می‌شوند. هزینهٔ واقعی نامعلوم است و داده‌ای از توبیت وجود ندارد.')}</p>
    <p>${t('Windows reaching 18,000 USDT','تعداد بازه‌های رسیده به ۱۸٬۰۰۰ تتر')} <bdi>${group().target_hits} / ${group().flat}</bdi> · ${t('Zero qualified prospective days.','صفر روز آینده‌نگر معتبر.')}</p>
    <code>${data.id}<br>study.json · SHA-256<br>${data.sha}</code>
    ${Object.entries(data.bounds||{}).map(([year,b])=>`<code>single-${year}.json · SHA-256<br>${b.sha}</code>`).join('')}`;
  $('sources').showModal();
}
function render() {
  const focused=document.activeElement?.id;
  document.documentElement.lang=fa?'fa':'en';
  document.body.classList.toggle('dark',network);
  document.body.dir=direction();
  $('stage').dir=$('detail').dir=direction();
  toolbar();
  drawField();
  inspector();
  timeline();
  shortTrade();
  ledger();
  $('note').innerHTML=`<span>${t('Historical simulation · Assumed costs · Continuous return unknown','شبیه‌سازی تاریخی · هزینه‌های فرضی · بازده پیوسته نامعلوم')}</span>
    <strong dir="ltr">NO-GO · LIVE DISABLED · 0 USDT</strong>`;
  if(focused && $(focused))$(focused).focus({preventScroll:true});
}
function selectTrial(i, j=-1) {
  index=i;
  eventId=j;
  drawField();
  inspector();
  ledger();
  $('range').value=i;
  $('strip').lastElementChild.setAttribute('d',`M${(i+.5)*1100/rows().length} 0v64`);
}
$('field').addEventListener('pointermove',ev=>{
  const node=ev.target.closest('[data-node]'), tip=$('tip');
  tip.hidden=!node;
  if(!node)return;
  const {node:i,event:j}=node.dataset,r=rows()[i],e=r.events?.[j];
  const rect=$('field').getBoundingClientRect();
  tip.textContent=stamp(r,e?.[0])+' UTC · '+(e?e[1]+' '+signed(+e[6],5):r.missing?'—':number(r.end,6))+' USDT';
  const padding=tip.offsetWidth/2+3;
  tip.style.left=Math.max(padding,Math.min(rect.width-padding,ev.clientX-rect.left))+'px';
  tip.style.top=(ev.clientY-rect.top)+'px';
});
$('field').addEventListener('pointerleave',()=>{$('tip').hidden=true});
let timer=null;
function pause() {
  clearInterval(timer);
  timer=null;
  $('play').textContent=t('▶ Replay','▶ بازپخش');
}
function play() {
  if(timer)return pause();
  if(index===rows().length-1)selectTrial(0);
  $('play').textContent=t('Ⅱ Pause','Ⅱ مکث');
  timer=setInterval(()=>{
    selectTrial(index+1);
    if(index===rows().length-1)pause();
  },1100);
}
document.addEventListener('visibilitychange',()=>{if(document.hidden)pause()});
$('history').addEventListener('input',e=>{if(e.target.id==='range'){pause();selectTrial(+e.target.value)}});
$('detail').addEventListener('focusin',pause);
$('detail').addEventListener('change',e=>{
  if(e.target.id==='window'){selectTrial(+e.target.value);$('window').focus({preventScroll:true})}
});
document.addEventListener('click',e=>{
  if(e.target.closest('#play'))return play();
  pause();
  const node=e.target.closest('[data-node]');
  if(node)return selectTrial(+node.dataset.node,Number(node.dataset.event??-1));
  if(e.target.closest('#strip')){
    const rect=$('strip').getBoundingClientRect();
    return selectTrial(Math.min(rows().length-1,Math.max(0,Math.floor((e.clientX-rect.left)/rect.width*rows().length))));
  }
  const button=e.target.closest('button');
  if(!button)return;
  if(button.dataset.order!=null){
    const j=+button.dataset.order;
    selectTrial(index,j);
    document.querySelector('[data-order="'+j+'"]').focus({preventScroll:true});
    return;
  }
  const id=button.id;
  if(id==='method')return evidence();
  if(id==='close')return $('sources').close();
  if(id==='lang')fa=!fa;
  if(id==='network'||id==='arena')network=id==='network';
  if(id==='four'||id==='day'){
    if(horizon===id)return;
    horizon=id;
    index=nearMedian();
    eventId=-1;
  }
  if(id==='base'||id==='stress'){cost=Number(id==='stress');eventId=-1}
  if(['best','worst','median','gap'].includes(id)){
    index=id==='median'?nearMedian():rows().findIndex(r=>id==='gap'?r.missing:+r.end===+group()[id]);
    eventId=-1;
  }
  render();
});
index=nearMedian();
render();
