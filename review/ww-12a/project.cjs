// Offline fixture projection. Follow tests/decision.test.cjs to exercise the pinned renderer.
const fs = require('node:fs');
const source = fs.readFileSync(__dirname + '/../../mountain_service/dashboard.js','utf8');
const code = source.slice(source.indexOf('  const date ='), source.indexOf('  function renderOpportunity'));
const {snowPlan, summitReport, clock, dateLabel} = require('node:vm').runInNewContext(
  code + '({snowPlan, summitReport, clock, dateLabel})');
const cases = JSON.parse(fs.readFileSync(0, 'utf8'));
const data = {};
for (const [name, {as_of, sources:s}] of Object.entries(cases)) {
  const now = Date.parse(as_of)/1000;
  const p = snowPlan(now, s.ifs.data.points.lodge, s.hrdps.data.points.lodge);
  const report = summitReport(s.whitewater, now);
  const night = p.finalHour || p.overnight;
  function period(w) {
    return {
      date:dateLabel(w.end).replace(',',''), start:clock(w.start), hours:w.hours,
      amount:w.range, models:w.totals.map(p.whole), type:w.category, single:w.single,
      phase:w.phase, gap:w.amount, timing:w.timing, split:w.split, partial:w===p.finalHour,
      cm:w.totals.map(v=>v==null?null:Number(p.exact(v))),
      temps:w.rows[0].range?.map(Math.round) ?? []
    };
  }
  const stations = s.whitewater_weather.data.stations;
  const air = s.freezing_profile.data;
  const display = at => clock(Date.parse(at)/1000);
  data[name] = {
    date:dateLabel(now), time:clock(now), report:report.state, label:report.label,
    updated:display(s.whitewater.data.report_updated_at), age:report.meta.split(' · ')[1],
    snow:['overnight','24h','base_depth'].map(k=>report.values?.[k] ?? '—'),
    night:period(night), storm:period(p.fixed[2]), days:p.days.map(w=>period(w.hours?w:p.finalHour)),
    best:p.days.indexOf(p.choice), opening:air.times.indexOf(night.end),
    contrasts:air.times.slice(0,49).map(at=>[s.ifs,s.hrdps].map(model=>{
      const {lodge,nelson} = model.data.points;
      const i = lodge.times.indexOf(at);
      return i<0 ? null : +(lodge.values.temperature_2m[i]-nelson.values.temperature_2m[i]).toFixed(1);
    })),
    stations:[s.nelson_cs.data,stations.lodge,stations.summit].map(x=>
      [x.temperature_c,display(x.valid_at),x.status==='stale']),
    // All examples have a continuous 1430–5560 m column or no samples.
    heights:air.crossings.slice(0,49).map((xs,i)=>xs.length?xs.map(x=>x.lower_m):
      !air.hourly_coverage[i]?.intervals.length?'missing':
      air.hourly_coverage[i].intervals[0].sampled_temperature_state==='all_above_zero'?'warm':'cold')
  };
}
process.stdout.write(JSON.stringify(data));
