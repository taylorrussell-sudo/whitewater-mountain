(() => {
  'use strict';

  document.title = 'Whitewater · Mountain Conditions';

  const date = value => new Date(typeof value === 'number' ? value * 1000 : value);
  const dateFormat = (timeZone, clock) => new Intl.DateTimeFormat('en-CA', {
    timeZone, month: 'short', day: 'numeric', ...(clock && {hour: 'numeric', minute: '2-digit'}),
  });
  const pacificChange = Date.parse('2026-03-08T10:00:00Z');
  const historicalTime = dateFormat('America/Vancouver', true);
  const historicalDay = dateFormat('America/Vancouver', false);
  const pacificTime = dateFormat('Etc/GMT+7', true);
  const pacificDay = dateFormat('Etc/GMT+7', false);
  const time = value => value == null ? '—'
    : (date(value) >= pacificChange ? pacificTime : historicalTime).format(date(value));
  const day = value => (date(value) >= pacificChange ? pacificDay : historicalDay).format(date(value));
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
      element.innerHTML = value;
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

  function snowTotal(bins, start, end) {
    if (!Number.isFinite(start) || end <= start) return null;
    let total = 0;
    // Values are preceding-hour accumulations, keyed by the bin's end.
    for (let at = start + hour; at <= end; at += hour) {
      const value = bins.get(at);
      if (!Number.isFinite(value) || value < 0) return null;
      total += value;
    }
    return total;
  }

  function lodgeSnowWindows(asOf, lodge, shortPoint) {
    if (!Number.isFinite(asOf)) return [];
    const openingHour = 9;
    const overnightStart = 16;
    const local = civilParts(asOf);
    const civilHour = (dayOffset, localHour) => {
      // These wall-clock hours always occur after UTC noon on their civil date.
      // Use that date's offset, including on historical daylight-change days.
      const noon = Date.UTC(local.year, local.month - 1, local.day + dayOffset, 12) / 1000;
      return noon + (localHour - civilParts(noon).hour) * hour;
    };
    const openingDay = local.hour < openingHour ? 0 : 1;
    const evening = civilHour(openingDay - 1, overnightStart);
    const opening = civilHour(openingDay, openingHour);
    const boundary = Math.ceil(asOf / hour) * hour;
    const bins = [lodge, shortPoint].map(point => timeSeries(point, 'snowfall'));
    const windows = [
      {label: 'Before lifts', start: Math.max(evening, boundary), end: opening, evening},
      ...[24, 48, 72].map(hours => ({label: `Next ${hours} h`, start: boundary, end: boundary + hours * hour})),
    ];
    return windows.map(window => ({...window, totals: bins.map(model => snowTotal(model, window.start, window.end))}));
  }

  function snowGuidance({totals: [ifs, hrdps]}) {
    if (ifs == null && hrdps == null) return {caption: 'No complete model guidance'};
    if (ifs == null || hrdps == null) {
      return {amount: Math.round(ifs ?? hrdps), caption: `${ifs == null ? 'HRDPS' : 'IFS'} only`};
    }
    const [low, high] = [ifs, hrdps].sort((a, b) => a - b).map(Math.round);
    return {amount: low === high ? low : `${low}–${high}`, caption: 'IFS + HRDPS · Model span'};
  }

  function snowDays(point, start) {
    const bins = timeSeries(point, 'snowfall');
    return Array.from({length: 7}, (_, day) =>
      snowTotal(bins, start + day * 24 * hour, start + (day + 1) * 24 * hour));
  }

  function inversion(source, anchor) {
    const model = fresh(source);
    const lodge = timeSeries(model?.points.lodge, 'temperature_2m');
    const valley = timeSeries(model?.points.nelson, 'temperature_2m');
    const samples = [...lodge].filter(([at]) => at >= anchor).map(([at, value]) =>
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
    const signals = [['Observed', measured], ['IFS forecast peak', primary]];
    html('forecast-inversion', inversionBrief([...signals, ['HRDPS forecast peak', shortRange.pair]]));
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

  const stationNames = {nelson: 'Nelson CS', lodge: 'Lodge', summit: 'Summit Top'};
  const stationPair = ids => ids.map(id => stationNames[id]).join('–');
  const approximate = meters => `≈${elevationText(Math.round(meters / 100) * 100)}`;
  const freezingLine = (label, summary, detail = '') =>
    `<span class="freezing-line"><strong>${label}</strong> · ${summary}${detail ? ' · ' + detail : ''}</span>`;
  const temperatureReading = reading => ['fresh', 'stale', 'time_mismatch'].includes(reading?.status) &&
    Number.isFinite(reading.temperature_c) ? reading : null;

  function surfaceFeature(feature, brief = false) {
    const pair = stationPair(feature.station_ids);
    if (feature.type === 'sampled_zero') return `0°C at ${pair}`;
    if (feature.type === 'zero_endpoint_interval') return `0°C at both stations · ${pair}`;
    if (brief) return feature.near_zero ? `Near 0°C · ${pair}` : approximate(feature.lower_m);
    const direction = feature.direction === 'cold_to_warm' ? 'Warms uphill' : 'Cools uphill';
    const sensitivity = feature.sensitivity_range_m
      ? `±0.5°C endpoint sensitivity ${feature.sensitivity_range_m.map(elevationText).join('–')}`
      : 'Sensitivity unresolved within the bracket';
    return `${approximate(feature.lower_m)} · ${pair} (${elevationText(feature.bracket_lower_m)}–${elevationText(feature.bracket_upper_m)})
      · ${direction}${feature.flags.includes('broad_bracket') ? ' · Broad bracket' : ''}${feature.near_zero ? ' · Near-zero endpoint' : ''}
      · ${sensitivity}`;
  }

  function surfaceSummary(observed) {
    if (observed?.state === 'disabled') return observed.reason_codes.includes('whitewater_clock_unconfirmed')
      ? 'Awaiting station clock confirmation' : 'Station collection disabled';
    if (observed?.state === 'no_crossing_in_assessed_pairs') return 'No crossing in assessed station pairs';
    if (observed?.state === 'resolved') return observed.features.length > 1
      ? `${observed.features.length} levels or intervals` : surfaceFeature(observed.features[0], true);
    return observed ? 'Insufficient station coverage' : 'Unavailable';
  }

  function surfaceDetails(observed, summary) {
    if (!observed) return `<h3>Surface 0°C estimate</h3><p>${summary}</p>`;
    const status = {fresh: 'Fresh', stale: 'Stale', invalid: 'Invalid', future: 'Future timestamp',
      missing: 'Unavailable', disabled: 'Collection disabled', time_mismatch: 'Outside selected time window'};
    const states = {assessed: 'Assessed', time_mismatch: 'No matching time window',
      missing_eligible_station: 'Missing eligible station', disabled: 'Estimate inactive'};
    const thermal = {all_above_zero: 'Sampled stations above 0°C', all_below_zero: 'Sampled stations below 0°C'};
    const window = observed.valid_from ? ` · ${time(observed.valid_from)}${observed.valid_through === observed.valid_from
      ? '' : ' – ' + time(observed.valid_through)}` : '';
    const stations = observed.stations.map(station => `<li>${stationNames[station.id]} · ${elevationText(station.elevation_m)}
      · ${temperature(temperatureReading(station)?.temperature_c)} · ${status[station.status]}
      ${station.valid_at ? ' · Valid ' + time(station.valid_at) : ''}${station.used ? ' · Used' : ''}</li>`).join('');
    const segments = observed.segments.map(segment => `<li>${stationPair(segment.station_ids)}
      · ${states[segment.status]}${segment.flags.includes('broad_bracket') ? ' · Broad bracket' : ''}
      ${segment.flags.includes('near_zero') ? ' · Endpoint within ±0.5°C' : ''}</li>`).join('');
    const features = observed.features.map(feature => `<li>${surfaceFeature(feature)}</li>`).join('');
    return `<h3>Surface 0°C estimate</h3><p>${summary}${window}${observed.coverage === 'partial' ? ' · Partial coverage' : ''}
      ${thermal[observed.sampled_temperature_state] ? ' · ' + thermal[observed.sampled_temperature_state] : ''}</p>
      ${features ? `<ul>${features}</ul>` : ''}
      <details><summary>Stations and brackets</summary><ul>${stations}</ul><ul>${segments}</ul>
      <p class="smallnote">Whitewater station times are interpreted as local Pacific time · Clock
      ${observed.whitewater_clock.confirmed ? 'confirmed' : 'unconfirmed'} · Maximum observation spread 30 minutes</p>
      <p class="smallnote">${observed.source_refs.map(credit).join(' · ')}</p></details>`;
  }

  function gfsDescription(crossings, diagnostics, brief = false) {
    if (crossings?.length) return brief && crossings.length > 3
      ? `${crossings.length} levels or layers` : crossingsText(crossings, brief);
    if (crossings) return 'No crossing in sampled layers';
    return diagnostics?.state === 'unavailable' ? 'Forecast unavailable' : 'Insufficient coverage';
  }

  function gfsCoverage(diagnostics) {
    if (!diagnostics) return 'Coverage details unavailable';
    if (diagnostics.reason === 'non_monotonic_heights') return 'Non-monotonic model heights';
    if (diagnostics.state === 'unavailable') return 'No model samples for this hour';
    if (!diagnostics.intervals.length) return 'No usable above-terrain samples';
    const signs = {all_above_zero: 'above 0°C', all_below_zero: 'below 0°C', contains_zero_or_mixed: 'mixed or 0°C'};
    return diagnostics.intervals.map(interval => interval.sample_count === 1
      ? `${elevationText(interval.lower_m)} (isolated)`
      : `${elevationText(interval.lower_m)}–${elevationText(interval.upper_m)} · sampled ${signs[interval.sampled_temperature_state]}`).join('<br>');
  }

  function renderFreezing(source, observed, anchor) {
    const data = fresh(source);
    const index = data?.times.indexOf(anchor) ?? -1;
    const current = index >= 0 ? data.crossings[index] : null;
    const diagnostics = data?.hourly_coverage?.[index];
    const state = source?.status === 'stale' ? 'Stale forecast' : source?.status === 'disabled' ? 'Collection disabled'
      : index < 0 ? 'Forecast unavailable' : gfsDescription(current, diagnostics, true);
    const bottom = diagnostics?.lowest_sampled_m;
    const coverage = Number.isFinite(bottom) ? `Lowest sample ${elevationText(bottom)}`
      : index >= 0 && !diagnostics ? 'Lowest sample unavailable' : '';
    const surface = surfaceSummary(observed);
    const detail = [index >= 0 ? `Valid ${time(anchor)}` : '', coverage].filter(Boolean).join(' · ');
    const atmospheric = `<span class="freezing-result"><strong>${state}</strong>
      <small>${['GFS air at 0°C', detail].filter(Boolean).join(' · ')}</small></span>`;
    html('profile', profile(current, {surface: observed?.features, status: state, bottom}));
    html('profile-valid', atmospheric);
    html('forecast-freezing', atmospheric + freezingLine('Surface 0°C estimate', surface));
    html('surface-detail', surfaceDetails(observed, surface));

    const next = !current && data?.times.find((at, i) => at > anchor && data.crossings[i] != null);
    const rows = data?.times.map((at, i) => at >= anchor
      ? `<tr><th scope="row">${time(at)}</th><td>${gfsDescription(data.crossings[i], data.hourly_coverage?.[i])}</td>
        <td>${gfsCoverage(data.hourly_coverage?.[i])}</td></tr>` : '').join('');
    const grid = data?.returned_grid_point;
    const provenance = [grid ? `Model terrain ${elevationText(grid.elevation)}` : '',
      source?.snapshot_retrieved_at ? `Retrieved ${time(source.snapshot_retrieved_at)}` : '',
      source?.last_success_at ? `Last successful check ${time(source.last_success_at)}` : '',
      data?.model_issued_at ? `Issued ${time(data.model_issued_at)}` : 'Exact model initialization unavailable',
    ].filter(Boolean).join(' · ');
    html('freezechart', `<h3>Atmospheric 0°C · GFS</h3><p>${[state, detail, next ? `Next assessed hour ${time(next)}` : '']
      .filter(Boolean).join(' · ')}</p>
      ${rows ? `<details><summary>Hourly crossings · through ${time(data.times.at(-1))}</summary>
        <table class="live-table"><thead><tr><th scope="col">Valid time</th><th scope="col">Detected 0°C levels</th>
        <th scope="col">Sampled intervals</th></tr></thead><tbody>${rows}</tbody></table></details>` : ''}
      <p class="smallnote">${provenance} · ${credit(source)}</p>
      <p class="smallnote">Heights use geopotential metres above sea level. Levels below model terrain are excluded.
        Gaps and layers below the lowest sample can hide a crossing.</p>`);
  }

  function measuredStation(label, reading, source, creditLabel) {
    const current = reading?.status === 'fresh' ? reading : null;
    const wind = current && Number.isFinite(current.wind_kmh) ? units(current.wind_kmh, 'km/h') : null;
    const windText = [escape(current?.wind_from ?? ''), wind].filter(Boolean).join(' ');
    const status = sourceStatus(reading ?? (source?.status === 'disabled' ? source : null));
    const shown = temperatureReading(reading);
    const heading = shown && status === 'Stale' ? '<b class="stale-label">Stale</b>' : status;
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
      return {id, label, models, current, valid, measured};
    });
    const values = panels.filter(panel => panel.id !== 'summit')
      .flatMap(({models, current}) => [current, ...models.flat().map(([, value]) => value)]).filter(Number.isFinite);
    const bottom = Math.min(-5, Math.floor(Math.min(0, ...values) / 5) * 5);
    const top = Math.max(5, Math.ceil(Math.max(0, ...values) / 5) * 5);
    const x = at => 42 + (at - start) / (end - start) * 292;
    const y = value => 70 - (value - bottom) / (top - bottom) * 60;

    html('temperature-trends', panels.map(({id, label, models, current, valid, measured}) => {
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
      const status = id === 'summit' ? ' · Station only' : hasForecast ? '' : ' · Forecast unavailable';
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
    const reported = fresh(report)?.values;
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
    const snow = ifsData?.lodge_snowfall_windows;
    const windows = lodgeSnowWindows(asOf, lodge, shortPoint);
    const overnight = windows[0];
    const guidance = overnight ? snowGuidance(overnight) : {caption: 'Forecast unavailable'};
    const peak = snow?.max_rolling_24h;
    const daily = snowDays(lodge, snow?.start);
    const lodgeTemps = timeSeries(lodge, 'temperature_2m');

    html('reported-snow', snowNumbers([
      ['Overnight', reported?.overnight], ['Last 24 h', reported?.['24h']], ['Base depth', reported?.base_depth],
    ]));
    html('forecast-snow', `<div class="snow-value">
      <dt>${overnight?.start > overnight?.evening ? 'Remaining before lifts' : 'Evening to lift opening'}</dt>
      <dd>${guidance.amount != null ? `${guidance.amount}<span> cm</span>`
        : '<span class="snow-missing">Unavailable</span>'}</dd></div>`);
    html('report-meta', `${report?.data ? `Updated ${time(report.data.report_updated_at)} · ` : ''}
      <strong class="${report?.status === 'stale' ? 'stale-label' : ''}">${sourceStatus(report)}</strong>`);
    text('forecast-model', `${guidance.caption} · Lodge`);
    text('forecast-meta', overnight ? (overnight.end > overnight.start
      ? `${time(overnight.start)} – ${time(overnight.end)} · Nelson · Opening assumed`
      : `No whole hours left · Opens ${time(overnight.end)} (assumed)`) : '');
    html('mountain-stations', [
      measuredStation('Nelson CS', reading, nelson, 'ECCC'),
      measuredStation('Lodge', stations?.lodge, mountain, 'Whitewater'),
      measuredStation('Summit Top', stations?.summit, mountain, 'Whitewater'),
    ].join(''));
    html('forecast-reference',
      row('Nelson CS · measured', `${temperature(temperatureReading(reading)?.temperature_c)} · ${sourceStatus(nelson)}${reading ? ` · Valid ${time(reading.valid_at)}` : ''}`)
      + row('Lodge · IFS forecast', `${temperature(temp.value)} · ${sourceStatus(ifs)}${temp.at ? ` · Valid ${time(temp.at)}` : ''}`));
    html('powdercards', powderMetrics(reported?.['24h'], peak?.cm, report?.status));
    html('resort-report', `<p class="smallnote">${report ? credit(report) + ' · ' : ''}Summit snow plot · 1,950 m
      · ${sourceStatus(report)}${report?.data ? ' · Updated ' + time(report.data.report_updated_at) : ''}</p>
      <div class="details">${[
        ['overnight', 'Overnight'], ['24h', 'Last 24 h'], ['48h', 'Last 48 h'], ['3d', 'Last 3 days'],
        ['7d', 'Last 7 days'], ['season', 'Season snowfall'], ['base_depth', 'Snowpack depth'],
      ].map(([key, label]) => box(label, units(reported?.[key], 'cm'))).join('')}</div>`);
    const starts = daily.map((_, i) => snow?.start + i * 24 * hour);
    html('live-weekly', sevenDayOutlook(daily.map(value => value === null ? null : Math.round(value)),
      starts.map(start => lodgeTemps.has(start) && Number.isFinite(lodgeTemps.get(start)) ? rounded(lodgeTemps.get(start)) : null),
      starts.map((start, i) => Number.isFinite(start) ? day(start) : `Day ${i + 1}`)));
    html('ifs-credit', ifs ? `${credit(ifs)} · Snow per 24 h block. Air temperature at block start.` : '');
    const short = hrdpsData?.lodge_snowfall_windows;
    const primaryStatus = sourceStatus(ifs);
    const shortStatus = sourceStatus(hrdps);
    text('model-valid', 'Snowfall · matching full hours in Nelson time');
    html('model-comparison', comparisonRows([
      ['Source status', primaryStatus, shortStatus],
      ...windows.map(window => {
        const {label, start, end, totals} = window;
        const singleModel = totals.filter(Number.isFinite).length === 1 ? ` · ${snowGuidance(window).caption}` : '';
        return [
          `${label}${singleModel}<small>${start < end ? `${time(start)} – ${time(end)}` : 'No whole hours left'}</small>`,
          ...totals.map(value => value == null ? '—' : units(value, 'cm')),
        ];
      }),
    ]));
    const modelCredits = [...new Set([ifs, hrdps].filter(Boolean).map(credit))].join(' · ');
    html('model-coverage', `4 p.m.–9 a.m. before lifts (opening assumed). — means no complete total.
      Model spread shows disagreement.${modelCredits ? ' · ' + modelCredits : ''}`);
    html('hrdps-summary', `<strong>Canadian HRDPS Continental · Short range</strong> · ${sourceStatus(hrdps)}
      ${shortPoint ? `<br>Lodge ${temperature(shortTemp.value)}${shortTemp.at ? ` · valid ${time(shortTemp.at)}` : ''}
      · Wind ${units(shortWind.value, 'km/h')}${shortWind.at && shortWind.at !== shortTemp.at ? ` · valid ${time(shortWind.at)}` : ''}
      · Next 24 h snow ${units(short?.totals_cm[24], 'cm')}${Number.isFinite(short?.totals_cm[24]) ?
      ` · ends ${time(short.start + 24 * hour)}` : ''}` : ''}
      ${hrdps ? `<br>${credit(hrdps)}` : ''}`);
    const shortRows = shortPoint?.times.map((at, index) => at >= anchor
      ? `<tr><th scope="row">${time(at)}</th>
        <td>${temperature(shortPoint.values.temperature_2m[index])}</td>
        <td>${units(shortPoint.values.wind_speed_10m[index], 'km/h')}</td>
        <td>${units(shortPoint.values.snowfall[index], 'cm')}</td></tr>` : '').join('');
    html('hrdps-hourly', shortRows ? `<details class="tight"><summary>Canadian HRDPS · Hourly lodge forecast</summary>
      <table class="live-table"><thead><tr><th scope="col">Valid</th><th scope="col">Air</th>
      <th scope="col">Wind</th><th scope="col">Snow per hour</th></tr></thead><tbody>${shortRows}</tbody></table>
      <p class="smallnote">${credit(hrdps)} · Snow ends at the listed hour.</p></details>` :
      `<p class="smallnote">Canadian HRDPS hourly forecast · ${sourceStatus(hrdps)}</p>`);
    text('timing', peak ? `IFS peak forecast ${time(peak.start)} – ${time(peak.end)} · Complete-hour totals from ${time(snow.start)}`
      : 'Forecast timing unavailable.');
    text('nordictemp', 'Unavailable');
    renderFreezing(freezing, weather?.observed_freezing_elevation, anchor);
    renderTemperatureTrends(ifsData, hrdpsData, reading, stations, asOf);
    renderLiveInversion(ifs, hrdps, anchor, measured);
  }

  function sourceDetails(weather, refresh) {
    html('live-sources', Object.entries(sourceNames).filter(([key]) => key !== 'drivebc_whitewater').map(([key, name]) => {
      const source = weather?.sources[key];
      const data = source?.data;
      const coverage = data?.points?.lodge.coverage.temperature_2m ?? data?.coverage?.crossings;
      let valid = data?.valid_at ? time(data.valid_at) : '—';
      if (data?.report_updated_at) valid = `Report updated ${time(data.report_updated_at)}`;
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
      return `<li><strong>${name}</strong><small>${sourceStatus(source)}${provider ? ` · ${provider}` : ''}</small>
        <small>Last checked ${time(source?.checked_at)}</small>
        <small>Last successful check ${time(source?.last_success_at)}</small>
        <small>${data?.report_updated_at ? valid : `Valid ${valid}`}</small>
        ${source?.next_attempt_at ? `<small>Next scheduled check ${time(source.next_attempt_at)}</small>` : ''}
        ${source?.last_error ? `<small>Last error · ${escape(source.last_error)}</small>` : ''}
        ${outcome ? `<small>Manual refresh · ${outcome}</small>` : ''}
        ${data?.attribution ? `<small>${escape(data.attribution)}</small>` : ''}
        ${source ? credit(source) : ''}</li>`;
    }).join(''));
  }

  const refreshButton = $('refresh-button');
  let weather, refresh, posting = false, timer, requestError = '', pollGeneration = 0;

  const busy = () => ['queued', 'running'].includes(refresh?.state);

  async function read(path) {
    const response = await fetch(path, {cache: 'no-store', signal: AbortSignal.timeout(5000)});
    if (!response.ok) throw new Error('Service unavailable');
    return response.json();
  }

  function showStatus() {
    const enabled = weather && (['fresh', 'stale', 'unavailable'].includes(weather.camera?.status)
      || Object.values(weather.sources).some(source => source.status !== 'disabled'));
    refreshButton.disabled = !enabled || !refresh || posting || busy() || refresh.retry_in > 0;
    const budget = refresh?.weather_budget;
    text('weather-budget', budget
      ? ` · Early weather checks ${budget.remaining}/${budget.limit} left` : '');
    const products = Object.entries(sourceNames).filter(([key]) => key !== 'drivebc_whitewater' && key !== 'southridge');
    const statuses = products.map(([key, name]) => [name, sourceStatus(weather?.sources?.[key])]);
    const statusCounts = ['Fresh', 'Stale', 'Unavailable', 'Collection disabled'].flatMap(state => {
      const count = statuses.filter(([, status]) => state === status).length;
      return count ? [`${count} ${state === 'Collection disabled' ? 'disabled' : lower(state)}`] : [];
    });
    const offline = 'Weather service unavailable';
    text('live-summary', weather ? statuses.map(([name, status]) => `${name} ${lower(status)}`).join(' · ') : offline);
    text('live-summary-compact', weather ? statusCounts.join(' · ') : offline);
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
    $('refresh-details').hidden = !details.length;
    text('refresh-status', [status, ...details].filter(Boolean).join(' · '));
    html('source-overview', `<dl class="source-summary">${statuses.map(([name, state]) =>
      `<div><dt>${name}</dt><dd>${state}</dd></div>`
    ).join('')}</dl>`);
    sourceDetails(weather, refresh);
  }

  async function poll() {
    if (posting) return;
    const generation = ++pollGeneration;
    const [weatherResult, refreshResult] = await Promise.allSettled([read('/v1/weather'), read('/v1/refresh')]);
    if (generation !== pollGeneration) return;
    weather = weatherResult.status === 'fulfilled' ? weatherResult.value : null;
    refresh = refreshResult.status === 'fulfilled' ? refreshResult.value : null;
    if (busy()) {
      requestError = '';
    }
    renderWeather(weather);
    $('metrics').removeAttribute('aria-busy');
    const camera = weather?.camera;
    updateLiveRoadCamera(camera && {...camera, displayTime: time(camera.updated_at)});
    showStatus();
    timer = setTimeout(poll, busy() || refresh?.retry_in > 0 ? 1000 : 15000);
  }

  refreshButton.addEventListener('click', async () => {
    if (refreshButton.disabled) return;
    clearTimeout(timer);
    pollGeneration++;
    posting = true;
    requestError = '';
    showStatus();
    try {
      const response = await fetch('/v1/refresh', {
        method: 'POST', headers: {'X-Mountain-Refresh': '1'}, signal: AbortSignal.timeout(5000),
      });
      const body = await response.json();
      if (body.refresh) refresh = body.refresh;
      if (!response.ok && ![409, 429].includes(response.status)) throw new Error('Refresh unavailable');
    } catch {
      requestError = 'Could not request a refresh.';
    } finally {
      posting = false;
      showStatus();
      await poll();
    }
  });

  $('metrics').setAttribute('aria-busy', 'true');
  text('report-meta', 'Loading current conditions…');
  text('forecast-meta', 'Loading snowfall outlook…');
  html('powdercards', '<p class="metrics-loading">Loading snowfall outlook…</p>');
  poll();
})();
