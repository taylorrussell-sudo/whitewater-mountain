// Static design review. No network, storage, live clock or provider operations.
const $ = id => document.getElementById(id);
const params = new URLSearchParams(location.search);
const cases = {
  light:'Light snow', powder:'Powder', split:'Model split', extended:'IFS peak',
  thaw:'Inversion', expired:'Expired', stale:'Stale', remaining:'Remaining',
  final:'Final hour', gap:'Gaps', empty:'Cold cache', partial:'Partial text',
  missing:'No text', blocked:'Unavailable', long:'Long text'
};
const key = automatic?.scene || (Object.hasOwn(cases,params.get('case')) ? params.get('case') : 'light');
const short = ['Light','Powder','Split','IFS','Thaw','Expiry','Stale','Late','Final','Gaps','Cold','Partial','None','Stop','Long'];
const d = snapshots[key] || snapshots.light;
const n = d.night;
const paths = {
  snow:'M12 2v20M3.3 7l17.4 10M3.3 17 20.7 7M9 4l3 3 3-3M9 20l3-3 3 3M3 10l4-1-1-4M18 19l-1-4 4-1M3 14l4 1-1 4M18 5l-1 4 4 1',
  cloud:'M6 15a4 4 0 1 1 0-8 6 6 0 0 1 11.6 1 3.6 3.6 0 1 1 0 7H17M8 18v.2M12 15v.2M16 18v.2M12 21v.2',
  wind:'M3 8h11a3 3 0 1 0-3-3M2 12h17a2.8 2.8 0 1 0-2-4.8M5 16h9a2.8 2.8 0 1 1-2.8 2.8',
  refresh:'M21 4v6h-6M3 20v-6h6M4 9a8.5 8.5 0 0 1 16.5 1M20 15a8.5 8.5 0 0 1-16.5-1',
  moon:'M21 13A9 9 0 0 1 11 3a9 9 0 1 0 10 10Z',
  sun:'M12 2v2m0 16v2M2 12h2m16 0h2M5 5l1 1m12 12 1 1M5 19l1-1M18 6l1-1M17 12a5 5 0 1 1-10 0 5 5 0 0 1 10 0',
  expand:'M3 9V3h6M15 3h6v6M21 15v6h-6M9 21H3v-6',
  time:'M12 7v5l3 2M21 12a9 9 0 1 1-18 0 9 9 0 0 1 18 0',
};
const icon = name => `<svg aria-hidden="true" viewBox="0 0 24 24"><path d="${paths[name]}"/></svg>`;
const pretty = v => String(v).replaceAll('<','&lt;').replaceAll('-','−');
const amount = v => v==='—' ? '—' : pretty(v)+'<small> cm</small>';
const degrees = v => (v>0?'+':'')+pretty(v)+'°';
const badge = {strong:'Strong agreement', moderate:'Moderate agreement', split:'Models split', missing:'Missing hours', single:n.single+' only'};
const state = ['split','missing'].includes(n.type) ? 'warn' : n.type==='strong'?'good':'';
const title = (name, symbol, label, target) => `<div class="title"><h2>${icon(symbol)}${name}</h2><button class="link" data-open="${target}">${label}</button></div>`;
const models = w => ['IFS','HRDPS'].map((m,i)=>m+' '+amount(w.models[i])).join(' · ');
const metric = (label, value, cls='', note='') => `<div class="metric ${cls}"><span>${label}</span><strong>${amount(value)}</strong>${note}</div>`;
const period = n.partial ? 'Full 08:00–09:00 hour in progress' :
  (n.start==='16:00'?'Overnight':'Remaining')+' · '+n.start+' → '+n.date.split(' ')[0]+' 09:00';
