"use strict";

(() => {
  const data = window.BIOMORPH_STUDIO;
  const el = id => document.getElementById(id);
  const node = (tag, text) => {
    const child = document.createElement(tag);
    if (text != null) child.textContent = String(text);
    return child;
  };
  if (!data || !data.cells?.length || !data.models?.length) {
    el("failure").hidden = false;
    el("failure").textContent = "The frozen prediction bundle (data.js) could not be loaded. Open this page from the complete release or regenerate the studio bundle using the reproduction instructions.";
    return;
  }
  const { cells, modalities, models, target, dataset } = data;
  const labels = new Map([...modalities, ...models].map(item => [item.id, item.label]));
  const name = id => labels.get(id) ?? id;
  const display = value => Number.isFinite(value)
    ? value.toLocaleString("en-US", { maximumFractionDigits: 3 }) : "Unavailable";
  const withUnit = value => Number.isFinite(value) ? display(value) + " " + target.unit : "Unavailable";
  const chosen = new Set(modalities.map(modality => modality.id));
  const activeKey = () => [...chosen].sort().join("+") || "none";
  const maskName = key => key === "none" ? "No inputs" : key.split("+").map(name).join(" + ");
  const cell = () => cells[Number(el("specimen").value)];
  const chosenModel = () => el("model").value;
  const prediction = specimen => specimen.predictions[activeKey()]?.[chosenModel()];
  const measuredVisible = () => el("reveal").checked;
  const option = (value, label) => new Option(label, value);
  const setText = (id, content) => { el(id).textContent = content; };
  const addPair = (list, term, value) => {
    if (value != null && value !== "") list.append(node("dt", term), node("dd", value));
  };
  const isHttp = value => {
    try { return ["https:", "http:"].includes(new URL(value).protocol); }
    catch { return false; }
  };

  function populate() {
    setText("dataset-line", [dataset.organism, dataset.tissue, dataset.name].filter(Boolean).join(" · "));
    setText("cohort-count", cells.length);
    setText("target-label", target.label);
    setText("plot-unit", target.unit);
    setText("interval-note", data.interval_note);
    setText("uncertainty-note", data.interval_note);
    cells.forEach((record, index) => el("specimen").add(option(index, record.id + (record.geometry ? " · 3D" : ""))));
    el("with-geometry").hidden = !cells.some(record => record.geometry?.nodes?.length);
    models.forEach(model => el("model").add(option(model.id, model.label)));
    el("model").value = data.default_model || models[0].id;
    for (const {id, label} of modalities) {
      const row = node("label");
      row.className = "optionrow";
      const checkbox = node("input");
      checkbox.type = "checkbox";
      checkbox.value = id;
      checkbox.checked = true;
      checkbox.setAttribute("aria-label", "Use " + label);
      checkbox.addEventListener("change", () => {
        if (checkbox.checked) chosen.add(id);
        else chosen.delete(id);
        render();
      });
      const state = node("small", "Included");
      state.dataset.modality = id;
      row.append(checkbox, node("span", label), state);
      el("modalities").append(row);
    }
    const benchMasks = [...new Set(data.benchmark.map(row => row.mask))];
    benchMasks.forEach(mask => el("bench-mask").add(option(mask, maskName(mask))));
    el("bench-mask").value = benchMasks.includes(activeKey()) ? activeKey() : benchMasks[0];
    setText("bench-subtitle", target.label + " (" + target.unit + ") · Seed " + data.seed + " · " + dataset.name);
    const record = el("dataset-record");
    addPair(record, "Source", dataset.name);
    addPair(record, "Organism", dataset.organism);
    addPair(record, "Tissue", dataset.tissue);
    addPair(record, "Scope", dataset.source_note);
    addPair(record, "Dataset SHA-256", dataset.sha256);
    addPair(record, "Explorer seed", data.seed);
    const sourceLink = el("source-link");
    if (isHttp(dataset.url)) sourceLink.href = dataset.url;
    else sourceLink.hidden = true;
    (data.limitations || []).forEach(line => el("limitations").append(node("li", line)));
  }

  function updateMeasurements(record) {
    const container = el("features");
    const expanded = new Set([...container.querySelectorAll("details[open]")].map(item => item.dataset.id));
    container.replaceChildren();
    for (const {id, label} of modalities) {
      const details = node("details");
      details.dataset.id = id;
      details.open = expanded.has(id);
      const entries = record.features[id] || [];
      const enabled = chosen.has(id);
      const summary = node("summary", label + " ");
      summary.append(node("span", enabled ? " · " + entries.length + " features" : " · masked"));
      details.append(summary);
      if (enabled) {
        const values = node("dl");
        values.className = "feature-values";
        for (const feature of entries) {
          const pair = node("div");
          const value = Number.isFinite(feature.value) ? display(feature.value) : feature.value ?? "Missing";
          addPair(pair, feature.label, [value, feature.unit].filter(v => v !== "" && v != null).join(" "));
          values.append(pair);
        }
        details.append(values);
      } else {
        const message = node("p", "Enable this input modality to inspect its measurements.");
        message.className = "small";
        details.append(message);
      }
      container.append(details);
    }
  }

  function updateTrace(record, result) {
    const trace = el("pipeline");
    trace.replaceChildren();
    const steps = [
      "Load same-cell record " + record.id + " from " + dataset.name + ".",
      chosenModel() === "prior" ? "Use the training-set mean. The reference model ignores the specimen's features." :
        chosen.size ? "Select inputs: " + maskName(activeKey()) + ". " + target.label + " stays held out." :
        "Mask every input. The training-set reference supplies the prediction.",
      "Read the held-out " + name(chosenModel()) + " prediction for seed " + data.seed + "."
    ];
    if (result?.weights && Object.keys(result.weights).length) {
      const weights = Object.entries(result.weights).map(([id, weight]) => name(id) + " " + display(weight));
      steps.push("Specialist weights: " + weights.join(", ") + ".");
    }
    if (Number.isFinite(result?.low) && Number.isFinite(result?.high)) steps.push("Apply the calibration interval for this model and input mask.");
    steps.forEach(step => trace.append(node("li", step)));
  }

  function render() {
    renderDiagnostics();
    renderComparison();
    setText("model-answer", "");
    const record = cell(), result = prediction(record);
    const info = el("specimen-info");
    info.replaceChildren();
    addPair(info, "Group", record.group);
    addPair(info, "Reference annotation", chosen.has("expression") ? record.annotation : "Masked");
    document.querySelectorAll("[data-modality]").forEach(item => {
      item.textContent = chosen.has(item.dataset.modality) ? "Included" : "Masked";
    });
    setText("result-mode", chosen.size + (chosen.size === 1 ? " input" : " inputs"));
    setText("prediction", withUnit(result?.value));
    setText("measured", measuredVisible() ? withUnit(record.measured) : "Hidden");
    const error = Number.isFinite(result?.value) && Number.isFinite(record.measured)
      ? Math.abs(result.value - record.measured) : null;
    setText("error", measuredVisible() ? withUnit(error) : "Hidden");
    setText("interval", Number.isFinite(result?.low) && Number.isFinite(result?.high)
      ? display(result.low) + " to " + display(result.high) + " " + target.unit : "Unavailable");
    updateMeasurements(record);
    updateTrace(record, result);
    el("answer").hidden = true;
    renderPanels();
  }

  function drawing(id) {
    const canvas = el(id), box = canvas.getBoundingClientRect();
    if (box.width <= 0 || box.height <= 0) return null;
    const scale = window.devicePixelRatio || 1;
    canvas.width = Math.round(box.width * scale);
    canvas.height = Math.round(box.height * scale);
    const ctx = canvas.getContext("2d");
    ctx.setTransform(scale, 0, 0, scale, 0, 0);
    ctx.font = "11px Consolas, monospace";
    return {ctx, w:box.width, h:box.height};
  }

  function line(ctx, x1, y1, x2, y2) {
    ctx.beginPath();
    ctx.moveTo(x1,y1);
    ctx.lineTo(x2,y2);
    ctx.stroke();
  }

  function drawPlot() {
    const canvas = drawing("plot");
    if (!canvas) return;
    const {ctx,w,h} = canvas;
    const selected = cell();
    const points = cells.filter(r => measuredVisible() || r !== selected)
      .map(record => ({record, x:record.measured, y:prediction(record)?.value}))
      .filter(p => Number.isFinite(p.x) && Number.isFinite(p.y));
    el("plot").setAttribute("aria-label", "Recorded and predicted " + target.label + " for " + points.length +
      " held-out neurons. " + (measuredVisible() ? "Selected neuron " + selected.id + " is highlighted." : "The selected neuron's recording is concealed."));
    if (!points.length) {
      ctx.fillStyle = "#e8f0dd";
      ctx.fillText("No visible paired predictions.", 12, h/2);
      return;
    }
    const lo = Math.min(...points.map(p => Math.min(p.x,p.y)));
    const hi = Math.max(...points.map(p => Math.max(p.x,p.y)));
    const approximateStep = (hi-lo || Math.abs(hi) || 1)/4;
    const power = 10**Math.floor(Math.log10(approximateStep));
    const step = [1,2,2.5,5,10].find(size => size * power >= approximateStep) * power;
    const lower = Math.floor(lo/step)*step;
    const upper = Math.max(lower+step,Math.ceil(hi/step)*step);
    const left = 59, right = w - 15, top = 8, bottom = h - 36;
    const xx = v => left + (v-lower)/(upper-lower)*(right-left);
    const yy = v => bottom - (v-lower)/(upper-lower)*(bottom-top);
    ctx.lineWidth = 1;
    for (let i = 0; i <= Math.round((upper-lower)/step); i++) {
      const v = lower + step*i;
      const x = xx(v), y = yy(v);
      ctx.strokeStyle = "#3a554b";
      line(ctx, left,y,right,y); line(ctx, x,top,x,bottom);
      ctx.fillStyle = "#ccdbcf";
      const tick = Number(v.toPrecision(3)).toString();
      ctx.textAlign = "right"; ctx.fillText(tick, left-4, y+3);
      ctx.textAlign = "center"; ctx.fillText(tick, x, bottom+14);
    }
    ctx.strokeStyle = "#a9bdad"; ctx.setLineDash([4,4]);
    line(ctx, left,bottom,right,top);
    ctx.setLineDash([]);
    const dot = (p, highlighted) => {
      const x = xx(p.x), y = yy(p.y);
      ctx.beginPath(); ctx.arc(x,y,highlighted ? 5 : 2.8,0,Math.PI*2);
      ctx.fillStyle = highlighted ? "#e4ffb2" : "#afc9ba";
      ctx.globalAlpha = highlighted ? 1 : .64; ctx.fill(); ctx.globalAlpha = 1;
      if (highlighted) {
        ctx.strokeStyle = "#d6fc9f"; ctx.lineWidth = 1.4;
        ctx.beginPath(); ctx.arc(x,y,8,0,Math.PI*2); ctx.stroke();
      }
    };
    points.filter(p => p.record !== selected).forEach(p => dot(p,false));
    const marked = points.find(p => p.record === selected);
    if (marked) dot(marked,true);
    ctx.fillStyle = "#e2ecdf"; ctx.textAlign = "center";
    ctx.fillText("Recorded (" + target.unit + ")", (left+right)/2, h-3);
    ctx.save(); ctx.translate(12,(top+bottom)/2); ctx.rotate(-Math.PI/2);
    ctx.fillText("Predicted (" + target.unit + ")", 0,0); ctx.restore();
  }

  function drawSimulation(result) {
    const enabled = /resistance/i.test(target.label) && Number.isFinite(result?.value) && result.value > 0;
    el("simulation").hidden = !enabled;
    if (!enabled) return;
    const current = Number(el("current").value);
    setText("current-value", current + " pA");
    const change = ms => .001 * current * result.value * (1 - Math.exp(-ms/20));
    setText("sim-summary", "Predicted resistance " + withUnit(result.value) + " gives ΔV = " + display(change(100)) + " mV at 100 ms.");
    const canvas = drawing("sim-plot");
    if (!canvas) return;
    const {ctx,w,h} = canvas, left = 52, right = w-13, top = 15, bottom = h-32;
    const limit = Math.max(.01, Math.abs(.001 * 50 * result.value));
    for (let i=0; i<=2; i++) {
      const y = top+(bottom-top)*i/2;
      ctx.strokeStyle = "#d9e0d7"; line(ctx,left,y,right,y);
      ctx.fillStyle = "#50625d"; ctx.textAlign = "right";
      ctx.fillText(Number((-limit*i/2).toPrecision(3)) + " mV", left-4,y+3);
    }
    for (let i=0; i<=2; i++) {
      const x = left+(right-left)*i/2;
      ctx.textAlign = "center"; ctx.fillText(i*50+" ms",x,bottom+18);
    }
    ctx.strokeStyle = "#17644d"; ctx.lineWidth = 2; ctx.beginPath();
    for (let ms=0; ms<=100; ms++) {
      const x = left+ms/100*(right-left), y = top-change(ms)/limit*(bottom-top);
      if (ms === 0) ctx.moveTo(x,y); else ctx.lineTo(x,y);
    }
    ctx.stroke();
  }

  function renderPanels() {
    if (el("explorer").hidden) return;
    drawPlot();
    drawSimulation(prediction(cell()));
    drawGeometry();
    drawSweep();
  }

  function drawSweep() {
    const sweep = cell().sweep;
    const times = sweep?.time_ms || [], volts = sweep?.voltage_mv || [];
    const enabled = measuredVisible() && times.length > 1 && times.length === volts.length;
    el("recording").hidden = !enabled;
    if (!enabled) return;
    const resistance = prediction(cell())?.value;
    const matched = /resistance/i.test(target.label) && Number.isFinite(resistance) && resistance > 0 &&
      [sweep.baseline_mv, sweep.step_pa, sweep.step_on_ms, sweep.step_off_ms].every(Number.isFinite) && sweep.step_on_ms < sweep.step_off_ms;
    const model = matched ? times.map(time => {
      const on = Math.max(0,time-sweep.step_on_ms), off = Math.max(0,time-sweep.step_off_ms);
      return sweep.baseline_mv + .001*sweep.step_pa*resistance*(Math.exp(-off/20)-Math.exp(-on/20));
    }) : [];
    const sweepNotes = [sweep.label, times.length + " displayed samples"];
    if (matched) {
      const mse = volts.reduce((sum,v,i) => sum+(v-model[i])**2,0)/volts.length;
      sweepNotes.push("Passive comparison uses the recorded baseline " + display(sweep.baseline_mv) + " mV and step " +
        display(sweep.step_pa) + " pA from " + display(sweep.step_on_ms) + " to " + display(sweep.step_off_ms) +
        " ms, with predicted resistance and fixed τ = 20 ms. RMSE over the displayed samples: " + display(Math.sqrt(mse)) + " mV.");
    }
    setText("sweep-note", sweepNotes.filter(Boolean).join(" · "));
    el("model-key").hidden = !matched;
    const source = el("sweep-source");
    source.hidden = !isHttp(sweep.source_url);
    if (!source.hidden) source.href = sweep.source_url;
    const canvas = drawing("sweep-plot");
    if (!canvas) return;
    const {ctx,w,h} = canvas, left = 66, right = w-26, top = 13, bottom = h-28;
    let low=Infinity, high=-Infinity;
    for (const series of [volts,model]) {
      for (const v of series) { low = Math.min(low,v); high=Math.max(high,v); }
    }
    const t0=times[0], dt=times[times.length-1]-t0 || 1;
    const xx = t => left + (t-t0)/dt*(right-left);
    const yy = v => bottom-(v-low)/(high-low || 1)*(bottom-top);
    for (let i=0;i<=2;i++) {
      const v = low+(high-low)*i/2, t = t0+dt*i/2;
      ctx.strokeStyle="#d9e0d7"; line(ctx,left,yy(v),right,yy(v));
      ctx.fillStyle="#50625d";ctx.textAlign="right";ctx.fillText(Number(v.toPrecision(3))+" mV",left-4,yy(v)+3);
      ctx.textAlign="center";ctx.fillText(Number(t.toPrecision(4))+" ms",xx(t),bottom+16);
    }
    ctx.strokeStyle="#17644d";ctx.lineWidth=1.5;ctx.beginPath();ctx.moveTo(xx(t0),yy(volts[0]));
    times.forEach((t,i) => ctx.lineTo(xx(t),yy(volts[i])));
    ctx.stroke();
    if (matched) {
      ctx.strokeStyle="#ae552d";ctx.setLineDash([5,3]);ctx.beginPath();ctx.moveTo(xx(t0),yy(model[0]));
      times.forEach((t,i) => ctx.lineTo(xx(t),yy(model[i])));ctx.stroke();ctx.setLineDash([]);
    }
  }

  function answerQuestion(event) {
    event.preventDefault();
    const question = el("question").value.trim().toLowerCase();
    const record = cell(), result = prediction(record);
    const source = record.id + " · " + name(chosenModel()) + " · seed " + data.seed;
    const match = modalities.flatMap(({id}) => (record.features[id] || []).map(feature => ({id,feature})))
      .find(({feature}) => question.includes(feature.label.toLowerCase()));
    let reply;
    if (match) {
      reply = chosen.has(match.id) ? match.feature.label + " is " + display(match.feature.value) + " " + match.feature.unit + "." :
        name(match.id) + " is masked. Enable it to inspect " + match.feature.label + ".";
    } else if (/confidence|uncertaint|interval|range/.test(question)) {
      reply = "The interval is " + el("interval").textContent + ". " + data.interval_note;
    } else if (/where|dataset|source|origin|stud(y|ies)/.test(question)) {
      reply = dataset.name + ". " + dataset.source_note + " The Evidence tab links to its source.";
    } else if (/input|modalit|weight|mask/.test(question)) {
      reply = chosenModel() === "prior" ? "The training mean ignores all specimen inputs." :
        "Available inputs: " + maskName(activeKey()) + ". " + target.label + " is excluded from model inputs.";
    } else if (/record|measur|error|observ/.test(question)) {
      reply = measuredVisible() ? "The recorded " + target.label.toLowerCase() + " is " + withUnit(record.measured) +
        ". Absolute prediction error is " + el("error").textContent + "." : "The recorded target is concealed. Use Reveal recorded target to inspect it.";
    } else if (/predict|estimate|resistance/.test(question)) {
      reply = "The selected model estimates " + target.label.toLowerCase() + " at " + withUnit(result?.value) + ".";
    } else {
      reply = "I can look up input feature names, the current prediction, its interval, the recorded target or dataset provenance.";
    }
    setText("answer",reply + "  [" + source + "]");
    el("answer").hidden = false;
  }

  function renderBenchmark() {
    const rows = data.benchmark.filter(row => row.mask === el("bench-mask").value);
    const body = el("bench-body");
    body.replaceChildren();
    for (const row of rows) {
      const tr = node("tr");
      const label = node("th",name(row.model));
      label.scope = "row";
      tr.append(label, node("td",withUnit(row.mae)), node("td", Number.isFinite(row.coverage)
        ? (row.coverage * 100).toFixed(1) + "%" : "Unavailable"), node("td",row.n));
      body.append(tr);
    }
  }

  function receipt() {
    const record = cell();
    const included = Object.fromEntries([...chosen].map(id => [id, record.features[id] || []]));
    const report = {
      schema:"biomorph.studio-receipt.v1", dataset, seed:data.seed, specimen:record.id,
      group:record.group, target, model:chosenModel(), input_mask:activeKey(), inputs:included,
      prediction:prediction(record), interval_note:data.interval_note,
      reference_revealed:measuredVisible(), limitations:data.limitations
    };
    if (measuredVisible()) report.recorded = record.measured;
    const url = URL.createObjectURL(new Blob([JSON.stringify(report,null,2)],{type:"application/json"}));
    const link = node("a");
    link.href = url;
    link.download = "biomorph-" + String(record.id).replace(/[^a-zA-Z0-9_-]/g,"_") + "-" + activeKey() + ".json";
    document.body.append(link); link.click(); link.remove();
    setTimeout(() => URL.revokeObjectURL(url),1000);
  }

  function navigate() {
    const requested = location.hash.slice(1);
    const views = ["explorer", "benchmarks", "evidence"];
    const current = views.includes(requested) ? requested : "explorer";
    views.forEach(id => { el(id).hidden = id !== current; });
    document.querySelectorAll("nav a").forEach(link => {
      if (link.hash === "#" + current) link.setAttribute("aria-current","page");
      else link.removeAttribute("aria-current");
    });
    renderPanels();
  }

  function drawGeometry() {
    const geo = cell().geometry;
    const enabled = geo?.nodes?.length && [...chosen].some(id => /morph/i.test(id));
    el("geometry").hidden = !enabled;
    if (!enabled) return;
    const rotation = Number(el("angle").value);
    setText("angle-value",rotation + "°");
    setText("geometry-note",geo.nodes.length + " reconstructed nodes in " + (geo.unit || "source coordinates") + ".");
    const source = el("geometry-source");
    source.hidden = !isHttp(geo.source_url);
    if (!source.hidden) source.href = geo.source_url;
    const canvas = drawing("morph-plot");
    if (!canvas) return;
    const {ctx,w,h} = canvas, rad = rotation*Math.PI/180;
    const points = new Map();
    let x0=Infinity,y0=Infinity,x1=-Infinity,y1=-Infinity;
    for (const [id,type,x,y,z,r,parent] of geo.nodes) {
      const px = x*Math.cos(rad)+z*Math.sin(rad);
      points.set(id,{x:px,y,parent,type});
      x0=Math.min(x0,px); x1=Math.max(x1,px); y0=Math.min(y0,y); y1=Math.max(y1,y);
    }
    const scale = Math.min((w-24)/(x1-x0 || 1),(h-24)/(y1-y0 || 1));
    const xx = p => w/2+(p.x-(x0+x1)/2)*scale;
    const yy = p => h/2-(p.y-(y0+y1)/2)*scale;
    ctx.strokeStyle = "#25674e"; ctx.lineWidth = .9; ctx.beginPath();
    for (const p of points.values()) {
      const parent = points.get(p.parent);
      if (parent) { ctx.moveTo(xx(p), yy(p)); ctx.lineTo(xx(parent),yy(parent)); }
    }
    ctx.stroke();
  }

  populate();
  const dot = (a, b) => a.reduce((sum, value, i) => sum + value * b[i], 0);
  function evaluateModel(model, edits) {
    const fit = data.checkpoint, specimen = cell();
    const blocks = [...chosen].sort(), groups = {};
    for (const b of blocks) {
      const raw = data.feature_order[b].map((k,i) => edits.has(k) ? edits.get(k) : specimen.features[b][i].value);
      const scaler = fit.scalers[b];
      groups[b] = raw.map((v,i) => v == null ? 0 : (v-scaler.center[i])/scaler.scale[i]).concat(raw.map(v => Number(v == null)));
    }
    const key = activeKey(), x = blocks.flatMap(b => groups[b]);
    let value = fit.prior;
    if (blocks.length && model !== "prior") {
      if (model === "joint") value = dot(x, fit.joint[key].coef) + fit.joint[key].intercept;
      else if (model === "mlp") {
        const net = fit.mlp[key], [w,b,v,c] = net.parameters;
        const h = b.map((bias,j) => Math.tanh(bias + x.reduce((sum,z,i) => sum + z*w[i][j],0)));
        value = (dot(h,v) + c[0])*net.scale + net.center;
      } else {
        const weights = blocks.map(b => model === "weighted" ? fit.reliability[b] : 1);
        const scores = blocks.map(b => dot(groups[b], fit.specialists[b].coef) + fit.specialists[b].intercept);
        value = dot(scores, weights) / weights.reduce((a,b) => a+b,0);
      }
    }
    if (!Number.isFinite(value)) throw Error("These values exceed the numerical range of the model.");
    return value;
  }
  function renderDiagnostics() {
    const mode = el("diagnostic-mode").value;
    const coverage = mode === "coverage";
    const record = cell(), model = chosenModel(), mask = activeKey();
    el("diag-group-label").hidden = el("diag-group").hidden = !coverage;
    const graph = el("diag-chart"), body = el("diag-body"), header = node("tr");
    graph.replaceChildren();
    body.replaceChildren();
    el("pair-controls").hidden = mode !== "pair";
    el("error-controls").hidden = mode !== "residual";
    graph.style.display = mode === "residual" ? "none" : "";
    if (mode === "residual") {
      header.append(node("th","Neuron"),...models.map(m=>node("th",m.label)));
      el("diag-head").replaceChildren(header);
      const residual = (c,m) => c.predictions[mask][m].value - c.measured;
      const scored = cells.filter(c => measuredVisible() || c !== record)
        .sort((a,b)=>Math.abs(residual(b,model))-Math.abs(residual(a,model)) || a.id.localeCompare(b.id));
      const pageMenu = el("error-page"), size = 12;
      const page = Math.min(Number(pageMenu.value)||0, Math.ceil(scored.length/size)-1);
      pageMenu.replaceChildren();
      for (let i=0;i<scored.length;i+=size) pageMenu.add(option(i/size,(i+1)+"–"+Math.min(scored.length,i+size)));
      pageMenu.value = String(page);
      // One shared scale across the entire visible cohort and all five model columns.
      const scale = Math.max(1,...scored.flatMap(c=>models.map(m=>Math.abs(residual(c,m.id)))));
      setText("diag-note",scored.length+" held-out neurons · "+maskName(mask)+". Values are predicted minus recorded resistance in MΩ. Orange indicates overprediction and blue indicates underprediction. Select a neuron ID to inspect it.");
      for (const c of scored.slice(page*size,(page+1)*size)) {
        const tr=node("tr"), th=node("th"), button=node("button",c.id);
        button.type="button"; button.className="secondary"; th.scope="row";
        button.addEventListener("click",()=>{el("specimen").value=String(cells.indexOf(c));render();el("specimen").focus();});
        th.append(button);tr.append(th);
        for (const m of models) {
          const e=residual(c,m.id), td=node("td",(e>0?"+":"")+display(e));
          const rgb=e>0?"222,128,52":"51,134,185";
          td.style.backgroundColor="rgba("+rgb+","+(.55*Math.sqrt(Math.abs(e)/scale))+")";
          tr.append(td);
        }
        body.append(tr);
      }
      return;
    }
    const headings = mode === "pair" ? ["Neuron","Prediction (MΩ)","Recorded (MΩ)","90% interval (MΩ)"] : coverage ? ["Model","Inside / scored","Coverage","Mean width (MΩ)"] :
      ["Available inputs","Prediction (MΩ)","Change from both (MΩ)","90% interval (MΩ)"];
    headings.forEach(h => header.append(node("th",h)));
    el("diag-head").replaceChildren(header);
    const rows = [];
    let low = 0, high = 100;
    if (mode === "pair") {
      const menu=el("reference-neuron"), previous=menu.value;
      menu.replaceChildren(...cells.filter(c=>c!==record).map(c=>option(c.id,c.id)));
      if (previous && previous!==record.id) menu.value=previous;
      const other=cells.find(c=>c.id===menu.value);
      const first=prediction(record), second=prediction(other);
      for (const c of [record,other]) {
        const p=prediction(c);
        rows.push({label:c.id,start:p.low,end:p.high,point:p.value,
          values:[display(p.value),measuredVisible()?display(c.measured):"Hidden",display(p.low)+" to "+display(p.high)]});
      }
      low=Math.floor(Math.min(first.low,second.low));
      high=Math.max(low+1,Math.ceil(Math.max(first.high,second.high)));
      setText("diag-note",name(model)+" · "+maskName(mask)+". Comparison minus selected prediction: "+withUnit(second.value-first.value)+
        ". Each line is an individual prediction interval. "+(other.group===record.group?"Both neurons come from the same mouse.":"These neurons come from different mice."));
    } else if (coverage) {
      const cohort = cells.filter(r => (measuredVisible() || r !== record) &&
        (el("diag-group").value === "all" || r.annotation === record.annotation));
      setText("diag-note", maskName(mask)+" · "+cohort.length+" scored neurons. The dashed line marks nominal 90% coverage. Small groups give imprecise coverage estimates."+
        (measuredVisible() ? "" : " The concealed specimen is excluded."));
      for (const m of models) {
        const preds = cohort.map(r=>r.predictions[mask][m.id]);
        const hits = preds.filter((p,i)=>p.low<=cohort[i].measured && cohort[i].measured<=p.high).length;
        const pct = cohort.length ? 100*hits/cohort.length : null;
        const width = cohort.length ? preds.reduce((s,p)=>s+p.high-p.low,0)/cohort.length : null;
        rows.push({label:m.label,start:0,end:pct,point:pct,values:[hits+" / "+cohort.length,pct===null?"—":display(pct)+"%",width===null?"—":display(width)]});
      }
    } else {
      const full = modalities.map(m=>m.id).sort().join("+");
      const baseline = record.predictions[full][model].value;
      for (const key of [full,...modalities.map(m=>m.id),"none"]) {
        const p = record.predictions[key][model];
        rows.push({label:maskName(key),start:p.low,end:p.high,point:p.value,
          values:[display(p.value),display(p.value-baseline),display(p.low)+" to "+display(p.high)]});
      }
      low = Math.floor(Math.min(...rows.map(r=>r.start)));
      high = Math.max(low+1,Math.ceil(Math.max(...rows.map(r=>r.end))));
      setText("diag-note",record.id+" · "+name(model)+". Each row scores the same neuron under a different input mask. Dots show estimates and lines show calibrated intervals.");
    }
    graph.setAttribute("aria-label",el("diag-note").textContent);
    function draw(tag,attrs,label) {
      const item = document.createElementNS("http://www.w3.org/2000/svg",tag);
      for (const [key,val] of Object.entries(attrs)) item.setAttribute(key,val);
      if (label!==undefined) item.textContent=label;
      graph.append(item);
    }
    const x=v=>240+400*(v-low)/(high-low);
    if (coverage) draw("line",{x1:x(90),x2:x(90),y1:5,y2:177,stroke:"#895a37","stroke-dasharray":"3 3"});
    rows.forEach((r,i)=>{
      const tr=node("tr"), th=node("th",r.label);
      th.scope="row"; tr.append(th,...r.values.map(v=>node("td",v))); body.append(tr);
      const y=23+34*i;
      draw("text",{x:2,y:y+4,"font-size":14},r.label);
      if (r.point===null) return;
      draw("line",{x1:x(r.start),x2:x(r.end),y1:y,y2:y,stroke:"#69a998","stroke-width":5});
      draw("circle",{cx:x(r.point),cy:y,r:5,fill:"#155647"});
    });
    const unit=coverage?"%":" MΩ";
    draw("text",{x:x(low),y:203},display(low)+unit);
    draw("text",{x:x(high),y:203,"text-anchor":"end"},display(high)+unit);
  }
  el("diagnostic-mode").addEventListener("change",renderDiagnostics);
  el("diag-group").addEventListener("change",renderDiagnostics);
  el("reference-neuron").addEventListener("change",renderDiagnostics);
  el("error-page").addEventListener("change",renderDiagnostics);
  function renderComparison() {
    const fieldMenu = el("sweep-field"), former = fieldMenu.value;
    fieldMenu.replaceChildren();
    for (const block of chosen) {
      data.feature_order[block].forEach((f,i) => fieldMenu.add(option(f, f+" ("+cell().features[block][i].unit+")")));
    }
    if ([...fieldMenu.options].some(o => o.value === former)) fieldMenu.value = former;
    const field = fieldMenu.value;
    const block = [...chosen].find(b => data.feature_order[b].includes(field));
    const chart = el("sweep-chart"), slider = el("sweep-position");
    slider.disabled = !block;
    chart.hidden = !block;
    const colors = ["#236655","#a24b28","#4267a4","#783d88","#526066"];
    let steps = [], selected = Number(slider.value);
    if (block) {
      const i = data.feature_order[block].indexOf(field);
      const observed = cells.map(c => c.features[block][i].value).filter(Number.isFinite);
      const low = Math.min(...observed), high = Math.max(...observed);
      steps = Array.from({length:41}, (_,j) => low+(high-low)*j/40);
      if (cell().features[block][i].unit === "count") steps = steps.map(Math.round);
      setText("sweep-value", field+" = "+display(steps[selected])+" "+cell().features[block][i].unit);
    } else setText("sweep-value","Enable an input modality to sweep a feature.");
    const curves = models.map(m => steps.map(v => evaluateModel(m.id,new Map([[field,v]]))));
    const rows = el("comparison-rows");
    rows.replaceChildren();
    models.forEach((m,i) => {
      const tr = node("tr"), label = node("th",m.label);
      label.scope = "row";
      label.style.borderLeft = "4px solid "+colors[i];
      const baseline = evaluateModel(m.id,new Map());
      tr.append(label,node("td",display(baseline)),node("td",block ? display(curves[i][selected]) : "—"));
      rows.append(tr);
    });
    if (!block) return;
    const lo = Math.floor(Math.min(...curves.flat())), hi = Math.max(lo+1,Math.ceil(Math.max(...curves.flat())));
    chart.replaceChildren();
    function shape(tag,attrs,text) {
      const item = document.createElementNS("http://www.w3.org/2000/svg",tag);
      for (const [k,v] of Object.entries(attrs)) item.setAttribute(k,v);
      if (text !== undefined) item.textContent = text;
      chart.append(item);
    }
    const x=j=>70+12*j, y=v=>155-128*(v-lo)/(hi-lo);
    for (const v of [lo,hi]) {
      shape("line",{x1:70,x2:550,y1:y(v),y2:y(v),stroke:"#b7c6bf"});
      shape("text",{x:4,y:y(v)+4},v+" MΩ");
    }
    shape("line",{x1:x(selected),x2:x(selected),y1:27,y2:155,stroke:"#999","stroke-dasharray":"3 3"});
    curves.forEach((c,i)=>shape("polyline",{points:c.map((v,j)=>x(j)+","+y(v)).join(" "),fill:"none",stroke:colors[i],"stroke-width":2}));
    shape("text",{x:70,y:182},display(steps[0]));
    shape("text",{x:550,y:182,"text-anchor":"end"},display(steps[40]));
  }
  el("sweep-field").addEventListener("change",renderComparison);
  el("sweep-position").addEventListener("input",renderComparison);
  function runPrompt(event) {
    event.preventDefault();
    const model = chosenModel(), fit = data.checkpoint, specimen = cell();
    try {
      const match = /^predict(?: input resistance)?(?: with (.+))?[?!.]?$/i.exec(el("model-command").value.trim());
      if (!match) throw Error("Use ‘predict’ or ‘predict with feature=value’. See the available features below.");
      const edits = new Map();
      for (const item of match[1]?.split(",") || []) {
        const pair = /^\s*(\w+)\s*=\s*([-+]?(?:\d+(?:\.\d*)?|\.\d+)(?:e[-+]?\d+)?)\s*$/i.exec(item);
        if (!pair || !Number.isFinite(Number(pair[2]))) throw Error("Enter a finite numeric value for each named feature.");
        const field = Object.values(data.feature_order).flat().find(k => k.toLowerCase() === pair[1].toLowerCase());
        if (!field || ![...chosen].some(b => data.feature_order[b].includes(field))) throw Error("Unknown or hidden feature: " + pair[1]);
        if (edits.has(field)) throw Error("Enter each feature only once.");
        edits.set(field, Number(pair[2]));
      }
      const key = activeKey(), value = evaluateModel(model, edits);
      const radius = fit.intervals[key][model];
      const context = model === "prior" || !chosen.size ? "Training mean; specimen inputs do not affect this result." : maskName(key) + ".";
      setText("model-answer", name(model) + " · " + specimen.id + " · " + context + " Predicted " + withUnit(value) +
        ". Calibration interval " + withUnit(value-radius) + " to " + withUnit(value+radius) + "." +
        (edits.size ? " Edited-input scenario. Coverage on edited measurements is untested." : ""));
    } catch (error) { setText("model-answer", error.message); }
  }
  for (const [block, fields] of Object.entries(data.feature_order)) {
    fields.forEach((field,i) => el("prompt-fields").append(node("li", field + " · " + cells[0].features[block][i].unit)));
  }
  el("prompt-link").addEventListener("click", event => { event.preventDefault(); el("model-command").focus(); });
  el("model-command").addEventListener("input", () => setText("model-answer", ""));
  el("live-prompt").addEventListener("submit", runPrompt);
  el("workspace").hidden = false;
  el("specimen").addEventListener("change",render);
  el("model").addEventListener("change",render);
  el("reveal").addEventListener("change",render);
  for (const [id,step] of [["prev",-1],["next",1]]) {
    el(id).addEventListener("click",() => {
      el("specimen").selectedIndex = (el("specimen").selectedIndex + step + cells.length) % cells.length;
      render();
    });
  }
  el("export").addEventListener("click",receipt);
  el("qa-form").addEventListener("submit",answerQuestion);
  el("with-geometry").addEventListener("click",() => {
    const next = cells.slice(Number(el("specimen").value)+1).find(row => row.geometry?.nodes?.length) ||
      cells.find(row => row.geometry?.nodes?.length);
    if (!next) return;
    el("specimen").selectedIndex = cells.indexOf(next);
    for (const check of el("modalities").querySelectorAll("input")) {
      if (/morph/i.test(check.value)) { chosen.add(check.value); check.checked = true; }
    }
    render();
    el("geometry").scrollIntoView({block:"center"});
    el("angle").focus({preventScroll:true});
  });
  el("current").addEventListener("input",() => drawSimulation(prediction(cell())));
  el("angle").addEventListener("input",drawGeometry);
  el("bench-mask").addEventListener("change",renderBenchmark);
  window.addEventListener("hashchange",navigate);
  window.addEventListener("resize",renderPanels);
  render();
  renderBenchmark();
  navigate();
})();
