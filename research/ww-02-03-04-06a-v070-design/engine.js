// Pure decision rules. UTC epoch hours (fractional for as-of). No host dependencies.
const thresholds = [5,10,15,25,40]
const tiers = ['Normal','Fresh snow','Powder watch','Powder day','Major powder day','Exceptional snowfall']
const tier = n => n == null ? null : thresholds.filter(x => n >= x).length
const many = (count, fn) => Array.from({length: count}, (_,i) => fn(i))
const valid = n => Number.isFinite(n) && n >= 0
// Exact decimal addition of the shortest round-trip decimal inputs. Round once to binary64.
// Subtraction for display and spread comparisons uses the same routine.
function sum(values) {
  const parts = values.map(n => {
    const [digits, exp=0] = String(n).split('e')
    return [BigInt(digits.replace('.','')), (digits.split('.')[1]?.length || 0) - Number(exp)]
  })
  const scale = Math.max(0,...parts.map(p=>p[1]))
  const ticks = parts.reduce((a,[m,d])=>a+m*10n**BigInt(scale-d),0n)
  return Number(ticks+'e-'+scale)
}
function cm(n) {
  if (n == null) return '—'
  if (n > 0 && n < 1) return '<1'
  const nearest = Math.round(n)
  return tier(nearest) === tier(n) ? String(nearest) : '<'+nearest
}
const dateAt = h => new Date(Math.round(3600000*h))
const zone = h => h >= Date.parse('2026-03-08T10:00Z')/3600000 ? 'Etc/GMT+7' : 'America/Vancouver'
function local(h,opts) {return dateAt(h).toLocaleString('en-US',{...opts,timeZone:zone(h)})}
const day = h => local(h,{weekday:'short',month:'short',day:'numeric'}).replace(',','')
const clock = h => local(h,{hour:'2-digit',minute:'2-digit',hourCycle:'h23'})
const stamp = h => day(h)+' · '+clock(h)
function windows(now) {
  const hour = +clock(now).slice(0,2)
  const start = Math.ceil(now)
  const localMidnight = Date.UTC(...[dateAt(Math.floor(now)-hour).getUTCFullYear(),
    dateAt(Math.floor(now)-hour).getUTCMonth(),dateAt(Math.floor(now)-hour).getUTCDate()])/3600000
  // Both 09 and 16 are safely beyond the historical transition hour.
  function civil(offset, target) {
    const guess = localMidnight + offset*24 + target + 7
    return guess + target - Number(clock(guess).slice(0,2))
  }
  const index = hour >= 9 ? 1 : 0
  const ends = many(7,i=>civil(index+i,9))
  return {start, ends, from:Math.max(start,civil(index-1,16)), opening:ends[0]}
}
function read(m,s,e) {
  const hours = many(e-s,i=>i+s+1)
  const missing = hours.filter(h=>!valid(m.snow.get(h)))
  const count = hours.length-missing.length
  const total = m.fresh && count && !missing.length ? sum(hours.map(h=>m.snow.get(h))) : null
  const temps = hours.map(h=>m.temp.get(h))
  const range = m.fresh && hours.length && temps.every(Number.isFinite) ? [Math.min(...temps),Math.max(...temps)] : null
  let median=null
  if (total>0) {
    let accumulated=[]
    median=hours.find(h=>{accumulated.push(m.snow.get(h));return sum(accumulated)*2>=total})
  }
  const wet = hours.filter(h=>m.snow.get(h)>0)
  const near = total>0 && wet.some(h=>Number.isFinite(m.temp.get(h)) && Math.abs(m.temp.get(h))<=1)
  const last = Math.max(...[...m.snow.keys()].filter(h=>valid(m.snow.get(h))))
  const reason = !hours.length?'No complete hours':!m.fresh?'Stale':!missing.length?'Complete':
    !Number.isFinite(last)?'No snow data':missing[0]<=last?'Gap':missing[0]>Math.max(...m.snow.keys())?'Beyond axis':'Tail missing'
  return {name:m.name,count,total,median,near,range,reason,first:missing[0],age:m.age}
}
function compare(a,b,hours=24) {
  const values = [a,b].filter(valid)
  if (values.length!==2) return {label:values.length?(valid(a)?'IFS':'HRDPS')+' only':'Insufficient coverage',pair:false,split:[]}
  const low=Math.min(a,b), high=Math.max(a,b), delta=sum([high,-low])
  const split=thresholds.filter(x=>low<x && x<=high)
  const relative=high?delta/high:0
  let label = high===0?'Both dry':low===0?'Dry vs snow':'Both expect snow'
  if (hours===24 && high>=5) label= low>=40?tiers[5]:low>=25?tiers[4]:low>=15?tiers[3]:
    high>=25?'Major powder possible':high>=15?'Powder day possible':high>=10?tiers[2]:tiers[1]
  return {pair:true,low,high,delta,relative,split,label,amount:delta>=5,large:high>=5 && delta*2>=high}
}
function analyze(models,s,e) {
  const rows=models.map(m=>read(m,s,e))
  const [a,b]=rows
  const agreement=compare(a.total,b.total,e-s)
  const timing=agreement.low>=5 && Math.abs(a.median-b.median)>=3
  return {s,e,rows,...agreement,timing,near:a.near||b.near}
}
function best(list,score) {
  return list.reduce((p,w)=>!p || score(w)>score(p)?w:p,null)
}
function outlook(models,now) {
  const {start,ends,from,opening}=windows(now)
  const at=(s,e)=>analyze(models,s,e)
  const remaining=at(from,opening)
  const future=ends.map(e=>at(Math.max(start,e-24),e))
  const complete=future.filter(w=>w.e-w.s===24)
  const matched=best(complete.filter(w=>w.pair),w=>w.low)
  const single=best(complete.filter(w=>!w.pair && w.rows[0].total!=null),w=>w.rows[0].total)
  const rolling=many(49,i=>at(start+i,start+i+24))
  const peak=best(rolling.filter(w=>w.rows.some(r=>r.total!=null)),w=>Math.max(...w.rows.map(r=>r.total??-1)))
  const unpaired=best(rolling.filter(w=>!w.pair && w.rows[0].total!=null),w=>w.rows[0].total)
  return {remaining,future,matched,single,peak,unpaired,pairs:rolling.filter(w=>w.pair).length,
    fixed:[24,48,72].map(n=>at(start,start+n))}
}
// Summaries retain signs per contiguous run. A mixed interval has no encoded orientation.
function classifyAir(coverage,features,fresh=true) {
  if (!fresh) return 'GFS stale'
  if (coverage?.state==='insufficient_coverage') return 'Insufficient coverage'
  if (!features || coverage?.state==='unavailable') return 'Forecast unavailable'
  if (features.length>1) return 'Multiple freezing levels'
  if (features.length) {
    const f=features[0]
    return f.method==='sampled_zero'?(f.lower_m===f.upper_m?'Sample at 0°C':'Layer at 0°C'):
      'Freezing level near '+Math.round(f.lower_m/10)*10+' m'
  }
  if (!coverage?.intervals?.length) return 'Sample signs unavailable'
  if (coverage.intervals.length>1) return 'Gaps in sampled air'
  return ({all_below_zero:'All samples below freezing',all_above_zero:'All samples above freezing'})[
    coverage.intervals[0].sampled_temperature_state] || 'Sample signs unavailable'
}
if (typeof module!=='undefined') module.exports={sum,tier,cm,thresholds,compare,read,analyze,windows,outlook,classifyAir,many,day,clock}