const tier = d.snow[1]>=40?'Exceptional snow':d.snow[1]>=25?'Major powder':d.snow[1]>=15?'Powder day':d.snow[1]>=10?'Powder watch':d.snow[1]>=5?'Fresh snow':'Light snow';
$('scenario').innerHTML = Object.entries(cases).map(([k,label],i)=>`<option value="${k}">Demo · ${innerWidth<710?short[i]:label}</option>`).join('');
$('scenario').value = key;
$('scenario').onchange = () => {
  params.set('case',$('scenario').value);
  location.search = params;
};
if (params.has('sheet')) document.body.classList.add('full');
function theme(mode) {
  document.documentElement.dataset.theme = mode;
  $('theme').innerHTML = icon(mode==='dark'?'sun':'moon');
  $('theme').onclick = () => {
    const next = mode==='dark'?'light':'dark';
    params.set('theme',next);
    theme(next);
  };
}
theme(params.get('theme') || (matchMedia('(prefers-color-scheme: dark)').matches?'dark':'light'));
document.querySelector('[data-open=refresh]').innerHTML = icon('refresh')+'<span>Refresh data</span>';
$('stamp').textContent = `${d.date} · ${d.time} Nelson time`;
$('received').innerHTML = title('Snow received','snow','Report →','report')+
  '<div class="subtitle">Summit snow plot · 1,950 m</div>'+
  '<div class="figures">'+metric('Overnight',d.snow[0])+metric(d.report==='current'?'Last 24 h':'24 h total',d.snow[1])+metric('Base depth',d.snow[2],'base')+'</div>'+
  `<div class="meta"><b class="${d.report==='current'?'accent':'warn'}">${d.report==='current'?tier:d.label}</b>
  <span>${icon('time')} ${d.report==='stale'?'Last report':'Reported'} ${d.updated} · ${d.age}</span></div>`;
$('forecast').innerHTML = title('Snow forecast','cloud','Models →','forecast')+
  '<div class="subtitle">Next opening · Lodge · 1,630 m</div>'+
  '<div class="figures">'+metric(period,n.amount,'lead '+(n.amount.length>4?'wide':''))+
  metric('Next 72 h',d.storm.amount,'base',`<span class="only">${d.storm.single?d.storm.single+' only':d.storm.amount==='—'?'Unavailable':''}</span></div>`)+'</div>'+
  `<div class="meta"><b class="${state}">${n.type==='strong'?'✓ ':''}${badge[n.type]}</b>
   <span>${n.type==='split'?models(n):n.phase?'Near freezing':n.partial?'No remainder estimate':n.gap?'Amounts differ':'09:00 assumed'}</span>
   </div>`;

// Entire invented weather fields. Newlines belong to the fixture itself.
const regular = 'Saturday night · Cloudy, 1–3 cm of snow.\nSouthwest ridge wind 30 km/h.\nTreeline temperature near −6°C.';
const discussions = {
  powder:'Saturday night · 20–30 cm of snow likely.\nStrong southwest winds on the ridges.\nTreeline temperature near −7°C.',
  split:'Saturday night · Snow amounts uncertain.\nLocally heavy snow possible in the west.\nLighter amounts farther east.',
  thaw:'Saturday night · Mixed rain and snow.\nFreezing level rising to 1,800 m.\nAmounts depend on the changeover.',
  partial:'Saturday night · Scattered flurries are possible, mainly on western slopes.',
  final:'Sunday morning · Flurries easing.\nCloud may linger in the valleys.',
  long:regular+'\nSunday · A change to rain is possible at lower elevations. The west may see heavier precipitation than the east.\nSunday night · Snow returns as the freezing level falls. Timing remains uncertain.'
};
const errors = {
  expired:['Bulletin expired','No current regional weather. Check the official forecast for a newer edition.'],
  blocked:['Regional weather unavailable','Access stopped. Use the official forecast.'],
  empty:['No bulletin loaded','Open the discussion to check for a current regional bulletin.'],
  missing:['Weather section unavailable','The bulletin has no verified weather discussion. Check the official forecast.']
};
const issue = 'Sat 15:00';
const until = 'Sun 15:00';
const wording = errors[key] ? null : discussions[key] || regular;
const validity = 'Issued '+issue+' · Valid until '+until;
if (!automatic) $('expert').innerHTML = title('Avalanche Canada','wind',wording||key==='empty'?'Discussion →':'Official →','weather')+
  '<div class="subtitle">Regional weather · Ymir area</div>'+
  (wording?`<div id="copy"></div><div class="meta"><span>${validity}</span></div>`:
    `<div class="problem"><b class="warn">${errors[key][0]}</b><p>${errors[key][1]}</p></div>
    <div class="meta">Regional bulletin · Check official sources</div>`);
