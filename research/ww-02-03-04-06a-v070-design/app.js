const $=s=>document.querySelector(s)
const btn=(action,text,cls='',pressed)=>`<button class="${cls}" data-do="${action}" ${pressed==null?'':'aria-pressed="'+pressed+'"'}>${text}</button>`
const query=new URLSearchParams(location.search)
const pages=['Overview','Forecast','Webcams','Weather & Avalanche','Sources']
const dialog=$('#modal'),external=$('#external')
const scenario=$('#scenario'),theme=$('#theme')
scenario.innerHTML=Object.entries(scenarios).map(([k,v])=>`<option value="${k}">${v}</option>`).join('')
scenario.value=Object.hasOwn(scenarios,query.get('case'))?query.get('case'):'powder'
theme.value=query.get('theme')==='light'?'Light':'Dark'
let key,data,tab=0,cam=0,selected,zoom=false
const exact=n=>n==null?'—':String(n)
const number=w=>w.pair?(cm(w.low)===cm(w.high)?cm(w.low):cm(w.low)+'–'+cm(w.high)):cm(w.rows.find(r=>r.total!=null)?.total)
const amounts=w=>w.rows.map((r,i)=>(i?'HRDPS ':'IFS ')+cm(r.total)).join('  ·  ')
const span=w=>day(w.s)+' '+clock(w.s)+' → '+day(w.e)+' '+clock(w.e)
const amount=n=>`<b>${n}${n==='—'?'':'<small> cm</small>'}</b>`
const flake=`<svg class="flake" viewBox="-30 -30 60 60" aria-hidden="true">${many(6,i=>`<path transform="rotate(${60*i})" d="M0 0V-26M-7 -20L0 -13 7 -20" stroke="currentColor" stroke-width="3.5" stroke-linecap="round" fill="none"/>`).join('')}</svg>`
function support(w) {
  if (!w.pair) return w.label
  if (!w.high) return 'Both dry'
  const split=w.split.includes(15)?15:w.split.at(-1)
  return (split?'Split at '+split:!w.low?'Dry vs snow':w.low>=15?'Both ≥15':'Both expect snow')+' · '+cm(w.delta)+' cm apart'
}
function hero(){
  const {report,age,now,remaining:r,matched:m,single}=data
  const w=m||single
  const hot=m?.low>=15
  const noHours=r.e===r.s
  const imminent=r.rows.some(row=>row.total>=15)
  const upcoming=!w?'Insufficient coverage':!m?'IFS only · '+cm(w.rows[0].total)+' cm':m.label
  const ageLabel=day(now-age)!==day(now)?'Previous report':'Report'
  return `<div class="heroes">
    <button class="card hero observed" data-do="report">
    <span class="eyebrow">Summit plot · 1,950 m</span>
    <span class="heroTitle">Snow received</span>
    <span class="metrics">${[[report,'Last 24 h'],[Math.floor(report*.7),'Overnight'],[152,'Base']].map(([n,l])=>`<span>${amount(n)}<span>${l}</span></span>`).join('')}</span>
    <strong>Reported · ${tiers[tier(report)]}${report>=15?' total':''}</strong>
    <span class="sub">${ageLabel} · ${stamp(now-age)} · ${Math.floor(age)} h ago</span></button>
    <button class="card hero prediction ${imminent?'imminent':''}" data-do="remaining">
    <span class="eyebrow">Lodge · 1,630 m · Forecast</span>
    <span class="heroTitle">By ${day(r.e)} · 09:00</span>
    <span class="metrics">${amount(number(r))}<span class="names">IFS ${cm(r.rows[0].total)}<br>HRDPS ${cm(r.rows[1].total)}</span></span>
    <strong>${noHours?'No complete hours left':imminent?'Powder possible · '+(r.pair?r.low>=15?'Both ≥15 cm':'Split at 15':r.label):support(r)}</strong>
    <span class="sub">${noHours?'Current hour partly elapsed':clock(r.s)+' → 09:00 · '+(r.e-r.s)+' full hours left'} · Assumed opening</span></button>
    <button class="card hero decision ${hot?'hot':''}" data-do="best">
    <span class="eyebrow">${m?'Best matched':w?'Extended · IFS':'No complete'} 24 h · Lodge</span>
    <span class="heroTitle">${w?day(w.e)+' · 09:00':'Upcoming openings'}</span>
    <span class="verdict">${w&&(w.high>=10||(!m&&w.rows[0].total>=10))?flake:''}${upcoming}</span>
    <strong>${m?m.low>=15?'Both models ≥'+thresholds[tier(m.low)-1]+' cm · '+cm(m.delta)+' cm apart':support(m):w?w.rows[0].total>=15?'Powder possible · No match':'No matched opening':'Check model coverage'}</strong>
    <span class="sub">${w?amounts(w)+' cm · '+(m?w.timing?'Timing differs':w.near?'Near freezing':'Matched':'Single model'):'No joint guidance'}</span></button>
  </div>`
}
function week(){
  const {future,matched,fixed}=data
  const top=Math.max(30,10*Math.ceil(Math.max(...future.flatMap(w=>w.rows.map(r=>r.total||0)))/10))
  return `<h2>Seven openings ${btn('tab1','Forecast →','link')}</h2>
  <div class="sub">Lodge snow · cm to 09:00 · IFS low / high °C</div>
  <div class="legend"><span>IFS</span><span>HRDPS</span><span>15 cm</span></div>
  <div class="week" style="--guide:${1500/top}%">${future.map((w,i)=>{
    const range=w.rows[0].range
    return btn('day'+i,`<b>${day(w.e).split(' ')[0]}</b><small>${day(w.e).slice(4)}</small>
    <strong>${number(w)}</strong>
    <span class="bars">${w.rows.map(r=>r.total==null?'':`<i style="height:${100*r.total/top}%" class="${r.name==='HRDPS'?'short':''}"></i>`).join('')}</span>
    <small>${range?range.join(' / '):'—'}</small>
    <small>${w.e===w.s?'0 h':w.pair?w.e-w.s+' h':w.label==='IFS only'?'IFS':w.label==='HRDPS only'?'HRDPS':'Gap'}</small>`,'column '+(w===matched?'picked':''))
  }).join('')}</div>
  <div class="sub">First · ${future[0].e-future[0].s} h left · Then 24 h each</div>
  <div class="storm"><b>Next 72 h</b><strong>${number(fixed[2])} cm · IFS</strong></div>`
}
function detail(w){
  if(w.s===w.e){
    const part=analyze(data.models,w.e-1,w.e)
    return `<h3>No complete hours left</h3><p>Lodge · ${stamp(w.e)} assumed opening</p>
      <p>08:00–09:00 is partly elapsed. The latest model values cover that entire hour (${amounts(part)} cm). We cannot tell how much is still to come.</p>`
  }
  const threshold=w.e-w.s===24
  const supportText=!w.pair?'Only complete, current windows can be compared.':w.low>=15&&threshold?'Both support a powder day. Amounts can still differ.':
    w.high>=25&&w.low<25&&threshold?'Only one model supports a major powder day.':
    threshold?'The label reflects shared thresholds and possible events.':'Short or multi-day periods show amounts without a 24 h rating.'
  return `<h3>${w.label+' · '+number(w)+' cm'}</h3><p>${span(w)} · Lodge</p>
    ${w.rows.map(r=>`<div class="record"><b>${r.name} · ${exact(r.total)} cm</b>
    <div>${r.reason} · ${r.count}/${w.e-w.s} h ${r.first?'· First absent '+stamp(r.first):''}</div>
    <div class="sub">Retrieved ${r.age} h ago ${r.median?'· Half the snow by '+stamp(r.median):''}</div></div>`).join('')}
    <p>${supportText}</p>
    ${w.pair?`<p><b>${support(w)}</b><br>Exact gap ${exact(w.delta)} cm · Gap ÷ larger amount ≈ ${w.relative.toFixed(2)}${w.large?' · Large relative gap':''}. ${w.amount?'Amounts differ materially.':''}</p>
    <p>${thresholds.map(x=>x+' cm · '+(w.low>=x?'Both':w.high<x?'Neither':w.rows[0].total>=x?'IFS':'HRDPS')).join(' &nbsp; / &nbsp; ')}</p>`:''}
    <p class="warn">${w.timing?'Timing differs by at least three hours. ':''}${w.near?'Air near freezing during modeled snowfall. Phase uncertain.':''}</p>
    <p class="sub">Starts in ${(w.s-data.now).toFixed(1)} h · Shared 7:1 conversion. ${w.pair?'The range shows two model totals.':'Matched range unavailable.'} It gives no probability or local skill estimate.</p>`
}
function forecast(){
  const {fixed,peak,unpaired,pairs,remaining,matched,single}=data
  const items=[['By 09:00',remaining],['Best matched opening',matched],['IFS only · opening',single],
    ...fixed.map((w,i)=>['Next '+24*(i+1)+' h',w]),['Highest rolling potential',peak],['Unmatched IFS peak',unpaired]]
  return `<div class="split"><section class="card"><h2>Snow forecast · Lodge ${btn('air','Mountain air →','link')}</h2>
  <div class="sub">Same hours · IFS / HRDPS in cm · Tap for agreement</div>
  ${items.map(([label,w],i)=>w?btn('item'+i,`<span><b>${label}</b><small>${span(w)}</small></span><strong>${amounts(w)}</strong>`,'row',w===selected):`<p>${label} · Unavailable</p>`).join('')}
  <p class="sub">${pairs} / 49 rolling pairs · Individual peaks never determine joint support.</p></section>
  <section class="card"><h2>Model agreement</h2>${detail(selected)}</section></div>`
}
const cameraKeys=['lodge','summit','raven','glory','weatherstick','road']
const cameras=['Lodge','Summit','Raven','Glory','Snow Plot','Hwy 6']
let message=''
function camera(){
  const road=cam===5
  return `<h2>${road?'DriveBC':'Webcams'} · ${cameras[cam]} ${zoom?'':btn(tab===2?'zoom':'tab2',tab===2?'Enlarge':'Gallery →','link')}</h2>
  ${btn('zoom',`<img alt="Simulated ${cameras[cam]} view" src="../../mountain_service/camera_fixtures/${cameraKeys[cam]}.webp"><span>${zoom?'Close':'Enlarge'} ⤢</span>`,'photo')}
  <div class="sub" role="status">${road?'DriveBC · Simulated junction · Feed '+clock(data.now-.3)+' · OGL-BC':message||'Simulated · Loaded '+clock(data.now)+' · Capture time unknown'}</div>
  <div class="modes actions">${zoom?btn('prev','‹ Previous'):''}${road?'':btn('current','Current','',true)+btn('loop','Time-lapse →')+btn('refresh','↻ Refresh') }${zoom?btn('next','Next ›'):''}</div>
  <div class="chips">${cameras.map((name,i)=>btn('cam'+i,name,'',cam===i)).join('')}</div>`
}
function sources(){
  return `<section class="card prose"><h2>Sources · Simulation</h2><p>Dashboard checked ${stamp(data.now)}. Forecast initialization and content change unknown. No archive reads.</p>
  ${data.models.map(m=>`<p>${m.name} · ${m.fresh?'Fresh':'Unavailable or stale'} · Retrieved ${m.age} h ago. ${[...m.snow.values()].filter(valid).length}/${m.snow.size} Lodge snow hours.</p>`).join('')}
  <p>Open-Meteo · ECMWF IFS, ECCC HRDPS, NOAA GFS. Model agreement measures shared thresholds. Conversion uses 7 cm of snow per 10 mm of snow water.</p>
  <p>Household 24 h tiers · ${tiers.map((t,i)=>(thresholds[i-1]||0)+' cm '+t).join(' · ')}</p>
  <p>Summit plot report and Lodge forecast cover different elevations and times. Never add them. Separate resort hours, avalanche guidance and travel decisions.</p></section>`
}
function render(){
  $('nav').innerHTML=pages.map((p,i)=>btn('tab'+i,p,'',tab===i)).join('')
  $('#status').innerHTML=`<span>Simulation · ${day(data.now)}</span> Checked ${clock(data.now)}${key==='delay'?' · Stations stale':key==='stale'?' · Summit stale':key==='old'?' · Stale models':key==='missing'?' · Forecast unavailable':''}`
  $('main').innerHTML=[()=>hero()+`<div class="grid"><section class="card outlook">${week()}</section><section class="card air">${air()}</section><section class="card gallery">${camera()}</section></div>`,
    forecast,()=>`<section class="card gallery full">${camera()}</section>`,
    ()=>`<section class="card prose"><h2>Weather & Avalanche</h2><p>Guidance unavailable in simulation. No danger level inferred.</p><p>Consult Avalanche Canada for backcountry guidance and Whitewater operations for resort terrain.</p>${btn('air','Mountain air →')}</section>`,sources][tab]()
}
function reset(){
  key=scenario.value
  data=build(key)
  selected=data.matched||data.remaining
  mode=cursor=0
  message=''
  render()
}
scenario.onchange=reset
theme.onchange=()=>{
  const hours=new Date().getHours()
  document.documentElement.dataset.theme=theme.value==='Auto'?(hours>=7&&hours<19?'light':'dark'):theme.value.toLowerCase()
}
theme.onchange()
reset()
function show(title,content,cls=''){
  dialog.className=cls
  dialog.innerHTML=`<h2 id="title">${title}${btn('close','Close ×')}</h2><article>${content}</article>`
  if(!dialog.open)dialog.showModal()
}
dialog.onclose=()=>{
  if(zoom)document.querySelector('main .photo')?.focus({preventScroll:true})
  zoom=false
  if(dialog.classList.contains('wide')&&!dialog.classList.contains('gallery')&&$('main .air')){
    const a=$('main .air'),focus=a.contains(document.activeElement)
    a.innerHTML=air()
    if(focus)a.querySelector('[data-do=air]').focus({preventScroll:true})
  }
  dialog.replaceChildren()
}
function choose(n){
  cam=(n+6)%6
  message=''
  if(zoom) dialog.querySelector('article').innerHTML=camera()
  document.querySelector('main .gallery').innerHTML=camera()
}
function move(h){
  cursor=Math.min(48,Math.max(0,h))
  mode=2
}
function redrawAir(){
  if(dialog.open){
    const range=$('input')
    const temp=document.createElement('div')
    temp.innerHTML=air(true)
    $('.airDetail').replaceWith(temp.querySelector('.airDetail'))
    $('.track').replaceWith(temp.querySelector('.track'))
    $('.timeline strong').textContent=stamp(data.start+cursor)
    range.value=cursor
    range.setAttribute('aria-valuetext',stamp(data.start+cursor))
  }
  const a=$('main .air')
  if(a&&!dialog.open)a.innerHTML=air()
}
document.oninput=e=>{if(e.target.type==='range'){move(+e.target.value);redrawAir()}}
document.onclick=e=>{
  const b=e.target.closest('button')
  if(!b)return
  const action=b.dataset.do
  const n=+action.at(-1)
  const {remaining,matched,single,future,fixed,peak,unpaired,now,age,report}=data
  if(action==='close') return dialog.close()
  if(action==='back') return external.close()
  if(action==='loop'){
    const address='https://webcams.skiwhitewater.com/webcams/time-lapse/'+cameraKeys[cam]+'.gif'
    external.innerHTML=`<h2>${cameras[cam]} · Time-lapse</h2><p>Official Whitewater animation · External viewing only</p><input readonly aria-label="Official address" value="${address}"><p>Simulation · Select and copy the address to view separately.</p>${btn('back','Return to '+cameras[cam])}`
    external.showModal()
    external.querySelector('input').select()
    return
  }
  if(action==='check')return show('Check eligible sources',`<p>Simulation · No network requests.</p><p>Dashboard checked ${stamp(now)}. Model checks can return the same values. Camera and guidance checks are separate.</p>`)
  if(action==='report')return show('Summit plot · 1,950 m',`<p>${report} cm in 24 h · ${tiers[tier(report)]}</p><p>Report updated ${stamp(now-age)}. Measurement cutoff unknown. Do not add this to Lodge snowfall.</p>`)
  if(action==='remaining'||action==='best'||action.startsWith('day')){
    const w=action==='remaining'?remaining:action==='best'?matched||single:future[n]
    return show('Snowfall · Model agreement',w?detail(w):'Insufficient coverage')
  }
  if(action==='air')return show('Atmospheric detail',air(true),'wide')
  if(action==='zoom'){
    if(zoom)return dialog.close()
    zoom=true
    return show('Enlarged view',camera(),'wide gallery')
  }
  if(action.startsWith('mode')){
    mode=n
    cursor=[0,remaining.e-data.start,0][n]
    if(n===2&&!dialog.open)return show('Atmospheric detail',air(true),'wide')
    redrawAir()
  }else if(action.endsWith('Hour')){
    move(cursor+(action==='nextHour'?1:-1));redrawAir()
  }else if(action.startsWith('cam'))choose(n)
  else if(action==='next'||action==='prev')choose(cam+(action==='next'?1:-1))
  else if(action==='refresh'||action==='current'){
    message=action==='refresh'?'Reused · 10 min cooldown · Capture unknown':'Simulated still · Capture time unknown'
    for(const el of document.querySelectorAll('.gallery [role=status]'))el.textContent=message
  }else if(action.startsWith('item')){
    selected=[remaining,matched,single,...fixed,peak,unpaired][n]
    render()
    document.querySelector('[data-do="'+action+'"]').focus({preventScroll:true})
    if(innerWidth<900)return show('Model agreement',detail(selected))
  }else{
    tab=action==='sources'?4:n
    render()
    window.scrollTo(0,0)
  }
  if(!b.isConnected)(dialog.open?dialog:document).querySelector('[data-do="'+action+'"]')?.focus({preventScroll:true})
}
let origin
document.addEventListener('touchstart',e=>{origin=e.target.closest('.photo')&&e.touches.length===1?e.touches[0]:null},{passive:true})
document.addEventListener('touchend',e=>{
  if(!origin)return
  const t=e.changedTouches[0],dx=t.clientX-origin.clientX
  if(Math.abs(dx)>Math.max(50,Math.abs(t.clientY-origin.clientY)*1.5))choose(cam-Math.sign(dx))
  origin=null
})
document.addEventListener('keydown',e=>{
  if(!external.open&&(zoom||e.target.closest('.gallery'))&&['ArrowLeft','ArrowRight'].includes(e.key)){
    e.preventDefault();choose(cam+(e.key==='ArrowRight'?1:-1))
    ;(zoom?dialog:document).querySelector('[data-do="cam'+cam+'"]').focus()
  }
})
