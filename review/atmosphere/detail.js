/* Loaded by the synthetic review runner. */
(async () => {
  const response = await fetch('/atmosphere-review/fixtures.json');
  const cases = await response.json();
  const el = id => document.getElementById(id);
  const gpm = value => new Intl.NumberFormat('en-CA').format(Math.round(value));
  const degrees = value => `${value.toFixed(1).replace('-', '−')}°C`;
  const signed = value => (value > 0 ? '+' : '') + degrees(value);
  const clock = unix => new Intl.DateTimeFormat('en-GB', {
    timeZone: 'UTC', hour: '2-digit', minute: '2-digit'
  }).format(unix * 1000) + ' UTC';
  const date = unix => new Intl.DateTimeFormat('en-GB', {
    timeZone: 'UTC', day: 'numeric', month: 'short', year: 'numeric'
  }).format(unix * 1000);

  const profileDialog = el('profile-detail');
  const surfaceDialog = el('inversion-detail');
  const overviewButton = document.querySelector('#overview [data-open-detail="profile-detail"]');
  const forecastButton = document.querySelector('#forecast [data-open-detail="profile-detail"]');
  const surfaceButton = document.querySelector('#forecast [data-open-detail="inversion-detail"]');
  const forecastSurface = surfaceButton.closest('section');
  const forecastAtmosphere = forecastButton.closest('.forecast-atmosphere');
  const mountain = document.createElement('div');
  mountain.id = 'atmos-mountain';
  el('profile').after(mountain);
  const stationReadings = document.createElement('div');
  stationReadings.id = 'atmos-stations';
  stationReadings.className = 'station-readings';
  stationReadings.setAttribute('aria-label', 'Simulated station observations');
  el('mountain-stations').after(stationReadings);

  const panel = document.createElement('section');
  panel.id = 'atmos-review';
  panel.innerHTML = `
    <div class="atmos-controls">
      <label>Example <select id="atmos-case">${Object.entries(cases).map(([key, item]) =>
        `<option value="${key}">${item.label}</option>`).join('')}</select></label>
      <label>Review layout <select id="atmos-layout">
        <option value="shared">A · Shared detail</option><option value="separate">B · Separate details</option>
      </select></label>
    </div>
    <div class="atmos-time" role="group" aria-label="Forecast valid time">
      <button id="atmos-prev" type="button" aria-label="Previous valid hour">‹</button>
      <label>Valid time <select id="atmos-hour"></select></label>
      <button id="atmos-next" type="button" aria-label="Next valid hour">›</button>
    </div>
    <div id="atmos-chart-area"></div>
    <details class="atmos-evidence">
      <summary>Profile evidence</summary><div id="atmos-evidence"></div>
    </details>
    <button id="atmos-see-surface" type="button" class="text-button" hidden>Surface temperatures →</button>
    <div id="atmos-surface-position"></div>`;
  profileDialog.querySelector('.detail-body').prepend(panel);

  const surface = document.createElement('section');
  surface.id = 'atmos-surface';
  surfaceDialog.querySelector('.detail-body').prepend(surface);
  document.body.dataset.atmosReview = '';
  el('inversion-detail-title').textContent = 'Surface temperatures';
  forecastSurface.querySelector('h2').textContent = 'Surface temperature contrast';
  surfaceButton.textContent = 'Surface temperatures →';
  let active = 'complex';
  let index = 0;
  let layout = 'shared';

  function featureLabel(feature) {
    const altitude = gpm(feature.lower_gpm);
    return feature.lower_gpm === feature.upper_gpm
      ? `${feature.method === 'linear_bracket' ? '≈' : ''}${altitude}`
      : `${altitude}–${gpm(feature.upper_gpm)}`;
  }

  function profileHeadline(profile) {
    if (profile.interpretation === 'insufficient') return 'Atmospheric profile unavailable';
    if (profile.features.length) return `0°C · ${profile.features.map(featureLabel).join(' / ')} gpm`;
    if (profile.sampled_sign === 'cold') return 'Sampled air below 0°C';
    if (profile.sampled_sign === 'warm') return 'Sampled air above 0°C';
    return '0°C crossing unresolved';
  }

  function patterns(prefix) {
    return `<defs>
      <pattern id="${prefix}-gap" width="6" height="6" patternUnits="userSpaceOnUse">
        <path class="atmos-hatch" d="M0 6L6 0"/>
      </pattern>
      <pattern id="${prefix}-ground" width="6" height="6" patternUnits="userSpaceOnUse">
        <path class="atmos-hatch" d="M0 0L6 6M0 6L6 0"/>
      </pattern>
    </defs>`;
  }

  function coverageBackground(p, prefix, x, width, y, bottom, top) {
    const band = (lower, upper, fill) => {
      const lo = Math.max(bottom, lower), hi = Math.min(top, upper);
      return hi <= lo ? '' : `<rect x="${x}" y="${y(hi)}" width="${width}" height="${y(lo) - y(hi)}" fill="${fill}"/>`;
    };
    return band(bottom, top, `url(#${prefix}-gap)`)
      + band(bottom, p.terrain_proxy_m, `url(#${prefix}-ground)`)
      + p.coverage.intervals.map(interval => interval.sample_count > 1
        ? band(interval.lower_m, interval.upper_m, 'var(--atmos-sampled)')
        : interval.lower_m >= bottom && interval.lower_m <= top
          ? `<circle cx="${x + width / 2}" cy="${y(interval.lower_m)}" r="2.8" fill="var(--blue)"/>`
          : '').join('');
  }

  function mountainGraphic(p, valid) {
    // Keep the landmark heights and silhouette from the dashboard. The adjacent
    // model rail compares separate vertical references on the same numeric scale.
    const {min, max} = profileRange;
    const y = z => 185 - (z - min) / (max - min) * 168;
    const marks = p.features.map(f => ({lower_m: f.lower_gpm, upper_m: f.upper_gpm}));
    const graphic = profile(marks, {status: profileHeadline(p)});
    const rail = `<g class="atmos-rail">${patterns('rail')}
      ${coverageBackground(p, 'rail', 426, 15, y, min, max)}
      <rect x="426" y="${y(max)}" width="15" height="168" fill="none" stroke="var(--line)"/>
      ${marks.filter(f => f.lower_m >= min && f.lower_m <= max).map(f =>
        `<path class="freeze" d="M425 ${y(f.lower_m)}h17"/>`).join('')}
    </g>`;
    const body = graphic.replace(/<g class="freeze-state">.*?<\/g>/s, '').replace('</svg>', rail + '</svg>');
    mountain.innerHTML = `<div class="atmos-overview-label"><strong>${profileHeadline(p)}</strong>
      <small>GFS dry-bulb · ${date(valid)} · ${clock(valid)}</small></div>${body}
      <p class="atmos-legend" aria-label="Model coverage key">
        <span><i class="sampled"></i>Sampled</span><span><i class="gap"></i>Unsupported</span>
        <span><i class="ground"></i>Below model terrain</span>
      </p>`;
    mountain.querySelector('svg').setAttribute('aria-label',
      'Elevation schematic with Nelson CS, Nordic access road, Whitewater Lodge and Summit Top. '
      + 'A separate GFS coverage strip shows sampled, unsupported and below-terrain model heights. '
      + profileHeadline(p));
  }

  function profileChart(p) {
    const temps = p.runs.flatMap(run => run.map(s => s.temperature_c));
    const low = Math.min(-5, Math.floor(Math.min(...temps) / 5) * 5);
    const high = Math.max(5, Math.ceil(Math.max(...temps) / 5) * 5);
    const bottom = Math.min(500, Math.floor(p.terrain_proxy_m / 500) * 500);
    const top = Math.max(2500, Math.ceil(((p.coverage.highest_sampled_m ?? 2500) + 200) / 500) * 500);
    const x = t => 57 + 315 * (t - low) / (high - low);
    const y = z => 273 - 237 * (z - bottom) / (top - bottom);
    const background = coverageBackground(p, 'chart', 57, 315, y, bottom, top);
    const bands = p.layers.map(layer => `<rect class="thermal-${layer.kind}" x="57" y="${y(layer.upper_gpm)}"
      width="315" height="${y(layer.lower_gpm) - y(layer.upper_gpm)}"/>`).join('');
    const ticks = [];
    for (let z = Math.ceil(bottom / 1000) * 1000; z <= top; z += 1000) {
      ticks.push(`<path class="axis" d="M57 ${y(z)}H372"/>
        <text class="sub" x="50" y="${y(z) + 4}" text-anchor="end">${gpm(z)}</text>`);
    }
    const curves = p.runs.map(run => `<polyline class="atmos-trace" points="${run.map(s =>
      `${x(s.temperature_c)},${y(s.height_gpm)}`).join(' ')}"/>
      ${run.map(s => `<circle class="atmos-node" cx="${x(s.temperature_c)}" cy="${y(s.height_gpm)}" r="3.3"/>`).join('')}`
    ).join('');
    const features = p.features.map(f => `
      <path class="atmos-root-line" d="M${x(0)} ${y(f.lower_gpm)}H372"/>
      <path class="atmos-root" d="M${x(0)} ${y(f.lower_gpm)}V${y(f.upper_gpm)}"/>
      <circle class="atmos-root" cx="${x(0)}" cy="${y(f.lower_gpm)}" r="3.5"/>
      ${f.upper_gpm > f.lower_gpm ? `<circle class="atmos-root" cx="${x(0)}" cy="${y(f.upper_gpm)}" r="3.5"/>` : ''}`).join('');
    const gaps = p.coverage.intervals.slice(1).map((run, i) => y((p.coverage.intervals[i].upper_m + run.lower_m) / 2));
    return `<svg class="plot atmos-chart" viewBox="0 0 390 312" role="img"
      aria-label="GFS dry-bulb temperature versus geopotential height. ${profileHeadline(p)}.
      ${gaps.length ? 'Missing data split the trace.' : ''} Exact values are in profile evidence.">
      ${patterns('chart')}${background}${bands}${ticks.join('')}
      <text class="sub" x="57" y="23">Height (gpm)</text>
      <line class="atmos-zero" x1="${x(0)}" y1="34" x2="${x(0)}" y2="273"/>
      ${[low, 0, high].map(t => `<text x="${x(t)}" y="292" text-anchor="middle">${t}°C</text>`).join('')}
      ${curves}${features}
      ${gaps.map(gap => `<text class="atmos-gap-label" x="367" y="${gap + 4}" text-anchor="end">Data gap</text>`).join('')}
    </svg>`;
  }

  function interpret(p) {
    const messages = {
      insufficient: 'There are too few ordered, adjacent samples to describe an atmospheric layer.',
      warm_between_cold: 'A sampled warm layer sits between colder layers. Melt and refreeze may be possible if precipitation falls through these layers.',
      multiple_crossings: 'Air passes through 0°C more than once within supported layers. Falling precipitation could encounter several temperature regimes.',
      sampled_cold: 'Supported layers favor less melting within the sampled air.',
      sampled_warm: 'Supported layers could contribute to melting if precipitation falls through them.',
      zero_features: 'The model resolves a 0°C feature in sampled air. Surface phase also depends on moisture and the layers precipitation falls through.',
      unresolved: 'The available samples leave the 0°C structure unresolved.'
    };
    return messages[p.interpretation];
  }

  function renderChart(hour) {
    const p = hour.profile;
    const low = p.coverage.lowest_sampled_m, high = p.coverage.highest_sampled_m;
    const range = low === null ? 'No supported height range' : `Samples ${gpm(low)}–${gpm(high)} gpm`;
    const gaps = p.coverage.intervals.length > 1 ? ' · Gaps within range' : '';
    const inversions = p.inversions.length
      ? `<p>${p.sampled_sign === 'cold' ? 'Subzero inversion. ' : ''}Temperature increases with height in ${p.inversions.length} sampled bracket${p.inversions.length === 1 ? '' : 's'}.</p>` : '';
    el('atmos-chart-area').innerHTML = `<div class="atmos-metadata"><strong>NOAA GFS 0.25°</strong>
      <span>Synthetic dry-bulb profile · ${date(hour.valid_unix)} · ${clock(hour.valid_unix)}</span></div>
      <div class="atmos-grid"><div class="atmos-figure">${profileChart(p)}
        <p class="atmos-legend"><span><i class="cold"></i>Below 0°C</span><span><i class="warm"></i>Above 0°C</span>
          <span><i class="zero-band"></i>0°C</span><span><i class="gap"></i>Unsupported</span>
          <span><i class="ground"></i>Below model terrain</span></p>
      </div><div class="atmos-reading"><h3>${profileHeadline(p)}</h3>
        <p class="muted">${range}${gaps}</p>
        <p>${interpret(p)}</p>${inversions}
        <p class="muted">The lowest air above the model terrain and air above the sampled top remain unresolved.</p>
      </div></div>`;
    const pressureList = values => values.length ? values.join(', ') + ' hPa' : 'None';
    const phaseDirections = {warming: 'Cold to warm', cooling: 'Warm to cold',
      touch: 'Touches 0°C', unresolved: 'Direction unresolved'};
    el('atmos-evidence').innerHTML = `<p>Open-Meteo / NOAA NCEP · Sample grid cell
      ${hour.returned_coordinates.latitude.toFixed(2)}° N, ${Math.abs(hour.returned_coordinates.longitude).toFixed(2)}° W.
      Exact GFS initialization unavailable in the archive product.</p>
      <p>Geopotential height (gpm) represents height in the model. Mountain landmarks use geometric elevation (m).
      The existing terrain mask uses the model-cell elevation (${gpm(p.terrain_proxy_m)} m) as a numeric proxy.</p>
      <p>Below or at model terrain · ${pressureList(p.coverage.below_terrain_hpa)}<br>
         Missing samples · ${pressureList(p.coverage.missing_hpa)}</p>
      ${p.features.length ? `<ul>${p.features.map(f => `<li>${featureLabel(f)} gpm · ${phaseDirections[f.direction]}
        ${f.bracket_hpa.every(Number.isFinite) ? ` · ${f.bracket_hpa.join('–')} hPa bracket` : ''}</li>`).join('')}</ul>` : ''}
      ${p.gradients.length ? `<table class="live-table"><caption>Dry-bulb gradients by sampled bracket</caption>
        <thead><tr><th scope="col">Pressure (hPa)</th><th scope="col">Height (gpm)</th><th scope="col">°C/km</th></tr></thead>
        <tbody>${p.gradients.map(g => `<tr><th scope="row">${g.lower_hpa}–${g.upper_hpa}</th>
          <td>${gpm(g.lower_gpm)}–${gpm(g.upper_gpm)}</td>
          <td>${signed(g.c_per_km).replace('°C', '')}</td></tr>`).join('')}</tbody></table>` : ''}
      <p>Dry-bulb is the air temperature. Wet-bulb accounts for evaporative cooling.
      The rain–snow transition also depends on moisture, melting distance and precipitation characteristics.
      Snowfall amount and phase attribution use the IFS and HRDPS point products on their own matched time windows.</p>`;
  }

  function renderSurface(item, hour) {
    const {contrast, observed, as_of: asOf} = item;
    const observedSummary = {
      aligned: 'Time-aligned station temperatures',
      provisional_clock: contrast.positive ? 'Provisional positive mountain–valley contrast'
        : 'Provisional mountain–valley contrast',
      stale: 'Station comparison withheld · stale reading',
      time_mismatch: 'Station comparison withheld · readings more than 30 min apart'
    }[contrast.status] ?? 'Station comparison unavailable';
    const relation = contrast.positive
      ? 'A warmer Lodge is consistent with valley cold-air pooling. Exposure, terrain and station timing can also contribute.' : '';
    surface.innerHTML = `<h3>Surface temperatures</h3>
      <div class="atmos-surface-grid"><div><h4>Simulated station observations</h4>
        <p class="muted">As of ${clock(asOf)} · Nelson CS (ECCC) and Whitewater stations</p>
        <ul>${observed.map(row => `<li><strong>${row.name}</strong> · ${degrees(row.temperature_c)}
          <small>${gpm(row.elevation_m)} m · ${clock(row.valid_unix)}${row.clock_confirmed ? '' : ' (time assumed)'}
          · ${(asOf - row.valid_unix) / 60} min old</small></li>`).join('')}</ul>
        <p><strong>${observedSummary}${contrast.delta_c === null ? '' : ' · ' + signed(contrast.delta_c)}</strong></p>
        <p class="muted">Lodge is ${gpm(contrast.elevation_difference_m)} m above Nelson CS. The Whitewater clock is
          unconfirmed and the station-based 0°C estimate is disabled. ${relation}</p>
      </div><div><h4>Simulated point forecasts</h4>
        <p class="muted">Valid ${clock(hour.valid_unix)} · Open-Meteo · Adjusted to requested elevations</p>
        <ul>${hour.forecasts.map(f => `<li><strong>${f.source}</strong>
          <small>Nelson ${degrees(f.nelson.temperature_c)} · Lodge ${degrees(f.lodge.temperature_c)}</small>
          <small>Lodge minus Nelson ${signed(f.contrast.delta_c)}${f.contrast.positive ? ' · Positive forecast contrast' : ''}</small>
          <small>Lodge wet-bulb ${degrees(f.wet_bulb_c)}${f.near_dry || f.near_wet
            ? ' · Near freezing (' + [f.near_dry ? 'dry-bulb' : '', f.near_wet ? 'wet-bulb' : ''].filter(Boolean).join(' and ') + ')' : ''}
          </small></li>`).join('')}</ul>
        <p class="muted">Each model compares two locations. Point readings cannot establish an atmospheric inversion.</p>
      </div></div>`;
  }

  function render() {
    const item = cases[active], hour = item.hours[index], p = hour.profile;
    el('atmos-hour').value = index;
    el('atmos-prev').disabled = index === 0;
    el('atmos-next').disabled = index === item.hours.length - 1;
    mountainGraphic(p, hour.valid_unix);
    el('atmos-forecast-summary').textContent = profileHeadline(p);
    stationReadings.innerHTML = item.observed.map(row => {
      const stale = item.as_of - row.valid_unix > 7200;
      return `<div class="station-reading"><h3>${row.name}</h3><strong>${degrees(row.temperature_c)}</strong>
        <small>${stale ? 'Stale · ' : ''}${clock(row.valid_unix)}${row.clock_confirmed ? '' : ' (assumed)'}</small>
        <small>Simulated observation</small></div>`;
    }).join('');
    renderChart(hour);
    renderSurface(item, hour);
  }

  const forecastSummary = document.createElement('p');
  forecastSummary.id = 'atmos-forecast-summary';
  el('forecast-freezing').after(forecastSummary);
  const contrastSummary = document.createElement('p');
  contrastSummary.className = 'muted';
  contrastSummary.textContent = 'Station readings and elevation-adjusted point forecasts.';
  el('forecast-inversion').after(contrastSummary);

  function setLayout(value) {
    layout = value;
    const shared = layout === 'shared';
    forecastSurface.hidden = shared;
    forecastAtmosphere.classList.toggle('atmos-shared', shared);
    const title = shared ? 'Atmospheric detail' : 'Freezing-level outlook';
    el('profile-detail-title').textContent = title;
    overviewButton.textContent = title + ' →';
    forecastButton.textContent = title + ' →';
    el('atmos-see-surface').hidden = shared;
    (shared ? el('atmos-surface-position') : surfaceDialog.querySelector('.detail-body')).prepend(surface);
  }

  function setCase(key) {
    active = key;
    index = 0;
    el('atmos-hour').innerHTML = cases[key].hours.map((h, i) =>
      `<option value="${i}">${clock(h.valid_unix)}</option>`).join('');
    render();
  }

  function step(amount) {
    const control = document.activeElement;
    index += amount;
    render();
    if (control.disabled) el('atmos-hour').focus();
  }

  el('atmos-case').addEventListener('change', event => setCase(event.target.value));
  el('atmos-layout').addEventListener('change', event => setLayout(event.target.value));
  el('atmos-hour').addEventListener('change', event => { index = Number(event.target.value); render(); });
  el('atmos-prev').addEventListener('click', () => step(-1));
  el('atmos-next').addEventListener('click', () => step(1));
  let returnToProfile = false;
  el('atmos-see-surface').addEventListener('click', () => {
    returnToProfile = true;
    profileDialog.close();
    surfaceDialog.showModal();
  });
  surfaceDialog.addEventListener('close', () => {
    if (!returnToProfile) return;
    returnToProfile = false;
    profileDialog.showModal();
    el('atmos-see-surface').focus();
  });

  setLayout(layout);
  setCase(active);
})();