if (!automatic && wording) {
  $('copy').textContent = wording;
  if (key==='long') {
    $('copy').tabIndex = 0;
    $('copy').setAttribute('role','region');
    $('copy').setAttribute('aria-label','Scrollable discussion');
    $('expert').querySelector('.subtitle').textContent += ' · Scroll for more ↓';
  }
}

const best = d.days[d.best];
const peak = Math.max(...d.days.flatMap(w=>w.cm));
const step = peak<=5?1:peak<=25?5:10;
const max = Math.max(1,step*Math.ceil(peak/step));
const paired = best && !best.single && best.hours===24 && best.cm.every(v=>v>=15);
const pick = !best?'No covered opening':best.single?best.single+' only · Possible':
  best.type==='split'?'Models split':best.hours<24?'Next '+best.hours+' h':paired?'Powder day':'Best opening';
$('week').innerHTML = `<div class="title"><h2>Seven-day outlook</h2><button class="link" data-open="forecast">Forecast →</button></div>
  <div class="subtitle">Lodge · Snow to 09:00 · IFS low / high °C</div>
  <div class="pick ${paired?'joint':''}"><b>${pick}</b><strong>${best?best.date+' · '+amount(best.amount):'—'}</strong></div>
  <div class="legend"><b>IFS</b><b>HRDPS</b><span>0–${max} cm · ${max<15?'15 above scale':'┄ 15 cm'}</span></div>
  <div class="days">${d.days.map((w,i)=>{
    const [day,month,date] = w.date.split(' ');
    const desc = [i===d.best?pick:'',w.date,w.partial?'Full hour in progress':w.hours+' hours',models(w).replace(/<\/?small>/g,''),w.temps.join(' to ')+' °C'].join(' ');
    return `<button class="day ${i===d.best?'best':''}" aria-label="${desc}" data-open="${i}">
      <b>${day}</b><span>${month} ${date}</span>
      <strong>${pretty(w.models[0])}</strong><strong>${pretty(w.models[1])}</strong>
      <span class="bars">${w.cm.map((cm,j)=>cm==null?'':`<i class="m${j}" style="height:${cm/max*100}%"></i>`).join('')}
      ${max>=15?`<u style="bottom:${1500/max}%"></u>`:''}</span>
      <span class="temps">${w.temps.map(t=>'<span>'+degrees(t)+'</span>').join('<i> / </i>')||'—'}</span>
      <span>${w.partial?'8–9':w.hours+'h'}</span></button>`;
  }).join('')}</div>
  <div class="chartnote">${n.partial?'08–09 full hour in progress':'First '+d.days[0].hours+' h, then 24 h'} · — missing</div>`;

const locations = ['Nelson CS','Lodge','Summit Top'];
$('stations').innerHTML = d.stations.map(([t,time,stale],i)=>
  `<div class="${stale?'warn':''}"><span>${locations[i]}</span><b>${degrees(t)}C</b><small>${stale?'Stale · ':''}${time}</small></div>`).join('');
$('contrast').innerHTML = key==='stale'?'<b class="warn">Inversion unknown · Stale readings</b>':
  key==='thaw'?'<b class="warn">Possible inversion · Lodge 4.5°C warmer</b>':
  'No inversion signal · Lodge 4°C colder';
