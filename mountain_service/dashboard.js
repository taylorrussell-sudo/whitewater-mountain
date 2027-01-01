(() => {
  'use strict';

  document.title = 'Whitewater · Mountain Conditions';

  const date = value => new Date(typeof value === 'number' ? value * 1000 : value);
  const dateFormat = (timeZone, clock) => new Intl.DateTimeFormat('en-CA', {
    timeZone, month: 'short', day: 'numeric', ...(clock && {hour: 'numeric', minute: '2-digit'}),
  });
  const pacificChange = Date.parse('2026-03-08T10:00:00Z');
  const historicalTime = dateFormat('America/Vancouver', true);
  const pacificTime = dateFormat('Etc/GMT+7', true);
  const time = value => value == null ? '—'
    : (date(value) >= pacificChange ? pacificTime : historicalTime).format(date(value));
  const civilClock = timeZone => new Intl.DateTimeFormat('en-CA', {
    timeZone, calendar: 'gregory', year: 'numeric', month: 'numeric', day: 'numeric',
    hour: 'numeric', hourCycle: 'h23',
  });
  const historicalClock = civilClock('America/Vancouver');
  const pacificClock = civilClock('Etc/GMT+7');
  const civilParts = at => Object.fromEntries((at * 1000 >= pacificChange ? pacificClock : historicalClock)
    .formatToParts(date(at)).filter(part => part.type !== 'literal').map(part => [part.type, Number(part.value)]));
  const rounded = value => Number(value.toFixed(1));
  const units = (value, unit) => Number.isFinite(value) ? `${rounded(value)} ${unit}` : 'Unavailable';
  const temperature = value => Number.isFinite(value) ? fmt(rounded(value)) : 'Unavailable';
  const lower = value => value[0].toLowerCase() + value.slice(1);
  const rendered = new WeakMap();
  const escape = text => String(text).replace(/[&<>"']/g, char =>
    ({'&':'&amp;', '<':'&lt;', '>':'&gt;', '"':'&quot;', "'":'&#39;'})[char]);
  const link = (url, label) => url?.startsWith('https://')
    ? `<a href="${escape(url)}" target="_blank" rel="noopener noreferrer">${escape(label)}</a>`
    : escape(label);
  const credit = source => source
    ? `${link(source.link, source.credit)}${source.licence ? ' · ' + link(source.licence, 'Licence') : ''}` : '';
  const sourceStatus = source => ({
    fresh: 'Fresh', stale: 'Stale', unavailable: 'Unavailable', disabled: 'Collection disabled',
  })[source?.status] ?? 'Unavailable';
  const fresh = source => source?.status === 'fresh' ? source.data : null;
  const outcomes = {
    queued: 'Queued', checking: 'Checking…', updated: 'Check succeeded',
    failed: 'Check failed', backoff: 'Skipped · source backoff',
    provider_blocked: 'Skipped · provider blocked', provider_cooldown: 'Skipped · provider cooldown',
    provider_spacing: 'Skipped · provider request spacing',
    recently_checked: 'Skipped · recently checked', interrupted: 'Interrupted',
    weather_budget_exhausted: 'Skipped · daily weather budget used',
  };
  const sourceNames = {
    ifs: 'ECMWF IFS HRES', hrdps: 'Canadian HRDPS', nelson_cs: 'Nelson CS',
    freezing_profile: 'NOAA GFS', drivebc_whitewater: 'DriveBC', whitewater: 'Whitewater snow report', whitewater_weather: 'Whitewater weather', southridge: 'Southridge',
  };

  const html = (id, value) => {
    const element = $(id);
    if (rendered.get(element) !== value) {
      const expanded = new Set([...element.querySelectorAll('details[open]')].map(d => d.dataset.period));
      const summary = element.contains(document.activeElement) && document.activeElement.closest('details')?.dataset.period;
      const focused = element.contains(document.activeElement) ? document.activeElement.dataset.window : null;
      element.innerHTML = value;
      for (const detail of element.querySelectorAll('details')) {
        if (expanded.has(detail.dataset.period)) detail.open = true;
        if (summary && detail.dataset.period === summary) detail.querySelector('summary').focus({preventScroll:true});
      }
      if (focused) element.querySelector(`[data-window="${focused}"]`)?.focus({preventScroll:true});
      rendered.set(element, value);
    }
  };
  const text = (id, value) => {
    if ($(id).textContent !== value) $(id).textContent = value;
  };
  const row = (label, value) => `<div class="row"><span>${label}</span><strong>${value}</strong></div>`;
  const box = (label, value) => `<div><strong>${value}</strong><span>${label}</span></div>`;
  const hour = 3600;
  const timeSeries = (point, field) => new Map(
    (point?.times ?? []).map((at, index) => [at, point.values[field]?.[index]]));

  function nextValue(point, field, anchor) {
    for (const [at, value] of timeSeries(point, field)) {
      if (at >= anchor && Number.isFinite(value)) return {at, value};
    }
    return {};
  }

  const thresholds = [5, 10, 15, 25, 40];
  const sequence = (length, fn) => Array.from({length}, (_, i) => fn(i));
  const names = ['IFS', 'HRDPS'];
  const dateLabel = (at, long = false) => date(at).toLocaleDateString('en-US', {
    timeZone: date(at) >= pacificChange ? 'Etc/GMT+7' : 'America/Vancouver',
    weekday: long ? 'long' : 'short', month: 'short', day: 'numeric',
  });
  const clock = at => date(at).toLocaleTimeString('en-GB', {
    timeZone: date(at) >= pacificChange ? 'Etc/GMT+7' : 'America/Vancouver',
    hour: '2-digit', minute: '2-digit',
  });

  // Service freshness decides eligibility. The report's Nelson date separately
  // decides whether those numbers can describe today's ski conditions.
  function summitReport(source, asOf) {
    const data = source?.data;
    const unavailable = (reason, state = 'unavailable') => ({
      state, status: source?.status === 'disabled' ? 'Collection disabled' : 'Unavailable',
      label: reason, meta: 'No usable report',
    });
    if (!data) return unavailable('Report unavailable');
    const stamp = data.report_updated_at;
    // Only accept an explicit instant. Date.parse alone rolls Feb 30 into March
    // and interprets zone-less times in the viewing device's time zone.
    const iso = /^(\d{4}-\d{2}-\d{2})T(?:[01]\d|2[0-3]):[0-5]\d(?::[0-5]\d(?:\.\d+)?)?(?:Z|[+-]\d{2}:\d{2})$/;
    const match = typeof stamp === 'string' && iso.exec(stamp);
    const at = match ? Date.parse(stamp) / 1000 : NaN;
    if (!Number.isFinite(at) || !Number.isFinite(asOf)
        || new Date(match[1]).toISOString().slice(0, 10) !== match[1]) {
      return unavailable('Invalid report time', 'invalid');
    }
    if (at > asOf) return unavailable('Future report time', 'future');
    const minutes = Math.floor((asOf - at) / 60);
    const age = minutes >= 60 ? Math.floor(minutes / 60)+' h ago' : minutes ? minutes+' min ago' : 'Just now';
    const updated = `Updated ${time(at)} · ${age}`;
    if (source.status === 'stale') {
      return {state: 'stale', status: 'Stale', label: 'Stale report', meta: updated+' · Stale'};
    }
    if (!fresh(source) || !data.values) return unavailable('Report unavailable');
    const day = civilParts(at);
    const today = civilParts(asOf);
    if (day.year !== today.year || day.month !== today.month || day.day !== today.day) {
      return {state: 'previous', status: 'Previous report', values: data.values,
        label: 'Previous report · '+dateLabel(at).replace(',', ''),
        meta: `Updated ${clock(at)} · ${age} · Awaiting today’s report`};
    }
    return {state: 'current', status: 'Fresh', values: data.values,
      label: 'Reported · Last 24 h', meta: updated+' · Fresh'};
  }

  // Expand the shortest round-trip decimal representation once per hourly bin.
  // Use a shared integer scale through sums, ties, thresholds and spread flags.
  function decimal(value) {
    if (!Number.isFinite(value) || value < 0) return null;
    const [digits, exponent = 0] = String(value).split('e');
    const places = (digits.split('.')[1]?.length ?? 0) - Number(exponent);
    return {digits: BigInt(digits.replace('.', '')), places};
  }

  function snowPlan(asOf, lodge, shortPoint) {
    const points = [lodge, shortPoint];
    const raw = points.map(point => (point?.values.snowfall ?? []).map(decimal));
    const scale = Math.max(0, ...raw.flat().map(value => value?.places ?? 0));
    const unit = 10n ** BigInt(scale);
    const cm = value => BigInt(value) * unit;
    const exact = value => {
      if (value == null) return '—';
      const digits = String(value).padStart(scale + 1, '0');
      return scale ? (digits.slice(0, -scale) + '.' + digits.slice(-scale)).replace(/\.?0+$/, '') : digits;
    };
    const tier = value => thresholds.filter(x => value >= cm(x)).length;
    const whole = value => {
      if (value == null) return '—';
      if (value > 0n && value < unit) return '<1';
      const nearest = (value + unit / 2n) / unit;
      return (tier(nearest * unit) > tier(value) ? '<' : '') + nearest;
    };
    const fields = points.map((point, i) => {
      const bins = new Map();
      (point?.times ?? []).forEach((at, j) => {
        const v = raw[i][j];
        bins.set(at, v ? v.digits * 10n ** BigInt(scale - v.places) : null);
      });
      const last = [...bins].reverse().find(([, v]) => v != null)?.[0];
      return {bins, last, air: timeSeries(point, 'temperature_2m')};
    });
    function period(start, end, label = '') {
      const hours = (end - start) / hour;
      const ends = sequence(hours, i => start + (i + 1) * hour);
      const rows = fields.map(({bins, air, last}) => {
        const missing = ends.filter(at => bins.get(at) == null);
        const temps = ends.map(at => air.get(at));
        const range = hours && temps.every(Number.isFinite) ? [Math.min(...temps), Math.max(...temps)] : null;
        const total = hours && !missing.length ? ends.reduce((n, at) => n + bins.get(at), 0n) : null;
        let subtotal = 0n;
        const half = total > 0n ? ends.find(at => (subtotal += bins.get(at)) * 2n >= total) : null;
        const wet = total > 0n ? ends.filter(at => bins.get(at) > 0n) : [];
        const near = wet.some(at => Number.isFinite(air.get(at)) && Math.abs(air.get(at)) <= 1);
        const unknownAir = wet.some(at => !Number.isFinite(air.get(at)));
        const first = missing[0];
        const reason = first == null ? '' : last == null ? 'No usable snow hours'
          : first <= last ? 'Gap' : bins.has(first) ? 'Missing tail' : 'Beyond forecast';
        return {total, range, half, near, unknownAir, reason, first, last, count: hours - missing.length};
      });
      const totals = rows.map(r => r.total);
      const available = totals.filter(x => x != null);
      const pair = available.length === 2;
      const high = available.length ? available.reduce((a,b) => a > b ? a : b) : null;
      const low = pair ? totals.reduce((a,b) => a < b ? a : b) : null;
      const spread = pair ? high - low : null;
      const split = thresholds.filter(x => pair && low < cm(x) && high >= cm(x));
      const timing = pair && low >= cm(5) && Math.abs(rows[0].half - rows[1].half) >= 3 * hour;
      const phase = rows.some(r => r.near);
      const large = pair && high >= cm(5) && spread * 2n >= high;
      const amount = pair && spread >= cm(5);
      const single = available.length === 1 ? names[totals[0] == null ? 1 : 0] : '';
      const category = !pair ? single ? 'single' : 'missing'
        : split.includes(15) || large || (low === 0n && high > 0n) ? 'split'
        : split.length || amount || timing || phase || rows.some(r => r.unknownAir) ? 'moderate' : 'strong';
      const endpoints = pair && whole(low) !== whole(high);
      // Only say "up to" when the exact upper bound really is one.
      const traceToOne = endpoints && whole(low) === '<1' && whole(high) === '1';
      const display = traceToOne ? (high === unit ? 'Up to 1' : 'Trace to 1')
        : endpoints ? whole(low)+'–'+whole(high) : whole(high);
      return {label, start, end, hours, rows, totals, pair, low, high, single, split, spread, timing,
        phase, large, amount, category, range: display};
    }

    const local = civilParts(asOf);
    const civilHour = (offset, target) => {
      const noon = Date.UTC(local.year, local.month - 1, local.day + offset, 12) / 1000;
      return noon + (target - civilParts(noon).hour) * hour;
    };
    const offset = local.hour < 9 ? 0 : 1;
    const boundary = Math.ceil(asOf / hour) * hour;
    const opening = civilHour(offset, 9);
    const overnight = period(Math.max(civilHour(offset - 1, 16), boundary), opening, 'New snow by 9 a.m.');
    const days = sequence(7, i => {
      const end = civilHour(offset + i, 9);
      return period(Math.max(boundary, end - 24 * hour), end);
    });
    const fixed = [24, 48, 72].map(n => period(boundary, boundary + n * hour, `Next ${n} h`));
    const rolling = sequence(49, i => period(boundary + i * hour, boundary + (i + 24) * hour));
    const best = (list, key) => list.reduce((winner, w) =>
      w[key] != null && (!winner || w[key] > winner[key]) ? w : winner, null);
    const paired = rolling.filter(w => w.pair);
    const potential = best(rolling, 'high');
    const extended = best(rolling.filter(w => w.single === 'IFS'), 'high');
    const complete = days.filter(w => w.hours === 24);
    const joint = best(complete, 'low');
    const solo = best(complete.filter(w => w.single), 'high');
    const next = days[0];
    // A shorter next morning can compete for attention, never for the full-day badge.
    // Preserve a stronger later joint event. Never substitute a distant solo maximum
    // for meaningful paired next-opening snow after the 09:00 boundary.
    const significant = next.hours < 24 && next.high >= cm(5);
    const preferNext = significant && (!joint || (next.pair && next.low >= joint.low)
      || (next.high >= cm(15) && joint.low < cm(15)));
    const betterSolo = solo?.high >= cm(15) && (!joint || joint.high < cm(10));
    const choice = preferNext ? next : betterSolo ? solo : joint
      || (next.pair && (!solo || solo.high < cm(5)) ? next : solo)
      || (next.high != null ? next : null);
    return {asOf, days, overnight, fixed, joint, solo, choice, potential, extended, pairs: paired.length,
      peak: best(paired, 'high') || potential, exact, whole, tier, cm,
      finalHour: overnight.hours ? null : period(opening - hour, opening)};
  }

  const agreementLabels = {
    strong: ['✓', 'Strong agreement'], moderate: ['≈', 'Moderate agreement'],
    split: ['⇄', 'Models split'], single: ['◐', 'Single model'], missing: ['?', 'Insufficient data'],
  };
  function agreement(w) {
    const [icon, label] = agreementLabels[w.category];
    return `<span class="agreement ${w.category}"><span aria-hidden="true">${icon}</span> ${label}${w.single ? ' · '+w.single+' only' : ''}</span>`;
  }
  const modelAmounts = (p, w) => w.totals.map((v, i) =>
    names[i] + ' ' + (v == null ? '—' : escape(p.whole(v)) + '&nbsp;cm')).join(' · ');
  const interval = w => `${time(w.start)} – ${time(w.end)}`;
  const briefInterval = w => `${dateLabel(w.start)} ${clock(w.start)} – ${dateLabel(w.end)} ${clock(w.end)}`;

  function verdict(p, w) {
    if (w?.high == null) return {headline: 'Forecast unavailable', reason: 'No complete guidance', supported: false};
    const full = w.hours === 24;
    const jointTier = w.pair ? p.tier(w.low) : 0;
    const upper = p.tier(w.high);
    const supported = full && jointTier >= 3;
    const headline = supported ? levels[jointTier] : upper >= 5 ? 'Exceptional snow possible'
      : upper >= 4 ? 'Major powder possible' : upper >= 3 ? 'Powder day possible'
      : upper >= 2 ? 'Powder watch' : upper >= 1 ? 'Fresh snow' : w.high === 0n ? 'Dry outlook' : 'Light snow';
    const reason = w.single ? 'Only '+w.single+' covers this period'
      : w.split.includes(15) ? 'Models disagree on powder potential'
      : supported ? 'Both models support powder' + (w.amount || w.large ? ' · Amounts differ' : '')
      : !full && jointTier >= 3 ? 'Both reach 15 cm in the hours left'
      : w.high === 0n ? 'Both models dry' : w.low === 0n ? 'Dry versus snow' : 'Both expect snow';
    return {headline, reason, supported};
  }

  function renderOpportunity(p) {
    const w = p?.choice;
    const {supported, headline} = verdict(p, w);
    $('opportunity').classList.toggle('joint', supported);
    text('opportunity-headline', !w ? 'No covered opening' : w.single ? w.single+' only · Possible'
      : supported ? headline : w.category === 'split' ? 'Models split'
      : w.hours < 24 ? 'Next '+w.hours+' h' : 'Best opening');
    text('opportunity-date', w ? dateLabel(w.end).replace(',', '')+' · '+w.range+' cm' : '—');
  }

  function renderPowder(summit, p) {
    const w = p?.peak;
    html('powdercards', `<div class="powderpair">${powderMetric(summit.values?.['24h'], summit.label, false, summit.state)}
      <div class="powder pred" data-level="0">
        <span>${!w ? 'Rolling 24 h' : w.pair ? 'Best rolling 24 h · Both models' : 'Best rolling 24 h · One model'}</span>
        <strong class="${w?.range.length > 5 ? 'wide-range' : ''}">${w ? escape(w.range) + '&nbsp;<small>cm</small>' : 'Unavailable'}</strong>
        <span>${w ? modelAmounts(p, w) : 'No complete guidance'}</span>
        ${w ? agreement(w) : ''}
      </div></div>`);
    text('timing', w ? 'Lodge · '+interval(w) : 'No complete 24-hour forecast.');
    const extended = p?.extended;
    text('extended-powder', extended
      ? `Extended outlook · IFS only · ${p.whole(extended.high)} cm · ${interval(extended)}` : '');
  }

  // Display only. The in-progress bin never enters future-hour rankings.
  const displayedPeriod = (p, w) => w.hours ? w : p.finalHour;

  function weekMarkup(p, compact=false) {
    if (!p) return '<p>Forecast unavailable</p>';
    const days = p.days.map(w => displayedPeriod(p, w));
    const peak = Math.max(...days.map(w => Number(p.exact(w.high ?? 0n))));
    const step = peak <= 5 ? 1 : peak <= 25 ? 5 : 10;
    const max = Math.max(1, step * Math.ceil(peak / step));
    const guide = max >= 15 ? `style="--guide:${1500/max}%"` : '';
    const legend = `<span class="model-key"><b>■ IFS</b> <b>■ HRDPS</b>
      0–${max} cm · ${max >= 15 ? '┄ 15 cm' : '15 cm above scale'}</span>`;
    const columns = days.map((w, i) => {
      const temps = w.rows[0].range?.map(t => Math.round(t)+'°');
      const [weekday, date] = dateLabel(w.end).split(', ');
      const active = w === p.finalHour;
      const best = p.choice === w;
      const bars = w.totals.map((total, j) => total == null ? '' :
        `<i class="model-${j}" style="height:${100 * Number(p.exact(total)) / max}%"></i>`).join('');
      const coverage = active ? '8–9' : w.hours+'h';
      const description = [best && 'Preferred opening', dateLabel(w.end), active && 'Full 08:00–09:00 hour in progress',
        w.hours+' h', ...w.totals.map((v, j) => names[j]+' '+(v == null ? 'missing' : p.whole(v)+' cm')),
        temps ? 'IFS low and high '+temps.join(' / ') : 'IFS temperatures missing'].filter(Boolean).join(', ');
      if (compact) return `<button class="day${best?' best':''}" data-window="${i}" aria-label="${escape(description)}">
        <b>${weekday}</b><span>${date}</span>
        ${w.totals.map(v => '<strong>'+escape(p.whole(v))+'</strong>').join('')}
        <span class="bars">${bars}${guide ? `<u style="bottom:${1500/max}%"></u>` : ''}</span>
        <span class="temps">${temps ? temps.map(t=>'<span>'+t+'</span>').join('<i> / </i>') : '—'}</span>
        <span>${coverage}</span></button>`;
      return `<button class="opening-day${best ? ' best' : ''}" data-window="${i}" aria-label="${escape(description)}">
        <b>${weekday}</b><small class="day-date">${date.split(' ').map(x => '<span>'+x+'</span>').join(' ')}</small>
        <strong class="day-range">${escape(w.range)}</strong>
        <strong class="day-models">${w.totals.map(v => `<span>${escape(p.whole(v))}</span>`).join('')}</strong>
        <span class="day-bars${guide ? ' guided' : ''}" ${guide}>${bars}</span>
        <small class="day-temps">${temps ? temps.map(x => '<span>'+x+'</span>').join('<i> / </i>') : '—'}</small>
        <small>${coverage}<span class="day-range">${w.single ? ' '+w.single : ''}</span></small>
      </button>`;
    }).join('');
    if (compact) return `<div class="legend"><b>IFS</b><b>HRDPS</b><span>0–${max} cm · ${guide?'┄ 15 cm':'15 above scale'}</span></div>
      <div class="days">${columns}</div>
      <div class="chartnote">${p.finalHour?'08–09 full hour in progress':'First '+days[0].hours+' h, then 24 h'} · — missing</div>`;
    return legend + columns + (p.finalHour ? '<small class="week-note">8–9 a.m. in progress · Full hour shown</small>' : '');
  }

  let selectedWindow, plan, modelSources;
  function snowEvidence(p, w, title) {
    if (!w) return '';
    const active = !w.hours;
    if (active) {
      w = p.finalHour;
      title = 'Full hour · 08:00–09:00';
    }
    const rows = w.rows.map((r, i) => {
      const source = modelSources[i];
      return `<div><strong>${i ? 'HRDPS' : 'ECMWF IFS'} · ${r.total == null ? '—' : escape(p.whole(r.total))+'&nbsp;cm'}</strong>
        <p>${r.half ? "Half by "+time(r.half) : r.total === 0n ? "Dry" : "Timing unavailable"}</p>
        <details data-period="${w.start}-${w.end}-${i}"><summary>Coverage and source</summary><p>${sourceStatus(source)} · Retrieved ${time(source?.last_success_at)}</p>
        <p>Last snow hour ${time(r.last)}</p>
        <p>${r.count}/${w.hours} hours ${r.first ? ' · '+r.reason+' at '+time(r.first) : ''}
        </p></details></div>`;
    }).join('');
    const flags = [w.timing && 'Snow timing differs by at least 3 hours',
      w.phase && 'Air near freezing during modeled snow. Phase uncertain',
      w.rows.some(r => r.unknownAir) && 'Air temperature incomplete during snow'].filter(Boolean);
    const relative = w.high > 0n && w.pair ? Number((w.spread * 100n + w.high / 2n) / w.high) / 100 : 0;
    return `<section class="evidence">
      <h3>${title} · ${w.high == null ? "Unavailable" : escape(w.range)+"&nbsp;cm"}</h3>
      <p>${interval(w)} · ${w.hours} h · ${active ? 'Hour in progress · Remaining snow unknown' : 'Starts in '+rounded((w.start - p.asOf) / hour)+' h'}</p>
      ${w.hours === 24 ? `<p>${verdict(p,w).reason}</p>` : ''}
      <div class="evidence-pair">${rows}</div>
      <p>${agreement(w)} ${w.pair ? ' · '+escape(p.whole(w.spread))+'&nbsp;cm apart · Relative gap '+relative : ''}</p>
      ${w.pair ? `<p>${w.low === 0n ? (w.high ? 'Dry versus snow' : 'Both dry') : 'Both expect snow'}.
        ${w.split.length ? 'Models differ at '+w.split.join(', ')+' cm.' : 'Same snowfall thresholds reached.'}
        ${w.low >= p.cm(15) ? 'Both reach 15 cm.' : ''}
        ${w.split.includes(25) ? 'Only '+names[w.totals.indexOf(w.high)]+' reaches 25 cm.' : ''} ${w.amount ? 'Amount differs by at least 5 cm.' : ''}</p>` : ''}
      ${flags.length ? '<p class="snow-disagreement">'+flags.join(' · ')+'</p>' : ''}
    </section>`;
  }
  function selectedOpening(p) {
    return selectedWindow === 'night' ? p.overnight
      : p.days.find(w => w.end === selectedWindow) || p.choice || p.overnight;
  }

  function updateEvidence() {
    const p = plan;
    if (!p) return html('snow-evidence', '<p>Weather unavailable</p>');
    const chosen = selectedOpening(p);
    const sections = [[chosen, chosen === p.overnight ? 'Overnight hours left'
      : 'Opening · '+(chosen ? dateLabel(chosen.end) : 'Unavailable')],
      [p.overnight, 'Overnight hours left'], [p.days[0], 'Next opening · All hours left'],
      [p.joint, 'Best full 24 h · Both models'], [p.solo, 'Strongest single-model opening'],
      [p.peak, p.peak?.pair ? 'Best rolling 24 h · Both models' : 'Best rolling 24 h · One model'],
      ...p.fixed.map(w => [w, w.label]), [p.potential, 'Highest rolling 24 h · Either model']];
    const seen = new Set();
    const list = sections.filter(([w]) => {
      if (!w) return false;
      const key = w.start+':'+w.end;
      if (seen.has(key)) return false;
      seen.add(key);
      return true;
    });
    html('snow-evidence', list.map(([w, label], i) => {
      const body = snowEvidence(p, w, label);
      if (!i) return body + '<button type="button" class="text-button" data-open-detail="expert-detail">Expert weather · Check coverage →</button>';
      const shown = displayedPeriod(p, w);
      const amount = shown.high == null ? 'Unavailable' : escape(shown.range)+'&nbsp;cm';
      const heading = w.hours ? label : '8–9 a.m. · Full hour in progress';
      return `<details data-period="${shown.start}-${shown.end}"><summary>${heading} · ${amount}
        ${shown.single ? ' · '+shown.single+' only' : ''}</summary>${body}</details>`;
    }).join('')
      + `<details data-period="rolling"><summary>Rolling coverage and individual peak</summary>
        <p>${p.pairs}/49 complete rolling pairs. Highest individual 24 h ·
        ${p.potential ? interval(p.potential)+' · '+modelAmounts(p, p.potential) : 'unavailable'}.</p></details>`);
  }
  document.addEventListener('click', event => {
    if (event.target.closest('#forecast [data-open-detail="snow-detail"]')) {
      selectedWindow = undefined;
      updateEvidence();
    }
    const button = event.target.closest('[data-window]');
    if (!button || !plan) return;
    const key = button.dataset.window;
    selectedWindow = key === 'best' ? plan.choice?.end : key === 'night' ? 'night' : plan.days[Number(key)]?.end;
    updateEvidence();
    if (!$('snow-detail').open) $('snow-detail').showModal();
    $('snow-evidence').scrollIntoView({block: 'start'});
    $('snow-evidence').focus({preventScroll:true});
  });

  function inversion(source, anchor) {
    const model = fresh(source);
    const lodge = timeSeries(model?.points.lodge, 'temperature_2m');
    const valley = timeSeries(model?.points.nelson, 'temperature_2m');
    const samples = [...lodge].filter(([at]) => at >= anchor && at <= anchor + 48 * hour).map(([at, value]) =>
      stationSamples('forecast', at / hour, valley.get(at), value));
    return forecastInversion(samples, 1);
  }

  function renderLiveInversion(ifs, hrdps, anchor, measured) {
    const forecast = inversion(ifs, anchor);
    const shortRange = inversion(hrdps, anchor);
    const panel = $('inversion-timing');
    const context = $('inversion-ski-context');
    const range = bounds => bounds ? bounds.map(at => time(at * hour)).join(' – ') : 'unavailable';
    const validTime = pair => pair ? `Peak · ${time(pair.hour * hour)}` : null;
    const primary = forecast.pair;
    const label = (model, pair) => model+' forecast'+(pair ? ' · '+validTime(pair) : '');
    const signals = [['Observed', measured], [label('IFS', primary), primary]];
    html('forecast-inversion', inversionBrief([...signals, [label('HRDPS', shortRange.pair), shortRange.pair]]));
    html('temperature-plot', temperaturePlot(measured, primary));
    html('inversion-comparison',
      inversionIndicator(measured, false, {source: 'Nelson CS / Lodge', validTime: measured?.validTime}) +
      inversionIndicator(primary, true, {source: 'IFS HRES', validTime: validTime(primary)}) +
      inversionIndicator(shortRange.pair, true, {source: 'HRDPS', validTime: validTime(shortRange.pair)}));
    panel.hidden = !(primary?.delta > 0);
    const duration = forecast.duration ? `${forecast.duration.join('–')} h` : 'unavailable';
    text('inversion-timing', panel.hidden ? '' :
      `IFS onset ${range(forecast.onset)} · Dissipation ${range(forecast.dissipation)} · Duration ${duration}`);
    const ski = [
      ['Observed', inversionSkiContext(measured, null, 'observed')],
      ['IFS', inversionSkiContext(primary, null, 'forecast')],
    ].filter(([, detail]) => detail);
    context.hidden = !ski.length;
    html('inversion-ski-context', ski.map(([label, detail]) => `<p>${label} · ${detail.thermal} ${detail.skyNote}</p>`).join(''));
  }

  const temperatureReading = reading => ['fresh', 'stale', 'time_mismatch'].includes(reading?.status) &&
    Number.isFinite(reading.temperature_c) ? reading : null;

  function airState(crossings, diagnostics) {
    if (crossings == null) return diagnostics?.state === 'unavailable' ? 'Forecast unavailable' : 'Insufficient coverage';
    if (crossings.length > 1) return 'Multiple freezing layers';
    if (crossings.length) return crossings[0].lower_m === crossings[0].upper_m ? 'Freezing level' : 'Layer at 0°C';
    const intervals = diagnostics?.intervals;
    if (!intervals) return 'No crossing in sampled layers';
    if (intervals.length > 1) return 'Gaps between sampled layers';
    if (!(intervals[0]?.sample_count >= 2)) return 'Insufficient coverage';
    return {all_above_zero: 'Above freezing at all samples',
      all_below_zero: 'Below freezing at all samples'}[intervals[0].sampled_temperature_state]
      || 'No crossing in sampled layers';
  }

  function gfsDescription(crossings, diagnostics, brief = false) {
    const state = airState(crossings, diagnostics);
    if (!crossings?.length) return state;
    return brief && crossings.length > 3 ? `${state} · ${crossings.length} levels or layers`
      : `${state} · ${crossingsText(crossings, brief)}`;
  }

  let airMode = 'now', selectedAt, airContext;
  const airControls = `<div class="air-choices" role="group" aria-label="Mountain air forecast">
    <button data-air="now">Now</button><button data-air="opening">Next opening</button>
    <button data-air="timeline">Next 48 h</button></div>`;
  for (const id of ['air-controls', 'air-options']) html(id, airControls);
  document.addEventListener('click', event => {
    const choice = event.target.closest('[data-air]');
    if (!choice || !airContext) return;
    airMode = choice.dataset.air;
    selectedAt = null;
    drawAir();
  });
  for (const id of ['overview-hour','air-slider']) $(id).addEventListener('input', event => {
    airMode = 'timeline';
    selectedAt = airContext.now + Number(event.target.value) * hour;
    drawAir();
  });
  function renderFreezing(source, now, ifs, hrdps) {
    airContext = {source, now, ifs, hrdps};
    drawAir();
  }

  function drawAir() {
    const {source, now, ifs, hrdps} = airContext;
    if (!Number.isFinite(now) || selectedAt < now || selectedAt > now + 48 * hour) selectedAt = null;
    const anchor = airMode === 'opening' ? plan?.days[0].end : selectedAt ?? now;
    for (const button of document.querySelectorAll('[data-air]')) {
      button.setAttribute('aria-pressed', String(button.dataset.air === airMode));
    }
    const series = fresh(source);
    const slider = $('air-slider');
    slider.disabled = !Number.isFinite(now);
    slider.value = slider.disabled ? 0 : (anchor - now) / hour;
    if (slider.disabled) slider.setAttribute('aria-valuetext', 'Unavailable');
    const contrasts = [ifs, hrdps].map((model, i) => {
      const points = fresh(model)?.points;
      const temps = ['lodge','nelson'].map(site => timeSeries(points?.[site], 'temperature_2m').get(anchor));
      return names[i]+' '+(temps.every(Number.isFinite) ? temperature(temps[0] - temps[1]) : '—');
    });
    const control = $('overview-hour');
    control.hidden = airMode !== 'timeline';
    control.disabled = slider.disabled;
    control.value = slider.value;
    text('air-time', slider.disabled ? 'Unavailable' : `${time(anchor)} · Lodge minus Nelson · ${contrasts.join(' · ')}`);
    html('air-timeline', sequence(49, i => {
      const at = now + i * hour;
      const j = series?.times.indexOf(at);
      const state = airState(series?.crossings[j], series?.hourly_coverage?.[j]);
      const band = state.startsWith('Below') ? 'cold' : state.startsWith('Above') ? 'warm'
        : state.startsWith('Multiple') ? 'many' : series?.crossings[j]?.length ? 'zero' : '';
      return `<i class="${band}${at === anchor ? ' chosen' : ''}"></i>`;
    }).join(''));
    renderAirHour(source, anchor, now, contrasts);
    control.setAttribute('aria-valuetext', slider.getAttribute('aria-valuetext'));
  }

  function gfsCoverage(diagnostics) {
    if (!diagnostics) return 'Coverage details unavailable';
    if (diagnostics.reason === 'non_monotonic_heights') return 'Non-monotonic model heights';
    if (diagnostics.state === 'unavailable') return 'No model samples for this hour';
    if (!diagnostics.intervals.length) return 'No usable above-terrain samples';
    const signs = {all_above_zero: 'above 0°C', all_below_zero: 'below 0°C', contains_zero_or_mixed: 'mixed or 0°C'};
    return diagnostics.intervals.map(interval => interval.sample_count === 1
      ? `${elevationText(interval.lower_m)} (isolated)`
      : `${elevationText(interval.lower_m)}–${elevationText(interval.upper_m)} · ${interval.sample_count} samples · ${signs[interval.sampled_temperature_state]}`).join('<br>');
  }

  function coverageStrip(diagnostics, crossings) {
    const intervals = diagnostics?.intervals ?? [];
    if (!intervals.length) return '';
    const lower = intervals[0].lower_m;
    const upper = intervals.at(-1).upper_m;
    if (upper <= lower) return '';
    const mark = ({lower_m, upper_m}, cls) => {
      const left = Math.max(0, 100 * (lower_m - lower) / (upper - lower));
      const right = Math.min(100, 100 * (upper_m - lower) / (upper - lower));
      return `<span class="${cls}" style="left:min(${left}%, calc(100% - 3px));width:${Math.max(0, right - left)}%"></span>`;
    };
    return `<div aria-hidden="true"><div class="coverage-strip">
      ${intervals.map(interval => mark(interval, 'coverage-interval')).join('')}
      ${(crossings ?? []).map(crossing => mark(crossing, 'coverage-crossing')).join('')}
      </div><div class="coverage-axis"><span>${elevationText(lower)}</span><span>${elevationText(upper)}</span></div></div>`;
  }

  function mountainProfile(crossings, intervals, bottom, state) {
    const {min,max} = profileRange;
    const y = m => 149-(Math.min(max,Math.max(min,m))-535)*0.083;
    const gaps = [...intervals,{lower_m:max}].map(({lower_m}, i) => {
      const height = y(i ? intervals[i-1].upper_m : min)-y(lower_m);
      return height>0 ? `<rect y="${y(lower_m)}" width="520" height="${height}" fill="url(#hatch)"/>` : '';
    });
    const levels = (crossings || []).map(({lower_m:a,upper_m:b}) => {
      const off = (b>max ? '<path class="above" d="M501 9l6 -6 6 6"/>' : '')
        + (a<min ? '<path class="below" d="M501 154l6 6 6 -6"/>' : '');
      if (a>max || b<min) return off;
      const band = a!==b ? `<rect class="freeze-layer" y="${y(b)}" height="${y(a)-y(b)}" width="520"/>` : '';
      return off+band+`<path class="freeze" d="M0 ${y(a)}h520${band?' M0 '+y(b)+'h520':''}"/>`;
    });
    const marks = [[26,535,'Nelson 535 m',36,155],[152,936,'Nordic 936 m',162,132],
    [301,1630,'Lodge 1,630 m',150,62],[445,2002,'Summit 2,002 m',280,19]];
    return `<svg viewBox="0 0 520 166" role="img" aria-label="Elevation profile. ${marks.map(m=>m[2]).join(', ')}. ${state}${Number.isFinite(bottom) ? ', lowest usable GFS sample at '+elevationText(bottom) : ''}">
    <defs><pattern id="hatch" width="9" height="9" patternUnits="userSpaceOnUse"><path d="M0 9 9 0" stroke="var(--hatch)" stroke-width="1"/></pattern></defs>
    <rect width="520" height="166" rx="9" fill="var(--soft)"/>
    <path d="M0 132 40 114 59 116 103 85 121 91 142 80 163 83 210 41 225 49 234 44 285 84 357 57 415 75 520 30V166H0Z" fill="var(--far)"/>
    <path d="M0 160 26 149 54 144 100 133 123 123 152 ${y(936)} 169 115 212 94 230 86 252 83 283 67 301 ${y(1630)} 324 59 364 45 383 47 410 33 428 38 445 ${y(2002)} 463 18 490 46 520 56V166H0Z" fill="var(--land)" stroke="var(--blue)" stroke-width="2"/>
    <path d="M346 53 364 45 383 47 410 33 428 38 445 ${y(2002)} 463 18 490 46 466 33 452 40 446 35 418 53 403 46 384 56 369 51Z" fill="var(--panel)"/>
    ${gaps.join('')}
    ${bottom>=min && bottom<=max ? `<path class="gfs-floor" d="M0 ${y(bottom)}H520"/>` : ''}
    ${levels.join('')}
    ${marks.map(([x,m,text,tx,ty])=>`<circle class="station-dot" data-elevation="${m}" cx="${x}" cy="${y(m)}" r="4.5" fill="var(--panel)" stroke="var(--ink)" stroke-width="2"/><text x="${tx}" y="${ty}">${text}</text>`).join('')}
  </svg>`;
  }

  function renderAirHour(source, anchor, now, contrasts) {
    const data = fresh(source);
    const index = data?.times.indexOf(anchor) ?? -1;
    const current = index >= 0 ? data.crossings[index] : null;
    const diagnostics = data?.hourly_coverage?.[index];
    const state = source?.status === 'stale' ? 'Stale forecast' : source?.status === 'disabled' ? 'Collection disabled'
      : index < 0 ? 'Forecast unavailable' : gfsDescription(current, diagnostics, true);
    const bottom = diagnostics?.lowest_sampled_m;
    const coverage = Number.isFinite(bottom) ? `Lowest sample ${elevationText(bottom)}`
      : index >= 0 && !diagnostics ? 'Coverage details unavailable' : '';
    const detail = [index >= 0 ? `Valid ${time(anchor)}` : '', coverage].filter(Boolean).join(' · ');
    const atmospheric = `<span class="freezing-result"><strong>${state}</strong>
      <small>${['GFS air at 0°C', detail].filter(Boolean).join(' · ')}</small></span>`;
    const intervals = diagnostics?.intervals ?? [];
    const caveat = Number.isFinite(bottom) && bottom > 535 ? 'Lower valley unresolved' : '';
    text('air-headline', state);
    if (Number.isFinite(anchor)) $('air-slider').setAttribute('aria-valuetext', time(anchor)+' · '+state);
    const diagram = profile(current, {status: state, bottom, intervals, simple: true});
    const hatched = !intervals.length ? 'Sample coverage unresolved' : intervals.length>1
      ? 'Hatched gaps · Unresolved' : 'Hatched · Unresolved';
    const overviewDiagram = mountainProfile(current, intervals, bottom, state);
    html('profile', overviewDiagram+`<div class="airnote">${hatched} · ${coverage || 'Air only'}</div>
      ${airMode === 'now' ? '' : '<div class="airnote">Forecast Lodge − Nelson · '+contrasts.join(' · ')+'</div>'}`);
    html('air-large', diagram.replaceAll('gfs-unsampled','detail-unsampled'));
    html('profile-valid', `<b>${state}</b><span>GFS · ${index >= 0 ? 'Valid '+time(anchor) : 'No current guidance'}</span>`);
    html('forecast-freezing', atmospheric);
    html('regional-air', atmospheric + (caveat ? ' · '+caveat : '') + ' · Not a snowline');
    text('air-caveat', [caveat, current?.length > 1 ? 'Air reaches 0°C at multiple heights. An elevated warm layer is possible. Crossing direction is unknown.' : '',
      'Hatching marks unresolved elevations outside the sampled air. Air at 0°C cannot establish snowline or precipitation type.'].filter(Boolean).join(' · '));
    const next = !current && data?.times.find((at, i) => at > anchor && data.crossings[i] != null);
    const rows = data?.times.map((at, i) => at >= now
      ? `<tr><th scope="row">${time(at)}</th><td>${gfsDescription(data.crossings[i], data.hourly_coverage?.[i])}</td>
        <td>${gfsCoverage(data.hourly_coverage?.[i])}</td></tr>` : '').join('');
    const grid = data?.returned_grid_point;
    const provenance = [grid ? `Model terrain ${elevationText(grid.elevation)}` : '',
      source?.snapshot_retrieved_at ? `Retrieved ${time(source.snapshot_retrieved_at)}` : '',
      data?.model_issued_at ? `Issued ${time(data.model_issued_at)}` : 'Exact model initialization unavailable',
    ].filter(Boolean).join(' · ');
    html('freezechart', `<h3>Modeled 0°C crossings and layers · GFS</h3>
      <div class="atmosphere-reading">
        <small>${detail || state}</small>
        <strong>${index >= 0 ? gfsDescription(current, diagnostics, true) : state}</strong>
        ${coverageStrip(diagnostics, current)}
        ${index >= 0 ? `<p class="smallnote">Sampled intervals · ${gfsCoverage(diagnostics)}</p>` : ''}
        ${next ? `<p class="smallnote">Next assessed hour ${time(next)}</p>` : ''}
      </div>
      ${rows ? `<details><summary>Hourly crossings · through ${time(data.times.at(-1))}</summary>
        <table class="live-table"><thead><tr><th scope="col">Valid time</th><th scope="col">Detected 0°C levels</th>
        <th scope="col">Sampled intervals</th></tr></thead><tbody>${rows}</tbody></table></details>` : ''}
      <p class="smallnote">${provenance} · ${credit(source)}</p>
      <p class="smallnote">Heights are in geopotential metres above sea level. Gaps and heights below the lowest sample can hide a crossing.</p>`);
  }

  function measuredStation(label, reading, source, creditLabel) {
    const current = reading?.status === 'fresh' ? reading : null;
    const wind = current && Number.isFinite(current.wind_kmh) ? units(current.wind_kmh, 'km/h') : null;
    const windText = [escape(current?.wind_from ?? ''), wind].filter(Boolean).join(' ');
    const status = reading?.status === 'time_mismatch' ? 'Clock mismatch' : sourceStatus(reading ?? (source?.status === 'disabled' ? source : null));
    const shown = temperatureReading(reading);
    const heading = shown && status === 'Stale' ? '<b class="stale-label">Stale</b> · Last known' : status;
    const valid = (shown || current) ? ` · ${time(reading.valid_at)}` : '';
    return stationSummary(label, temperature(shown?.temperature_c),
      creditLabel === 'Whitewater' ? (windText ? `Wind ${windText}` : 'Wind unavailable') : creditLabel,
      `${heading}${valid}`);
  }

  function renderTemperatureTrends(ifs, hrdps, nelson, stations, asOf) {
    const sites = [
      ['nelson', 'Nelson CS', nelson],
      ['lodge', 'Lodge', stations?.lodge],
      ['summit', 'Summit Top', stations?.summit],
    ];
    const first = Math.floor(asOf / hour) * hour;
    const start = asOf - 2 * hour;
    const end = asOf + 24 * hour;
    const hours = Array.from({length: 25}, (_, i) => first + i * hour).filter(at => at >= asOf);
    const panels = sites.map(([id, label, reading]) => {
      const recorded = temperatureReading(reading);
      const valid = Date.parse(recorded?.valid_at) / 1000;
      const current = recorded?.status === 'fresh' && valid >= start && valid <= asOf
        ? recorded.temperature_c : null;
      const models = id === 'summit' ? [] : [ifs, hrdps].map(model => {
        const series = timeSeries(model?.points[id], 'temperature_2m');
        return hours.map(at => [at, series.get(at)]);
      });
      const measured = recorded ? `Measured ${temperature(recorded.temperature_c)} · ${time(recorded.valid_at)}
        ${recorded.status === 'stale' ? ' · <b class="stale-label">Stale</b>' : ''}` : 'Measurement unavailable';
      return {id, label, models, current, valid, measured, recorded};
    });
    const values = panels.filter(panel => panel.id !== 'summit')
      .flatMap(({models, current}) => [current, ...models.flat().map(([, value]) => value)]).filter(Number.isFinite);
    const bottom = Math.min(-5, Math.floor(Math.min(0, ...values) / 5) * 5);
    const top = Math.max(5, Math.ceil(Math.max(0, ...values) / 5) * 5);
    const x = at => 42 + (at - start) / (end - start) * 292;
    const y = value => 70 - (value - bottom) / (top - bottom) * 60;

    html('temperature-trends', panels.map(({id, label, models, current, valid, measured, recorded}) => {
      const hasForecast = models.some(samples => samples.some(([, value]) => Number.isFinite(value)));
      const paths = models.map((samples, model) => {
        const points = samples.map(([at, value], index) => {
          if (!Number.isFinite(value)) return '';
          const command = Number.isFinite(samples[index - 1]?.[1]) ? 'L' : 'M';
          return `${command}${x(at)},${y(value)}`;
        }).join(' ');
        const solo = samples.map(([at, value], index) => Number.isFinite(value)
          && !Number.isFinite(samples[index - 1]?.[1]) && !Number.isFinite(samples[index + 1]?.[1])
          ? `<circle cx="${x(at)}" cy="${y(value)}" r="2.5"/>` : '').join('');
        return `<g class="trend-${model === 0 ? 'ifs' : 'hrdps'}"><path d="${points}"/>${solo}</g>`;
      }).join('');
      const summitWind = recorded?.status === 'fresh' && Number.isFinite(recorded.wind_kmh)
        ? 'Wind '+units(recorded.wind_kmh, 'km/h') : 'Wind unavailable';
      const status = id === 'summit' ? '<br>Station only · 2,002 m<br>'+summitWind : hasForecast ? '' : ' · Forecast unavailable';
      return `<section class="trend-site"><h3>${label}</h3><p>${measured}${status}</p>
        ${hasForecast || Number.isFinite(current) && id !== 'summit' ? `<svg class="plot trend-plot" viewBox="0 0 350 93"
          role="img" aria-label="${label} · ${models.map((samples, model) => {
            const finite = samples.map(([, value]) => value).filter(Number.isFinite);
            return `${model === 0 ? 'IFS' : 'HRDPS'} ${finite.length
              ? `${fmt(rounded(Math.min(...finite)))} to ${fmt(rounded(Math.max(...finite)))}` : 'unavailable'}`;
          }).join(' · ')}">
          ${[top, 0, bottom].map(value => `<path class="axis" d="M42 ${y(value)}H334"/>
            <text class="sub" x="36" y="${y(value) + 4}" text-anchor="end">${value}°</text>`).join('')}
          <path class="axis" d="M${x(asOf)} 10V70"/>
          ${paths}
          ${Number.isFinite(current) ? `<circle class="trend-observed" cx="${x(valid)}" cy="${y(current)}" r="3.5"/>` : ''}
          <text class="sub" x="${x(asOf)}" y="87" text-anchor="middle">Now</text>
          <text class="sub" x="334" y="87" text-anchor="end">${time(end)}</text>
        </svg>` : ''}
      </section>`;
    }).join(''));
  }

  function renderWeather(weather) {
    const sources = weather?.sources ?? {};
    const {ifs, hrdps, nelson_cs: nelson, freezing_profile: freezing,
      whitewater: report, whitewater_weather: mountain} = sources;
    const reported = summit.values;
    const stations = mountain?.data?.stations;
    const rawPair = weather?.measured_inversion;
    const measured = rawPair ? {
      valley: rawPair.nelson.temperature_c, lodge: rawPair.lodge.temperature_c,
      delta: rawPair.lodge.temperature_c - rawPair.nelson.temperature_c,
      validTime: `Valley ${time(rawPair.nelson.valid_at)} · Lodge ${time(rawPair.lodge.valid_at)}`,
    } : null;
    const asOf = Date.parse(weather?.as_of) / 1000;
    const anchor = Math.floor(asOf / hour) * hour;
    const ifsData = fresh(ifs);
    const lodge = ifsData?.points.lodge;
    const hrdpsData = fresh(hrdps);
    const shortPoint = hrdpsData?.points.lodge;
    const reading = nelson?.data ? {...nelson.data, status: nelson.status} : null;
    const temp = nextValue(lodge, 'temperature_2m', anchor);
    const shortTemp = nextValue(shortPoint, 'temperature_2m', anchor);
    const shortWind = nextValue(shortPoint, 'wind_speed_10m', anchor);
    plan = Number.isFinite(asOf) ? snowPlan(asOf, lodge, shortPoint) : null;
    modelSources = [ifs, hrdps];
    renderOpportunity(plan);
    updateEvidence();
    renderExpertTarget();
    const night = plan && displayedPeriod(plan, plan.overnight);
    const next = plan?.days[0];
    const amount = reported?.['24h'];
    const size = value => value?.startsWith('Trace') ? 'long' : value?.startsWith('Up to')
      ? 'phrase' : value?.length > 4 ? 'wide' : '';
    const metric = (label, value, cls='') => `<div class="metric ${cls} ${size(value)}">
      <dt>${label}</dt><dd>${value == null ? '<small class="missing">Unavailable</small>' : value+'<small> cm</small>'}</dd></div>`;
    html('reported-snow', [
      ['Overnight', reported?.overnight],
      [summit.state === 'previous' ? '24 h total' : 'Last 24 h', amount],
      ['Base depth', reported?.base_depth],
    ].map(([label, value],i) => metric(label, Number.isFinite(value) ? snowAmount(value) : null, i===2?'base':'')).join(''));
    text('report-tier', summit.state !== 'current' ? summit.label
      : Number.isFinite(amount) ? levels[level(amount)] : '24 h total unavailable');
    text('report-meta', summit.meta.replace(' · Awaiting today’s report', ''));
    $('report-tier').classList.toggle('warning', summit.state !== 'current');
    text('forecast-model', 'Next opening · Lodge · 1,630 m');
    const final = !!plan?.finalHour;
    const title = !night ? 'Forecast unavailable' : final ? 'Full 08:00–09:00 hour in progress'
      : `${clock(night.start) === '16:00' ? 'Overnight' : 'Remaining'} · ${clock(night.start)} → ${dateLabel(night.end).split(',')[0]} 09:00`;
    html('forecast-snow', metric(title, night?.high != null ? escape(night.range) : null, 'lead'));
    const storm = plan?.fixed[2];
    const covered = storm?.high != null;
    html('storm', `<span>Next 72 h</span><strong>${covered ? escape(storm.range)+'<small> cm</small>' : '—'}</strong>
      <span class="only">${!covered ? 'Unavailable' : storm.single ? storm.single+' only' : 'IFS + HRDPS'}</span>`);
    $('storm').className = 'metric base live-only '+size(storm?.range);
    $('forecast-spread').classList.toggle('snow-disagreement', night?.category === 'split');
    html('forecast-spread', night ? agreement(night) : 'Insufficient data');
    const stale = modelSources.flatMap((m,i) => m?.status === 'stale' ? [names[i]+' stale'] : []);
    const extra = next !== plan?.choice && next?.hours && next.hours < 24 && next.start !== night.start && next.high != null
      && next.high >= plan.cm(5) && next.high !== night.high;
    const note = !night ? '' : night.category === 'split' ? modelAmounts(plan,night)
      : night.phase ? 'Near freezing' : final ? 'No remainder estimate'
      : night.amount ? 'Amounts differ' : '09:00 assumed';
    html('forecast-meta', [...stale,note].filter(Boolean).join(' · ') + (extra ? ` · All ${next.hours} h left · ${escape(next.range)} cm ${next.single}` : ''));
    const reason = stations?.lodge?.status !== 'fresh' ? 'Fresh Lodge reading unavailable'
      : nelson?.status !== 'fresh' ? 'Fresh Nelson reading unavailable'
      : 'No usable pair within 30 minutes';
    text('measured-reason', measured ? `Observed Lodge minus Nelson · ${temperature(measured.delta)} · ${measured.validTime}`
      : 'Observed contrast unavailable · '+reason);
    const stationDetails = [
      measuredStation('Nelson CS', reading, nelson, 'ECCC'),
      measuredStation('Lodge', stations?.lodge, mountain, 'Whitewater'),
      measuredStation('Summit Top', stations?.summit, mountain, 'Whitewater'),
    ].join('');
    html('mountain-stations', [reading,stations?.lodge,stations?.summit].map((item,i) => {
      const shown = temperatureReading(item);
      const current = shown && item.status === 'fresh';
      const status = !shown ? 'Unavailable' : current ? clock(Date.parse(item.valid_at)/1000)
        : (item.status==='stale' ? 'Stale' : 'Clock mismatch')+' · '+time(item.valid_at);
      return `<div class="${current?'':'warning'}"><span>${['Nelson CS','Lodge','Summit Top'][i]}</span>
        <b>${shown ? temperature(shown.temperature_c) : '—'}</b><small>${status}</small></div>`;
    }).join(''));
    const delta = measured?.delta;
    $('contrast').classList.toggle('warning', !measured || delta>0);
    text('contrast', !measured ? 'Inversion unknown · No fresh pair' : delta>0
      ? 'Possible inversion · Lodge '+rounded(delta)+'°C warmer'
      : 'No inversion signal · '+(delta===0 ? 'Same temperature' : 'Lodge '+rounded(-delta)+'°C colder'));
    html('atmospheric-stations', stationDetails);
    html('forecast-reference',
      row('Nelson CS · measured', `${temperature(temperatureReading(reading)?.temperature_c)} · ${sourceStatus(nelson)}${reading ? ` · Valid ${time(reading.valid_at)}` : ''}`)
      + row('Lodge · IFS forecast', `${temperature(temp.value)} · ${sourceStatus(ifs)}${temp.at ? ` · Valid ${time(temp.at)}` : ''}`));
    renderPowder(summit, plan);
    html('resort-report', `<p class="smallnote">${report ? credit(report) + ' · ' : ''}Summit snow plot · 1,950 m
      · ${summit.label} · ${summit.meta}</p>
      <div class="details">${[
        ['overnight', 'Overnight'], ['24h', 'Last 24 h'], ['48h', 'Last 48 h'], ['3d', 'Last 3 days'],
        ['7d', 'Last 7 days'], ['season', 'Season snowfall'], ['base_depth', 'Snowpack depth'],
      ].map(([key, label]) => box(label, Number.isFinite(reported?.[key]) ? snowAmount(reported[key])+'&nbsp;cm' : 'Unavailable')).join('')}</div>`);
    const weekly = weekMarkup(plan);
    html('overview-week', weekMarkup(plan, true));
    html('live-weekly', weekly);
    html('ifs-credit', [ifs, hrdps].filter(Boolean).map(credit).join(' · '));
    const short = plan?.fixed[0];
    text('model-valid', 'Nelson time · Next 24–72 h from first full hour');
    html('model-comparison', comparisonRows([
      ['Source status', sourceStatus(ifs), sourceStatus(hrdps)],
      ...(plan ? [night, ...plan.fixed].map(w => [
        `${w === plan.finalHour ? 'Full hour in progress' : w.label}<small>${briefInterval(w)}</small>${agreement(w)}`,
        ...w.totals.map(value => value == null ? '—' : escape(plan.whole(value))+'&nbsp;cm'),
      ]) : []),
    ]));
    const modelCredits = [...new Set([ifs, hrdps].filter(Boolean).map(credit))].join(' · ');
    html('model-coverage', `16:00–09:00 overnight · Opening assumed · — incomplete.${modelCredits ? ' · ' + modelCredits : ''}`);
    html('hrdps-summary', `<strong>Canadian HRDPS Continental · Short range</strong> · ${sourceStatus(hrdps)}
      ${shortPoint ? `<br>Lodge ${temperature(shortTemp.value)}${shortTemp.at ? ` · valid ${time(shortTemp.at)}` : ''}
      · Wind ${units(shortWind.value, 'km/h')}${shortWind.at && shortWind.at !== shortTemp.at ? ` · valid ${time(shortWind.at)}` : ''}
      · Next 24 h snow ${short?.totals[1] != null ? escape(plan.whole(short.totals[1]))+'&nbsp;cm' : 'Unavailable'}${short?.totals[1] != null ?
      ` · ends ${time(short.start + 24 * hour)}` : ''}` : ''}
      ${hrdps ? `<br>${credit(hrdps)}` : ''}`);
    const shortRows = shortPoint?.times.map((at, index) => at >= anchor
      ? `<tr><th scope="row">${time(at)}</th>
        <td>${temperature(shortPoint.values.temperature_2m[index])}</td>
        <td>${units(shortPoint.values.wind_speed_10m[index], 'km/h')}</td>
        <td>${Number.isFinite(shortPoint.values.snowfall[index]) ? snowAmount(shortPoint.values.snowfall[index])+'&nbsp;cm' : 'Unavailable'}</td></tr>` : '').join('');
    html('hrdps-hourly', shortRows ? `<details class="tight"><summary>Canadian HRDPS · Hourly lodge forecast</summary>
      <table class="live-table"><thead><tr><th scope="col">Valid</th><th scope="col">Air</th>
      <th scope="col">Wind</th><th scope="col">Snow per hour</th></tr></thead><tbody>${shortRows}</tbody></table>
      <p class="smallnote">${credit(hrdps)} · Snow ends at the listed hour.</p></details>` :
      `<p class="smallnote">Canadian HRDPS hourly forecast · ${sourceStatus(hrdps)}</p>`);
    text('nordictemp', 'Unavailable');
    renderFreezing(freezing, anchor, ifs, hrdps);
    renderTemperatureTrends(ifsData, hrdpsData, reading, stations, asOf);
    renderLiveInversion(ifs, hrdps, anchor, measured);
  }

  function sourceDetails(weather, refresh) {
    html('live-sources', Object.entries(sourceNames).filter(([key]) => key !== 'drivebc_whitewater').map(([key, name]) => {
      const source = weather?.sources[key];
      const data = source?.data;
      const coverage = data?.points?.lodge.coverage.temperature_2m ?? data?.coverage?.crossings;
      let valid = data?.valid_at ? time(data.valid_at) : '—';
      if (key === 'whitewater') valid = `${summit.label} · ${summit.meta}`;
      if (data?.stations) valid = ['lodge', 'summit'].map(site => {
        const reading = data.stations[site];
        return reading ? `${reading.station} ${time(reading.valid_at)} · ${sourceStatus(reading)}` : '';
      }).filter(Boolean).join(' / ');
      if (coverage?.first_valid_at) valid = `${time(coverage.first_valid_at)} – ${time(coverage.last_valid_at)}`;
      if (key === 'southridge') {
        return `<li><strong>${name}</strong><small>Unavailable · collection disabled pending permission</small>
          ${source ? link(source.link, 'Official source') : ''}</li>`;
      }
      const outcome = outcomes[refresh?.outcomes?.[key]];
      const provider = {blocked: 'Provider blocked', cooldown: 'Provider cooldown'}[source?.provider_state];
      return `<li><strong>${name}</strong><small>${key === 'whitewater' ? summit.status : sourceStatus(source)}${provider ? ` · ${provider}` : ''}</small>
        <small>Last checked ${time(source?.checked_at)}</small>
        <small>Last successful check ${time(source?.last_success_at)}</small>
        ${source?.snapshot_retrieved_at ? `<small>Stored snapshot retrieved ${time(source.snapshot_retrieved_at)}</small>` : ''}
        ${data?.model_issued_at ? `<small>Model issued ${time(data.model_issued_at)}</small>` : ''}
        <small>${key === 'whitewater' ? valid : `Valid ${valid}`}</small>
        ${source?.next_attempt_at ? `<small>Next scheduled check ${time(source.next_attempt_at)}</small>` : ''}
        ${source?.last_error ? `<small>Last error · ${escape(source.last_error)}</small>` : ''}
        ${outcome ? `<small>Manual refresh · ${outcome}</small>` : ''}
        ${data?.attribution ? `<small>${escape(data.attribution)}</small>` : ''}
        ${source ? credit(source) : ''}</li>`;
    }).join(''));
  }

  const refreshButton = $('refresh-button');
  let summit = summitReport();
  let weather, refresh, posting = false, timer, requestError = '', pollGeneration = 0;

  const busy = () => ['queued', 'running'].includes(refresh?.state);

  // Mountain transport v1 · begin
  const platform = {
    request(path, headers) {
      const refresh = path === 'refresh-now';
      return fetch(refresh ? '/v1/refresh' : path, {
        method: refresh ? 'POST' : 'GET',
        headers: refresh ? {'X-Mountain-Refresh': '1'} : headers,
        cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(5000),
      });
    },
    async graphic(path) {
      const response = await fetch(path, {cache: 'no-store', redirect: 'error', signal: AbortSignal.timeout(5000)});
      if (!response.ok) throw new Error('Graphic unavailable');
      return response.blob();
    },
  };
  // Mountain transport v1 · end

  async function read(path, headers) {
    const response = await platform.request(path, headers);
    if (!response.ok) throw new Error('Service unavailable');
    return response.json();
  }

  const guidanceStatus = {
    disabled: 'Private display is disabled. Use the official link.',
    checking: 'Checking Avalanche Canada…',
    unavailable: 'Unavailable. Check the official source.',
    expired: 'Expired. Check the official source for a newer edition.',
    superseded: 'Superseded. Check the official source for the current edition.',
    malformed: 'The source response could not be verified. Check the official source.',
    blocked: 'Provider access stopped. Use the official link.',
  };

  // The weather narrative has no structured subperiods. Never use bulletin
  // validity, danger dates or words in the text to assign hours or amounts.
  const expertDialog = $('expert-detail');
  const forecastExpert = $('forecast-expert');
  function renderExpertTarget() {
    if (!expertDialog.open) return;
    const w = plan && ($('snow-detail').open ? selectedOpening(plan) : plan.overnight);
    if (!w) return html('expert-target', '<p>Lodge forecast unavailable</p>');
    const shown = displayedPeriod(plan, w);
    const timing = shown.rows.flatMap((row, i) => row.half ? [names[i]+' by '+time(row.half)] : []);
    html('expert-target', `<h3>Lodge models · 1,630 m</h3>
      <p>${interval(shown)} · Nelson</p>
      <p><strong>${modelAmounts(plan, shown)}</strong></p>
      ${timing.length ? '<p>Half the snow · '+timing.join(' · ')+'</p>' : ''}
      ${!w.hours ? '<p>Full hour in progress · Remaining snow unknown</p>' : ''}
      <p class="smallnote">Regional only · Bulletin dates don’t confirm which hours the weather covers. Agreement compares the two models only.</p>`);
  }

  function renderDiscussion(id, result, compact) {
    if (!result) return html(id, '');
    const report = result.data;
    const wording = report?.weather;
    const available = typeof wording === 'string' && wording.trim();
    const message = !report ? guidanceStatus[result.status] || guidanceStatus.unavailable
      : available ? wording : 'Weather discussion unavailable.';
    html(id, `<div class="expert-panel"${compact && available ? ' tabindex="0" role="region" aria-label="Regional weather discussion"' : ''}>
      <strong>Avalanche Canada · Bulletin weather</strong>
      ${report ? `<p class="smallnote">${escape(report.title)} · Regional only · Lodge area · v${report.version}</p>
        <p class="smallnote">Issued ${time(report.issued_at)} · Valid until ${time(report.valid_until)} Nelson time</p>` : ''}
      <p class="bulletin-copy">${escape(message)}</p>
      ${available && !compact ? '<p class="smallnote">Official wording · Check named areas and periods.</p>' : ''}
      </div>`);
  }

  // Navigate inside the original text. Dates are issue-relative, never taken
  // from the viewer's calendar. A literal weekday has no assumed night cutoff.
  function bulletinPosition(report, now) {
    const fallback = {cue:'Read in order', index:0};
    const issue = Date.parse(report.issued_at), until = Date.parse(report.valid_until);
    const day = 86400000;
    if (report.timezone !== 'America/Vancouver' || !(issue <= now && now < until)
        || now - issue > 2*day || report.weather.length > 8000) return fallback;
    const lines = report.weather.split('\n');
    if (lines.length < 2 || lines.length > 16) return fallback;
    const civil = ms => {
      const {year, month, day, hour} = civilParts(ms/1000);
      return Date.UTC(year, month-1, day, hour) + ms % 3600000;
    };
    const midnight = Math.floor(civil(issue)/day)*day;
    const days = ['Sunday','Monday','Tuesday','Wednesday','Thursday','Friday','Saturday'];
    const weekday = new Date(midnight).getUTCDay();
    const offset = name => (days.indexOf(name)-weekday+7)%7;
    const today = Math.floor((civil(now)-midnight)/day);
    // Reject nonexistent or repeated civil hours at historical DST transitions.
    const instant = local => {
      const candidates = [7,8].map(h => local+h*3600000).filter(t => civil(t) === local);
      return candidates.length === 1 ? candidates[0] : NaN;
    };
    const sections = [];
    for (let i=0; i<lines.length; i++) {
      const index = i;
      const clocked = /^([A-Z][a-z]+) ([01]\d|2[0-3]):([0-5]\d)–(?:([A-Z][a-z]+) )?([01]\d|2[0-3]):([0-5]\d) PT\s*—\s*(.+)$/.exec(lines[i]);
      if (clocked) {
        const [, a, sh, sm, b, eh, em, body] = clocked;
        if (!days.includes(a) || (b && !days.includes(b))) return fallback;
        const start = instant(midnight + offset(a)*day + (60*Number(sh)+Number(sm))*60000);
        const end = instant(midnight + offset(b || a)*day + (60*Number(eh)+Number(em))*60000);
        if (!(start < end) || end-start > day || offset(b || a)>3 ||
            (!index && offset(a)) || start < sections.at(-1)?.end) return fallback;
        sections.push({index,start,end,body});
      } else {
        const match = /^([A-Z][a-z]+)( night)?(?:\s*[:.\-–—](?:\s+(.+))?)?$/i.exec(lines[i]);
        if (!match || !days.includes(match[1])) return fallback;
        const body = match[3] || lines[++i];
        const date = offset(match[1]);
        const night = Boolean(match[2]);
        const previous = sections.at(-1);
        if (!body || /^(Sunday|Monday|Tuesday|Wednesday|Thursday|Friday|Saturday)\b/i.test(body)
            || date>3 || (!previous && date) || (previous && !(date === previous.date+1 ||
              (date === previous.date && night && !previous.night)))) return fallback;
        sections.push({index, date, night, body});
      }
    }
    if (sections.length < 2 || sections.length > 8 ||
        sections.some(s => /\b(?:all (?:days|periods|areas)|throughout the (?:forecast|period)|as above|both days|same as|previous period)\b/i.test(s.body))) return fallback;
    if (sections.every(s => s.start != null)) {
      const slot = sections.find(s => s.end > now);
      if (!slot || slot.start >= until) return fallback;
      return {sections, index:slot.index, cue:slot.start <= now ? 'Current period' : 'Next period',
        boundary:slot.start <= now ? slot.end : slot.start};
    }
    if (sections.some(s => s.date == null)) return fallback;
    const section = sections.find(s => s.date === today && !s.night);
    return {sections, index:section?.index ?? 0,
      cue:section ? days[(weekday+today)%7]+' section' : fallback.cue,
      boundary:instant(midnight+(today+1)*day)};
  }

  let turnTimer;
  function renderRegional(result) {
    clearTimeout(turnTimer);
    const box = $('regional-copy'), report = result?.data;
    const present = typeof report?.weather === 'string' && report.weather.trim();
    const region = 'Regional · '+(report?.title || 'Bulletin weather');
    const stamp = value => dateLabel(Date.parse(value)/1000).split(',')[0]+' '+clock(Date.parse(value)/1000);
    text('regional-meta', report
      ? 'Issued '+stamp(report.issued_at)+' · Until '+stamp(report.valid_until)+' · v'+report.version
      : 'Regional backcountry guidance');
    const subtitle = $('regional-title');
    subtitle.textContent = region;
    box.replaceChildren();
    box.onscroll = null;
    box.classList.toggle('problem', !present);
    if (!present) {
      box.removeAttribute('tabindex');
      box.textContent = report ? 'Weather discussion unavailable.' : !result
        ? 'Open Discussion to check for a current regional bulletin.'
        : guidanceStatus[result.status] || guidanceStatus.unavailable;
      if (result && !report && result.status !== 'checking') {
        box.insertAdjacentHTML('beforeend',link('https://avalanche.ca/en/map','Official forecast →'));
      }
      return;
    }
    box.tabIndex = 0;
    const now = result.serverNow();
    const pos = bulletinPosition(report, now);
    const lines = report.weather.split('\n');
    const sections = pos.sections || [{index:0}];
    sections.forEach(({index}, i) => {
      if (i) box.append('\n');
      const part = document.createElement('span');
      part.textContent = lines.slice(index, sections[i+1]?.index).join('\n');
      box.append(part);
    });
    const target = box.children[sections.findIndex(s => s.index === pos.index)];
    const cue = target.scrollHeight > box.clientHeight+1 ? 'Read in full' : pos.cue;
    subtitle.textContent = region+' · '+cue+' ↕';
    box.scrollTop = target.offsetTop;
    box.onscroll = () => {
      if (Math.abs(box.scrollTop-target.offsetTop)>2) subtitle.textContent = region+' · Discussion ↕';
    };
    if (pos.boundary > now && pos.boundary < Date.parse(result.cache_until)) {
      turnTimer = setTimeout(() => {
        if (result.serverNow() >= Date.parse(result.cache_until)) displayBulletin({status:'expired'});
        else renderRegional(result);
      }, pos.boundary-now);
    }
  }

  function renderExpert(result) {
    renderRegional(overview.classList.contains('active') ? result : null);
    const tab = guidanceTab.classList.contains('active');
    renderBulletin(tab ? result : null);
    renderDiscussion('regional-discussion', tab ? result : null, true);
    renderDiscussion('forecast-discussion', forecastExpert.open ? result : null, true);
    renderDiscussion('expert-discussion', expertDialog.open ? result : null, false);
    $('expert-bulletin').href = expertDialog.open && result?.data ? result.data.url : 'https://avalanche.ca/en/map';
    renderExpertTarget();
  }

  function renderBulletin(result) {
    const report = result?.data;
    const official = $('bulletin-link');
    const more = $('bulletin-more');
    if (!report) {
      if ($('bulletin-detail').open) {
        $('bulletin-detail').close();
        official.focus();
      }
      more.hidden = true;
      official.href = 'https://avalanche.ca/en/map';
      html('bulletin-summary', `<p>${guidanceStatus[result?.status] ?? guidanceStatus.unavailable}</p>`);
      html('bulletin-discussion', '');
      return;
    }

    more.hidden = false;
    official.href = report.url;
    const elevations = ['Alpine', 'Treeline', 'Below treeline'];
    const ratingDay = dateFormat("UTC", false);
    const dates = report.days.map(entry =>
      `<th scope="col"><time datetime="${entry.date}">${ratingDay.format(date(entry.date + 'T00:00:00Z'))}</time></th>`).join('');
    const matrix = report.days.length
      ? `<table class="live-table danger-matrix" aria-label="Official danger ratings by elevation and date">
        <thead><tr><th scope="col">Elevation</th>${dates}</tr></thead><tbody>
        ${elevations.map(elevation => `<tr><th scope="row">${elevation}</th>
          ${report.days.map(({ratings}) => {
            const rating = ratings[elevation];
            return rating
              ? `<td><div class="rating" data-level="${rating[0]}"><strong>${rating[0]}</strong><span>${escape(rating[1])}</span></div></td>`
              : '<td><span class="rating">No rating</span></td>';
          }).join('')}</tr>`).join('')}</tbody></table>`
      : '<p>Danger ratings unavailable.</p>';
    const issue = `Issued ${time(report.issued_at)} · Valid until ${time(report.valid_until)} Pacific`;
    html('bulletin-summary', `<p class="bulletin-region"><strong>${escape(report.title)}</strong></p>
      <p class="smallnote">${issue}</p>${matrix}
      <p class="smallnote">Official forecast confidence: ${escape(report.confidence || 'Unavailable')}</p>`);
    html('bulletin-discussion', `<p class="smallnote">Avalanche Canada · ${issue}</p>
      <section><h3>Avalanche problems</h3>
        ${report.problems.map(problem => `<article class="problem">
          <h4>${escape(problem.name || 'Problem type unavailable')}</h4>
          ${Object.keys(problem.paired_aspects).length
            ? `<ul>${Object.entries(problem.paired_aspects).map(([band, aspects]) =>
              `<li>${escape(band)} · ${escape(aspects.join(', '))}</li>`).join('')}</ul>`
            : `<p>${escape(problem.elevations.join(', ') || 'Elevations unavailable')} ·
              ${escape(problem.aspects.join(', ') || 'Aspects unavailable')}</p>`}
          <p class="bulletin-copy">${escape(problem.comment)}</p></article>`).join('') || '<p>Problem details unavailable.</p>'}</section>
      <section><h3>Weather discussion</h3><p class="bulletin-copy">${escape(typeof report.weather === 'string' && report.weather || 'Unavailable.')}</p></section>
      <section><h3>Forecast confidence · ${escape(report.confidence || 'Unavailable')}</h3>
        ${report.confidence_detail.map(statement => `<p class="bulletin-copy">${escape(statement)}</p>`).join('')}</section>`);
  }

  const sherpaImage = $('sherpa-image');
  let graphicKey, graphicGeneration = 0, failures = 0, retryAt = 0;
  function clearGraphic() {
    graphicGeneration++;
    sherpaImage.hidden = true;
    sherpaImage.width = sherpaImage.height = 0;
  }
  async function renderSherpa(result, deadline) {
    const graphic = result?.data;
    if (!graphic) {
      clearGraphic();
      graphicKey = null;
      failures = retryAt = 0;
      text('sherpa-status', guidanceStatus[result?.status] ?? guidanceStatus.unavailable);
      return;
    }
    const {cycle_at: cycle, file_updated_at: updated, image: path} = graphic;
    const key = JSON.stringify([cycle, updated, path, result.cache_until]);
    if (key === graphicKey && (!sherpaImage.hidden || Date.now() < retryAt)) return;
    if (key !== graphicKey) failures = 0;
    graphicKey = key;
    // A slow authenticated read plus decode may straddle a metadata check.
    retryAt = Date.now() + 17000;
    clearGraphic();
    const generation = graphicGeneration;
    let bitmap, timeout;
    const valid = () => generation === graphicGeneration && sherpa.open && !suspended && Date.now() < deadline;
    text('sherpa-status', 'Loading graphic…');
    try {
      if (!/^\/v1\/backcountry\/sherpa\/\d+\.png$/.test(path)
          || path !== `/v1/backcountry/sherpa/${Date.parse(cycle)/1000}.png`) throw new Error('Unexpected cycle');
      const blob = await platform.graphic(path);
      if (!valid()) return;
      if (blob.type !== 'image/png' || blob.size > 2500000 || blob.size < 45) throw new Error('Invalid PNG');
      const header = new DataView(await blob.slice(0, 24).arrayBuffer());
      if (header.getUint32(16) > 2048 || header.getUint32(20) > 2048) throw new Error('Image too large');
      const decode = createImageBitmap(blob).then(image => {
        if (!valid()) { image.close(); return; }
        return image;
      });
      bitmap = await Promise.race([decode, new Promise((_, reject) => {
        timeout = setTimeout(() => reject(new Error('Decode timeout')), 4000);
      })]);
      if (!valid()) return;
      sherpaImage.width = bitmap.width;
      sherpaImage.height = bitmap.height;
      sherpaImage.getContext('2d').drawImage(bitmap, 0, 0);
      sherpaImage.hidden = false;
      failures = retryAt = 0;
      const label = new Date(cycle).toISOString().slice(0, 13).replace('T', ' · ') + ' UTC';
      text('sherpa-status', `Expected cycle ${label} · File updated ${time(updated)} Pacific. Check the timestamp on the plot.`);
    } catch {
      if (!valid()) return;
      clearGraphic();
      retryAt = Date.now() + 15000 * 2 ** Math.min(2, failures++);
      text('sherpa-status', 'Unavailable · Retrying while open. Check the official source.');
    } finally {
      clearTimeout(timeout);
      bitmap?.close();
    }
  }

  let suspended = false, leftView = false;
  const guidanceViews = [];
  function watchGuidance(product, targets, isOpen, render) {
    let generation = 0, timer, expiryTimer;
    function clear() {
      clearTimeout(timer);
      clearTimeout(expiryTimer);
    }
    async function pollGuidance(current) {
      const started = Date.now();
      let result;
      try {
        result = await read(`/v1/backcountry/${product}`, {'X-Mountain-Guidance': '1'});
      } catch {
        result = {status: 'unavailable'};
      }
      if (current !== generation || suspended || !isOpen()) return;
      clear();
      result ??= {status: 'unavailable'};
      const deadline = started + (Date.parse(result.cache_until) - Date.parse(result.as_of));
      const remaining = deadline - Date.now();
      const publish = result.data && !(remaining > 0) ? {status: 'expired'} : result;
      render(publish, deadline);
      if (publish.data) expiryTimer = setTimeout(() => render({status: 'expired'}), remaining);
      if (result.status !== 'disabled') timer = setTimeout(() => pollGuidance(current), result.status === 'checking' ? 700 : 15000);
    }
    function sync() {
      generation++;
      clear();
      if (isOpen() && !suspended) {
        render({status: 'checking'});
        pollGuidance(generation);
      } else render(null);
    }
    guidanceViews.push(sync);
    const observer = new MutationObserver(sync);
    for (const [target, attribute] of targets) {
      observer.observe(target, {attributes: true, attributeFilter: [attribute]});
    }
  }

  // One visible consumer per document, regardless of the number of open
  // surfaces. The service alone admits upstream starts, including legacy reads.
  const guidanceTab = $('avalanche');
  const overview = $('overview');
  const explicit = () => guidanceTab.classList.contains('active') || expertDialog.open ||
    (forecastExpert.open && $('forecast').classList.contains('active'));
  const busyDelays = [700,700,700,700,700,700,1500,3000,6000,15000];
  let healthy = true, automatic = false, incompatible = false, active = false, inFlight = false;
  let generation = 0, attempts = 0, scheduled, expiry, current, latest;
  const wanted = () => healthy && !suspended && !document.hidden && !leftView && entered && navigator.onLine &&
    (explicit() || (automatic && !incompatible && overview.classList.contains('active')));
  const timestamp = value => typeof value === 'string' && /(?:Z|[+-]\d\d:\d\d)$/.test(value)
    ? Date.parse(value) : NaN;

  function acceptBulletin(r, now, end, serverNow) {
    const a = r.data;
    const issue = timestamp(a.issued_at);
    if (r.status !== 'available' || !(issue <= now && now < end && end <= timestamp(a.valid_until))
        || end-now > 7230000 || !Number.isSafeInteger(a.version) || a.version < 1
        || typeof a.title !== 'string' || !a.title.trim() || typeof a.url !== 'string'
        || !/^https:\/\/avalanche\.ca\/(?:en\/)?forecasts\/[a-zA-Z0-9_-]+$/.test(a.url)
        || !Array.isArray(a.days) || !Array.isArray(a.problems) || !Array.isArray(a.confidence_detail)) {
      return {status:'malformed'};
    }
    if (latest && (issue < latest.issue || (issue === latest.issue &&
        (a.url !== latest.url || a.version < latest.version)))) return {status:'superseded'};
    if (!(serverNow() < end)) return {status:'expired'};
    latest = {issue, url:a.url, version:a.version};
    return {...r, serverNow};
  }

  function displayBulletin(result) {
    if (current?.data && current.data.url !== result?.data?.url &&
        $('external-link-address').value === current.data.url) {
      $('external-link-address').value = '';
      $('external-link-dialog').close();
    }
    current = result;
    renderExpert(result);
  }

  async function checkBulletin() {
    if (inFlight || !wanted()) return;
    inFlight = true;
    const token = generation, wall = Date.now(), start = performance.now();
    // Keep a separate expiry alarm during the local read. Charge the entire
    // round trip and use the larger elapsed time across sleep/clock changes.
    let r;
    try {
      r = await read('/v1/backcountry/bulletin', {'X-Mountain-Guidance':'1'});
    } catch { r = null; }
    inFlight = false;
    if (!wanted()) return;
    if (generation !== token) return checkBulletin();
    clearTimeout(expiry);
    const now = timestamp(r?.as_of), end = timestamp(r?.cache_until), due = timestamp(r?.next_check_at);
    const serverNow = () => now + Math.max(Date.now()-wall, performance.now()-start);
    const stop = ['disabled','blocked'].includes(r?.status);
    const compatible = Number.isFinite(now) && typeof r?.checking === 'boolean' &&
      (r.checking ? !stop && r.next_check_at === null :
        stop ? r.next_check_at === null : r.status !== 'checking' && due > now);
    if (r && !compatible && automatic) {
      incompatible = true;
      if (!explicit()) return syncBulletin();
    }
    const checking = r?.checking === true || r?.status === 'checking';
    const result = checking ? {status:'checking'} : r?.data ? acceptBulletin(r,now,end,serverNow)
      : {status:r?.status || 'unavailable'};
    displayBulletin(result);
    if (result.data) expiry = setTimeout(() => displayBulletin({status:'expired'}), end-serverNow());
    if (stop) return;
    let delay = 60000;
    if (checking) {
      if (attempts < busyDelays.length) delay = busyDelays[attempts++];
      else {
        displayBulletin({status:'unavailable'});
        attempts = 0;
      }
    } else {
      attempts = 0;
      if (compatible) delay = Math.max(1000, due-now);
      else if (r && explicit()) delay = 15000; // pre-0.8 explicit viewer
    }
    scheduled = setTimeout(checkBulletin, Math.min(delay, 2147483647));
  }

  function syncBulletin() {
    if (!$('forecast').classList.contains('active')) forecastExpert.open = false;
    const requested = wanted();
    if (requested === active) {
      if (current?.data && current.serverNow() >= timestamp(current.cache_until)) displayBulletin({status:'expired'});
      else renderExpert(current);
      return;
    }
    active = requested;
    generation++;
    attempts = 0;
    clearTimeout(scheduled);
    clearTimeout(expiry);
    latest = null;
    displayBulletin(active ? {status:'checking'} : null);
    if (active) checkBulletin();
  }
  guidanceViews.push(syncBulletin);
  const observer = new MutationObserver(syncBulletin);
  for (const target of [overview, guidanceTab, $('forecast'), expertDialog, forecastExpert]) {
    observer.observe(target, {attributes:true, attributeFilter:['class','open']});
  }
  const sherpa = $('sherpa-detail');
  watchGuidance('sherpa', [[sherpa, 'open']], () => sherpa.open, renderSherpa);

  function showStatus() {
    const enabled = weather && (['fresh', 'stale', 'unavailable'].includes(weather.camera?.status)
      || Object.values(weather.sources).some(source => source.status !== 'disabled'));
    refreshButton.disabled = !enabled || !refresh || posting || busy() || refresh.retry_in > 0;
    const budget = refresh?.weather_budget;
    text('weather-budget', budget
      ? `Early checks ${budget.remaining}/${budget.limit} left` : '');
    const products = Object.entries(sourceNames).filter(([key]) => key !== 'drivebc_whitewater' && key !== 'southridge');
    const statuses = products.map(([key, name]) =>
      [name, key === 'whitewater' ? summit.status : sourceStatus(weather?.sources?.[key])]);
    const statusCounts = ['Fresh', 'Previous report', 'Stale', 'Unavailable', 'Collection disabled'].flatMap(state => {
      const count = statuses.filter(([, status]) => state === status).length;
      return count ? [`${count} ${state === 'Collection disabled' ? 'disabled' : lower(state)}`] : [];
    });
    const offline = 'Weather service unavailable';
    text('bulletin-policy', !weather ? 'Service unavailable' :
      'Avalanche Canada · '+(automatic && !incompatible ? 'Visible Overview checks enabled' : 'Open Discussion to check')+
      ' · Regional bulletin only. Dates and headings follow Nelson time. Read the full discussion for qualifications.');
    text('live-summary', weather ? statuses.map(([name, status]) => `${name} ${lower(status)}`).join(' · ') : offline);
    const stations = weather?.sources.whitewater_weather?.data?.stations;
    const exceptions = ['lodge', 'summit'].filter(site => stations && stations[site]?.status !== 'fresh');
    const note = exceptions.map(site => (site === 'lodge' ? 'Lodge' : 'Summit')+' '+lower(sourceStatus(stations[site])));
    text('live-summary-compact', weather ? ['Checked '+clock(Date.parse(weather.as_of) / 1000), ...statusCounts, ...note].join(' · ') : offline);
    const counts = Object.entries(refresh?.outcomes ?? {});
    const status = posting ? 'Requesting refresh…' : requestError || ({
      queued: 'Refresh queued.', running: 'Checking data sources…',
      complete: 'Refresh finished.', failed: 'Refresh interrupted.',
    })[refresh?.state] || '';
    const details = counts.map(([key, outcome]) => `${sourceNames[key]} ${lower(outcomes[outcome])}`);
    // Keep countdown announcements out of the live region.
    refreshButton.textContent = refresh?.retry_in > 0 && !busy()
      ? `Refresh Data (${refresh.retry_in}s)` : 'Refresh Data';
    text('refresh-brief', status);
    $('health-sources').hidden = !!weather;
    text('checked-at', weather ? dateLabel(lastServerTime/1000)+' · '+clock(lastServerTime/1000)+' Nelson time'
      : offline+(Number.isFinite(lastServerTime) ? ' · Last success '+time(lastServerTime/1000) : ''));
    $('checked-at').classList.toggle('stale-label', !weather);
    $('refresh-details').hidden = !details.length;
    text('refresh-status', [status, ...details].filter(Boolean).join(' · '));
    html('source-overview', `<dl class="source-summary">${statuses.map(([name, state]) =>
      `<div><dt>${name}</dt><dd>${state}</dd></div>`
    ).join('')}</dl>`);
    sourceDetails(weather, refresh);
  }

  let lastServerTime = -Infinity, acceptedAt, resumeTimer;
  function publish(snapshot, status) {
    weather = snapshot;
    const enabled = snapshot?.automatic_bulletin === true;
    if (enabled !== automatic || healthy !== Boolean(snapshot)) {
      healthy = Boolean(snapshot);
      automatic = enabled;
      incompatible = false;
      syncBulletin();
    }
    summit = summitReport(weather?.sources?.whitewater, Date.parse(weather?.as_of) / 1000);
    refresh = status;
    if (busy()) requestError = '';
    renderWeather(weather);
    $('metrics').removeAttribute('aria-busy');
    const camera = weather?.camera;
    updateLiveRoadCamera(camera && {...camera, displayTime: time(camera.updated_at)});
    showStatus();
  }

  async function poll() {
    if (posting || suspended) return;
    clearTimeout(timer);
    const generation = ++pollGeneration;
    const started = Date.now();
    const [snapshot, status] = await Promise.allSettled([read('/v1/weather'), read('/v1/refresh')]);
    if (generation !== pollGeneration || suspended) return;
    const serverTime = Date.parse(snapshot.value?.as_of);
    const freshResponse = Number.isFinite(serverTime) && serverTime >= lastServerTime
      && Date.now() - started < 15000
      && (!acceptedAt || serverTime - lastServerTime >= started - acceptedAt - 60000);
    if (freshResponse) {
      if (serverTime !== lastServerTime) acceptedAt = started;
      lastServerTime = serverTime;
    }
    publish(freshResponse ? snapshot.value : null, status.value ?? null);
    timer = setTimeout(poll, busy() || refresh?.retry_in > 0 ? 1000 : 15000);
  }

  function pause() {
    suspended = true;
    clearTimeout(timer);
    clearTimeout(resumeTimer);
    pollGeneration++;
    posting = false;
    guidanceViews.forEach(sync => sync());
    publish(null, null);
  }
  let lastWake = -Infinity;
  function wake() {
    if (document.hidden || leftView || (!suspended && Date.now() >= lastWake && Date.now() - lastWake < 500)) return;
    if (!suspended) pause();
    clearTimeout(resumeTimer);
    resumeTimer = setTimeout(() => {
      if (document.hidden) return;
      suspended = false;
      lastWake = Date.now();
      poll();
      guidanceViews.forEach(sync => sync());
    }, 100);
  }
  let entered = false;
  document.addEventListener('mountain-view-leave', () => {
    leftView = true;
    pause();
  });
  document.addEventListener('mountain-view-enter', () => {
    leftView = false;
    if (entered || suspended) wake();
    entered = true;
    syncBulletin();
  });
  document.addEventListener('freeze', pause);
  document.addEventListener('resume', wake);
  window.addEventListener('online', wake);
  window.addEventListener('offline', pause);
  // Some kiosk displays sleep without visibility events.
  let heartbeat = Date.now();
  setInterval(() => {
    if (!suspended && (Date.now() < heartbeat || Date.now() - heartbeat > 30000)) wake();
    heartbeat = Date.now();
  }, 5000);

  refreshButton.addEventListener('click', async () => {
    if (refreshButton.disabled || suspended) return;
    clearTimeout(timer);
    const generation = ++pollGeneration;
    posting = true;
    requestError = '';
    showStatus();
    try {
      const response = await platform.request('refresh-now');
      const body = await response.json();
      if (generation !== pollGeneration) return;
      if (body.refresh) refresh = body.refresh;
      if (!response.ok && ![409, 429].includes(response.status)) throw new Error('Refresh unavailable');
    } catch {
      if (generation === pollGeneration) requestError = 'Could not request a refresh.';
    } finally {
      if (generation === pollGeneration) {
        posting = false;
        showStatus();
        await poll();
      }
    }
  });

  $('metrics').setAttribute('aria-busy', 'true');
  text('report-meta', 'Loading current conditions…');
  text('forecast-meta', 'Loading snowfall outlook…');
  html('powdercards', '<p class="metrics-loading">Loading snowfall outlook…</p>');
  poll();
})();
