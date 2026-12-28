const test=require('node:test')
const assert=require('node:assert/strict')
const {sum,tier,cm,thresholds,compare,read,analyze,windows,outlook,classifyAir,many,clock}=require('./engine')
const {Reads,Graphic}=require('./recovery')
function model(n=170){
  return {fresh:true,temp:new Map(),snow:new Map(many(n,i=>[i,i?0:99]))}
}
test('drift vs exact decimals',()=>{
  for(const n of thresholds){
    const terms=[n-1,...Array(10).fill(.1)]
    assert.equal(sum(terms),n)
    assert.equal(tier(sum(terms)),tier(n))
    for(const d of [.4,.01,1e-8,1e-12]){
      assert.equal(tier(n-d),tier(n)-1)
      assert.equal(cm(n-d),'<'+n)
      assert.equal(tier(n+d),tier(n))
    }
  }
  assert.ok([14,...Array(10).fill(.1)].reduce((a,b)=>a+b)<15)
  assert.equal(compare(sum([4,...Array(10).fill(.1)]),0).amount,true)
})
test('opening cutovers and historical elapsed hours',()=>{
  for(const [iso,expected] of [['2026-12-10T16:00-07:00',17],['2026-12-10T22:10-07:00',10],
    ['2026-12-11T00:00-07:00',9],['2026-12-11T06:15-07:00',2],['2026-12-11T08:00-07:00',1],
    ['2026-12-11T08:01-07:00',0],['2026-12-11T09:00-07:00',17],['2025-03-08T16:00-08:00',16],
    ['2025-11-01T16:00-07:00',18],['2026-03-07T16:00-08:00',16],['2026-10-31T16:00-07:00',17]]){
    const {opening,from}=windows(Date.parse(iso)/3600000)
    assert.equal(opening-from,expected,iso)
    assert.equal(clock(opening),'09:00')
  }
})
test('preceding hours, null, zero, gaps and seventh limit',()=>{
  const m=model()
  assert.equal(read(m,0,0).total,null)
  assert.equal(read(m,0,24).total,0)
  assert.equal(read(m,1,169).total,0)
  assert.equal(read(m,2,170).total,null)
  m.snow.delete(3)
  assert.equal(read(m,0,24).reason,'Gap')
  m.snow.set(169,null)
  assert.equal(read(m,145,169).reason,'Tail missing')
  assert.equal(read(m,145,169).total,null)
})
test('unmatched strongest storm includes null tail and interior holes',()=>{
  const a=model(), b=model(48)
  a.snow.set(24,20).set(47,20)
  for(let i=45;i<48;i++)b.snow.set(i,null)
  const result=outlook([a,b],0)
  assert.equal(result.unpaired.rows[0].total,40)
  assert.equal(result.unpaired.s,23)
  b.snow.delete(21)
  assert.equal(outlook([a,b],0).remaining.pair,true)
  b.snow.delete(15)
  assert.equal(outlook([a,b],0).remaining.pair,false)
})
test('rank by lower matched amount, earliest ties, retain imminent period',()=>{
  const a=model(), b=model()
  a.snow.set(12,18).set(28,10).set(45,15)
  b.snow.set(12,20).set(28,35).set(45,16)
  const w=outlook([a,b],8.5)
  assert.equal(w.remaining.low,18)
  assert.equal(w.matched.e,65)
  b.snow.set(45,10)
  assert.equal(outlook([a,b],8.5).matched.e,41)
})
test('threshold support and agreement heuristics',()=>{
  for(const [a,b,label] of [[15,20,'Powder day'],[10,30,'Major powder possible'],[14,16,'Powder day possible'],
    [25,35,'Major powder day'],[40,41,'Exceptional snowfall'],[10,12,'Powder watch'],[0,0,'Both dry']]){
    assert.equal(compare(a,b).label,label)
    assert.deepEqual(compare(a,b),compare(b,a))
  }
  assert.equal(compare(10,30).large,true)
  assert.deepEqual(compare(10,30).split,[15,25])
  assert.equal(compare(15,20,17).label,'Both expect snow')
  assert.equal(compare(0,null).label,'IFS only')
  assert.equal(compare(null,null).label,'Insufficient coverage')
})
test('timing and phase require actual support',()=>{
  const a=model(),b=model()
  a.snow.set(2,16);b.snow.set(9,16);b.temp.set(9,0)
  assert.equal(analyze([a,b],0,24).timing,true)
  assert.equal(analyze([a,b],0,24).near,true)
  b.fresh=false
  assert.equal(analyze([a,b],0,24).near,false)
  assert.equal(analyze([a,b],0,24).label,'IFS only')
})
test('sign, gaps, zero and stale precedence',()=>{
  const below={sampled_temperature_state:'all_below_zero'},above={sampled_temperature_state:'all_above_zero'}
  assert.match(classifyAir({intervals:[below]},[]),/below/)
  assert.match(classifyAir({intervals:[above]},[]),/above/)
  assert.match(classifyAir({intervals:[above,below]},[]),/Gaps/)
  assert.match(classifyAir({},[{method:'sampled_zero',lower_m:1400,upper_m:1800}]),/Layer/)
  assert.match(classifyAir({},[{},{}]),/Multiple/)
  assert.match(classifyAir({},[],false),/stale/)
  assert.match(classifyAir({},null),/unavailable/)
})
function deferred(){
  let resolve,reject
  const promise=new Promise((yes,no)=>{resolve=yes;reject=no})
  return {promise,resolve,reject}
}
test('old reply cannot cross hide, wake burst coalesces, no POST',async()=>{
  const jobs=[],ops=[]
  let now=0,last
  const r=new Reads(op=>{ops.push(op);jobs.push(deferred());return jobs.at(-1).promise},()=>now,v=>last=v)
  const first=r.wake()
  r.hide()
  now+=14400000
  const second=r.wake()
  r.wake();r.wake()
  jobs[1].resolve({status:200,asOf:now});await second
  r.wake()
  jobs[0].resolve({status:200,asOf:0});await first
  assert.equal(last.asOf,now)
  assert.deepEqual(ops,['weather','weather'])
})
test('outage, old cache, recovery and denial',async()=>{
  let now=100000,state
  const replies=[null,{status:503},{status:200,asOf:0},{status:200,asOf:103000},{status:403}]
  const r=new Reads(async()=>{const v=replies.shift();if(!v)throw Error();return v},()=>now,(_,s)=>state=s)
  for(const s of ['offline','offline','offline','ok','denied','denied']){
    await r.wake();assert.equal(state,s);now+=1000
  }
})
test('same-slot retry, correction and unchanged stamp on lease rollover',async()=>{
  let now=0,calls=0,paint
  const g=new Graphic(()=>now,async()=>{if(!calls++)throw Error();return calls},v=>paint=v)
  const m={path:'1.png',slot:1,modified:1,until:90000}
  await g.check(m);await g.check(m);assert.equal(calls,1);assert.equal(paint,null)
  now=15000;await g.check(m);assert.equal(paint,2)
  await g.check({...m,modified:2});assert.equal(paint,3)
  await g.check({...m,modified:2,until:100000});assert.equal(paint,4)
  await g.check(null);assert.equal(paint,null)
})
test('late decode, closure and expiry',async()=>{
  const jobs=[]
  let now=0,paint
  const g=new Graphic(()=>now,()=>{jobs.push(deferred());return jobs.at(-1).promise},v=>paint=v)
  const first=g.check({until:20}),second=g.check({until:40})
  jobs[1].resolve(2);await second;jobs[0].resolve(1);await first;assert.equal(paint,2)
  const third=g.check({until:60});g.clear();jobs[2].resolve(3);await third;assert.equal(paint,null)
  const fourth=g.check({until:80});now=90;jobs[3].resolve(4);await fourth;assert.equal(paint,null)
})
test('09 reference survives a missing seventh opening independently of temperature',()=>{
  const a=model(),b=model(48)
  // Historical winter UTC 17 is 09 Nelson. At 09 the next opening is +24.
  const w=outlook([a,b],17)
  assert.equal(w.future[0].e,41)
  assert.equal(w.future[0].e-w.future[0].s,24)
  assert.equal(w.future[6].e,185)
  assert.equal(w.future[6].rows[0].total,null)
  for(let h=162;h<=185;h++)a.temp.set(h,-5)
  assert.deepEqual(read(a,161,185).range,[-5,-5])
  a.temp.delete(171)
  assert.equal(read(a,161,185).range,null)
})
test('08:01 has no whole interval, future opportunities remain eligible',()=>{
  const a=model(),b=model(48)
  a.snow.set(17,9).set(18,20)
  b.snow.set(17,8).set(18,16)
  const w=outlook([a,b],16+1/60)
  assert.equal(w.remaining.s,w.remaining.e)
  assert.equal(w.remaining.rows[0].total,null)
  assert.equal(w.matched.low,16)
  assert.equal(w.matched.high,20)
  assert.equal(w.matched.e,41)
})