const slider = $('slider');
function showAir(mode) {
  const h = mode==='opening'?d.opening:mode==='range'?+slider.value:0;
  slider.hidden = mode!=='range';
  document.querySelectorAll('[data-hour]').forEach(b=>b.setAttribute('aria-pressed',b.dataset.hour===mode));
  const heights = d.heights[h];
  const levels = Array.isArray(heights)?heights:[];
  const label = levels.length?'Freezing at '+levels.map(x=>x.toLocaleString('en-US')+' m').join(' & '):
    heights==='missing'?'Freezing level unavailable':(heights==='cold'?'Below':'Above')+' freezing at all samples';
  const total = parseInt(d.time)+h;
  const at = ['Sat','Sun','Mon','Tue'][(key==='final'?1:0)+Math.floor(total/24)]+' '+String(total%24).padStart(2,'0')+':00';
  slider.setAttribute('aria-valuetext',at+' · '+label);
  const airContrast = d.contrasts[h].map((v,i)=>(i?'HRDPS ':'IFS ')+(v==null?'—':degrees(v)+'C')).join(' · ');
  const y = m => 149-(m-535)*0.083;
  const floor = heights==='missing'?0:y(1430);
  const marks = [[26,535,'Nelson 535 m',36,155],[152,936,'Nordic 936 m',162,132],
    [301,1630,'Lodge 1,630 m',150,62],[445,2002,'Summit 2,002 m',280,19]];
  $('profile').innerHTML = `<div class="airCaption"><b>${label}</b><span>GFS · ${at}</span></div>
  <svg viewBox="0 0 520 166" role="img" aria-label="Elevation profile. ${marks.map(m=>m[2]).join(', ')}. ${label}">
    <defs><pattern id="hatch" width="9" height="9" patternUnits="userSpaceOnUse"><path d="M0 9 9 0" stroke="var(--hatch)" stroke-width="1"/></pattern></defs>
    <rect width="520" height="166" rx="9" fill="var(--soft)"/>
    <path d="M0 132 40 114 59 116 103 85 121 91 142 80 163 83 210 41 225 49 234 44 285 84 357 57 415 75 520 30V166H0Z" fill="var(--far)"/>
    <path d="M0 160 26 149 54 144 100 133 123 123 152 ${y(936)} 169 115 212 94 230 86 252 83 283 67 301 ${y(1630)} 324 59 364 45 383 47 410 33 428 38 445 ${y(2002)} 463 18 490 46 520 56V166H0Z" fill="var(--land)" stroke="var(--blue)" stroke-width="2"/>
    <path d="M346 53 364 45 383 47 410 33 428 38 445 ${y(2002)} 463 18 490 46 466 33 452 40 446 35 418 53 403 46 384 56 369 51Z" fill="var(--panel)"/>
    <rect y="${floor}" width="520" height="${166-floor}" fill="url(#hatch)"/>
    ${levels.map(m=>`<path d="M0 ${y(m)}h520" stroke="var(--hot)" stroke-width="2.5" stroke-dasharray="8 4"/>`).join('')}
    ${marks.map(([x,m,text,tx,ty])=>`<circle cx="${x}" cy="${y(m)}" r="4.5" fill="var(--panel)" stroke="var(--ink)" stroke-width="2"/><text x="${tx}" y="${ty}">${text}</text>`).join('')}
  </svg><div class="airnote">${heights==='missing'?'No samples · Elevations unresolved':'Hatched below 1,430 m · Unresolved'} · Air only</div>
  ${mode==='now'?'':`<div class="airnote">Forecast Lodge − Nelson · ${airContrast}</div>`}`;
}
showAir('now');
slider.oninput = ()=>showAir('range');
document.querySelectorAll('[data-hour]').forEach(b=>b.onclick=()=>showAir(b.dataset.hour));

const cameras = ['Lodge','Summit','Raven','Glory','Snow plot','Hwy 6 junction'];
const images = ['lodge','summit','raven','glory','weatherstick','road'];
let camera = 0;
const still = index=>`<img src="cameras/${images[index]}.webp" alt="Synthetic ${cameras[index]} view">`;
$('location').innerHTML = cameras.map(c=>'<option>'+c+'</option>').join('');
function cameraView(index) {
  camera = (index+6)%6;
  $('location').selectedIndex = camera;
  $('frame').innerHTML = still(camera)+icon('expand');
  $('credit').innerHTML = camera===5?'DriveBC · Sample · Source time unavailable':
    'Whitewater · Capture time unknown';
  document.querySelector('.cameraActions').innerHTML =
    '<button data-open="image">'+icon('refresh')+' Refresh</button>'+
    (camera===5?'<button data-open="official">Licence →</button>':'<button data-open="lapse">Time-lapse →</button>')+
    '<button data-open="official">Official still →</button>';
}
cameraView(0);
$('location').onchange = e=>cameraView(e.target.selectedIndex);
document.querySelectorAll('[data-step]').forEach(b=>b.onclick=()=>cameraView(camera+Number(b.dataset.step)));

