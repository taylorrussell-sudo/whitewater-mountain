// Test the exact shipped calculations. No production debug API or runtime dependency.
const {test} = require('node:test');
const assert = require('node:assert/strict');
const {readFileSync} = require('node:fs');
const {join} = require('node:path');
const vm = require('node:vm');
const source = readFileSync(join(__dirname, '../mountain_service/dashboard.js'), 'utf8');
const slice = (from, to) => source.slice(source.indexOf(from), source.indexOf(to));
const {snowPlan, verdict, airState, summitReport} = vm.runInNewContext(
  slice('  const date =', '  function renderOpportunity') +
  slice('  function airState', '  function gfsDescription') + '({snowPlan, verdict, airState, summitReport})',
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

function observed(view, stamp, total, status = 'fresh') {
  return summitReport({status, data: {report_updated_at: stamp, values: {'24h': total}}},
    Date.parse(view) / 1000);
}

test('report calendar follows Nelson midnight even when UTC has advanced', () => {
  const stamp = '2027-01-15T12:49:00Z'; // 05:49 local
  for (const [view, state] of [
    ['2027-01-16T05:55:00Z', 'current'],
    ['2027-01-16T06:59:59Z', 'current'],
    ['2027-01-16T07:00:00Z', 'previous'],
    ['2027-01-16T12:42:00Z', 'previous'],
  ]) {
    const report = observed(view, stamp, 22);
    assert.equal(report.state, state);
    assert.equal(report.values['24h'], 22);
  }
  const current = observed('2027-01-16T12:57:00Z', '2027-01-16T12:50:00Z', 0);
  assert.equal(current.state, 'current');
  assert.equal(current.values['24h'], 0);
  assert.match(current.meta, /7 min ago/);
});

test('month and year boundaries use local year, month and day, including historical Vancouver offsets', () => {
  for (const [day, next, offset] of [
    ['2027-01-31', '2027-02-01', '-07:00'],
    ['2026-12-31', '2027-01-01', '-07:00'],
    ['2025-12-31', '2026-01-01', '-08:00'],
    ['2024-02-29', '2024-03-01', '-08:00'],
  ]) {
    const stamp = day+'T05:49:00'+offset;
    assert.equal(observed(day+'T23:59:59'+offset, stamp, 15).state, 'current');
    assert.equal(observed(next+'T00:00:00'+offset, stamp, 15).state, 'previous');
  }
});

test('service eligibility is distinct from the date and amount of an earlier report', () => {
  const stamp = '2027-01-15T12:49:00Z';
  for (const snow of [0, 15, 22, 25, 40, null]) {
    const previous = observed('2027-01-16T18:49:00Z', stamp, snow);
    assert.equal(previous.state, 'previous');
    assert.equal(previous.label, 'Previous report · Fri Jan 15');
    assert.match(previous.meta, /05:49 · 30 h ago/);
    assert.equal(previous.values['24h'], snow);
    const expired = observed('2027-01-16T18:49:01Z', stamp, snow, 'stale');
    assert.equal(expired.state, 'stale');
    assert.equal(expired.values, undefined);
  }
});

test('missing, ambiguous, invalid and future times cannot qualify as a report', () => {
  const view = '2027-01-16T12:00:00Z';
  assert.equal(summitReport(undefined, Date.parse(view)/1000).state, 'unavailable');
  for (const stamp of [undefined, '', 0, '2027-01-16', '2027-01-16T10:00:00', '2027-02-29T00:00:00Z',
                        '2027-01-16T24:00:00Z', '2027-14-01T08:30:00Z', 'bad']) {
    const report = observed(view, stamp, 25);
    assert.equal(report.state, 'invalid');
    assert.equal(report.values, undefined);
  }
  assert.equal(observed(view, view, 0).state, 'current');
  assert.equal(observed(view, '2027-01-16T12:00:01Z', 15).state, 'future');
});

test('opening detail with neither model complete cannot say both expect snow', () => {
  const p = snowPlan(A);
  const w = p.days[0];
  assert.equal(w.hours, 24);
  assert.equal(w.category, 'missing');
  assert.equal(verdict(p,w).reason, 'No complete guidance');
  assert.equal(verdict(p,w).supported, false);
  const dry = amounts([], []);
  assert.equal(verdict(dry,dry.days[0]).reason, 'Both models dry');
});

test('display preserves trace, equal rounded endpoints and threshold splits', () => {
  for (const [a, b, expected] of [[0,0,'0'], [0,.01,'0–<1'], [.1,.9,'<1'], [1.1,1.4,'1'],
    [3.8,4.49,'4'], [4.99,5,'<5–5'], [14.95,15.1,'<15–15'], [25,39.99,'25–<40']]) {
    const p = amounts([a],[b]);
    assert.equal(p.days[0].range, expected);
    assert.equal(p.whole(null), '—');
  }
});

test('final hour is context only, never counted as future snow after 08:00', () => {
  const start = at('07:00');
  for (const delta of [-1, 0, 1, 300, 3599, 3600, 3601]) {
    const p = snowPlan(start+h+delta, ...[0,2.7].map(v=>point(start, t=>t===A?v:0)));
    const active = delta > 0 && delta < h;
    assert.equal(!!p.finalHour, active);
    assert.equal(p.overnight.end, delta < h ? A : A+24*h);
    assert.equal(p.overnight.range, delta <= 0 ? '0–3' : active ? '—' : '0');
    if (active) {
      assert.equal(p.finalHour.range, '0–3');
      assert.equal(p.finalHour.start, A-h);
      assert.equal(p.finalHour.end, A);
      assert.equal(p.fixed[0].range,'0');
      assert.notEqual(p.choice, p.finalHour);
    }
  }
});

const position = vm.runInNewContext(
  slice('  const date =', '  const rounded =') +
  slice('  function bulletinPosition', '  let turnTimer') + 'bulletinPosition');
const observedFormat = `Wednesday Night
Mostly cloudy with 10 cm of snow.
Thursday
Mostly cloudy with 0 to 1 cm of snow.
Friday
Additional forecast discussion.`;
const regional = (weather, issued_at='2026-12-30T15:00:00-07:00', timezone='America/Vancouver') => ({
  weather, issued_at, timezone, valid_until:new Date(Date.parse(issued_at)+48*h*1000).toISOString()
});

test('standalone headings, mixed punctuation and year rollover use Nelson dates', () => {
  const thu = Date.parse('2026-12-31T07:00:00Z');
  const r = regional(observedFormat);
  assert.equal(position(r,thu-1).cue,'Read in order');
  assert.equal(position(r,thu).index,2);
  assert.equal(position(r,thu).cue,'Thursday section');
  assert.equal(position(r,thu).boundary,thu+86400000);
  assert.equal(position(r,thu+86400000).index,4);
  for (const sep of [':',' —',' –',' -','.']) {
    const mixed = regional('Wednesday night'+sep+' Snow.\nThursday'+sep+'\nDry.\nFriday — Cloudy.');
    assert.equal(position(mixed,thu).index,1);
    assert.equal(position(mixed,thu+86400000).index,3);
  }
  const winter = regional('Tuesday Night\nCloud.\nWednesday\nSnow.', '2024-12-31T16:00:00-08:00');
  assert.equal(position(winter,Date.parse('2025-01-01T07:59Z')).index,0);
  assert.equal(position(winter,Date.parse('2025-01-01T08:00Z')).index,2);
});

test('only ordered explicit PT intervals can claim current or next', () => {
  const r = regional('Wednesday 15:00–Thursday 06:00 PT — Snow.\nThursday 07:00–18:00 PT — Clearing.');
  const end = Date.parse('2026-12-31T13:00Z');
  assert.equal(position(r,end-1).cue,'Current period');
  assert.equal(position(r,end).cue,'Next period');
  assert.equal(position(r,end+h*1000).index,1);
  assert.equal(position(r,end+h*1000).cue,'Current period');
  assert.equal(position(r,end+12*h*1000).cue,'Read in order');
  for (const weather of [r.weather.replace('07:00','05:00'),r.weather.replace('PT','ET'),
      'Wednesday Night\nThursday\nSnow.', 'Thursday: Snow.\nFriday: Cloud.',
      observedFormat+'\nThursday: Wind.', observedFormat.replace('Thursday','Friday'),
      observedFormat.replace('Friday','Sunday'), 'Except above treeline.\n'+observedFormat,
      observedFormat+'\nAll periods except the west.', 'Storm tonight.\nLater, mixed precipitation.',
      observedFormat.replace('Friday','Weekend'), 'Wednesday: Snow.\nThursday: As above.']) {
    assert.equal(position(regional(weather),end).cue,'Read in order',weather);
  }
  assert.equal(position({...r,timezone:'UTC'},end).cue,'Read in order');
});

test('trace to one has no spurious range or changes to exact totals', () => {
  for (const [a,b,expected] of [[0.6,1,'Up to 1'],[1,.2,'Up to 1'],[.9,1.1,'Trace to 1'],
      [0,1,'0–1'],[0,0,'0'],[.3,.4,'<1']]) {
    const p=amounts([a],[b]);
    assert.equal(p.days[0].range,expected);
    assert.equal(p.exact(p.days[0].totals[0]),String(a));
    assert.equal(p.exact(p.days[0].totals[1]),String(b));
  }
});
