/* Loaded only by the synthetic review server. */
(async function () {
  const panel = document.createElement("section");
  panel.id = "snow-attribution-review";
  panel.setAttribute("aria-labelledby", "attribution-heading");
  document.querySelector("#snow-detail .detail-body").prepend(panel);
  panel.innerHTML = `
    <header class="attribution-heading">
      <div>
        <p class="kicker">Synthetic forecast · Whitewater Lodge, 1,630 m</p>
        <h3 id="attribution-heading">Why snowfall forecasts differ</h3>
      </div>
      <label>Example<select id="attribution-case"></select></label>
    </header>
    <div id="attribution-content"></div>`;
  const select = panel.querySelector("select");
  const content = panel.querySelector("#attribution-content");
  const number = (value, places = 1) => Number(value.toFixed(places)).toLocaleString("en-CA");
  const signed = (value) => (value > 0.005 ? "+" : value < -0.005 ? "−" : "") + number(Math.abs(value), 2);
  const value = (amount, unit) => amount == null ? "Unavailable" : `${number(amount)} ${unit}`;
  const time = (stamp) => stamp.replace("T", " ") + " UTC";
  const range = (pair) => pair ? [...new Set(pair)].map(t => number(t)).join(" to ") + " °C" : "Unavailable";
  const fieldNames = {amount: "Precipitation amount", phase: "Solid fraction",
    conversion: "Conversion deviation", unassigned: "Unassigned"};

  function modelCard(model, index, totals, maximum, complete) {
    const snow = complete ? totals.snowfall?.[index] : null;
    const share = snow == null ? 0 : 100 * snow / maximum;
    return `<section class="attribution-model">
      <h4>${model.model}</h4>
      <p class="attribution-depth">${value(snow, "cm")}</p>
      <div class="attribution-bar" aria-hidden="true"><i style="width:${share}%"></i></div>
      <dl>
        <div><dt>Total precip.</dt><dd>${value(totals.precipitation?.[index], "mm")}</dd></div>
        <div><dt>Solid water</dt><dd>${value(totals.snowfall_water_equivalent?.[index], "mm")}</dd></div>
      </dl>
    </section>`;
  }

  function explain(report) {
    switch (report.indicator) {
      case "Mostly precipitation amount":
        return "The model with more snow forecasts more precipitation on equal intervals.";
      case "Mostly precipitation phase":
        return "The modeled share of precipitation falling as snow explains most of the gap.";
      case "Models broadly agree on snowfall":
        return "The two snowfall totals and hourly differences are small for this window.";
      case "Incomplete snowfall comparison":
        return "At least one snowfall hour is missing. Full-window totals are unavailable.";
      case "Insufficient information to explain the difference":
        return "Some matched hours lack comparable water or phase data.";
      default:
        return "See how amount, phase, conversion and unresolved values contribute.";
    }
  }

  function context(model) {
    const t = model.wet_hour_temperatures;
    const air = t.temperature_2m;
    const wet = t.wet_bulb_temperature_2m;
    const run = model.init_utc
      ? `Run ${time(model.init_utc)} · +${model.lead_end_hours.join(" to +")} h`
      : "Initialization and lead unavailable";
    return `<div><strong>${model.model}</strong><p>Air ${range(air.range_c)} · wet-bulb ${range(wet.range_c)}</p>
      <small>Air ${air.hours}/${model.wet_hours} and wet-bulb ${wet.hours}/${model.wet_hours} wet hours · ${run}</small></div>`;
  }

  function profileDetail(profile) {
    if (!profile) return "";
    const coverage = profile.coverage;
    const roots = profile.crossings.map(root => {
      const low = Math.round(root.lower_m);
      const high = Math.round(root.upper_m);
      return low === high ? `${low} gpm` : `${low}–${high} gpm`;
    });
    return `<p><strong>${profile.model} · separate forecast</strong><br>
      ${time(profile.valid)} · 0 °C at ${roots.join(" and ")} within
      ${coverage.lowest_sampled_m}–${coverage.highest_sampled_m} gpm sampled.
      GFS supplies regional atmospheric context.</p>`;
  }

  function render(example) {
    const {report, profile, bridge} = example;
    const {totals, field_hours: hours, expected_hours: expected, common_hours: common} = report;
    const complete = common === expected;
    const primary = Object.fromEntries(Object.entries(totals).map(([field, pair]) =>
      [field, hours[field] === expected ? pair : null]));
    const max = Math.max(1, ...(primary.snowfall ?? []));
    const near = report.model_context.some(model => {
      const wet = model.wet_hour_temperatures.wet_bulb_temperature_2m;
      return wet.near_zero_hours > 0;
    });
    const diff = report.difference_cm;
    const terms = report.contributions_cm;
    content.innerHTML = `
      <div class="attribution-summary">
        <div><h4>${report.indicator}</h4><p>${explain(report)}</p></div>
        <div class="attribution-gap">
          <strong>${complete ? signed(diff) + " cm" : "Unavailable"}</strong><small>HRDPS minus IFS</small>
        </div>
      </div>
      <p class="attribution-support">${time(example.start)} → ${time(example.end)} · ${common}/${expected} matched hours</p>
      <div class="attribution-models">
        ${report.model_context.map((model, i) => modelCard(model, i, primary, max, complete)).join("")}
      </div>
      <p class="attribution-context">
        ${profile?.warm_nose ? "Independent GFS context suggests complex precipitation conditions. " : ""}
        ${near ? "Snowfall may be sensitive to near-freezing wet-bulb temperatures. " : ""}
        Forecast comparison · qualitative agreement.
      </p>
      <details class="attribution-evidence">
        <summary>Supporting evidence</summary>
        <div class="attribution-evidence-grid">
          <section>
            <h4>Contributions to the snowfall gap</h4>
            ${terms ? `<dl>${Object.entries(terms).map(([field, amount]) =>
              `<div><dt>${fieldNames[field]}</dt><dd>${signed(amount)} cm</dd></div>`).join("")}</dl>`
              : "<p>Unavailable.</p>"}
            ${!complete && diff != null ? `<p>Matched subset only · ${signed(diff)} cm over ${common} hours.</p>` : ""}
            <p>${hours.precipitation}/${expected} hours with paired total water ·
              ${hours.snowfall_water_equivalent}/${expected} with paired solid water.
              Reference conversion 7:1.</p>
            ${bridge ? `<p><strong>Same-cell elevation test</strong><br>
              Gap with adjustment off ${signed(bridge.grid_option)} cm. Applying the Lodge elevation changes
              IFS by ${signed(bridge.ifs_adjustment)} cm and HRDPS by ${signed(bridge.hrdps_adjustment)} cm.</p>`
                : "<p>Amount and phase describe the site-adjusted forecasts. A same-cell elevation test is unavailable.</p>"}
          </section>
          <section>
            <h4>Forecast temperatures in wet hours</h4>
            ${report.model_context.map(context).join("")}
            ${profileDetail(profile)}
          </section>
        </div>
      </details>`;
  }

  try {
    const response = await fetch("/snowfall-review/fixtures.json");
    if (!response.ok) throw new Error("Missing review fixtures");
    const cases = await response.json();
    Object.entries(cases).forEach(([key, example]) => select.add(new Option(example.title, key)));
    select.addEventListener("change", () => render(cases[select.value]));
    select.value = "mixed";
    render(cases[select.value]);
  } catch {
    select.disabled = true;
    content.textContent = "Synthetic attribution examples unavailable.";
  }
})();
