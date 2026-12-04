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
    (point?.times ?? []).map((at, index) => [at, point.values[field][index]]));

  function nextValue(point, field, anchor) {
    for (const [at, value] of timeSeries(point, field)) {
      if (at >= anchor && Number.isFinite(value)) return {at, value};
    }
    return {};
  }

  function snowDays(point, start) {
    const snow = timeSeries(point, 'snowfall');
    return Array.from({length: 7}, (_, day) => {
      const values = Array.from({length: 24}, (_, i) => snow.get(start + (day * 24 + i + 1) * hour));
      return values.every(Number.isFinite) ? sum(values) : null;
    });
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
    html('inversion-brief', inversionBrief(signals));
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

  function renderFreezing(source, anchor) {
    const data = fresh(source);
    const index = data?.times.indexOf(anchor) ?? -1;
    const current = data?.crossings[index] ?? null;
    html('profile', profile(current));
    const status = sourceStatus(source);
    const statusNote = status === 'Stale' || status === 'Collection disabled' ? ` · ${status}` : '';
    const valid = index >= 0 ? ` · Valid ${time(anchor)}` : '';
    const summary = current?.length > 3 ? `${current.length} crossings or layers · See freezing outlook` : crossingsText(current, true);
    const profileStatus = `<strong>0°C · ${summary}</strong><span class="profile-source"> · GFS derived${valid}${statusNote}</span>`;
    html('profile-valid', profileStatus);
    html('forecast-freezing', profileStatus);
    const rows = data?.times.map((at, i) => at >= anchor
      ? `<tr><th scope="row">${time(at)}</th><td>${crossingsText(data.crossings[i])}</td></tr>` : '').join('');
    html('freezechart', rows ? `<details><summary>Hourly crossings · ${time(data.times.at(-1))} horizon</summary>
      <table class="live-table"><thead><tr><th scope="col">Valid time</th><th scope="col">Detected 0°C levels</th></tr></thead>
      <tbody>${rows}</tbody></table></details><p class="smallnote">${credit(source)}</p>` :
      `<p>${sourceStatus(source)}</p>${source ? `<p class="smallnote">${credit(source)}</p>` : ''}`);
  }

  function measuredStation(label, reading, source) {
    const current = reading?.status === 'fresh' ? reading : null;
    const wind = current && Number.isFinite(current.wind_kmh) ? units(current.wind_kmh, 'km/h') : null;
    const windText = [escape(current?.wind_from ?? ''), wind].filter(Boolean).join(' ');
    const status = sourceStatus(reading ?? (source?.status === 'disabled' ? source : null));
    const valid = reading ? ` · ${time(reading.valid_at)}` : '';
    return stationSummary(label, temperature(current?.temperature_c),
      windText ? `Wind ${windText}` : 'Wind unavailable', `Whitewater · ${status}${valid}`);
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
    const anchor = Math.floor(Date.parse(weather?.as_of) / (1000 * hour)) * hour;
    const lodge = fresh(ifs)?.points.lodge;
    const hrdpsData = fresh(hrdps);
    const shortPoint = hrdpsData?.points.lodge;
    const reading = fresh(nelson);
    const temp = nextValue(lodge, 'temperature_2m', anchor);
    const shortTemp = nextValue(shortPoint, 'temperature_2m', anchor);
    const shortWind = nextValue(shortPoint, 'wind_speed_10m', anchor);
    const snow = fresh(ifs)?.lodge_snowfall_windows;
    const next = snow?.totals_cm;
    const peak = snow?.max_rolling_24h;
    const daily = snowDays(lodge, snow?.start);
    const chartDays = Array.from({length: 7}, (_, i) => `Day ${i + 1}`);
    const chart = bars({snow: daily.map(value => value === null ? null : rounded(value))}, chartDays);
    const lodgeTemps = timeSeries(lodge, 'temperature_2m');

    html('reported-snow', snowNumbers([
      ['Overnight', reported?.overnight], ['Last 24 h', reported?.['24h']], ['Snowpack depth', reported?.base_depth],
    ]));
    html('forecast-snow', snowNumbers([['Next 24 h', next?.[24]], ['Next 48 h', next?.[48]]]));
    html('report-meta', `${report?.data ? `Updated ${time(report.data.report_updated_at)} · ` : ''}
      <strong class="${report?.status === 'stale' ? 'stale-label' : ''}">${sourceStatus(report)}</strong>`);
    text('forecast-model', 'ECMWF IFS HRES · Lodge');
    text('forecast-meta', `${Number.isFinite(snow?.start) ? `From ${time(snow.start)} · ` : ''}${sourceStatus(ifs)}`);
    text('outlook-model', 'IFS HRES · Lodge');
    html('mountain-stations', [
      measuredStation('Lodge', stations?.lodge, mountain),
      measuredStation('Summit Top', stations?.summit, mountain),
    ].join(''));
    html('forecast-reference',
      row('Nelson CS · measured', `${temperature(reading?.temperature_c)} · ${sourceStatus(nelson)}${reading ? ` · Valid ${time(reading.valid_at)}` : ''}`)
      + row('Lodge · IFS forecast', `${temperature(temp.value)} · ${sourceStatus(ifs)}${temp.at ? ` · Valid ${time(temp.at)}` : ''}`));
    html('powdercards', powderMetrics(reported?.['24h'], peak?.cm, report?.status));
    html('resort-report', `<p class="smallnote">${report ? credit(report) + ' · ' : ''}Summit snow plot · 1,950 m
      · ${sourceStatus(report)}${report?.data ? ' · Updated ' + time(report.data.report_updated_at) : ''}</p>
      <div class="details">${[
        ['overnight', 'Overnight'], ['24h', 'Last 24 h'], ['48h', 'Last 48 h'], ['3d', 'Last 3 days'],
        ['7d', 'Last 7 days'], ['season', 'Season snowfall'], ['base_depth', 'Snowpack depth'],
      ].map(([key, label]) => box(label, units(reported?.[key], 'cm'))).join('')}</div>`);
    html('powderchart', chart);
    const starts = daily.map((_, i) => snow?.start + i * 24 * hour);
    html('dailystrip', sevenDayOutlook(daily.map(value => value === null ? null : rounded(value)),
      starts.map(start => lodgeTemps.has(start) && Number.isFinite(lodgeTemps.get(start)) ? rounded(lodgeTemps.get(start)) : null),
      starts.map((start, i) => Number.isFinite(start) ? day(start) : chartDays[i])));
    html('ifs-credit', ifs ? `${credit(ifs)} · Snow per 24 h block. Air temperature at block start.` : '');
    const short = hrdpsData?.lodge_snowfall_windows;
    const primaryStatus = sourceStatus(ifs);
    const shortStatus = sourceStatus(hrdps);
    text('model-valid', `Air and wind valid ${Number.isFinite(anchor) ? time(anchor) : '—'} · Snow totals use complete hours`);
    const atHour = (point, field) => timeSeries(point, field).get(anchor);
    html('model-comparison', comparisonRows([
      ['Source status', primaryStatus, shortStatus],
      ['Air temperature', temperature(atHour(lodge, 'temperature_2m')), temperature(atHour(shortPoint, 'temperature_2m'))],
      ['Wind', units(atHour(lodge, 'wind_speed_10m'), 'km/h'), units(atHour(shortPoint, 'wind_speed_10m'), 'km/h')],
      ...[24, 48, 72].map(hours => [`Next ${hours} h snow`, units(next?.[hours], 'cm'), units(short?.totals_cm[hours], 'cm')]),
    ]));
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
    html('totals2', box('Next 7 days', units(daily.every(Number.isFinite) ? sum(daily) : null, 'cm')));
    text('timing', peak ? `Peak forecast ${time(peak.start)} – ${time(peak.end)} · Complete-hour totals from ${time(snow.start)}`
      : 'Forecast timing unavailable.');
    html('powder-credit', ifs ? `${credit(ifs)} · ${sourceStatus(ifs)} · Adapted snowfall windows` : '');
    text('nordictemp', 'Unavailable');
    renderFreezing(freezing, anchor);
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
