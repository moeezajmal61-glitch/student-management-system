/* SMS Portal front end: dashboard charts from the REST API, the attendance
   sheet (saved through the API), live grade preview, toasts and tooltips.
   Plain JavaScript, no external libraries. */
(function () {
  "use strict";

  const csrf = document.querySelector('meta[name="csrf-token"]')?.content || "";
  const NS = "http://www.w3.org/2000/svg";

  // ------------------------------------------------------------ helpers
  function el(tag, attrs, parent, text) {
    const node = document.createElementNS(NS, tag);
    for (const [k, v] of Object.entries(attrs || {})) node.setAttribute(k, v);
    if (text !== undefined) node.textContent = text;
    if (parent) parent.appendChild(node);
    return node;
  }

  const tooltip = document.getElementById("tooltip");
  function showTip(x, y, value, label) {
    if (!tooltip) return;
    tooltip.replaceChildren();
    const strong = document.createElement("strong");
    strong.textContent = value;
    const span = document.createElement("span");
    span.textContent = label;
    tooltip.append(strong, span);
    tooltip.style.left = x + "px";
    tooltip.style.top = y + "px";
    tooltip.classList.add("show");
  }
  function hideTip() { tooltip && tooltip.classList.remove("show"); }

  const toastEl = document.getElementById("toast");
  let toastTimer;
  function toast(message, isError) {
    if (!toastEl) return;
    toastEl.textContent = message;
    toastEl.classList.toggle("is-error", !!isError);
    toastEl.classList.add("show");
    clearTimeout(toastTimer);
    toastTimer = setTimeout(() => toastEl.classList.remove("show"), 3600);
  }

  // Confirm before destructive form posts (delete student / course).
  document.querySelectorAll("form[data-confirm]").forEach((form) => {
    form.addEventListener("submit", (e) => {
      if (!window.confirm(form.dataset.confirm)) e.preventDefault();
    });
  });

  // Simple tooltips for any element carrying data-tip (e.g. attendance segments).
  document.querySelectorAll("[data-tip]").forEach((node) => {
    node.addEventListener("pointerenter", () => {
      const r = node.getBoundingClientRect();
      const [value, ...rest] = node.dataset.tip.split(" ");
      showTip(r.left + r.width / 2, r.top, value, rest.join(" "));
    });
    node.addEventListener("pointerleave", hideTip);
  });

  // ------------------------------------------------------------ charts
  function areaChart(box, points, threshold) {
    box.replaceChildren();
    if (!points.length) { box.innerHTML = '<p class="chart-loading">No attendance recorded yet.</p>'; return; }
    const w = box.clientWidth, h = box.clientHeight;
    const m = { l: 40, r: 14, t: 12, b: 30 };
    const iw = w - m.l - m.r, ih = h - m.t - m.b;
    const lowest = Math.min(threshold, ...points.map((p) => p.pct));
    const lo = Math.max(0, Math.floor((lowest - 8) / 10) * 10), hi = 100;
    const x = (i) => m.l + (points.length === 1 ? iw / 2 : (i * iw) / (points.length - 1));
    const y = (v) => m.t + ((hi - v) / (hi - lo)) * ih;
    const svg = el("svg", { viewBox: `0 0 ${w} ${h}`, role: "img", "aria-label": "Attendance trend by class day" }, box);

    const step = hi - lo > 40 ? 20 : 10;
    for (let v = lo; v <= hi; v += step) {
      el("line", { x1: m.l, x2: w - m.r, y1: y(v), y2: y(v), class: "grid-line" }, svg);
      el("text", { x: m.l - 8, y: y(v) + 4, "text-anchor": "end", class: "axis-label" }, svg, v + "%");
    }
    const line = points.map((p, i) => `${i ? "L" : "M"}${x(i).toFixed(1)},${y(p.pct).toFixed(1)}`).join("");
    el("path", { d: `${line}L${x(points.length - 1)},${y(lo)}L${x(0)},${y(lo)}Z`, class: "area" }, svg);
    el("line", { x1: m.l, x2: w - m.r, y1: y(threshold), y2: y(threshold), class: "rule" }, svg);
    el("text", { x: w - m.r, y: y(threshold) - 6, "text-anchor": "end", class: "rule-label" }, svg, `${threshold}% required`);
    el("path", { d: line, class: "line" }, svg);

    const every = Math.max(1, Math.ceil(points.length / 6));
    points.forEach((p, i) => {
      if (i % every === 0 || i === points.length - 1) {
        el("text", { x: x(i), y: h - 8, "text-anchor": "middle", class: "axis-label" }, svg, p.label);
      }
    });
    // Latest value, labelled directly.
    const last = points[points.length - 1];
    el("circle", { cx: x(points.length - 1), cy: y(last.pct), r: 4.5, class: "dot" }, svg);

    // Crosshair + tooltip that snaps to the nearest class day (pointer and keyboard).
    const cross = el("line", { y1: m.t, y2: m.t + ih, class: "crosshair", visibility: "hidden" }, svg);
    const dot = el("circle", { r: 5, class: "dot", visibility: "hidden" }, svg);
    const hit = el("rect", { x: m.l, y: 0, width: iw, height: h, fill: "transparent", tabindex: 0, "aria-label": "Use left and right arrow keys to read each day" }, svg);
    let index = points.length - 1;
    function show(i) {
      index = Math.max(0, Math.min(points.length - 1, i));
      const p = points[index];
      cross.setAttribute("x1", x(index)); cross.setAttribute("x2", x(index));
      dot.setAttribute("cx", x(index)); dot.setAttribute("cy", y(p.pct));
      cross.setAttribute("visibility", "visible"); dot.setAttribute("visibility", "visible");
      const r = svg.getBoundingClientRect();
      showTip(r.left + (x(index) / w) * r.width, r.top + (y(p.pct) / h) * r.height, `${p.pct}%`, `${p.label}, ${p.classes} class records`);
    }
    function hide() { cross.setAttribute("visibility", "hidden"); dot.setAttribute("visibility", "hidden"); hideTip(); }
    hit.addEventListener("pointermove", (e) => {
      const r = svg.getBoundingClientRect();
      const px = ((e.clientX - r.left) / r.width) * w;
      show(Math.round(((px - m.l) / iw) * (points.length - 1)));
    });
    hit.addEventListener("pointerleave", hide);
    hit.addEventListener("focus", () => show(index));
    hit.addEventListener("blur", hide);
    hit.addEventListener("keydown", (e) => {
      if (e.key === "ArrowLeft") { show(index - 1); e.preventDefault(); }
      if (e.key === "ArrowRight") { show(index + 1); e.preventDefault(); }
    });
  }

  function roundedBarPath(x0, y0, x1, y1, r, horizontal) {
    // Rounded data-end, square at the baseline.
    if (horizontal) {
      r = Math.min(r, (x1 - x0), (y1 - y0) / 2);
      return `M${x0},${y0}H${x1 - r}Q${x1},${y0} ${x1},${y0 + r}V${y1 - r}Q${x1},${y1} ${x1 - r},${y1}H${x0}Z`;
    }
    r = Math.min(r, (y1 - y0), (x1 - x0) / 2);
    return `M${x0},${y1}V${y0 + r}Q${x0},${y0} ${x0 + r},${y0}H${x1 - r}Q${x1},${y0} ${x1},${y0 + r}V${y1}Z`;
  }

  function columnChart(box, items, unit) {
    box.replaceChildren();
    const w = box.clientWidth, h = box.clientHeight;
    const m = { l: 8, r: 8, t: 22, b: 30 };
    const iw = w - m.l - m.r, ih = h - m.t - m.b;
    const max = Math.max(1, ...items.map((d) => d.value));
    const slot = iw / items.length, bw = Math.min(24, slot * 0.5);
    const svg = el("svg", { viewBox: `0 0 ${w} ${h}`, role: "img", "aria-label": "Students per CGPA band" }, box);
    el("line", { x1: m.l, x2: w - m.r, y1: m.t + ih, y2: m.t + ih, class: "grid-line" }, svg);
    items.forEach((d, i) => {
      const cx = m.l + slot * i + slot / 2;
      const bh = d.value ? Math.max(3, (d.value / max) * ih) : 0;
      if (bh) el("path", { d: roundedBarPath(cx - bw / 2, m.t + ih - bh, cx + bw / 2, m.t + ih, 4), class: "bar" }, svg);
      el("text", { x: cx, y: m.t + ih - bh - 7, "text-anchor": "middle", class: "value-label" }, svg, d.value);
      el("text", { x: cx, y: h - 9, "text-anchor": "middle", class: "axis-label" }, svg, d.label);
      const hit = el("rect", { x: cx - slot / 2, y: m.t, width: slot, height: ih, class: "bar-hit", tabindex: 0 }, svg);
      const tip = () => { const r = svg.getBoundingClientRect(); showTip(r.left + (cx / w) * r.width, r.top + ((m.t + ih - bh) / h) * r.height, `${d.value} ${unit}`, `CGPA ${d.label}`); };
      hit.addEventListener("pointerenter", tip); hit.addEventListener("focus", tip);
      hit.addEventListener("pointerleave", hideTip); hit.addEventListener("blur", hideTip);
    });
  }

  function barList(box, items, unit) {
    box.replaceChildren();
    const w = box.clientWidth;
    const rowH = 34, bh = 12;
    const h = Math.max(box.clientHeight, items.length * rowH + 4);
    const labelW = Math.min(150, w * 0.42), valueW = 30;
    const iw = w - labelW - valueW - 8;
    const max = Math.max(1, ...items.map((d) => d.value));
    const svg = el("svg", { viewBox: `0 0 ${w} ${h}`, role: "img", "aria-label": "Students per program" }, box);
    items.forEach((d, i) => {
      const cy = i * rowH + rowH / 2 + 2;
      const len = Math.max(3, (d.value / max) * iw);
      el("text", { x: 0, y: cy + 4, class: "axis-label", style: "font-size:12.5px;fill:var(--text)" }, svg, d.label);
      el("path", { d: roundedBarPath(labelW, cy - bh / 2, labelW + len, cy + bh / 2, 4, true), class: "bar" }, svg);
      el("text", { x: labelW + len + 8, y: cy + 4, class: "value-label" }, svg, d.value);
      const hit = el("rect", { x: 0, y: cy - rowH / 2, width: w, height: rowH, class: "bar-hit", tabindex: 0 }, svg);
      const tip = () => { const r = svg.getBoundingClientRect(); showTip(r.left + ((labelW + len) / w) * r.width, r.top + ((cy - bh / 2) / h) * r.height, `${d.value} ${unit}`, d.full); };
      hit.addEventListener("pointerenter", tip); hit.addEventListener("focus", tip);
      hit.addEventListener("pointerleave", hideTip); hit.addEventListener("blur", hideTip);
    });
  }

  const charts = document.querySelectorAll("[data-chart]");
  if (charts.length) {
    fetch("/api/v1/dashboard", { headers: { Accept: "application/json" } })
      .then((res) => { if (!res.ok) throw new Error(res.status); return res.json(); })
      .then((data) => {
        const draw = () => charts.forEach((box) => {
          const kind = box.dataset.chart;
          if (kind === "trend") areaChart(box, data.attendance_trend, data.threshold);
          if (kind === "cgpa") columnChart(box, data.cgpa_bands.map((b) => ({ label: b.label.replace(" – ", "–"), value: b.count })), "students");
          if (kind === "programs") barList(box, data.programs.map((p) => ({ label: p.program.replace(/^BS /, ""), full: p.program, value: p.students })), "students");
        });
        draw();
        let t;
        window.addEventListener("resize", () => { clearTimeout(t); t = setTimeout(draw, 150); });
      })
      .catch(() => charts.forEach((box) => { box.innerHTML = '<p class="chart-loading">Chart could not be loaded. Refresh the page.</p>'; }));
  }

  // ------------------------------------------------------------ attendance sheet
  const sheet = document.getElementById("attendance-sheet");
  if (sheet) {
    const threshold = Number(sheet.dataset.threshold || 75);
    const tally = () => {
      const counts = { present: 0, late: 0, absent: 0 };
      sheet.querySelectorAll('input[type="radio"]:checked').forEach((r) => { counts[r.value] += 1; });
      for (const [k, v] of Object.entries(counts)) {
        const node = document.querySelector(`[data-count="${k}"]`);
        if (node) node.textContent = v;
      }
    };
    sheet.addEventListener("change", tally);
    tally();
    sheet.querySelector("[data-all]")?.addEventListener("click", () => {
      sheet.querySelectorAll('input[value="present"]').forEach((r) => { r.checked = true; });
      tally();
    });

    function renderSoFar(cell, s) {
      cell.replaceChildren();
      const wrap = document.createElement("span"); wrap.className = "meter-cell";
      const meter = document.createElement("span"); meter.className = "meter " + (s.pct < threshold ? "meter-low" : "meter-ok");
      const fill = document.createElement("span"); fill.style.width = s.pct + "%";
      const tick = document.createElement("i"); tick.style.left = threshold + "%";
      meter.append(fill, tick);
      const pct = document.createElement("span"); pct.textContent = s.pct.toFixed(1) + "%";
      wrap.append(meter, pct);
      const sub = document.createElement("small"); sub.className = "sub"; sub.textContent = `${s.attended} of ${s.total} classes`;
      cell.append(wrap, sub);
    }

    sheet.addEventListener("submit", async (e) => {
      e.preventDefault();
      const button = sheet.querySelector('button[type="submit"]');
      const records = [...sheet.querySelectorAll('input[type="radio"]:checked')].map((r) => ({
        student_id: Number(r.name.slice(7)), status: r.value,
      }));
      button.disabled = true;
      try {
        const res = await fetch(sheet.dataset.api, {
          method: "POST",
          headers: { "Content-Type": "application/json", "X-CSRF-Token": csrf },
          body: JSON.stringify({ course_id: Number(sheet.dataset.course), date: sheet.dataset.date, records }),
        });
        const data = await res.json();
        if (!res.ok) throw new Error(data.error || "Attendance could not be saved.");
        for (const [id, s] of Object.entries(data.summaries)) {
          const cell = sheet.querySelector(`[data-sofar="${id}"]`);
          if (cell) renderSoFar(cell, s);
        }
        document.querySelectorAll(".nav-badge, .bell span").forEach((n) => { n.textContent = data.alerts; });
        toast(`Attendance saved for ${data.saved} students in ${data.course}.`);
      } catch (err) {
        toast(err.message, true);
      } finally {
        button.disabled = false;
      }
    });
  }

  // ------------------------------------------------------------ marks sheet: live grade preview
  const marks = document.getElementById("marks-sheet");
  if (marks) {
    const scale = JSON.parse(marks.dataset.scale);
    marks.addEventListener("input", (e) => {
      if (!e.target.classList.contains("marks-input")) return;
      const row = e.target.closest("tr");
      const value = parseFloat(e.target.value);
      const gradeEl = row.querySelector("[data-grade]"), gpEl = row.querySelector("[data-gp]");
      if (Number.isNaN(value) || value < 0 || value > 100) {
        gradeEl.textContent = "—"; gradeEl.className = "grade"; gpEl.textContent = "—";
        e.target.setCustomValidity(Number.isNaN(value) ? "" : "Marks must be between 0 and 100.");
        return;
      }
      e.target.setCustomValidity("");
      const [, letter, point] = scale.find(([min]) => value >= min) || [0, "F", 0];
      gradeEl.textContent = letter; gradeEl.className = "grade grade-" + letter[0];
      gpEl.textContent = point.toFixed(2);
    });
  }
})();
