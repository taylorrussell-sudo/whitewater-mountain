// Elevation, not horizontal distance, is to scale.
function mountain(p) {
  const y=z=>Math.min(216,Math.max(0,216-(z-400)*.12))
  const stops=[[61,535,'Nelson'],[164,936,'Nordic / road'],[301,1630,'Lodge'],[409,2002,'Summit']]
  const sign=s=>s==='all_below_zero'?'var(--blue)':s==='all_above_zero'?'var(--gold)':'var(--violet)'
  const paint=p.intervals.map(r=>`<rect y="${y(r.upper_m)}" width="520" height="${y(r.lower_m)-y(r.upper_m)}" fill="var(--inner)"/>
    <rect y="${y(r.upper_m)}" width="520" height="${y(r.lower_m)-y(r.upper_m)}" fill="${sign(r.sampled_temperature_state)}" opacity=".16"/>`).join('')
  const ticks=stops.map(([x,z,name])=>`<circle cx="${x}" cy="${y(z)}" r="5" stroke="var(--text)" stroke-width="2.4" fill="var(--panel)"/>
    <text x="${x+(z>1000?-11:11)}" y="${y(z)+5}" text-anchor="${z>1000?'end':'start'}">${name} · ${z} m</text>`).join('')
  return `<svg class="mountain" viewBox="0 0 520 216" role="img" aria-label="Schematic mountain. ${p.title}. Hatched elevations unresolved">
  <defs><pattern id="hatch" width="9" height="9" patternUnits="userSpaceOnUse"><path stroke="var(--muted)" opacity=".28" d="M0 9L9 0"/></pattern></defs>
  <rect width="520" height="216" fill="url(#hatch)"/>${paint}
  <path d="M0 185 43 156 79 169 127 127 158 141 198 108 220 124 274 85 324 96 378 57 423 87 468 50 520 75V216H0Z" fill="var(--land)" opacity=".42"/>
  <path d="M0 192 24 186 61 200 98 181 132 176 164 152 190 145 213 127 231 130 252 111 274 103 301 68 322 78 349 58 361 62 385 39 409 24 436 53 448 48 471 83 491 90 520 124V216H0Z" fill="var(--land)" stroke="var(--blue)" stroke-width="1.6"/>
  <path fill="var(--blue)" opacity=".43" d="M409 24 385 39 362 62 397 44 401 52 415 39 436 53Z M301 68 274 103 303 86 322 78Z"/>
  <path fill="var(--panel)" opacity=".28" d="M409 24 414 73 390 95 385 132 310 216H520V124L491 90 471 83 448 48 436 53Z"/>
  ${p.features.map(f=>`<rect x="0" width="520" y="${y(f.upper_m)}" height="${y(f.lower_m)-y(f.upper_m)}" fill="var(--gold)" opacity=".3"/>
  <path stroke="var(--gold)" stroke-width="3" stroke-dasharray="9 4" d="M0 ${y(f.lower_m)}H520 M0 ${y(f.upper_m)}H520"/>
  <text x="10" y="${y(f.upper_m)-6}" style="fill:var(--gold)">${f.lower_m===f.upper_m?Math.round(f.lower_m/10)*10+' m':'0°C band'}</text>`).join('')}
  ${ticks}</svg>`
}
function stations(){
  const delayed=key==='delay',old=key==='stale', positive=key==='layers',warm=key==='warm'
  return `<div class="stations">${['Nelson CS','Lodge','Summit Top'].map((n,i)=>{
    const t=(old?[null,-4,-7]:positive?[-8,-1,-4]:warm?[6,4,2]:[-2,-6,-9])[i]
    const h=data.now-(delayed?[.15,125/60,185/60]:old?[0,1.8,3.2]:[.15,.35,.52])[i]
    return `<div>${n}<b class="${(delayed&&i>0 || old&&i===2)?'warn':''}">${t==null?'—':t+'°C'}</b><span>${t==null?'Missing':((delayed&&i>0 || old&&i===2)?'Stale · ':'')+clock(h)}</span></div>`
  }).join('')}</div>`
}
let cursor=0,mode=0
function air(detail=false) {
  const p=profile(key,cursor),h=data.start+cursor
  const bounds=p.intervals.map(r=>r.lower_m+'–'+r.upper_m).join(' / ')
  const forecast=data.models.map(m=>{
    const a=m.temp.get(h),b=m.valley.get(h)
    return m.name.split(' ').pop()+' '+(m.fresh&&Number.isFinite(a)&&Number.isFinite(b)?(a>b?'+':'')+(a-b)+'°C':'—')
  }).join(' · ')
  const measured=key==='delay'?'Lodge stale':key==='stale'?'No comparable pair':key==='layers'?'Lodge 7°C warmer':key==='warm'?'Lodge 2°C colder':'Lodge 4°C colder'
  const head=`<h2>Mountain air ${detail?'':btn('air','Explore →','link')}</h2>
    <div class="modes">${['Now','Next opening','Next 48 h'].map((t,i)=>btn('mode'+i,t,'',mode===i)).join('')}</div>
    <h3 class="blue">${p.title}</h3><div class="sub">GFS · ${stamp(h)}${bounds?' · '+bounds+' gpm':''}</div>`
  const delayNote=key==='delay'?'Weather retrieved 20:35 · Lodge and Summit already 95 and 155 min old at retrieval. Both now stale. No measured comparison.':key==='stale'?'Nelson missing · No measured comparison.':''
  const caption=p.intervals.length?'Hatched · Unknown':'No usable column'
  const notes=`<div class="sub">${caption} · ${cursor?'Lodge − Nelson forecast':'Observations today · Resort clocks provisional'}</div>
    ${cursor?`<h3>${forecast}</h3><p>At ${stamp(h)} · Separate point forecasts</p>`:stations()}`
  if(!detail) return head+mountain(p)+notes
  const track=many(49,i=>{
    const q=profile(key,i)
    return `<i class="${!q.intervals.length||q.intervals.length>1?'none':q.features.length?'cross':q.kind==='warm'?'warm':'cold'} ${i===cursor?'selected':''}"></i>`
  }).join('')
  return `<div class="airDetail"><section>${head}${mountain(p)}<div class="sub">${caption} · Approximate elevations</div></section>
  <section><h3>Free air · ${stamp(h)}</h3>
  <p>${p.intervals.length?'Lower valley unresolved. ':''}${p.features.length?p.features.map(f=>f.method==='linear_bracket'?'0°C near '+Math.round(f.lower_m/10)*10+' gpm':'0°C at '+f.lower_m+'–'+f.upper_m+' gpm').join(' · '):p.title}.</p>
  <p>${p.features.length>1?'An elevated warm layer is possible. The signs between crossings are unknown. ':''}GFS samples air above terrain. Snowline and surface freezing remain unknown.</p>
  <h3>Lodge minus Nelson · Forecast</h3><strong class="purple">${forecast}</strong>
  <p>At ${stamp(h)}. Two locations cannot establish a vertical inversion.</p>
  <h3>Measured today · ${measured}</h3>${stations()}<div class="sub">ECCC / Whitewater · Resort clocks provisional</div><div class="warn">${delayNote}</div></section></div>
  <div class="timeline"><h3>Next 48 hours · GFS</h3>
  <div class="sub">Blue − cold · Gold + warm · Striped 0°C · Hollow gap</div>
  <div class="track">${track}</div><input aria-label="Hours ahead" type="range" min="0" max="48" value="${cursor}" aria-valuetext="${stamp(h)}">
  <div class="between">${btn('prevHour','−1 h')}<strong>${stamp(h)}</strong>${btn('nextHour','+1 h')}</div></div>`
}