const dialog = document.querySelector('dialog');
$('close').onclick = ()=>dialog.close();
function openPanel(id) {
  if (automatic && id==='weather') return automatic.discussion();
  const day = d.days[id];
  const panels = {
    report:['Whitewater · Summit snow plot',`1,950 m · ${d.label} · ${d.updated} · ${d.age}<p>Overnight ${amount(d.snow[0])} · 24 h ${amount(d.snow[1])} · Depth ${amount(d.snow[2])}</p>The resort’s report cutoff is unverified.`],
    forecast:['Lodge · Snow forecast',`${period} · ${n.hours} h<p>${models(n)} · ${badge[n.type]}</p>
      ${n.partial?'Full hour shown. No remaining estimate or ranking credit.':'Only whole hours count.'}
      ${n.phase?'Temperatures near freezing make precipitation type uncertain.':''}
      <p>Next 72 hours · ${models(d.storm)}</p>09:00 is an assumed opening. Agreement describes two models with a shared snow conversion and gives no probability.`],
    weather:['Avalanche Canada · Regional bulletin',`<p>Ymir area · Synthetic example</p>${wording?
      validity+' · v2<p class="discussion"></p>':errors[key].join(' · ')}
      <p>Read periods relative to issue. This regional discussion cannot establish Lodge snowfall or avalanche safety.</p>
      <button data-open="official">Official forecast →</button> <button data-open="official">MSC Mountain Weather →</button>`],
    sources:['Sources & status','Whitewater Mountain Resort · Summit report, Lodge and Summit Top observations, resort stills.<p>ECCC · Nelson CS. NOAA GFS · Air profile. Open-Meteo · ECMWF IFS and Canadian HRDPS snow guidance.</p>Avalanche Canada · Regional bulletin. DriveBC · Highway 6, Open Government Licence – BC.<p>All readings, weather text and images in this review are simulated.</p>'],
    air:['Mountain air', 'Station temperatures are last observations. A fresh Lodge and Nelson pair within 30 minutes can suggest an inversion, without locating a layer. Station clocks are provisional.<p>Hatching marks unsampled air. A GFS freezing level is an air temperature, not a snowline. Multiple heights can occur. Air between samples may differ.</p>'],
    refresh:['Refresh data','Synthetic review · No check sent.<p>6 of 6 early weather checks left. Source outcomes, cooldowns and retry guidance belong here.</p>'],
    gallery:['Camera gallery',`<div class="gallery">${cameras.map((c,i)=>`<button data-camera="${i}">${still(i)}${c}</button>`).join('')}</div>`],
    large:[cameras[camera],still(camera)+'<p>Synthetic still · Capture time unknown</p><button data-slide="-1">Previous</button> <button data-slide="1">Next</button> <button data-open="gallery">Gallery</button>'],
    image:['Refresh image','Synthetic still · No request sent. Capture time unknown.'],
    official:['Official source','External links are inactive in this offline review.'],
    lapse:[cameras[camera]+' · Time-lapse','The existing time-lapse action is represented here. Navigation and playback are outside this review.']
  };
  const [name,html] = day ? [day.date+' · Lodge',
    `${day.partial?'Full hour in progress':day.hours+' h'} · ${day.start} → 09:00<p>${models(day)}</p>
     ${day.single?day.single+' only':day.type==='missing'?'Missing hours':day.type==='split'?'Models split':'Paired forecast'}
     <p>IFS low / high · ${day.temps.map(degrees).join(' / ')}C</p>— means incomplete coverage.`] : panels[id];
  $('dialogTitle').textContent = name;
  $('content').innerHTML = html;
  if (id==='weather' && wording) dialog.querySelector('.discussion').textContent = wording;
  if (!dialog.open) dialog.showModal();
  $('close').focus();
}
document.addEventListener('click',event=>{
  const b = event.target.closest('button');
  if (!b) return;
  const {open,camera:index,slide} = b.dataset;
  if (open==='overview') $('view').scrollTop = 0;
  else if (open) openPanel(open);
  if (index!=null) { cameraView(+index); dialog.close(); $('location').focus(); }
  if (slide) { cameraView(camera+Number(slide)); openPanel('large'); }
});

automatic?.init();
