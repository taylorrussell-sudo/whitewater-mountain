const scenarios = {
  powder:'Supported powder', quiet:'Light snow', split:'Major split', watch:'Powder watch',
  overnight:'Overnight',partial:'Short coverage', gap:'Interior gap',late:'08:01', stale:'Old readings',delay:'Station delays',
  warm:'Warm column',single:'One crossing',layers:'Multiple levels',band:'Zero band',
  broken:'Profile gaps',thin:'Too few levels',old:'Stale models',missing:'Forecast missing',dry:'Zero snow'
}
function build(key) {
  const base=Date.parse('2027-01-16T01:00Z')/3600000 // Fri 18 Nelson
  const now=base+({overnight:5+20/60,late:14+1/60,stale:4,delay:3+5/60} [key]||0)
  const start=Math.floor(now)
  const [ifs,hrdps]=({
    quiet:[[1,3,1,0,2,0,0],[2,2]],dry:[[0,0,0,0,0,0,0],[0,0]],
    watch:[[3,11,4,0,2,3,1],[4,13]],split:[[5,10,7,2,12,3,1],[6,30]],
    overnight:[[22,6,8,0,2,1,0],[26,8]],partial:[[9,29,12,0,6,1,0],[11,14]],
    gap:[[9,33,5,0,1,0,0],[10,9]],warm:[[0,1,0,0,3,1,0],[0,2]],
    missing:[[],[]]
  })[key] || [[6,15,12,3,0,8,2],[8,20]]
  const models=[ifs,hrdps].map((days,i)=>{
    const snow=new Map(),temp=new Map(),valley=new Map()
    const age=key==='old'?11:i?1.3:1.8
    const anchor=Math.ceil(now-age)
    for(const h of many(i?48:170,j=>anchor+j)){
      const d=Math.max(0,Math.ceil((h-base-15)/24))
      const end=base+15+d*24
      const n=days[d]
      const width=d===0?12:16
      const shift=(i && d===1 && key==='split')?7:i&&d?2:0
      const j=h-end+width-1+shift
      // Integer hundredths distributed by a smooth storm pulse.
      const acc=k=>Math.round(50*n*(1-Math.cos(Math.PI*k/width)))
      const absent=n==null || (i && (h>start+(key==='partial'?24:41) || (key==='gap' && h===base+9)))
      snow.set(h,absent?null:j>=0&&j<width?(acc(j+1)-acc(j))/100:0)
      const t=Math.round(-6+2.6*Math.cos((h-base+3)*Math.PI/12)+2*Math.sin(d+i)+
        (key==='warm'?8:key==='layers'||key==='split'?4:0))
      temp.set(h,absent?null:t)
      valley.set(h,absent?null:t+Math.round(4+2*Math.sin(h/5)-(key==='layers'?9:0)))
    }
    return {snow,temp,valley,age,fresh:key!=='old'&&key!=='missing',name:i?'HRDPS':'ECMWF IFS'}
  })
  const report=key==='overnight'?19:key==='quiet'?3:key==='dry'?0:11
  const age=key==='stale'?17:key==='late'?1:now-base+11
  return {now,start,models,report,age,...outlook(models,now)}
}
function profile(key,i) {
  const kind=i===0?key:i<8?'powder':i<16?'single':i<23?'layers':i<26?'band':i<32?'single':i===36?'broken':'powder'
  const fresh=key!=='old'
  function interval(lower_m,upper_m,sign,sample_count=10) {
    return {lower_m,upper_m,sampled_temperature_state:sign,sample_count}
  }
  function root(lower_m,upper_m=lower_m,method='linear_bracket') {return {lower_m,upper_m,method}}
  const features=({single:[root(Math.round(1470+300*Math.sin(i/4)))],layers:[root(1230),root(1810)],
    band:[root(1390,1660,'sampled_zero')]})[kind]||[]
  const sign=features.length?'contains_zero_or_mixed':kind==='warm'?'all_above_zero':'all_below_zero'
  let intervals=[interval(features.length?980:1480,5510,sign)]
  if(kind==='broken') intervals=[interval(880,1230,'all_above_zero',2),interval(1720,5510,'all_below_zero',8)]
  const state=key==='missing'?'unavailable':kind==='thin'?'insufficient_coverage':features.length?'resolved':'no_crossing_in_sampled_layers'
  if(!fresh || ['unavailable','insufficient_coverage'].includes(state)) intervals=[]
  const title=classifyAir({state,intervals},features,fresh)
  return {kind,title,intervals,features:intervals.length?features:[]}
}
