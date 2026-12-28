// Test the exact shipped calculations. No production debug API or runtime dependency.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const vm = require('node:vm');
const source = readFileSync(join(__dirname, '../mountain_service/dashboard.js'), 'utf8');
const slice = (from, to) => source.slice(source.indexOf(from), source.indexOf(to));
const {snowPlan, verdict, airState} = vm.runInNewContext(
  slice('  const date =', '  function renderOpportunity') +
  slice('  function airState', '  function gfsDescription') + '({snowPlan, verdict, airState})',
  {levels: ['Normal', 'Fresh snow', 'Powder watch', 'Powder day', 'Major powder day', 'Exceptional snowfall']});
const h = 3600;
const at = clock => Date.parse('2027-01-16T'+clock+':00-07:00') / 1000;
const A = at('09:00');
function point(start, bins, n=170, available=n) {
  const times = Array.from({length:n}, (_, i) => start + h*i);
  return {times, values:{snowfall:times.map((t,i) => i >= available ? null : bins(t,i)), temperature_2m:times.map(()=>-6)}};
}
function amounts(a,b) {
  const series = list => point(A, (_,i)=>list[i-1] ?? 0);
  return snowPlan(A,series(a),series(b));
}

test('exact decimal thresholds, exponent notation, order and no rounded promotion', () => {
  for (const [tier, target] of [5,10,15,25,40].entries()) {
    for (const delta of [-0.01,-1e-8,0,1e-8,0.01]) {
      const values = [target-1, ...Array(9).fill(0.1), Number((0.1+delta).toFixed(8))];
      const p = amounts(values,[...values].reverse());
      assert.equal(p.tier(p.choice.low),tier+Number(delta>=0));
      assert.equal(p.choice.spread,0n);
      assert.equal(p.choice.range,(delta<0?'<':'')+target);
    }
    const p = amounts([target-1,0.9999999999999999],[target-1,0.99999999,1e-8]);
    assert.equal(p.tier(p.choice.low),tier);
    assert.equal(p.tier(p.choice.high),tier+1);
    assert.equal(p.choice.split[0],target);
  }
});

for (const [clock, hours, overnight] of [
  ['08:01',0,0], ['08:29',0,0], ['09:00',24,17], ['09:01',23,17],
  ['12:01',20,17], ['16:00',17,17], ['22:10',10,10], ['00:00',9,9],
]) test(clock+' · planning cutoff through numeric tail, exhaustion and interior gap', () => {
  const now = at(clock);
  const start = Math.floor(now/h)*h;
  const end = now < A && hours ? A : A+24*h;
  const event = t=>t===end ? 20 : 0;
  for (const usable of [40,43,48]) {
    const long = point(start,event);
    const short = point(start,event,48,usable);
    const p = snowPlan(now,long,short);
    assert.equal(p.days[0].hours,hours);
    assert.equal(p.overnight.hours,overnight);
    assert.equal(p.overnight.high,overnight ? p.cm(20) : null);
    assert.equal(p.choice.end,end);
    assert.equal(p.choice.low,p.cm(20));
    assert.equal(p.choice.hours,hours||24);
    assert.equal(verdict(p,p.choice).supported,hours===24 || hours===0);
    if (clock==='09:01') assert.equal(p.joint,null);
    const gap = (end-start)/h-1;
    short.values.snowfall[gap]=null;
    const broken = snowPlan(now,long,short);
    const missed = broken.days[hours ? 0 : 1];
    assert.equal(missed.single,'IFS');
    assert.equal(missed.rows[1].reason,'Gap');
    assert.equal(missed.rows[1].count,missed.hours-1);
    assert.equal(verdict(broken,missed).supported,false);
    assert.equal(broken.extended.high,broken.cm(20));
  }
});

test('distinguish occurrence, amount, phase and timing',()=>{
  for (const [a,b,kind,headline] of [
    [0,0,'strong','Dry outlook'], [0,1,'split','Light snow'], [7,8,'strong','Fresh snow'],
    [9,13,'moderate','Powder watch'], [10,30,'split','Major powder possible'],
    [15,20,'moderate','Powder day'], [15,30,'split','Powder day'],
    [25,40,'moderate','Major powder day'], [40,40,'strong','Exceptional snowfall'],
  ]) {
    const p = amounts([a],[b]);
    assert.equal(p.choice.category,kind);
    assert.equal(verdict(p,p.choice).headline,headline);
  }
  assert.equal(amounts([15],[0,0,0,15]).choice.timing,true);
  const warm = point(A,()=>1);
  warm.values.temperature_2m[4] = 0;
  assert.equal(snowPlan(A,warm,warm).choice.category,'moderate');
});

test('rank by joint floor, keep named single guidance and detect missing tail',()=>{
  const long = point(A,(_,i)=>i===1 ? 40 : i===25 ? 20 : 0);
  const short = point(A,(_,i)=>i===1 ? 5 : i===25 ? 16 : 0);
  assert.equal(snowPlan(A,long,short).choice.end,A+48*h);
  const limited = point(A,(_,i)=>i===1 ? 5 : 0,48,43);
  const p = snowPlan(A,long,limited);
  assert.equal(p.days[1].rows[1].reason,'Missing tail');
  assert.equal(p.days[1].single,'IFS');
  assert.equal(p.solo.end,A+48*h);
  assert.equal(verdict(p,p.choice).supported,false);
  assert.equal(snowPlan(A,undefined,short).choice.single,'HRDPS');
  assert.equal(snowPlan(A).choice,null);
  const late = snowPlan(A+2*h,long);
  assert.equal(late.days[6].high,late.cm(0));
  const aged = snowPlan(A,point(A-2*h,()=>0));
  assert.equal(aged.days[6].high,null);
  assert.equal(aged.days[6].rows[0].reason,'Beyond forecast');
});

test('unmatched rolling maximum includes shifted interior and trailing gaps',()=>{
  const long = point(A,(_,i)=>i===24 || i===47 ? 20 : 0);
  for (const n of [45,48]) {
    const short = point(A,()=>0,48,n);
    if (n===48) short.values.snowfall[31]=null;
    const p = snowPlan(A,long,short);
    assert.equal(p.extended.high,p.cm(40));
    assert.equal(p.extended.start,A+23*h);
    assert.equal(p.extended.end,A+47*h);
    assert.equal(p.potential.high,p.cm(40));
  }
});

test('cold, warm, gaps, layers, unavailable and unsampled observations',()=>{
  const band = {sample_count:5,sampled_temperature_state:'all_below_zero'};
  assert.match(airState([],{intervals:[band]}),/Below/);
  assert.match(airState([],{intervals:[band,band]}),/Gaps/);
  assert.match(airState([],{intervals:[{...band,sampled_temperature_state:'all_above_zero'}]}),/Above/);
  assert.match(airState(null,{state:'unavailable'}),/unavailable/);
  assert.match(airState([],{intervals:[]}),/Insufficient/);
  assert.match(airState([{lower_m:1500,upper_m:1700}]),/Layer/);
  assert.match(airState([{},{}]),/Multiple/);
});
