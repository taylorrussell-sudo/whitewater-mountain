(async () => {
  const byId = id => document.getElementById(id);
  const reviewMode = location.hash === '#snowpack-page' ? 'page' : 'dialog';
  const overview = byId('metrics');
  const summary = document.createElement('article');
  summary.className = 'card regional-summary';
  summary.setAttribute('aria-label', 'Regional snowpack');
  summary.innerHTML = '<h2>Regional snowpack</h2><p class="muted" role="status">Loading synthetic fixture…</p>';
  overview.append(summary);

  let fixture;
  try {
    const response = await fetch('/snowpack-preview/fixture.json');
    if (!response.ok) throw new Error('Fixture unavailable');
    fixture = await response.json();
    if (fixture.kind !== 'synthetic') throw new Error('Expected synthetic preview data');
  } catch (error) {
    summary.querySelector('[role=status]').textContent = 'Synthetic fixture unavailable';
    return;
  }

  const {as_of_date: asOf, metrics, minimum_years: minimum, reference_water_year_starts: reference} = fixture;
  const days = metrics.depth.days;
  const years = metrics.depth.seasons;
  const latest = days.findIndex(row => row.day === asOf.slice(5));
  const yearText = year => `${year}–${String(year + 1).slice(-2)}`;
  const inReference = year => year >= reference[0] && year <= reference[1];
  const number = new Intl.NumberFormat('en-CA', {maximumFractionDigits: 1});
  const dayFormat = new Intl.DateTimeFormat('en-CA', {month: 'short', day: 'numeric', timeZone: 'UTC'});
  const hour = String(fixture.hour_utc).padStart(2, '0') + ':00 UTC';
  const dateText = day => dayFormat.format(new Date(`2000-${day}T00:00:00Z`));
  const valueText = (value, unit) => value == null ? '—' : `${number.format(value)} ${unit}`;
  const percentText = row => row.percent_of_median == null ? '—' : Math.round(row.percent_of_median) + '%';
  const departureText = (value, unit) => value == null ? '—' :
    `${value > 0 ? '+' : value < 0 ? '−' : ''}${valueText(Math.abs(value), unit)}`;
  const latestRows = Object.values(metrics).map(({days: rows}) => rows[latest]);
  const fixtureDate = `${dateText(days[latest].day)}, ${asOf.slice(0, 4)} · ${hour}`;
  const interpretation = latestRows.every(row => row.value != null && row.p10 != null && row.value < row.p10)
    ? 'Depth and SWE are below their same-date historical ranges in this example.'
    : 'Compare each measure with its own same-date history.';

  summary.innerHTML = `
    <div class="regional-summary-head"><h2>Regional snowpack</h2><span class="tag">Synthetic</span></div>
    <p class="regional-site">Redfish Creek · B.C. Snow Survey</p>
    <dl class="regional-metrics">
      <div><dt>Depth</dt><dd>${valueText(latestRows[0].value, 'cm')} <span>${percentText(latestRows[0])}</span></dd></div>
      <div><dt>SWE</dt><dd>${valueText(latestRows[1].value, 'mm')} <span>${percentText(latestRows[1])}</span></dd></div>
    </dl>
    <div class="regional-summary-foot"><p>% of same-date median<br><time datetime="${asOf}T${hour.slice(0, 5)}:00Z">${fixtureDate}</time></p>
    <button type="button" class="text-button" data-snowpack-open>Season detail <span aria-hidden="true">→</span></button></div>`;

  const forecastEntry = document.createElement('button');
  forecastEntry.type = 'button';
  forecastEntry.className = 'text-button regional-forecast-entry';
  forecastEntry.dataset.snowpackOpen = '';
  forecastEntry.textContent = 'Regional snowpack →';
  document.querySelector('[data-open-detail="snow-detail"]').after(forecastEntry);

  const detail = document.createElement(reviewMode === 'dialog' ? 'dialog' : 'section');
  detail.id = 'regional-snowpack';
  detail.className = reviewMode === 'dialog' ? 'detail-dialog' : 'section regional-page';
  detail.setAttribute('aria-labelledby', 'regional-title');
  detail.innerHTML = `
    <div class="detail-heading regional-heading">
      <div><h2 id="regional-title" tabindex="-1">Regional snowpack</h2>
      <p class="muted">Redfish Creek · 2,100 m · Synthetic example</p></div>
      <button type="button" id="regional-close" autofocus>${reviewMode === 'dialog' ? 'Close' : 'Back'}</button>
    </div>
    <div class="detail-body regional-body">
      <div class="regional-layout">
        <div class="regional-chart-panel">
          <div class="regional-controls">
            <div class="regional-metric-toggle" role="group" aria-label="Snowpack measure">
              <button type="button" data-snow-metric="depth" aria-pressed="true">Depth (cm)</button>
              <button type="button" data-snow-metric="swe" aria-pressed="false">SWE (mm)</button>
            </div>
            <label class="regional-season"><span>Compare</span> <select id="regional-season" aria-label="Compare previous season">
              <option value="">Past seasons</option>
              ${years.slice(1).map((year, i) => `<option value="${i}">${yearText(year)}</option>`).join('')}
            </select></label>
          </div>
          <div class="regional-legend" aria-label="Chart legend">
            <span class="regional-current-key">${yearText(years[0])}</span>
            <span class="regional-median-key">Median</span>
            <span class="regional-range-key">10th–90th percentile</span>
            <span class="regional-previous-key" hidden></span>
          </div>
          <svg id="regional-chart" role="img" aria-label="Daily snowpack by water-year date. Use the date slider to inspect the values."></svg>
          <div class="regional-scrubber">
            <input id="regional-day" type="range" aria-label="Inspect date" min="0" max="${days.length - 1}" value="${latest}">
            <button type="button" id="regional-latest"></button>
          </div>
        </div>
        <div class="regional-inspect">
          <div class="regional-readout" role="status" aria-live="polite">
            <div class="regional-readout-head"><h3 id="regional-date"></h3><small id="regional-time"></small></div>
            <dl class="regional-daily" id="regional-values"></dl>
            <p class="muted" id="regional-sample"></p>
          </div>
          <div class="regional-context">
            <h3>Season context</h3>
            <p>${interpretation}</p>
            <p class="muted">SWE is the water depth if the snowpack melted.</p>
          </div>
        </div>
      </div>
      <details class="regional-method">
        <summary>Source and method</summary>
        <div class="regional-method-content">
          <p><strong>What you’re viewing.</strong> Fictional readings generated offline. ${fixtureDate} is the fixture cutoff. There is no live freshness status.</p>
          <p><strong>Historical comparison.</strong> One sample per UTC date at ${hour}. Water years run Oct 1–Sep 30. The ${yearText(reference[0])} to ${yearText(reference[1])} reference uses at least ${minimum} years per date. Gaps mark missing readings or insufficient history. The range shows the middle 80% of available historical readings.</p>
          <p><strong>Station context.</strong> The B.C. Automated Snow Weather Station network reports standing pack depth in cm and water equivalent in mm. Redfish Creek (2D14P) is about 28 km from Whitewater Lodge in a different basin. Whitewater’s base depth comes from its own Summit snow plot. Depth and SWE describe the standing pack. Assessing snow density or ski conditions requires additional evidence.</p>
          <p>Reference station metadata from the Province of British Columbia. <a href="https://catalogue.data.gov.bc.ca/dataset/current-season-automated-snow-weather-station-data">B.C. Snow Survey catalogue</a> · <a href="https://www2.gov.bc.ca/gov/content/data/open-data/open-government-licence-bc">Open Government Licence – British Columbia</a></p>
        </div>
      </details>
    </div>`;
  if (reviewMode === 'page') byId('overview').after(detail);
  else document.body.append(detail);
  const chart = byId('regional-chart');
  const dateSlider = byId('regional-day');
  const previousPicker = byId('regional-season');
  const previousKey = detail.querySelector('.regional-previous-key');
  byId('regional-latest').textContent = 'As of ' + dateText(days[latest].day);
  let selectedMetric = 'depth';
  let opener;
  let plot;

  // Generate separate shapes for contiguous numeric runs. Single observations stay visible.
  function segments(rows, get, draw) {
    const shapes = [];
    let points = [];
    rows.forEach((row, index) => {
      const value = get(row);
      if (value != null) points.push({index, value});
      else if (points.length) {
        shapes.push(draw(points));
        points = [];
      }
    });
    if (points.length) shapes.push(draw(points));
    return shapes.join('');
  }

  function drawChart() {
    const {width, height} = chart.getBoundingClientRect();
    if (!width || !height) return;
    const {days: rows, unit} = metrics[selectedMetric];
    const previous = previousPicker.value === '' ? null : Number(previousPicker.value);
    previousKey.hidden = previous === null;
    if (previous !== null) previousKey.textContent = yearText(years[previous + 1]);
    // Fixed scale across date selection and season toggles for each metric.
    const max = Math.max(1, ...rows.flatMap(row => [row.p90 ?? 0, row.value ?? 0, ...row.previous]));
    const power = 10 ** Math.floor(Math.log10(max / 4));
    const step = [1, 2, 2.5, 5, 10].map(multiplier => multiplier * power).find(size => size * 4 >= max);
    const ceiling = Math.ceil(max / step) * step;
    const left = width < 450 ? 38 : 53;
    const right = width - 17;
    const top = 13;
    const bottom = height - 27;
    const x = index => left + (right - left) * index / (rows.length - 1);
    const y = value => bottom - (bottom - top) * value / ceiling;
    const pt = (index, value) => `${x(index).toFixed(2)},${y(value).toFixed(2)}`;
    const tickMonths = width < 450 ? ['10', '12', '02', '04', '06', '08'] :
      ['10', '11', '12', '01', '02', '03', '04', '05', '06', '07', '08', '09'];
    const ticks = tickMonths.map(month => rows.findIndex(row => row.day === month + '-01'));
    const grid = Array.from({length: Math.round(ceiling / step) + 1}, (_, i) => {
      const h = y(i * step);
      return `<line x1="${left}" x2="${right}" y1="${h}" y2="${h}" class="regional-gridline"/>
        <text x="${left - 7}" y="${h + 4}" text-anchor="end">${number.format(i * step)}</text>`;
    }).join('');
    const labels = ticks.map(i => `<text x="${x(i)}" y="${height - 7}" text-anchor="middle">${dateText(rows[i].day).split(' ')[0]}</text>`).join('');
    const range = segments(rows, row => row.p10 == null ? null : [row.p10, row.p90], points => {
      if (points.length === 1) {
        const [{index, value: [low, high]}] = points;
        return `<line class="regional-range-single" x1="${x(index)}" x2="${x(index)}" y1="${y(low)}" y2="${y(high)}"/>`;
      }
      const upper = points.map(({index, value}) => pt(index, value[1]));
      const lower = points.slice().reverse().map(({index, value}) => pt(index, value[0]));
      return `<path class="regional-range" d="M${upper.join(' L')} L${lower.join(' L')} Z"/>`;
    });
    const trace = (name, get) => segments(rows, get, points => {
      if (points.length === 1) {
        const [{index, value}] = points;
        return `<circle class="regional-${name}-point" cx="${x(index)}" cy="${y(value)}" r="2.5"/>`;
      }
      return `<path class="regional-${name}" d="M${points.map(({index, value}) => pt(index, value)).join(' L')}"/>`;
    });
    chart.setAttribute('viewBox', `0 0 ${width} ${height}`);
    chart.setAttribute('aria-label', `${selectedMetric === 'depth' ? 'Snow depth' : 'SWE'} in ${unit}. Use the date slider to inspect daily values.`);
    chart.innerHTML = grid + labels + range + trace('median', row => row.median) +
      (previous === null ? '' : trace('previous', row => row.previous[previous])) +
      trace('current', row => row.value) +
      '<line id="regional-cursor" class="regional-crosshair"/><circle id="regional-dot" class="regional-cursor-point" r="4"/>';
    plot = {left, right, x, y, top, bottom};
    drawCursor();
  }

  function drawCursor() {
    if (!plot) return;
    const index = Number(dateSlider.value);
    const row = metrics[selectedMetric].days[index];
    const cursor = byId('regional-cursor');
    const dot = byId('regional-dot');
    const px = plot.x(index);
    cursor.setAttribute('x1', px);
    cursor.setAttribute('x2', px);
    cursor.setAttribute('y1', plot.top);
    cursor.setAttribute('y2', plot.bottom);
    dot.style.display = row.value == null ? 'none' : '';
    if (row.value != null) {
      dot.setAttribute('cx', px);
      dot.setAttribute('cy', plot.y(row.value));
    }
  }

  function updateReadout() {
    const index = Number(dateSlider.value);
    const {days: rows, unit} = metrics[selectedMetric];
    const row = rows[index];
    const previous = previousPicker.value === '' ? null : Number(previousPicker.value);
    const date = dateText(row.day);
    const calendarYear = years[0] + (row.day < '10-01');
    const pastCutoff = index > latest;
    const leapGap = row.day === '02-29' && new Date(Date.UTC(calendarYear, 1, 29)).getUTCMonth() !== 1;
    const noValue = leapGap ? 'No Feb 29 this season' : pastCutoff ? 'After fixture cutoff' : 'Observation missing';
    const validTime = row.observation_utc ? `${row.observation_utc.slice(0, 10)} · ${hour}` : noValue;
    dateSlider.setAttribute('aria-valuetext', date + ' · ' + (row.value == null ? noValue : valueText(row.value, unit)));
    byId('regional-date').textContent = date + ' comparison';
    byId('regional-time').textContent = validTime;
    const stats = [
      ['This season', valueText(row.value, unit)],
      ['Historical median', valueText(row.median, unit)],
      ['Of median', percentText(row)],
      ['Above / below median', departureText(row.departure_from_median, unit)],
    ];
    if (previous !== null) {
      const year = years[previous + 1];
      stats.push([yearText(year) + (inReference(year) ? ' · in reference' : ' · outside reference'),
                  valueText(row.previous[previous], unit)]);
    }
    byId('regional-values').innerHTML = stats.map(([label, value]) =>
      `<div><dt>${label}</dt><dd>${value}</dd></div>`).join('');
    const rangeText = row.p10 == null ? `Need ${minimum} years for reference` :
      `10th–90th: ${number.format(row.p10)}–${valueText(row.p90, unit)}`;
    byId('regional-sample').textContent = `${row.n} of ${row.possible} reference years · ${rangeText}`;
    drawCursor();
  }

  detail.querySelectorAll('[data-snow-metric]').forEach(button => {
    button.addEventListener('click', () => {
      selectedMetric = button.dataset.snowMetric;
      detail.querySelectorAll('[data-snow-metric]').forEach(item => item.setAttribute('aria-pressed', item === button));
      drawChart();
      updateReadout();
    });
  });
  dateSlider.addEventListener('input', updateReadout);
  previousPicker.addEventListener('change', () => {
    drawChart();
    updateReadout();
  });
  chart.addEventListener('click', event => {
    if (!plot) return;
    const offset = event.clientX - chart.getBoundingClientRect().left;
    const fraction = Math.min(1, Math.max(0, (offset - plot.left) / (plot.right - plot.left)));
    dateSlider.value = Math.round(fraction * (days.length - 1));
    updateReadout();
  });
  byId('regional-latest').addEventListener('click', () => {
    dateSlider.value = latest;
    updateReadout();
  });
  new ResizeObserver(drawChart).observe(chart);
  updateReadout();

  function closeDetail() {
    if (reviewMode === 'dialog') detail.close();
    else {
      show(opener.closest('.section').id);
      opener.focus();
    }
  }
  detail.addEventListener('close', () => opener.focus());
  byId('regional-close').addEventListener('click', closeDetail);
  document.querySelectorAll('[data-snowpack-open]').forEach(button => {
    button.addEventListener('click', () => {
      opener = button;
      if (reviewMode === 'dialog') detail.showModal();
      else show(detail.id);
      byId('regional-title').focus({preventScroll: true});
      drawChart();
    });
  });
})();
