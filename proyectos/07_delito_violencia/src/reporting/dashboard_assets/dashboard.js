/* ===========================================================================
   Dashboard EDA — lógica e interfaz (JavaScript puro, sin librerías ni internet)
   Todo texto proveniente del dataset (nombres de columnas, categorías, celdas) se
   inserta con textContent / createTextNode, nunca con innerHTML.
   =========================================================================== */
(function () {
  "use strict";

  /* ----------------------------------------------------------------- errores visibles (depuración) */
  window.__dashErrors = [];
  window.addEventListener("error", function (e) {
    if (/ResizeObserver loop/.test(String(e.message))) { e.stopImmediatePropagation(); return; } // aviso inofensivo del navegador
    window.__dashErrors.push(String(e.message));
    document.documentElement.setAttribute("data-js-errors", String(window.__dashErrors.length));
    document.documentElement.setAttribute("data-js-msg", window.__dashErrors[0]);
  });

  /* ----------------------------------------------------------------- datos */
  var DATA = JSON.parse(document.getElementById("dashboard-data").textContent);
  var COLS = DATA.columns;
  var BY_NAME = {};
  COLS.forEach(function (c) { BY_NAME[c.name] = c; });
  var NUM_COLS = COLS.filter(function (c) { return c.numeric; });
  var CAT_COLS = COLS.filter(function (c) { return c.categorical; });
  var DATE_COLS = COLS.filter(function (c) { return c.datetime; });

  var KIND = {
    numeric: { label: "Numérica", color: "var(--series-1)", ink: "#fff" },
    categorical: { label: "Categórica", color: "var(--series-2)", ink: "#fff" },
    boolean: { label: "Booleana", color: "var(--series-3)", ink: "#fff" },
    datetime: { label: "Fecha", color: "var(--series-4)", ink: "#0b0b0b" },
    text: { label: "Texto libre", color: "var(--series-7)", ink: "#fff" },
    other: { label: "Otra", color: "var(--muted-mark)", ink: "#0b0b0b" }
  };
  var SEV = {
    critical: { label: "Crítica", order: 0 }, serious: { label: "Grave", order: 1 },
    warning: { label: "Atención", order: 2 }, good: { label: "Correcto", order: 3 }
  };
  var SEV_ICON = {
    critical: '<path d="M5 1h6l4 4v6l-4 4H5l-4-4V5z" fill="currentColor"/><path d="M8 4.5v4.2M8 10.6v1" stroke="#fff" stroke-width="1.6" stroke-linecap="round"/>',
    serious: '<path d="M8 1.2l7 13H1z" fill="currentColor"/><path d="M8 6v4M8 11.6v.9" stroke="#0b0b0b" stroke-width="1.6" stroke-linecap="round"/>',
    warning: '<path d="M8 1l7 7-7 7-7-7z" fill="currentColor"/><path d="M8 5.2v3.6M8 10.4v.9" stroke="#0b0b0b" stroke-width="1.6" stroke-linecap="round"/>',
    good: '<circle cx="8" cy="8" r="7" fill="currentColor"/><path d="M4.8 8.2l2.2 2.2 4.2-4.6" stroke="#fff" stroke-width="1.8" fill="none" stroke-linecap="round" stroke-linejoin="round"/>'
  };

  /* ----------------------------------------------------------------- utilidades DOM */
  var SVGNS = "http://www.w3.org/2000/svg";
  function setAttrs(node, attrs) {
    for (var k in attrs) {
      if (!Object.prototype.hasOwnProperty.call(attrs, k) || attrs[k] === null || attrs[k] === undefined || attrs[k] === false) continue;
      if (k === "class") node.setAttribute("class", attrs[k]);
      else if (k === "text") node.textContent = attrs[k];
      else if (k.slice(0, 2) === "on" && typeof attrs[k] === "function") node.addEventListener(k.slice(2), attrs[k]);
      else node.setAttribute(k, attrs[k] === true ? "" : attrs[k]);
    }
  }
  function append(node, children) {
    (children || []).forEach(function (ch) {
      if (ch === null || ch === undefined || ch === false) return;
      if (Array.isArray(ch)) append(node, ch);
      else node.appendChild(typeof ch === "string" || typeof ch === "number" ? document.createTextNode(String(ch)) : ch);
    });
    return node;
  }
  function el(tag, attrs) { var n = document.createElement(tag); setAttrs(n, attrs || {}); return append(n, Array.prototype.slice.call(arguments, 2)); }
  function sv(tag, attrs) { var n = document.createElementNS(SVGNS, tag); setAttrs(n, attrs || {}); return append(n, Array.prototype.slice.call(arguments, 2)); }
  function clear(node) { while (node.firstChild) node.removeChild(node.firstChild); return node; }
  function icon(sev) { var s = sv("svg", { viewBox: "0 0 16 16", "aria-hidden": "true" }); s.innerHTML = SEV_ICON[sev]; return s; } // contenido fijo, no del dataset

  /* ----------------------------------------------------------------- formato */
  var nf0 = new Intl.NumberFormat("es", { maximumFractionDigits: 0, useGrouping: "always" });
  var nf2 = new Intl.NumberFormat("es", { maximumFractionDigits: 2 });
  var nf1 = new Intl.NumberFormat("es", { maximumFractionDigits: 1 });
  function fmt(n, full) {
    if (n === null || n === undefined || isNaN(n)) return "—";
    var a = Math.abs(n);
    if (a >= 1e12) return n.toExponential(2).replace(".", ",").replace("e+", "e"); // evita números de 19 dígitos
    if (!full && a >= 1e9) return nf1.format(n / 1e9) + " G";
    if (!full && a >= 1e6) return nf1.format(n / 1e6) + " M";
    if (!full && a >= 1e4) return nf1.format(n / 1e3) + " K";
    if (a >= 1000) return nf0.format(n);
    if (a >= 100) return nf1.format(n);
    return nf2.format(n);
  }
  function fmtInt(n) { return nf0.format(n); }
  function pct(n, d) { return (n === null || n === undefined) ? "—" : new Intl.NumberFormat("es", { maximumFractionDigits: d === undefined ? 1 : d }).format(n) + " %"; }
  function trunc(s, n) { s = String(s); return s.length > n ? s.slice(0, n - 1) + "…" : s; }
  function clamp(v, a, b) { return Math.max(a, Math.min(b, v)); }

  /* Quita etiquetas de eje que se pisarían entre sí (según el largo del texto). */
  function thinTicks(ticks, X, label) {
    var out = [], lastEnd = -1e9;
    ticks.forEach(function (tk) {
      var text = label(tk), half = (String(text).length * 6.4 + 12) / 2, x = X(tk);
      if (x - half >= lastEnd) { out.push(tk); lastEnd = x + half; }
    });
    return out;
  }
  function niceStep(range, count) {
    var rough = range / Math.max(1, count), mag = Math.pow(10, Math.floor(Math.log10(rough))), n = rough / mag;
    return (n < 1.5 ? 1 : n < 3 ? 2 : n < 7 ? 5 : 10) * mag;
  }
  function niceScale(min, max, count) {
    if (min === max) { max = min + 1; }
    var step = niceStep(max - min, count || 4), lo = Math.floor(min / step) * step, hi = Math.ceil(max / step) * step, ticks = [];
    for (var v = lo; v <= hi + step / 2; v += step) ticks.push(Math.abs(v) < step / 1e6 ? 0 : v);
    return { min: lo, max: hi, ticks: ticks, step: step };
  }

  /* ----------------------------------------------------------------- tooltip global */
  var tipEl = document.getElementById("tooltip");
  function tipShow(build, x, y) {
    clear(tipEl); append(tipEl, [build()]);
    tipEl.classList.add("show");
    var r = tipEl.getBoundingClientRect(), nx = x + 14, ny = y + 14;
    if (nx + r.width > window.innerWidth - 8) nx = x - r.width - 14;
    if (ny + r.height > window.innerHeight - 8) ny = y - r.height - 14;
    tipEl.style.left = Math.max(4, nx) + "px"; tipEl.style.top = Math.max(4, ny) + "px";
  }
  function tipHide() { tipEl.classList.remove("show"); }
  function tipRows(title, rows) { // rows: [{key:color, name, value}]
    var box = el("div", {});
    if (title) box.appendChild(el("div", { class: "t-title", text: title }));
    rows.forEach(function (r) {
      var line = el("div", { class: "t-row" });
      if (r.key) line.appendChild(el("span", { class: "t-key", style: "background:" + r.key }));
      line.appendChild(el("span", { class: "t-val", text: r.value }));
      if (r.name) line.appendChild(el("span", { class: "muted", text: r.name }));
      box.appendChild(line);
    });
    return box;
  }
  function attachTip(node, build, focusable) {
    node.addEventListener("pointermove", function (e) { tipShow(build, e.clientX, e.clientY); });
    node.addEventListener("pointerleave", tipHide);
    if (focusable) {
      node.setAttribute("tabindex", "0");
      node.addEventListener("focus", function () { var b = node.getBoundingClientRect(); tipShow(build, b.left + b.width / 2, b.top); });
      node.addEventListener("blur", tipHide);
    }
  }

  /* ----------------------------------------------------------------- CSV */
  function downloadCSV(name, headers, rows) {
    function cell(v) { v = v === null || v === undefined ? "" : String(v); return /[",\n;]/.test(v) ? '"' + v.replace(/"/g, '""') + '"' : v; }
    var text = "﻿" + [headers].concat(rows).map(function (r) { return r.map(cell).join(","); }).join("\n");
    var url = URL.createObjectURL(new Blob([text], { type: "text/csv;charset=utf-8" }));
    var a = el("a", { href: url, download: name }); document.body.appendChild(a); a.click();
    setTimeout(function () { URL.revokeObjectURL(url); a.remove(); }, 500);
  }

  /* ----------------------------------------------------------------- tabla genérica (también gemela de gráficos) */
  function dataTable(headers, rows, opts) {
    opts = opts || {};
    var state = { sort: -1, dir: 1 };
    var table = el("table", { class: "data" });
    var thead = el("thead"), tbody = el("tbody");
    table.appendChild(thead); table.appendChild(tbody);
    function render() {
      clear(thead); clear(tbody);
      var tr = el("tr");
      headers.forEach(function (h, i) {
        var th = el("th", { scope: "col", class: (opts.numeric && opts.numeric.indexOf(i) >= 0) ? "r" : "", tabindex: 0, text: h });
        if (state.sort === i) th.setAttribute("aria-sort", state.dir > 0 ? "ascending" : "descending");
        function sortBy() { state.dir = state.sort === i ? -state.dir : 1; state.sort = i; render(); }
        th.addEventListener("click", sortBy);
        th.addEventListener("keydown", function (e) { if (e.key === "Enter" || e.key === " ") { e.preventDefault(); sortBy(); } });
        tr.appendChild(th);
      });
      thead.appendChild(tr);
      var data = rows.slice();
      if (state.sort >= 0) {
        var k = state.sort, d = state.dir;
        data.sort(function (a, b) {
          var x = a[k], y = b[k], nx = x === null || x === undefined || x === "", ny = y === null || y === undefined || y === "";
          if (nx || ny) return nx && ny ? 0 : nx ? 1 : -1;
          var fx = parseFloat(String(x).replace(",", ".")), fy = parseFloat(String(y).replace(",", "."));
          if (!isNaN(fx) && !isNaN(fy) && /^-?[\d.,]+\s*%?$/.test(String(x)) && /^-?[\d.,]+\s*%?$/.test(String(y))) return (fx - fy) * d;
          return String(x).localeCompare(String(y), "es", { numeric: true }) * d;
        });
      }
      data.forEach(function (r) {
        var row = el("tr", opts.onRow ? { class: "clickable", tabindex: 0 } : {});
        if (opts.onRow) {
          row.addEventListener("click", function () { opts.onRow(r); });
          row.addEventListener("keydown", function (e) { if (e.key === "Enter") opts.onRow(r); });
        }
        r.forEach(function (v, i) {
          var isNum = opts.numeric && opts.numeric.indexOf(i) >= 0;
          var isNull = v === null || v === undefined;
          row.appendChild(el("td", { class: (isNum ? "r " : "") + (isNull ? "nul" : ""), title: isNull ? "" : String(v), text: isNull ? "NaN" : String(v) }));
        });
        tbody.appendChild(row);
      });
    }
    render();
    return el("div", { class: "table-wrap", style: opts.maxHeight ? "max-height:" + opts.maxHeight : null }, table);
  }

  /* ----------------------------------------------------------------- ancho responsivo */
  var CURW = 620;
  function responsive(box, draw) { // redibuja cuando cambia el ancho del contenedor
    var last = 0;
    function run() { var w = box.clientWidth; if (w > 0) CURW = clamp(w, 280, 1100); last = w; draw(); }
    draw();
    if (window.ResizeObserver) {
      new ResizeObserver(function () { window.requestAnimationFrame(function () { var w = box.clientWidth; if (w > 0 && Math.abs(w - last) > 12) run(); }); }).observe(box);
    }
  }

  /* ----------------------------------------------------------------- tarjeta con gemela de tabla */
  function card(title, sub, build, tableSpec, extra) {
    var box = el("div", { class: "chart-box" });
    var showTable = false, tableBtn = null;
    var c = el("section", { class: "card" });
    var tools = el("div", { class: "card-tools" });
    if (extra) append(tools, [extra]);
    if (tableSpec && (typeof tableSpec === "function" || (tableSpec.rows && tableSpec.rows.length))) {
      tableBtn = el("button", { class: "mini-btn", type: "button", "aria-pressed": "false", title: "Alternar entre gráfico y tabla de valores", text: "Tabla" });
      tableBtn.addEventListener("click", function () { showTable = !showTable; tableBtn.setAttribute("aria-pressed", String(showTable)); draw(); });
      tools.appendChild(tableBtn);
    }
    c.appendChild(el("div", { class: "card-head" }, el("div", {}, el("h3", { text: title }), sub ? el("div", { class: "sub", text: sub }) : null), tools));
    c.appendChild(box);
    function draw() {
      clear(box);
      var spec = typeof tableSpec === "function" ? tableSpec() : tableSpec;
      if (showTable && spec) box.appendChild(dataTable(spec.headers, spec.rows, { numeric: spec.numeric, maxHeight: "340px" }));
      else box.appendChild(build());
    }
    c.redraw = draw; responsive(box, draw);
    return c;
  }
  function emptyState(msg) { return el("div", { class: "empty", text: msg }); }

  /* ----------------------------------------------------------------- formas con extremo redondeado */
  function barPathH(x, y, w, h, r) { // base cuadrada a la izquierda, extremo derecho redondeado
    r = Math.min(r, w, h / 2);
    if (w <= 0) return "";
    return "M" + x + "," + y + "h" + (w - r) + "a" + r + "," + r + " 0 0 1 " + r + "," + r + "v" + (h - 2 * r) + "a" + r + "," + r + " 0 0 1 " + (-r) + "," + r + "h" + (-(w - r)) + "z";
  }
  function barPathV(x, y, w, h, r) { // base cuadrada abajo, extremo superior redondeado
    r = Math.min(r, w / 2, h);
    if (h <= 0) return "";
    return "M" + x + "," + (y + h) + "v" + (-(h - r)) + "a" + r + "," + r + " 0 0 1 " + r + "," + (-r) + "h" + (w - 2 * r) + "a" + r + "," + r + " 0 0 1 " + r + "," + r + "v" + (h - r) + "z";
  }

  /* ----------------------------------------------------------------- gráfico: barras horizontales ordenadas */
  function hbar(items, o) {
    o = o || {};
    if (!items.length) return emptyState("Sin datos para mostrar.");
    var W = o.width || CURW, rowH = o.rowH || 26, barH = 14;
    var longest = Math.max.apply(null, items.map(function (i) { return Math.min(i.label.length, o.maxLabel || 28); }));
    var labelW = o.labelW || clamp(longest * 6.4 + 10, 70, 230), padR = o.padR || 70;
    var max = o.max !== undefined ? o.max : Math.max.apply(null, items.map(function (i) { return i.value; })) || 1;
    var H = items.length * rowH + 6, plotW = W - labelW - padR;
    var svg = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": o.aria || "Gráfico de barras" });
    svg.appendChild(sv("line", { class: "axis-line", x1: labelW, x2: labelW, y1: 0, y2: H - 4 }));
    items.forEach(function (it, i) {
      var y = i * rowH + 3, w = Math.max(it.value > 0 ? 2 : 0, plotW * it.value / max);
      var g = sv("g", { class: "hoverable", style: it.onClick ? "cursor:pointer" : null });
      g.appendChild(sv("text", { x: labelW - 8, y: y + rowH / 2 + 1, "text-anchor": "end", "dominant-baseline": "middle", text: trunc(it.label, o.maxLabel || 28) }));
      g.appendChild(sv("path", { class: "mark", d: barPathH(labelW, y + (rowH - barH) / 2, w, barH, 4), fill: it.color || o.color || "var(--series-1)" }));
      g.appendChild(sv("text", { class: "strong", x: labelW + w + 6, y: y + rowH / 2 + 1, "dominant-baseline": "middle", text: it.text !== undefined ? it.text : fmt(it.value) }));
      g.appendChild(sv("rect", { class: "hit", x: 0, y: y - 1, width: W, height: rowH }));
      attachTip(g, function () { return tipRows(it.label, [{ key: it.color || o.color || "var(--series-1)", value: it.tip || it.text || fmt(it.value, true), name: it.tipName || "" }]); }, items.length <= 60);
      if (it.onClick) g.addEventListener("click", it.onClick);
      svg.appendChild(g);
    });
    return svg;
  }

  /* ----------------------------------------------------------------- gráfico: columnas verticales */
  function columns(items, o) {
    o = o || {};
    if (!items.length) return emptyState("Sin datos para mostrar.");
    var W = o.width || CURW, H = o.height || 230, padL = 46, padR = 8, padT = 10, padB = o.rotate ? 52 : 26;
    var maxV = Math.max.apply(null, items.map(function (i) { return i.value; })) || 1;
    var sc = niceScale(0, maxV, 4), plotW = W - padL - padR, plotH = H - padT - padB, band = plotW / items.length;
    var svg = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": o.aria || "Gráfico de columnas" });
    sc.ticks.forEach(function (t) {
      var y = padT + plotH - plotH * t / sc.max;
      svg.appendChild(sv("line", { class: "grid-line", x1: padL, x2: W - padR, y1: y, y2: y }));
      svg.appendChild(sv("text", { x: padL - 6, y: y, "text-anchor": "end", "dominant-baseline": "middle", text: fmt(t, t < 10000) }));
    });
    svg.appendChild(sv("line", { class: "axis-line", x1: padL, x2: W - padR, y1: padT + plotH, y2: padT + plotH }));
    var every = Math.ceil(items.length / (o.rotate ? 40 : Math.max(4, Math.floor(plotW / 44))));
    items.forEach(function (it, i) {
      var bw = Math.min(24, band * 0.7), x = padL + band * i + (band - bw) / 2, h = plotH * it.value / sc.max, y = padT + plotH - h;
      var g = sv("g", { class: "hoverable" });
      g.appendChild(sv("path", { class: "mark", d: barPathV(x, y, bw, h, 4), fill: it.color || o.color || "var(--series-1)" }));
      g.appendChild(sv("rect", { class: "hit", x: padL + band * i, y: padT, width: band, height: plotH }));
      attachTip(g, function () { return tipRows(it.label, [{ key: it.color || o.color || "var(--series-1)", value: fmt(it.value, true), name: o.unit || "" }]); }, items.length <= 40);
      svg.appendChild(g);
      if (i % every === 0) {
        var tx = padL + band * i + band / 2;
        svg.appendChild(sv("text", o.rotate ? { x: tx, y: padT + plotH + 10, "text-anchor": "end", transform: "rotate(-45 " + tx + " " + (padT + plotH + 10) + ")", text: trunc(it.label, 14) } : { x: tx, y: padT + plotH + 16, "text-anchor": "middle", text: trunc(it.label, 10) }));
      }
    });
    return svg;
  }

  /* ----------------------------------------------------------------- gráfico: histograma */
  function histogram(h, o) {
    o = o || {};
    if (!h || !h.counts || !h.counts.length) return emptyState("Sin datos para mostrar.");
    var compact = !!o.compact, W = o.width || (compact ? 300 : CURW), H = o.height || (compact ? 110 : 230);
    var padL = compact ? 6 : 46, padR = 8, padT = 8, padB = compact ? 18 : 26;
    var x0 = h.edges[0], x1 = h.edges[h.edges.length - 1], span = (x1 - x0) || 1;
    var maxC = Math.max.apply(null, h.counts) || 1, sc = niceScale(0, maxC, compact ? 2 : 4);
    var plotW = W - padL - padR, plotH = H - padT - padB;
    function X(v) { return padL + plotW * (v - x0) / span; }
    var svg = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": o.aria || "Histograma" });
    if (!compact) sc.ticks.forEach(function (t) {
      var y = padT + plotH - plotH * t / sc.max;
      svg.appendChild(sv("line", { class: "grid-line", x1: padL, x2: W - padR, y1: y, y2: y }));
      svg.appendChild(sv("text", { x: padL - 6, y: y, "text-anchor": "end", "dominant-baseline": "middle", text: fmt(t, t < 10000) }));
    });
    svg.appendChild(sv("line", { class: "axis-line", x1: padL, x2: W - padR, y1: padT + plotH, y2: padT + plotH }));
    h.counts.forEach(function (c, i) {
      var xa = X(h.edges[i]), xb = X(h.edges[i + 1]), w = Math.max(1, xb - xa - 2), bh = plotH * c / sc.max, y = padT + plotH - bh;
      var g = sv("g", { class: "hoverable" });
      g.appendChild(sv("path", { class: "mark", d: barPathV(xa + 1, y, w, bh, Math.min(4, w / 2)), fill: "var(--series-1)" }));
      g.appendChild(sv("rect", { class: "hit", x: xa, y: padT, width: xb - xa, height: plotH }));
      attachTip(g, function () { return tipRows(fmt(h.edges[i], true) + " – " + fmt(h.edges[i + 1], true), [{ key: "var(--series-1)", value: fmtInt(c), name: "registros" }]); }, false);
      svg.appendChild(g);
    });
    var xt = niceScale(x0, x1, compact ? 2 : 5);
    var ticks = compact ? [x0, x1] : thinTicks(xt.ticks.filter(function (t) { return t >= x0 - 1e-9 && t <= x1 + 1e-9; }), X, function (v) { return fmt(v, true); });
    ticks.forEach(function (t, i) {
      var anchor = compact ? (i === 0 ? "start" : "end") : "middle";
      svg.appendChild(sv("text", { x: X(t), y: padT + plotH + 15, "text-anchor": anchor, text: fmt(t, true) }));
    });
    (o.lines || []).forEach(function (ln) {
      if (ln.v === null || ln.v === undefined || ln.v < x0 || ln.v > x1) return;
      svg.appendChild(sv("line", { x1: X(ln.v), x2: X(ln.v), y1: padT, y2: padT + plotH, stroke: ln.color, "stroke-width": 2 }));
    });
    return svg;
  }

  /* ----------------------------------------------------------------- gráfico: boxplot horizontal */
  function boxplot(n) {
    var o = n.outliers, W = CURW, H = 76, padL = 12, padR = 12, lo = n.min, hi = n.max, span = (hi - lo) || 1;
    function X(v) { return padL + (W - padL - padR) * (v - lo) / span; }
    var svg = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Boxplot" });
    var y = 28, h = 22;
    svg.appendChild(sv("line", { class: "axis-line", x1: padL, x2: W - padR, y1: y + h + 12, y2: y + h + 12 }));
    svg.appendChild(sv("line", { x1: X(o.whisker_low), x2: X(o.whisker_high), y1: y + h / 2, y2: y + h / 2, stroke: "var(--ink-2)", "stroke-width": 2 }));
    [o.whisker_low, o.whisker_high].forEach(function (v) { svg.appendChild(sv("line", { x1: X(v), x2: X(v), y1: y + 4, y2: y + h - 4, stroke: "var(--ink-2)", "stroke-width": 2 })); });
    var box = sv("rect", { x: X(n.q1), y: y, width: Math.max(3, X(n.q3) - X(n.q1)), height: h, rx: 4, fill: "var(--series-1)", "fill-opacity": 0.28, stroke: "var(--series-1)", "stroke-width": 2 });
    attachTip(box, function () { return tipRows("Rango intercuartílico", [{ key: "var(--series-1)", value: fmt(n.q1, true) + " – " + fmt(n.q3, true), name: "Q1 – Q3" }]); }, false);
    svg.appendChild(box);
    svg.appendChild(sv("line", { x1: X(n.median), x2: X(n.median), y1: y - 3, y2: y + h + 3, stroke: "var(--ink)", "stroke-width": 3 }));
    [[n.min, "start", "mín"], [n.max, "end", "máx"]].forEach(function (p) {
      var out = (p[2] === "mín" && n.min < o.lower) || (p[2] === "máx" && n.max > o.upper);
      if (out) svg.appendChild(sv("circle", { cx: X(p[0]), cy: y + h / 2, r: 4, fill: "var(--critical)", class: "dot-ring" }));
      svg.appendChild(sv("text", { x: X(p[0]), y: y + h + 26, "text-anchor": p[1], text: p[2] + " " + fmt(p[0], true) }));
    });
    svg.appendChild(sv("text", { class: "strong", x: X(n.median), y: y - 8, "text-anchor": "middle", text: "mediana " + fmt(n.median, true) }));
    return svg;
  }

  /* ----------------------------------------------------------------- gráfico: línea de tiempo */
  function lineChart(points, o) { // points: [{t, v}] ordenados
    o = o || {};
    if (points.length < 2) return emptyState(points.length ? "Solo hay un período con datos." : "No hay registros en el rango elegido.");
    var W = CURW, H = 250, padL = 48, padR = 16, padT = 14, padB = 28;
    var t0 = points[0].t, t1 = points[points.length - 1].t, maxV = Math.max.apply(null, points.map(function (p) { return p.v; })) || 1;
    var sc = niceScale(0, maxV, 4), plotW = W - padL - padR, plotH = H - padT - padB;
    function X(t) { return padL + plotW * (t - t0) / ((t1 - t0) || 1); }
    function Y(v) { return padT + plotH - plotH * v / sc.max; }
    var svg = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": o.aria || "Evolución en el tiempo" });
    sc.ticks.forEach(function (t) {
      svg.appendChild(sv("line", { class: "grid-line", x1: padL, x2: W - padR, y1: Y(t), y2: Y(t) }));
      svg.appendChild(sv("text", { x: padL - 6, y: Y(t), "text-anchor": "end", "dominant-baseline": "middle", text: fmt(t, t < 10000) }));
    });
    svg.appendChild(sv("line", { class: "axis-line", x1: padL, x2: W - padR, y1: padT + plotH, y2: padT + plotH }));
    var nT = Math.min(6, points.length);
    for (var i = 0; i < nT; i++) {
      var t = t0 + (t1 - t0) * i / Math.max(1, nT - 1);
      svg.appendChild(sv("text", { x: X(t), y: padT + plotH + 17, "text-anchor": i === 0 ? "start" : i === nT - 1 ? "end" : "middle", text: o.tickFmt(t) }));
    }
    var d = points.map(function (p, i) { return (i ? "L" : "M") + X(p.t).toFixed(1) + "," + Y(p.v).toFixed(1); }).join("");
    svg.appendChild(sv("path", { d: d + "L" + X(t1) + "," + (padT + plotH) + "L" + X(t0) + "," + (padT + plotH) + "Z", fill: "var(--series-1)", "fill-opacity": 0.1 }));
    svg.appendChild(sv("path", { class: "line-path", d: d, stroke: "var(--series-1)" }));
    var last = points[points.length - 1];
    svg.appendChild(sv("circle", { class: "dot-ring", cx: X(last.t), cy: Y(last.v), r: 4, fill: "var(--series-1)" }));
    var cross = sv("line", { class: "cross", y1: padT, y2: padT + plotH, style: "display:none" });
    var dot = sv("circle", { class: "dot-ring", r: 4.5, fill: "var(--series-1)", style: "display:none" });
    var overlay = sv("rect", { class: "hit", x: padL, y: padT, width: plotW, height: plotH });
    svg.appendChild(cross); svg.appendChild(dot); svg.appendChild(overlay);
    overlay.addEventListener("pointermove", function (e) {
      var r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * W / r.width, t = t0 + (px - padL) / plotW * (t1 - t0), lo = 0, hi = points.length - 1;
      while (hi - lo > 1) { var mid = (lo + hi) >> 1; if (points[mid].t < t) lo = mid; else hi = mid; }
      var p = Math.abs(points[lo].t - t) <= Math.abs(points[hi].t - t) ? points[lo] : points[hi];
      cross.setAttribute("x1", X(p.t)); cross.setAttribute("x2", X(p.t)); cross.style.display = "";
      dot.setAttribute("cx", X(p.t)); dot.setAttribute("cy", Y(p.v)); dot.style.display = "";
      tipShow(function () { return tipRows(o.tipFmt(p.t), [{ key: "var(--series-1)", value: fmtInt(p.v), name: "registros" }]); }, e.clientX, e.clientY);
    });
    overlay.addEventListener("pointerleave", function () { cross.style.display = "none"; dot.style.display = "none"; tipHide(); });
    return svg;
  }

  /* ----------------------------------------------------------------- gráfico: mapa de calor de correlación */
  function corrColor(v) { var a = Math.round(Math.abs(v) * 100); return "color-mix(in srgb, " + (v >= 0 ? "var(--div-pos)" : "var(--div-neg)") + " " + a + "%, var(--div-mid))"; }
  function corrHeatmap(cor, onPick) {
    var n = cor.columns.length, cell = clamp(Math.floor(560 / n), 15, 34), labelW = 170, topH = 120, W = labelW + n * cell + 10, H = topH + n * cell + 6;
    var svg = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Matriz de correlación " + cor.method, style: "max-width:" + Math.max(W, 420) + "px" });
    cor.columns.forEach(function (name, i) {
      svg.appendChild(sv("text", { x: labelW - 6, y: topH + i * cell + cell / 2, "text-anchor": "end", "dominant-baseline": "middle", text: trunc(name, 26) }));
      var tx = labelW + i * cell + cell / 2;
      svg.appendChild(sv("text", { x: tx, y: topH - 6, "text-anchor": "start", transform: "rotate(-55 " + tx + " " + (topH - 6) + ")", text: trunc(name, 26) }));
    });
    cor.matrix.forEach(function (row, i) {
      row.forEach(function (v, j) {
        if (v === null) return;
        var g = sv("g", { class: "hoverable", style: i !== j ? "cursor:pointer" : null });
        g.appendChild(sv("rect", { x: labelW + j * cell + 1, y: topH + i * cell + 1, width: cell - 2, height: cell - 2, rx: 3, style: "fill:" + corrColor(v) }));
        if (n <= 14) g.appendChild(sv("text", { x: labelW + j * cell + cell / 2, y: topH + i * cell + cell / 2 + 1, "text-anchor": "middle", "dominant-baseline": "middle", style: "fill:" + (Math.abs(v) > 0.55 ? "#fff" : "var(--ink)") + ";font-size:10px", text: nf2.format(v) }));
        attachTip(g, function () { return tipRows(cor.columns[i] + " × " + cor.columns[j], [{ key: corrColor(v), value: nf2.format(v), name: "r (" + cor.method + ")" }]); }, false);
        if (i !== j) g.addEventListener("click", function () { onPick(cor.columns[j], cor.columns[i]); });
        svg.appendChild(g);
      });
    });
    return svg;
  }

  /* ----------------------------------------------------------------- gráfico: mapa de nulos */
  function missingHeat(m) {
    if (!m.heat_columns.length) return emptyState("No hay valores nulos en el dataset.");
    var nc = m.heat_columns.length, nr = m.heat_rows.length, W = CURW, padL = 6, padT = 130, cw = (W - padL - 6) / nc, rh = clamp(300 / nr, 3, 7), H = padT + nr * rh + 6;
    var svg = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Mapa de valores nulos" });
    svg.appendChild(sv("rect", { x: padL, y: padT, width: W - padL - 6, height: nr * rh, rx: 4, fill: "var(--track)", "fill-opacity": 0.5 }));
    m.heat_columns.forEach(function (name, j) {
      var tx = padL + j * cw + cw / 2;
      if (cw >= 9 || j % 2 === 0) svg.appendChild(sv("text", { x: tx, y: padT - 5, "text-anchor": "start", transform: "rotate(-60 " + tx + " " + (padT - 5) + ")", text: trunc(name, 24) }));
    });
    m.heat_rows.forEach(function (row, i) {
      for (var j = 0; j < nc; j++) if (row.charAt(j) === "1") {
        svg.appendChild(sv("rect", { x: padL + j * cw + 0.5, y: padT + i * rh, width: Math.max(1, cw - 1), height: Math.max(1, rh - 0.5), fill: "var(--series-1)" }));
      }
    });
    var overlay = sv("rect", { class: "hit", x: padL, y: padT, width: W - padL - 6, height: nr * rh });
    overlay.addEventListener("pointermove", function (e) {
      var r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * W / r.width, j = clamp(Math.floor((px - padL) / cw), 0, nc - 1);
      var py = (e.clientY - r.top) * W / r.width, i = clamp(Math.floor((py - padT) / rh), 0, nr - 1);
      tipShow(function () { return tipRows(m.heat_columns[j], [{ key: "var(--series-1)", value: m.heat_rows[i].charAt(j) === "1" ? "Nulo" : "Con dato", name: "fila de muestra " + (i + 1) + "/" + nr }]); }, e.clientX, e.clientY);
    });
    overlay.addEventListener("pointerleave", tipHide);
    svg.appendChild(overlay);
    return svg;
  }

  /* ----------------------------------------------------------------- gráfico: dispersión con tendencia */
  function scatterChart(xs, ys, xName, yName) {
    var pts = [];
    for (var i = 0; i < xs.length; i++) if (xs[i] !== null && ys[i] !== null) pts.push([xs[i], ys[i]]);
    if (pts.length < 3) return emptyState("No hay suficientes pares de datos para graficar.");
    var W = CURW, H = clamp(Math.round(CURW * 0.5), 280, 440), padL = 56, padR = 16, padT = 12, padB = 44;
    var xmin = Math.min.apply(null, pts.map(function (p) { return p[0]; })), xmax = Math.max.apply(null, pts.map(function (p) { return p[0]; }));
    var ymin = Math.min.apply(null, pts.map(function (p) { return p[1]; })), ymax = Math.max.apply(null, pts.map(function (p) { return p[1]; }));
    var sx = niceScale(xmin, xmax, 6), sy = niceScale(ymin, ymax, 5), plotW = W - padL - padR, plotH = H - padT - padB;
    function X(v) { return padL + plotW * (v - sx.min) / (sx.max - sx.min); }
    function Y(v) { return padT + plotH - plotH * (v - sy.min) / (sy.max - sy.min); }
    var svg = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": "Dispersión de " + yName + " contra " + xName });
    sy.ticks.forEach(function (t) { svg.appendChild(sv("line", { class: "grid-line", x1: padL, x2: W - padR, y1: Y(t), y2: Y(t) })); svg.appendChild(sv("text", { x: padL - 6, y: Y(t), "text-anchor": "end", "dominant-baseline": "middle", text: fmt(t, true) })); });
    thinTicks(sx.ticks, X, function (v) { return fmt(v, true); }).forEach(function (t) { svg.appendChild(sv("line", { class: "grid-line", x1: X(t), x2: X(t), y1: padT, y2: padT + plotH })); svg.appendChild(sv("text", { x: X(t), y: padT + plotH + 16, "text-anchor": "middle", text: fmt(t, true) })); });
    svg.appendChild(sv("line", { class: "axis-line", x1: padL, x2: W - padR, y1: padT + plotH, y2: padT + plotH }));
    svg.appendChild(sv("text", { class: "strong", x: padL + plotW / 2, y: H - 6, "text-anchor": "middle", text: trunc(xName, 60) }));
    svg.appendChild(sv("text", { class: "strong", transform: "rotate(-90)", x: -(padT + plotH / 2), y: 12, "text-anchor": "middle", text: trunc(yName, 60) }));
    pts.forEach(function (p) { svg.appendChild(sv("circle", { cx: X(p[0]), cy: Y(p[1]), r: 4, fill: "var(--series-1)", "fill-opacity": 0.5 })); });
    var n = pts.length, mx = 0, my = 0; pts.forEach(function (p) { mx += p[0] / n; my += p[1] / n; });
    var sxx = 0, syy = 0, sxy = 0; pts.forEach(function (p) { sxx += (p[0] - mx) * (p[0] - mx); syy += (p[1] - my) * (p[1] - my); sxy += (p[0] - mx) * (p[1] - my); });
    var r = sxx > 0 && syy > 0 ? sxy / Math.sqrt(sxx * syy) : null;
    if (sxx > 0) {
      var b = sxy / sxx, a = my - b * mx;
      svg.appendChild(sv("line", { x1: X(sx.min), x2: X(sx.max), y1: Y(clamp(a + b * sx.min, sy.min, sy.max)), y2: Y(clamp(a + b * sx.max, sy.min, sy.max)), stroke: "var(--ink)", "stroke-width": 2, "stroke-linecap": "round" }));
    }
    var mark = sv("circle", { r: 7, fill: "none", stroke: "var(--ink)", "stroke-width": 2, style: "display:none", "pointer-events": "none" });
    var overlay = sv("rect", { class: "hit", x: padL, y: padT, width: plotW, height: plotH });
    svg.appendChild(mark); svg.appendChild(overlay);
    overlay.addEventListener("pointermove", function (e) { // punto más cercano (no hace falta apuntar al centro)
      var rc = svg.getBoundingClientRect(), px = (e.clientX - rc.left) * W / rc.width, py = (e.clientY - rc.top) * W / rc.width, best = null, bd = 1e18;
      pts.forEach(function (p) { var dx = X(p[0]) - px, dy = Y(p[1]) - py, d = dx * dx + dy * dy; if (d < bd) { bd = d; best = p; } });
      if (!best || bd > 40 * 40) { mark.style.display = "none"; tipHide(); return; }
      mark.setAttribute("cx", X(best[0])); mark.setAttribute("cy", Y(best[1])); mark.style.display = "";
      tipShow(function () { return tipRows(null, [{ key: "var(--series-1)", value: fmt(best[0], true), name: xName }, { key: "var(--series-1)", value: fmt(best[1], true), name: yName }]); }, e.clientX, e.clientY);
    });
    overlay.addEventListener("pointerleave", function () { mark.style.display = "none"; tipHide(); });
    svg.pearson = r; svg.n = n;
    return svg;
  }

  /* ----------------------------------------------------------------- bloques de interfaz */
  function sevBadge(sev) { return el("span", { class: "sev sev-" + sev }, icon(sev), SEV[sev].label); }
  function tile(label, value, note, onClick) {
    var t = el(onClick ? "button" : "div", { class: "card tile" + (onClick ? " link" : ""), type: onClick ? "button" : null }, el("div", { class: "label", text: label }), el("div", { class: "value num", text: value }), note ? el("div", { class: "note", text: note }) : null);
    if (onClick) t.addEventListener("click", onClick);
    return t;
  }
  function meterRow(name, hint, value, color) {
    return el("div", { class: "meter-row" }, el("div", { class: "m-name" }, name, hint ? el("small", { text: hint }) : null),
      el("div", { class: "meter", role: "img", "aria-label": name + ": " + nf1.format(value) + " de 100" }, el("span", { style: "width:" + clamp(value, 0, 100) + "%;background:" + color })),
      el("div", { class: "m-val num", text: nf1.format(value) }));
  }
  function meterColor(v) { return v >= 90 ? "var(--series-1)" : v >= 75 ? "var(--series-1)" : v >= 60 ? "var(--warning)" : "var(--critical)"; }
  function chipLink(name) { var b = el("button", { class: "chip", type: "button", title: "Abrir en el explorador", text: name }); b.addEventListener("click", function () { openColumn(name); }); return b; }
  function panelHead(title, desc) { return el("div", { class: "panel-head" }, el("h2", { text: title }), desc ? el("p", { text: desc }) : null); }
  function kindDot(kind) { return el("span", { class: "kind-dot", style: "background:" + KIND[kind].color, title: KIND[kind].label }); }

  function alertList(alerts) {
    var box = el("div", {});
    alerts.forEach(function (a) {
      var row = el("div", { class: "alert" }, sevBadge(a.severity), el("div", {}, el("div", { class: "a-title", text: a.title }), el("div", { class: "a-detail", text: a.detail })));
      if (a.columns && a.columns.length) {
        var chips = el("div", { class: "a-cols" });
        a.columns.slice(0, 12).forEach(function (c) { if (BY_NAME[c]) chips.appendChild(chipLink(c)); else chips.appendChild(el("span", { class: "chip", text: c })); });
        if (a.columns.length > 12) chips.appendChild(el("span", { class: "muted", text: "+" + (a.columns.length - 12) + " más" }));
        row.appendChild(chips);
      }
      box.appendChild(row);
    });
    return box;
  }

  function typeBar() {
    var tc = DATA.kpis.type_counts, kinds = Object.keys(tc), total = kinds.reduce(function (s, k) { return s + tc[k]; }, 0);
    var bar = el("div", { class: "segbar", role: "img", "aria-label": "Composición de columnas por tipo" }), legend = el("div", { class: "legend" });
    kinds.forEach(function (k) {
      var share = tc[k] / total * 100, fits = share > 7;
      var seg = el("div", { style: "flex:" + tc[k] + " 1 0;background:" + KIND[k].color + ";color:" + KIND[k].ink, text: fits ? String(tc[k]) : "" });
      attachTip(seg, function () { return tipRows(KIND[k].label, [{ key: KIND[k].color, value: tc[k] + " columna(s)", name: pct(share) }]); }, false);
      bar.appendChild(seg);
      legend.appendChild(el("span", { class: "key" }, el("span", { class: "sw", style: "background:" + KIND[k].color }), KIND[k].label + (fits ? "" : " · " + tc[k])));
    });
    return el("div", {}, bar, legend);
  }

  /* ----------------------------------------------------------------- PESTAÑA: Resumen */
  function renderResumen(root) {
    var q = DATA.quality, k = DATA.kpis;
    root.appendChild(panelHead("Resumen", "Vista general del dataset y su calidad. Haz clic en una alerta o en el nombre de una columna para explorarla."));
    var sev = q.score >= 90 ? "good" : q.score >= 75 ? "good" : q.score >= 60 ? "warning" : "critical";
    var hero = el("section", { class: "card hero-card" }, el("div", { class: "hero-label", text: "Calidad de datos" }),
      el("div", { class: "hero-value num" }, nf0.format(Math.round(q.score)), el("small", { text: "/ 100" })),
      el("div", { class: "hero-grade sev-" + sev }, el("span", { class: "sev sev-" + sev }, icon(sev), q.label)),
      el("div", { class: "muted", style: "font-size:12px;margin-top:6px", text: "Índice orientativo; ver cómo se calcula en la pestaña Metodología." }));
    var comp = el("section", { class: "card" }, el("div", { class: "card-head" }, el("h3", { text: "Componentes del puntaje" })));
    q.components.forEach(function (c) { comp.appendChild(meterRow(c.name + " (" + c.weight + " %)", c.hint, c.value, meterColor(c.value))); });
    root.appendChild(el("div", { class: "grid g-hero" }, hero, comp));

    root.appendChild(el("div", { class: "grid g-5" },
      tile("Filas", fmtInt(k.rows)), tile("Columnas", fmtInt(k.cols), DATA.meta.profiled_columns < k.cols ? "perfiladas: " + DATA.meta.profiled_columns : null),
      tile("Completitud", pct(k.completeness_pct), fmtInt(k.missing_cells) + " celdas vacías", function () { go("calidad"); }),
      tile("Filas duplicadas", fmtInt(k.duplicate_rows), pct(k.duplicate_pct) + " del total", function () { go("calidad"); }),
      tile("Memoria", nf1.format(k.memory_mb) + " MB", fmtInt(k.cells) + " celdas")));

    var typeCard = el("section", { class: "card" }, el("div", { class: "card-head" }, el("h3", { text: "Composición de columnas" })), typeBar());
    var top = DATA.alerts.slice(0, 5);
    var alertCard = el("section", { class: "card" }, el("div", { class: "card-head" }, el("h3", { text: "Alertas principales" }), el("div", { class: "card-tools" }, DATA.alerts.length > 5 ? el("button", { class: "mini-btn", type: "button", text: "Ver todas (" + DATA.alerts.length + ")", onclick: function () { go("calidad"); } }) : null)), top.length ? alertList(top) : emptyState("Las alertas están desactivadas (dashboard.include_alerts)."));
    root.appendChild(el("div", { class: "grid g-2", style: "align-items:start" }, typeCard, alertCard));

    var nulls = COLS.filter(function (c) { return c.null_count > 0; }).sort(function (a, b) { return b.null_pct - a.null_pct; }).slice(0, 10);
    var items = nulls.map(function (c) { return { label: c.name, value: c.null_pct, text: pct(c.null_pct), tip: fmtInt(c.null_count) + " nulos (" + pct(c.null_pct) + ")", onClick: function () { openColumn(c.name); } }; });
    root.appendChild(card("Columnas con más valores nulos", nulls.length ? "Top " + nulls.length + " · % de filas sin dato" : "", function () { return items.length ? hbar(items, { max: 100, aria: "Columnas con más nulos" }) : emptyState("Ninguna columna tiene valores nulos."); },
      { headers: ["Columna", "% nulos", "Nulos"], rows: nulls.map(function (c) { return [c.name, pct(c.null_pct), c.null_count]; }), numeric: [1, 2] }));
  }

  /* ----------------------------------------------------------------- PESTAÑA: Calidad */
  function renderCalidad(root) {
    var m = DATA.missing, k = DATA.kpis;
    root.appendChild(panelHead("Calidad de datos", "Alertas con los umbrales de tu configuración (analysis.findings), distribución de nulos y duplicados."));
    root.appendChild(el("div", { class: "grid g-4" }, tile("Celdas vacías", fmtInt(k.missing_cells), pct(100 - k.completeness_pct) + " del total"),
      tile("Filas con algún nulo", fmtInt(m.rows_with_nulls), pct(k.rows ? m.rows_with_nulls / k.rows * 100 : 0)), tile("Filas completas", fmtInt(m.complete_rows), pct(k.rows ? m.complete_rows / k.rows * 100 : 0)),
      tile("Filas duplicadas", fmtInt(k.duplicate_rows), pct(k.duplicate_pct) + " · idénticas en todas las columnas")));

    var filter = "all", listBox = el("div", {});
    var chips = el("div", { class: "chips" });
    function drawAlerts() {
      clear(listBox); clear(chips);
      var counts = { all: DATA.alerts.length };
      DATA.alerts.forEach(function (a) { counts[a.severity] = (counts[a.severity] || 0) + 1; });
      [["all", "Todas"], ["critical", "Crítica"], ["serious", "Grave"], ["warning", "Atención"], ["good", "Correcto"]].forEach(function (f) {
        if (f[0] !== "all" && !counts[f[0]]) return;
        var b = el("button", { class: "chip" + (filter === f[0] ? " on" : ""), type: "button", text: f[1] + " · " + (counts[f[0]] || 0) });
        b.addEventListener("click", function () { filter = f[0]; drawAlerts(); }); chips.appendChild(b);
      });
      var shown = DATA.alerts.filter(function (a) { return filter === "all" || a.severity === filter; });
      listBox.appendChild(shown.length ? alertList(shown) : emptyState("No hay alertas para este filtro."));
    }
    drawAlerts();
    root.appendChild(el("section", { class: "card" }, el("div", { class: "card-head" }, el("h3", { text: "Alertas de calidad" })), chips, el("div", { style: "height:8px" }), listBox));

    var nulls = COLS.filter(function (c) { return c.null_count > 0; }).sort(function (a, b) { return b.null_pct - a.null_pct; });
    var limit = 25, items = function () { return nulls.slice(0, limit).map(function (c) { return { label: c.name, value: c.null_pct, text: pct(c.null_pct), tip: fmtInt(c.null_count) + " nulos", onClick: function () { openColumn(c.name); } }; }); };
    var moreBtn = nulls.length > limit ? el("button", { class: "mini-btn", type: "button", text: "Ver todas (" + nulls.length + ")", onclick: function () { limit = limit === 25 ? nulls.length : 25; this.textContent = limit === 25 ? "Ver todas (" + nulls.length + ")" : "Ver menos"; nullCard.redraw(); } }) : null;
    var nullCard = card("Nulos por columna", nulls.length + " columna(s) con nulos · % de filas", function () { return nulls.length ? hbar(items(), { max: 100 }) : emptyState("Ninguna columna tiene nulos."); },
      { headers: ["Columna", "% nulos", "Nulos"], rows: nulls.map(function (c) { return [c.name, pct(c.null_pct), c.null_count]; }), numeric: [1, 2] }, moreBtn);
    var rowHist = card("Nulos por fila", "Cuántas filas tienen cada porcentaje de columnas vacías", function () { return columns(m.row_hist.map(function (r) { return { label: r[0], value: r[1] }; }), { unit: "filas" }); },
      { headers: ["Porcentaje de columnas nulas", "Filas"], rows: m.row_hist, numeric: [1] });
    root.appendChild(el("div", { class: "grid g-2" }, nullCard, rowHist));
    root.appendChild(card("Mapa de nulos (muestra de filas)", "Cada fila del mapa es una fila del dataset elegida a intervalos regulares; se muestran las " + m.heat_columns.length + " columnas con más nulos" + (m.heat_total_columns > m.heat_columns.length ? " de " + m.heat_total_columns : ""), function () { return missingHeat(m); }));
  }

  /* ----------------------------------------------------------------- explorador de variables */
  var explorerState = { selected: null, kind: "all", search: "", sort: "orden" };
  var kpiNote = "";

  function statBox(k, v) { return el("div", { class: "stat" }, el("div", { class: "k", text: k }), el("div", { class: "v", text: v })); }
  function numericDetail(c, box) {
    var n = c.numeric, o = n.outliers;
    var stats = el("div", { class: "stat-grid" });
    [["Mínimo", fmt(n.min, true)], ["Q1", fmt(n.q1, true)], ["Mediana", fmt(n.median, true)], ["Media", fmt(n.mean, true)], ["Q3", fmt(n.q3, true)], ["Máximo", fmt(n.max, true)],
      ["Desv. estándar", fmt(n.std, true)], ["Asimetría", nf2.format(n.skew)], ["Ceros", fmtInt(n.zeros)], ["Negativos", fmtInt(n.negatives)],
      ["Outliers (" + o.method.toUpperCase() + ")", fmtInt(o.count) + " · " + pct(o.pct)], ["Límites", fmt(o.lower, true) + " … " + fmt(o.upper, true)]].forEach(function (s) { stats.appendChild(statBox(s[0], s[1])); });
    box.appendChild(stats);
    if (n.discrete) {
      box.appendChild(card("Distribución de valores", "Variable discreta: " + n.discrete.length + " valores distintos", function () { return columns(n.discrete.map(function (d) { return { label: fmt(d[0], true), value: d[1] }; }), { unit: "registros" }); },
        { headers: ["Valor", "Registros"], rows: n.discrete.map(function (d) { return [d[0], d[1]]; }), numeric: [0, 1] }));
    } else {
      var trimmed = false, toggle = null;
      if (n.hist_trim) { toggle = el("button", { class: "mini-btn", type: "button", "aria-pressed": "false", text: "Recortar P1–P99", title: "Oculta el 1 % más extremo de cada lado para ver mejor el centro", onclick: function () { trimmed = !trimmed; this.setAttribute("aria-pressed", String(trimmed)); hc.redraw(); } }); }
      var hc = card("Histograma", "Línea oscura = mediana · línea roja = límites de outliers", function () {
        var h = trimmed ? n.hist_trim : n.hist;
        return histogram(h, { lines: [{ v: n.median, color: "var(--ink)" }, { v: o.lower, color: "var(--critical)" }, { v: o.upper, color: "var(--critical)" }] });
      }, { headers: ["Desde", "Hasta", "Registros"], rows: (n.hist.counts || []).map(function (cnt, i) { return [n.hist.edges[i], n.hist.edges[i + 1], cnt]; }), numeric: [0, 1, 2] }, toggle);
      box.appendChild(hc);
      box.appendChild(card("Boxplot", "Caja = Q1–Q3 · punto rojo = valor fuera de los límites", function () { return boxplot(n); }));
    }
  }
  function categoricalDetail(c, box) {
    var k = c.categorical;
    var stats = el("div", { class: "stat-grid" });
    [["Categorías", fmtInt(k.n_categories)], ["Más frecuente", trunc(k.mode, 18)], ["% de la moda", pct(k.mode_pct)], ["Categorías raras", fmtInt(k.rare_count)], ["Filas en raras", fmtInt(k.rare_rows)], ["Diversidad (0–1)", nf2.format(k.entropy_norm)]].forEach(function (s) { stats.appendChild(statBox(s[0], s[1])); });
    box.appendChild(stats);
    var total = c.null_count !== undefined ? DATA.kpis.rows - c.null_count : 0;
    var items = k.top.map(function (t) { return { label: t[0], value: t[1], text: fmtInt(t[1]) + " · " + pct(t[1] / total * 100), tip: fmtInt(t[1]) + " (" + pct(t[1] / total * 100) + ")" }; });
    if (k.other_count > 0) items.push({ label: "Otras (" + (k.n_categories - k.top.length) + ")", value: k.other_count, color: "var(--muted-mark)", text: fmtInt(k.other_count) + " · " + pct(k.other_count / total * 100) });
    box.appendChild(card("Frecuencia de categorías", "Top " + k.top.length + " de " + k.n_categories + " · % sobre los valores no nulos", function () { return hbar(items, { maxLabel: 30, padR: 110 }); },
      { headers: ["Categoría", "Registros", "% del total"], rows: items.map(function (i) { return [i.label, i.value, pct(i.value / total * 100)]; }), numeric: [1, 2] }));
  }
  var dateRender = null;
  function datetimeDetail(c, box) { box.appendChild(dateBlock(c, false)); }
  function textDetail(c, box) {
    var t = c.text; if (!t) return;
    var stats = el("div", { class: "stat-grid" }); [["Largo medio", nf1.format(t.avg_len) + " car."], ["Largo máximo", fmtInt(t.max_len) + " car."]].forEach(function (s) { stats.appendChild(statBox(s[0], s[1])); });
    box.appendChild(stats);
    box.appendChild(el("section", { class: "card" }, el("div", { class: "card-head" }, el("h3", { text: "Ejemplos de valores" })), el("div", { class: "chips" }, t.examples.map(function (x) { return el("span", { class: "chip", text: x }); }))));
  }

  function columnDetail(c) {
    var box = el("div", { class: "grid", style: "gap:16px" });
    var head = el("section", { class: "card" }, el("div", { class: "detail-title", text: c.name }),
      el("div", { class: "chips", style: "margin-top:8px" }, el("span", { class: "chip" }, kindDot(c.kind), KIND[c.kind].label), el("span", { class: "chip", text: "dtype: " + c.dtype }), c.excluded ? el("span", { class: "chip", text: "excluida del análisis" }) : null, c.constant ? el("span", { class: "chip", text: "constante" }) : null));
    var base = el("div", { class: "stat-grid", style: "margin-top:12px" });
    [["Con dato", fmtInt(DATA.kpis.rows - c.null_count)], ["Nulos", fmtInt(c.null_count) + " · " + pct(c.null_pct)], ["Valores únicos", fmtInt(c.unique) + " · " + pct(c.unique_pct, 0)]].forEach(function (s) { base.appendChild(statBox(s[0], s[1])); });
    head.appendChild(base); box.appendChild(head);
    var related = DATA.alerts.filter(function (a) { return a.columns && a.columns.indexOf(c.name) >= 0 && a.severity !== "good"; });
    if (related.length) box.appendChild(el("section", { class: "card" }, el("div", { class: "card-head" }, el("h3", { text: "Alertas que mencionan esta columna" })), alertList(related.map(function (a) { return { severity: a.severity, title: a.title, detail: a.detail, columns: [] }; }))));
    if (c.excluded) box.appendChild(el("div", { class: "callout", text: "Esta columna está en analysis.exclude_columns: se muestran solo sus datos básicos (nulos y únicos)." }));
    else if (c.null_count === DATA.kpis.rows) box.appendChild(el("div", { class: "callout", text: "La columna está 100 % vacía: no hay nada que graficar." }));
    else if (c.numeric) numericDetail(c, box);
    else if (c.categorical) categoricalDetail(c, box);
    else if (c.datetime) datetimeDetail(c, box);
    else if (c.text) textDetail(c, box);
    else box.appendChild(el("div", { class: "callout", text: "No hay un análisis detallado para el tipo de esta columna." }));
    return box;
  }

  function visibleColumns() {
    var s = explorerState, term = s.search.trim().toLowerCase();
    var list = COLS.filter(function (c) { return (s.kind === "all" || c.kind === s.kind) && (!term || c.name.toLowerCase().indexOf(term) >= 0); });
    if (s.sort === "nulos") list.sort(function (a, b) { return b.null_pct - a.null_pct; });
    else if (s.sort === "unicos") list.sort(function (a, b) { return b.unique - a.unique; });
    else if (s.sort === "nombre") list.sort(function (a, b) { return a.name.localeCompare(b.name, "es"); });
    return list;
  }

  function renderVariables(root) {
    root.appendChild(panelHead("Variables", "Explora cada columna con su distribución, estadísticos y alertas. También puedes ver el diccionario de datos completo."));
    var mode = "explorer", body = el("div", {});
    var seg = el("div", { class: "seg", role: "group", "aria-label": "Vista" });
    [["explorer", "Explorador"], ["dict", "Diccionario de datos"]].forEach(function (m) {
      var b = el("button", { type: "button", "aria-pressed": String(m[0] === mode), text: m[1] });
      b.addEventListener("click", function () { mode = m[0]; Array.prototype.forEach.call(seg.children, function (x) { x.setAttribute("aria-pressed", String(x === b)); }); draw(); });
      seg.appendChild(b);
    });
    root.appendChild(seg); root.appendChild(body);

    function draw() {
      clear(body);
      if (mode === "dict") {
        var rows = COLS.map(function (c) {
          var s = c.numeric ? fmt(c.numeric.min, true) + " … " + fmt(c.numeric.max, true) : c.categorical ? "moda: " + c.categorical.mode : c.datetime ? c.datetime.min.slice(0, 10) + " … " + c.datetime.max.slice(0, 10) : c.text ? "largo medio " + nf1.format(c.text.avg_len) : "";
          return [c.name, KIND[c.kind].label, c.dtype, c.null_pct.toFixed(1) + " %", c.unique, s, c.excluded ? "excluida" : ""];
        });
        var dl = el("button", { class: "btn", type: "button", text: "Descargar CSV", onclick: function () { downloadCSV("diccionario_de_datos.csv", ["columna", "tipo", "dtype", "nulos_pct", "unicos", "resumen", "estado"], rows); } });
        body.appendChild(el("div", { class: "table-tools" }, dl, el("span", { class: "muted", text: rows.length + " columnas · clic en una fila para explorarla" })));
        body.appendChild(dataTable(["Columna", "Tipo", "dtype", "% nulos", "Únicos", "Resumen", "Estado"], rows, { numeric: [3, 4], onRow: function (r) { explorerState.selected = r[0]; mode = "explorer"; Array.prototype.forEach.call(seg.children, function (x, i) { x.setAttribute("aria-pressed", String(i === 0)); }); draw(); }, maxHeight: "640px" }));
        return;
      }
      var s = explorerState, listBox = el("div", { class: "card col-list" }), detail = el("div", { "aria-live": "polite" });
      var search = el("input", { class: "field", type: "search", placeholder: "Buscar columna…", value: s.search, "aria-label": "Buscar columna" });
      var sort = el("select", { class: "field", "aria-label": "Ordenar" }); [["orden", "Orden del archivo"], ["nombre", "Nombre"], ["nulos", "% nulos"], ["unicos", "Valores únicos"]].forEach(function (o) { sort.appendChild(el("option", { value: o[0], text: o[1], selected: s.sort === o[0] })); });
      var kinds = el("div", { class: "chips" });
      var present = Object.keys(DATA.kpis.type_counts);
      var itemsBox = el("div", {});
      function drawList() {
        clear(kinds); clear(itemsBox);
        [["all", "Todas"]].concat(present.map(function (k) { return [k, KIND[k].label]; })).forEach(function (k) {
          var b = el("button", { class: "chip" + (s.kind === k[0] ? " on" : ""), type: "button", text: k[1] }); b.addEventListener("click", function () { s.kind = k[0]; drawList(); }); kinds.appendChild(b);
        });
        var list = visibleColumns();
        if (!list.length) itemsBox.appendChild(emptyState("Ninguna columna coincide."));
        list.slice(0, 400).forEach(function (c) {
          var b = el("button", { class: "col-item" + (c.excluded ? " is-excluded" : ""), type: "button", "aria-current": String(c.name === s.selected) },
            el("span", { class: "c-name" }, kindDot(c.kind), c.name), el("span", { class: "muted num", text: c.null_pct > 0 ? pct(c.null_pct, 0) + " nulos" : "" }),
            el("span", { class: "c-meta" }, el("span", { text: KIND[c.kind].label }), el("span", { text: fmtInt(c.unique) + " únicos" })));
          b.addEventListener("click", function () { s.selected = c.name; history.replaceState(null, "", "#tab=variables&col=" + encodeURIComponent(c.name)); drawList(); drawDetail(); });
          itemsBox.appendChild(b);
        });
        if (list.length > 400) itemsBox.appendChild(emptyState("Mostrando 400 de " + list.length + ". Usa el buscador para acotar."));
      }
      function drawDetail() { clear(detail); var c = BY_NAME[s.selected]; detail.appendChild(c ? columnDetail(c) : emptyState("Elige una columna de la lista.")); }
      search.addEventListener("input", function () { s.search = search.value; drawList(); });
      sort.addEventListener("change", function () { s.sort = sort.value; drawList(); });
      listBox.appendChild(el("div", { class: "col-list-head" }, search, sort, kinds)); listBox.appendChild(itemsBox);
      if (!s.selected && COLS.length) s.selected = COLS[0].name;
      drawList(); drawDetail();
      body.appendChild(el("div", { class: "explorer" }, listBox, detail));
    }
    draw();
  }

  /* ----------------------------------------------------------------- PESTAÑA: Numéricas */
  function renderNumericas(root) {
    root.appendChild(panelHead("Variables numéricas", "Distribución de cada variable (histograma), mediana y porcentaje de outliers. Clic en una tarjeta para ver el detalle."));
    var sortKey = "orden", grid = el("div", { class: "grid g-auto" });
    var sel = el("select", { class: "field", "aria-label": "Ordenar variables numéricas" });
    [["orden", "Orden del archivo"], ["outliers", "Más outliers"], ["skew", "Más asimétricas"], ["nulos", "Más nulos"]].forEach(function (o) { sel.appendChild(el("option", { value: o[0], text: o[1] })); });
    root.appendChild(el("div", { class: "table-tools" }, el("span", { class: "muted", text: "Ordenar por" }), sel));
    root.appendChild(grid);
    function draw() {
      clear(grid);
      var list = NUM_COLS.slice();
      if (sortKey === "outliers") list.sort(function (a, b) { return b.numeric.outliers.pct - a.numeric.outliers.pct; });
      else if (sortKey === "skew") list.sort(function (a, b) { return Math.abs(b.numeric.skew || 0) - Math.abs(a.numeric.skew || 0); });
      else if (sortKey === "nulos") list.sort(function (a, b) { return b.null_pct - a.null_pct; });
      list.forEach(function (c) {
        var n = c.numeric;
        var chart = n.discrete ? columns(n.discrete.map(function (d) { return { label: fmt(d[0], true), value: d[1] }; }), { width: 300, height: 130 }) : histogram(n.hist_trim || n.hist, { compact: true, lines: [{ v: n.median, color: "var(--ink)" }] });
        var t = el("section", { class: "card", style: "cursor:pointer" }, el("div", { class: "card-head" }, el("div", {}, el("h3", { text: trunc(c.name, 44), title: c.name }), el("div", { class: "sub num", text: "mediana " + fmt(n.median, true) + " · media " + fmt(n.mean, true) + (n.hist_trim ? " · vista P1–P99" : "") }))), chart,
          el("div", { class: "legend", style: "margin-top:6px" }, el("span", { text: "outliers " + pct(n.outliers.pct) }), el("span", { text: "nulos " + pct(c.null_pct) }), el("span", { text: "asimetría " + nf2.format(n.skew) })));
        t.addEventListener("click", function (e) { if (e.target.closest && e.target.closest("svg")) { /* permite tooltips */ } openColumn(c.name); });
        grid.appendChild(t);
      });
    }
    sel.addEventListener("change", function () { sortKey = sel.value; draw(); }); draw();
    var rows = NUM_COLS.map(function (c) { var n = c.numeric; return [c.name, fmtInt(n.count), fmt(n.min, true), fmt(n.q1, true), fmt(n.median, true), fmt(n.mean, true), fmt(n.q3, true), fmt(n.max, true), fmt(n.std, true), nf2.format(n.skew), fmtInt(n.outliers.count), n.outliers.pct.toFixed(1) + " %"]; });
    var headers = ["Variable", "n", "Mín", "Q1", "Mediana", "Media", "Q3", "Máx", "Desv.", "Asim.", "Outliers", "% out."];
    root.appendChild(el("section", { class: "card" }, el("div", { class: "card-head" }, el("h3", { text: "Tabla resumen" }), el("div", { class: "card-tools" }, el("button", { class: "mini-btn", type: "button", text: "Descargar CSV", onclick: function () { downloadCSV("resumen_numerico.csv", headers, rows); } }))),
      dataTable(headers, rows, { numeric: [1, 2, 3, 4, 5, 6, 7, 8, 9, 10, 11], onRow: function (r) { openColumn(r[0]); } })));
  }

  /* ----------------------------------------------------------------- PESTAÑA: Categóricas */
  function renderCategoricas(root) {
    root.appendChild(panelHead("Variables categóricas", "Las categorías más frecuentes de cada variable. Clic en una tarjeta para ver todas."));
    var grid = el("div", { class: "grid g-auto" }), sel = el("select", { class: "field", "aria-label": "Ordenar variables categóricas" }), key = "orden";
    [["orden", "Orden del archivo"], ["cats", "Más categorías"], ["moda", "Más concentradas"], ["nulos", "Más nulos"]].forEach(function (o) { sel.appendChild(el("option", { value: o[0], text: o[1] })); });
    root.appendChild(el("div", { class: "table-tools" }, el("span", { class: "muted", text: "Ordenar por" }), sel)); root.appendChild(grid);
    function draw() {
      clear(grid); var list = CAT_COLS.slice();
      if (key === "cats") list.sort(function (a, b) { return b.categorical.n_categories - a.categorical.n_categories; });
      else if (key === "moda") list.sort(function (a, b) { return b.categorical.mode_pct - a.categorical.mode_pct; });
      else if (key === "nulos") list.sort(function (a, b) { return b.null_pct - a.null_pct; });
      list.forEach(function (c) {
        var k = c.categorical, total = DATA.kpis.rows - c.null_count;
        var items = k.top.slice(0, 5).map(function (t) { return { label: t[0], value: t[1], text: pct(t[1] / total * 100, 0), tip: fmtInt(t[1]) + " (" + pct(t[1] / total * 100) + ")" }; });
        var t = el("section", { class: "card", style: "cursor:pointer" }, el("div", { class: "card-head" }, el("div", {}, el("h3", { text: trunc(c.name, 44), title: c.name }), el("div", { class: "sub", text: k.n_categories + " categorías · nulos " + pct(c.null_pct, 0) }))), hbar(items, { width: 300, rowH: 22, maxLabel: 16, padR: 40, labelW: 110 }));
        t.addEventListener("click", function () { openColumn(c.name); }); grid.appendChild(t);
      });
    }
    sel.addEventListener("change", function () { key = sel.value; draw(); }); draw();
    var rows = CAT_COLS.map(function (c) { var k = c.categorical; return [c.name, fmtInt(k.n_categories), k.mode, k.mode_pct.toFixed(1) + " %", fmtInt(k.rare_count), c.null_pct.toFixed(1) + " %"]; });
    var headers = ["Variable", "Categorías", "Moda", "% moda", "Raras", "% nulos"];
    root.appendChild(el("section", { class: "card" }, el("div", { class: "card-head" }, el("h3", { text: "Tabla resumen" }), el("div", { class: "card-tools" }, el("button", { class: "mini-btn", type: "button", text: "Descargar CSV", onclick: function () { downloadCSV("resumen_categorico.csv", headers, rows); } }))),
      dataTable(headers, rows, { numeric: [1, 3, 4, 5], onRow: function (r) { openColumn(r[0]); } })));
  }

  /* ----------------------------------------------------------------- PESTAÑA: Fechas */
  var MS_DAY = 86400000;
  function aggregateSeries(c, gran, range) {
    var d = c.datetime, pts = d.series.map(function (p) { return [Date.parse(p[0] + "T00:00:00Z"), p[1]]; });
    var maxT = pts[pts.length - 1][0], minT = range === "all" ? -Infinity : maxT - { "365": 365, "90": 90, "30": 30 }[range] * MS_DAY;
    pts = pts.filter(function (p) { return p[0] >= minT; });
    if (!pts.length) return [];
    function bucket(t) {
      var dt = new Date(t);
      if (gran === "year") return Date.UTC(dt.getUTCFullYear(), 0, 1);
      if (gran === "month") return Date.UTC(dt.getUTCFullYear(), dt.getUTCMonth(), 1);
      if (gran === "week") { var wd = (dt.getUTCDay() + 6) % 7; return t - wd * MS_DAY; }
      return t;
    }
    var acc = {}; pts.forEach(function (p) { var b = bucket(p[0]); acc[b] = (acc[b] || 0) + p[1]; });
    var keys = Object.keys(acc).map(Number).sort(function (a, b) { return a - b; }), out = [];
    var cur = keys[0], end = keys[keys.length - 1];
    while (cur <= end && out.length < 6000) {
      out.push({ t: cur, v: acc[cur] || 0 });
      var dt = new Date(cur);
      cur = gran === "year" ? Date.UTC(dt.getUTCFullYear() + 1, 0, 1) : gran === "month" ? Date.UTC(dt.getUTCFullYear(), dt.getUTCMonth() + 1, 1) : gran === "week" ? cur + 7 * MS_DAY : cur + MS_DAY;
    }
    return out;
  }
  var MONTHS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  function fmtDate(t, gran) {
    var d = new Date(t), y = d.getUTCFullYear(), m = MONTHS[d.getUTCMonth()];
    if (gran === "year") return String(y);
    if (gran === "month") return m + " " + y;
    return d.getUTCDate() + " " + m + " " + y;
  }
  function dateBlock(c, withTitle) {
    var d = c.datetime, box = el("div", { class: "grid", style: "gap:16px" });
    var gran = d.grain === "month" ? "month" : (d.span_days <= 120 ? "day" : d.span_days <= 900 ? "week" : "month"), range = "all";
    var stats = el("div", { class: "stat-grid" });
    [["Primera fecha", d.min.slice(0, 10)], ["Última fecha", d.max.slice(0, 10)], ["Rango", fmtInt(Math.round(d.span_days)) + " días"], ["Registros con fecha", fmtInt(d.count)]].forEach(function (s) { stats.appendChild(statBox(s[0], s[1])); });
    box.appendChild(stats);
    var ctl = el("div", { class: "table-tools" }), chartHolder = el("div", {});
    function segment(label, options, get, set) {
      var s = el("div", { class: "seg", role: "group", "aria-label": label });
      options.forEach(function (o) {
        if (o.disabled) return;
        var b = el("button", { type: "button", "aria-pressed": String(get() === o.v), text: o.t });
        b.addEventListener("click", function () { set(o.v); Array.prototype.forEach.call(s.children, function (x, i) { x.setAttribute("aria-pressed", String(options.filter(function (q) { return !q.disabled; })[i].v === get())); }); drawLine(); });
        s.appendChild(b);
      });
      return s;
    }
    ctl.appendChild(el("span", { class: "muted", text: "Rango" }));
    ctl.appendChild(segment("Rango", [{ v: "all", t: "Todo" }, { v: "365", t: "Último año", disabled: d.span_days < 400 }, { v: "90", t: "90 días", disabled: d.span_days < 120 }, { v: "30", t: "30 días", disabled: d.span_days < 45 }], function () { return range; }, function (v) { range = v; }));
    ctl.appendChild(el("span", { class: "muted", text: "Agrupar por" }));
    ctl.appendChild(segment("Agrupación", [{ v: "day", t: "Día", disabled: d.grain === "month" }, { v: "week", t: "Semana", disabled: d.grain === "month" }, { v: "month", t: "Mes" }, { v: "year", t: "Año", disabled: d.span_days < 500 }], function () { return gran; }, function (v) { gran = v; }));
    function drawLine() {
      clear(chartHolder);
      var pts = aggregateSeries(c, gran, range);
      chartHolder.appendChild(card("Registros en el tiempo", c.name + " · " + ({ day: "por día", week: "por semana", month: "por mes", year: "por año" })[gran] + (d.grain === "month" ? " (dataset grande: serie mensual)" : ""),
        function () { return lineChart(pts, { tickFmt: function (t) { return fmtDate(t, gran); }, tipFmt: function (t) { return fmtDate(t, gran); }, aria: "Evolución de " + c.name }); },
        { headers: ["Período", "Registros"], rows: pts.map(function (p) { return [fmtDate(p.t, gran), p.v]; }), numeric: [1] }));
    }
    box.appendChild(ctl); box.appendChild(chartHolder); drawLine();
    var cards = [["Por año", d.by_year], ["Por mes del año", d.by_month], ["Por día de la semana", d.by_weekday], ["Por hora del día", d.by_hour]].filter(function (x) { return x[1] && x[1].length > 1; });
    box.appendChild(el("div", { class: "grid g-2" }, cards.map(function (x) {
      return card(x[0], null, function () { return columns(x[1].map(function (r) { return { label: r[0], value: r[1] }; }), { unit: "registros", height: 200 }); }, { headers: [x[0], "Registros"], rows: x[1], numeric: [1] });
    })));
    return box;
  }
  function renderFechas(root) {
    root.appendChild(panelHead("Fechas y tendencias", "Evolución en el tiempo y estacionalidad (año, mes, día de la semana y hora) de cada columna de fecha."));
    var sel = el("select", { class: "field", "aria-label": "Columna de fecha" }), holder = el("div", {});
    DATE_COLS.forEach(function (c) { sel.appendChild(el("option", { value: c.name, text: c.name })); });
    if (DATE_COLS.length > 1) root.appendChild(el("div", { class: "table-tools" }, el("span", { class: "muted", text: "Columna" }), sel));
    root.appendChild(holder);
    function draw() { clear(holder); holder.appendChild(dateBlock(BY_NAME[sel.value || DATE_COLS[0].name], true)); }
    sel.addEventListener("change", draw); draw();
  }

  /* ----------------------------------------------------------------- PESTAÑA: Relaciones */
  function renderRelaciones(root) {
    var cor = DATA.correlation, sc = DATA.scatter;
    root.appendChild(panelHead("Relaciones entre variables", "Correlación (" + (cor ? cor.method : "—") + ") entre variables numéricas y explorador de dispersión. Correlación no implica causalidad."));
    var scBox = el("div", {});
    if (cor) {
      root.appendChild(el("div", { class: "grid g-hero", style: "grid-template-columns:minmax(0,3fr) minmax(280px,2fr)" },
        card("Matriz de correlación", cor.columns.length + " variables" + (cor.truncated ? " (se muestran las primeras " + cor.columns.length + ")" : "") + " · azul = positiva, rojo = negativa · clic en una celda para ver su dispersión", function () {
          var holder = el("div", { style: "overflow:auto" }); holder.appendChild(corrHeatmap(cor, function (a, b) { setScatter(a, b); scBox.scrollIntoView({ behavior: "smooth", block: "center" }); })); holder.appendChild(el("div", { class: "scale-legend" }, el("span", { text: "−1" }), el("span", { class: "scale-bar", style: "background:linear-gradient(90deg,var(--div-neg),var(--div-mid),var(--div-pos))" }), el("span", { text: "+1" }))); return holder;
        }, { headers: ["Variable A", "Variable B", "r"], rows: cor.pairs.map(function (p) { return [p.a, p.b, nf2.format(p.r)]; }), numeric: [2] }),
        card("Pares más relacionados", "Ordenados por |r| · el color indica el signo", function () {
          var items = cor.pairs.slice(0, 12).map(function (p) { return { label: trunc(p.a, 14) + " × " + trunc(p.b, 14), value: Math.abs(p.r), color: p.r >= 0 ? "var(--div-pos)" : "var(--div-neg)", text: (p.r >= 0 ? "+" : "−") + nf2.format(Math.abs(p.r)), tip: nf2.format(p.r), tipName: p.a + " × " + p.b, onClick: function () { setScatter(p.a, p.b); } }; });
          return hbar(items, { max: 1, maxLabel: 32, labelW: 210, padR: 50 });
        })));
    } else root.appendChild(el("div", { class: "callout", text: "No hay suficientes variables numéricas (o la correlación está desactivada) para calcular la matriz." }));

    if (sc) {
      var xs = el("select", { class: "field", "aria-label": "Eje X" }), ys = el("select", { class: "field", "aria-label": "Eje Y" });
      sc.columns.forEach(function (n, i) { xs.appendChild(el("option", { value: n, text: n })); ys.appendChild(el("option", { value: n, text: n })); });
      var best = cor && cor.pairs.length ? cor.pairs[0] : null;
      xs.value = best ? best.a : sc.columns[0]; ys.value = best ? best.b : sc.columns[1];
      var info = el("span", { class: "muted" }), chartBox = el("div", { class: "chart-box" });
      function drawScatter() {
        clear(chartBox);
        var xi = sc.columns.indexOf(xs.value), yi = sc.columns.indexOf(ys.value);
        var svg = scatterChart(sc.rows.map(function (r) { return r[xi]; }), sc.rows.map(function (r) { return r[yi]; }), xs.value, ys.value);
        chartBox.appendChild(svg);
        info.textContent = svg.pearson === null || svg.pearson === undefined ? "" : "n = " + fmtInt(svg.n) + " pares · r de Pearson (muestra) = " + nf2.format(svg.pearson) + " · línea = tendencia lineal";
      }
      xs.addEventListener("change", function () { drawScatter(); }); ys.addEventListener("change", function () { drawScatter(); });
      window.setScatterPair = function (a, b) { xs.value = a; ys.value = b; drawScatter(); };
      scBox.appendChild(el("section", { class: "card" }, el("div", { class: "card-head" }, el("div", {}, el("h3", { text: "Explorador de dispersión" }), el("div", { class: "sub", text: "Muestra reproducible de " + fmtInt(sc.sample_size) + " de " + fmtInt(sc.total_rows) + " filas" }))),
        el("div", { class: "table-tools" }, el("span", { class: "muted", text: "Eje Y" }), ys, el("span", { class: "muted", text: "Eje X" }), xs, info), chartBox));
      responsive(chartBox, drawScatter);
    }
    root.appendChild(scBox);
  }
  function setScatter(a, b) { if (window.setScatterPair) window.setScatterPair(a, b); }

  /* ----------------------------------------------------------------- PESTAÑA: Datos */
  function renderDatos(root) {
    var pv = DATA.preview, view = "head", term = "", page = 0, PAGE = 25;
    root.appendChild(panelHead("Vista de datos", "Filas reales del dataset (acotadas para mantener el archivo liviano). Ordena haciendo clic en una columna."));
    var body = el("div", {}), seg = el("div", { class: "seg", role: "group", "aria-label": "Muestra de filas" });
    [["head", "Primeras"], ["tail", "Últimas"], ["sample", "Muestra aleatoria"]].forEach(function (v) {
      var b = el("button", { type: "button", "aria-pressed": String(v[0] === view), text: v[1] });
      b.addEventListener("click", function () { view = v[0]; page = 0; Array.prototype.forEach.call(seg.children, function (x) { x.setAttribute("aria-pressed", String(x === b)); }); draw(); });
      seg.appendChild(b);
    });
    var search = el("input", { class: "field", type: "search", placeholder: "Filtrar filas…", "aria-label": "Filtrar filas" });
    search.addEventListener("input", function () { term = search.value.toLowerCase(); page = 0; draw(); });
    var dl = el("button", { class: "btn", type: "button", text: "Descargar CSV" });
    root.appendChild(el("div", { class: "table-tools" }, seg, search, dl));
    if (pv.total_columns > pv.columns.length) root.appendChild(el("div", { class: "callout", text: "Se muestran las primeras " + pv.columns.length + " de " + pv.total_columns + " columnas (dashboard.preview_max_columns)." }));
    root.appendChild(body);
    function rowsNow() { var r = pv[view]; return term ? r.filter(function (x) { return x.some(function (v) { return v !== null && String(v).toLowerCase().indexOf(term) >= 0; }); }) : r; }
    function draw() {
      clear(body); var rows = rowsNow(), pages = Math.max(1, Math.ceil(rows.length / PAGE)); page = Math.min(page, pages - 1);
      body.appendChild(dataTable(pv.columns, rows.slice(page * PAGE, page * PAGE + PAGE), { maxHeight: "620px" }));
      var prev = el("button", { class: "btn", type: "button", text: "← Anterior", disabled: page === 0 ? true : null }), next = el("button", { class: "btn", type: "button", text: "Siguiente →", disabled: page >= pages - 1 ? true : null });
      prev.addEventListener("click", function () { page--; draw(); }); next.addEventListener("click", function () { page++; draw(); });
      body.appendChild(el("div", { class: "pager" }, prev, el("span", { text: "Página " + (page + 1) + " de " + pages + " · " + fmtInt(rows.length) + " filas" }), next));
      dl.onclick = function () { downloadCSV("vista_de_datos.csv", pv.columns, rows); };
    }
    draw();
  }

  /* ----------------------------------------------------------------- PESTAÑA: Metodología */
  function renderMetodo(root) {
    root.appendChild(panelHead("Metodología y notas", "Cómo se calculan los indicadores de este dashboard."));
    var q = DATA.quality, m = DATA.meta;
    var dl = el("dl", { class: "method" });
    function item(t, d) { dl.appendChild(el("dt", { text: t })); dl.appendChild(el("dd", { text: d })); }
    item("Puntaje de calidad (0–100)", "Promedio ponderado de cuatro componentes: " + q.components.map(function (c) { return c.name + " " + c.weight + " %"; }).join(", ") + ". Es un indicador orientativo para comparar versiones del mismo dataset; no sustituye la revisión de las alertas.");
    item("Completitud", "Porcentaje de celdas que tienen dato sobre todas las celdas (filas × columnas).");
    item("Unicidad", "100 menos el porcentaje de filas completamente idénticas a otra fila anterior.");
    item("Estructura", "Porcentaje de columnas que no están 100 % vacías ni son constantes.");
    item("Atípicos", "100 − 4 × el porcentaje medio de outliers de las variables numéricas (método " + m.outlier_method.toUpperCase() + "; límites y umbrales en analysis.numeric).");
    item("Alertas", "Usan los umbrales de analysis.findings y analysis.categorical del YAML. Son avisos para decidir en la fase de preparación de datos: nada se elimina ni se corrige automáticamente.");
    item("Muestras", "La dispersión usa una muestra reproducible (semilla fija). El mapa de nulos y la vista de datos muestran solo un subconjunto de filas; los KPIs, nulos y estadísticos se calculan sobre todas las filas.");
    item("Privacidad", "Este archivo es autónomo: no carga recursos de internet ni envía datos a ningún servidor. Contiene una vista previa de filas reales; compártelo con el mismo cuidado que el dataset.");
    root.appendChild(el("section", { class: "card" }, dl));
    root.appendChild(el("section", { class: "card" }, el("div", { class: "card-head" }, el("h3", { text: "Esta corrida" })), el("dl", { class: "method" },
      el("dt", { text: "Dataset" }), el("dd", { text: m.dataset + " (" + (m.format || "") + ")" }), el("dt", { text: "Configuración" }), el("dd", { text: m.config }), el("dt", { text: "Generado" }), el("dd", { text: m.generated_at || "" }),
      el("dt", { text: "Columnas perfiladas" }), el("dd", { text: m.profiled_columns + " de " + m.total_columns }))));
  }


  /* ----------------------------------------------------------------- PESTAÑA: Series de tiempo */
  var AGG_LABEL = { mean: "Promedio", min: "Mínimo", max: "Máximo", sum: "Suma", last: "Último" };
  var MONTH_LABELS = ["ene", "feb", "mar", "abr", "may", "jun", "jul", "ago", "sep", "oct", "nov", "dic"];
  var WEEKDAY_LABELS = ["lun", "mar", "mié", "jue", "vie", "sáb", "dom"];
  function pad2(n) { return n < 10 ? "0" + n : String(n); }
  function fmtTs(t, gid) {
    var d = new Date(t), y = d.getUTCFullYear(), m = MONTHS[d.getUTCMonth()];
    if (gid === "Y") return String(y);
    if (gid === "M") return m + " " + y;
    if (gid === "H") return d.getUTCDate() + " " + m + " " + y + " " + pad2(d.getUTCHours()) + ":00";
    return d.getUTCDate() + " " + m + " " + y;
  }
  function fmtStep(sec) {
    if (sec === null || sec === undefined) return "—";
    if (sec < 90) return nf0.format(sec) + " s";
    if (sec < 5400) return nf0.format(sec / 60) + " min";
    if (sec < 129600) return nf1.format(sec / 3600) + " h";
    return nf1.format(sec / 86400) + " días";
  }
  function segments(values) { // tramos contiguos sin huecos
    var out = [], cur = [];
    values.forEach(function (v, i) { if (v === null || v === undefined) { if (cur.length) out.push(cur); cur = []; } else cur.push(i); });
    if (cur.length) out.push(cur);
    return out;
  }
  function movingAverage(values, k) {
    if (!k || k < 2) return null;
    var need = Math.ceil(k / 2);
    return values.map(function (_, i) {
      var s = 0, c = 0;
      for (var j = Math.max(0, i - k + 1); j <= i; j++) if (values[j] !== null && values[j] !== undefined) { s += values[j]; c++; }
      return c >= need ? s / c : null;
    });
  }
  function seriesColor(name) { var i = DATA.timeseries.value_columns.indexOf(name); return "var(--series-" + (i % 8 + 1) + ")"; }

  function multiLine(o) {
    var n = o.t.length;
    if (n < 2) return emptyState("Hay menos de 2 períodos en este rango: elige una frecuencia más fina o un rango mayor.");
    var many = o.series.length > 4, W = CURW, H = 310, padL = 58, padR = many ? 16 : 104, padT = 14, padB = 28, all = [];
    o.series.forEach(function (s) { [s.v, s.ma, s.lo, s.hi].forEach(function (a) { if (a) a.forEach(function (v) { if (v !== null && v !== undefined) all.push(v); }); }); });
    if (!all.length) return emptyState("No hay datos para esta combinación.");
    var lo = Math.min.apply(null, all), hi = Math.max.apply(null, all), padV = (hi - lo) * 0.06 || Math.abs(hi) * 0.05 || 1;
    var sc = niceScale(lo - padV, hi + padV, 5), plotW = W - padL - padR, plotH = H - padT - padB, t0 = o.t[0], t1 = o.t[n - 1];
    function X(t) { return padL + plotW * (t - t0) / ((t1 - t0) || 1); }
    function Y(v) { return padT + plotH - plotH * (v - sc.min) / (sc.max - sc.min); }
    var svg = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": o.aria || "Series de tiempo" });
    sc.ticks.forEach(function (v) {
      svg.appendChild(sv("line", { class: "grid-line", x1: padL, x2: W - padR, y1: Y(v), y2: Y(v) }));
      svg.appendChild(sv("text", { x: padL - 6, y: Y(v), "text-anchor": "end", "dominant-baseline": "middle", text: fmt(v, true) }));
    });
    svg.appendChild(sv("line", { class: "axis-line", x1: padL, x2: W - padR, y1: padT + plotH, y2: padT + plotH }));
    var xt = [], nT = Math.max(2, Math.min(6, Math.floor(plotW / 120)));
    for (var i = 0; i < nT; i++) xt.push(t0 + (t1 - t0) * i / (nT - 1));
    thinTicks(xt, X, function (t) { return fmtTs(t, o.gid); }).forEach(function (tk, i, arr) {
      svg.appendChild(sv("text", { x: X(tk), y: padT + plotH + 17, "text-anchor": i === 0 ? "start" : (i === arr.length - 1 && tk === t1 ? "end" : "middle"), text: fmtTs(tk, o.gid) }));
    });
    function path(vals, idxs) { return idxs.map(function (i, k) { return (k ? "L" : "M") + X(o.t[i]).toFixed(1) + "," + Y(vals[i]).toFixed(1); }).join(""); }
    var ends = [];
    o.series.forEach(function (s) {
      if (s.lo && s.hi) segments(s.lo).forEach(function (seg) {
        var up = seg.map(function (i, k) { return (k ? "L" : "M") + X(o.t[i]).toFixed(1) + "," + Y(s.hi[i]).toFixed(1); }).join("");
        var dn = seg.slice().reverse().map(function (i) { return "L" + X(o.t[i]).toFixed(1) + "," + Y(s.lo[i]).toFixed(1); }).join("");
        svg.appendChild(sv("path", { d: up + dn + "Z", fill: s.color, "fill-opacity": 0.14 }));
      });
      segments(s.v).forEach(function (seg) {
        if (seg.length === 1) svg.appendChild(sv("circle", { cx: X(o.t[seg[0]]), cy: Y(s.v[seg[0]]), r: 2.5, fill: s.color }));
        else svg.appendChild(sv("path", { class: "line-path", d: path(s.v, seg), stroke: s.color, style: s.ma ? "opacity:.35;stroke-width:1.25" : null }));
      });
      if (s.ma) segments(s.ma).forEach(function (seg) { if (seg.length > 1) svg.appendChild(sv("path", { class: "line-path", d: path(s.ma, seg), stroke: s.color, style: "stroke-width:2.5" })); });
      var ref = s.ma || s.v, k = ref.length - 1; while (k >= 0 && (ref[k] === null || ref[k] === undefined)) k--;
      if (k >= 0) { svg.appendChild(sv("circle", { class: "dot-ring", cx: X(o.t[k]), cy: Y(ref[k]), r: 4, fill: s.color })); ends.push({ y: Y(ref[k]), name: s.name, x: X(o.t[k]) }); }
    });
    if (!many) { // etiquetas directas al final de cada línea, sin que se pisen
      ends.sort(function (a, b) { return a.y - b.y; });
      for (var e = 1; e < ends.length; e++) if (ends[e].y - ends[e - 1].y < 14) ends[e].y = ends[e - 1].y + 14;
      ends.forEach(function (en) { svg.appendChild(sv("text", { class: "strong", x: Math.min(en.x + 8, W - padR + 6), y: en.y, "dominant-baseline": "middle", text: trunc(en.name, 15) })); });
    }
    var cross = sv("line", { class: "cross", y1: padT, y2: padT + plotH, style: "display:none" });
    var dots = o.series.map(function (s) { var d = sv("circle", { class: "dot-ring", r: 4.5, fill: s.color, style: "display:none" }); return d; });
    var overlay = sv("rect", { class: "hit", x: padL, y: padT, width: plotW, height: plotH });
    svg.appendChild(cross); dots.forEach(function (d) { svg.appendChild(d); }); svg.appendChild(overlay);
    overlay.addEventListener("pointermove", function (e) {
      var r = svg.getBoundingClientRect(), px = (e.clientX - r.left) * W / r.width, t = t0 + (px - padL) / plotW * (t1 - t0), a = 0, b = n - 1;
      while (b - a > 1) { var mid = (a + b) >> 1; if (o.t[mid] < t) a = mid; else b = mid; }
      var k = Math.abs(o.t[a] - t) <= Math.abs(o.t[b] - t) ? a : b;
      cross.setAttribute("x1", X(o.t[k])); cross.setAttribute("x2", X(o.t[k])); cross.style.display = "";
      o.series.forEach(function (s, j) {
        var v = (s.ma || s.v)[k]; if (v === null || v === undefined) { dots[j].style.display = "none"; return; }
        dots[j].setAttribute("cx", X(o.t[k])); dots[j].setAttribute("cy", Y(v)); dots[j].style.display = "";
      });
      tipShow(function () {
        var rows = [];
        o.series.forEach(function (s) {
          var v = s.v[k], m = s.ma ? s.ma[k] : null;
          rows.push({ key: s.color, value: v === null || v === undefined ? "sin datos" : fmt(v, true), name: s.name });
          if (m !== null && m !== undefined) rows.push({ value: fmt(m, true), name: "media móvil " + s.name });
          if (s.lo && s.hi && s.lo[k] !== null && s.lo[k] !== undefined) rows.push({ value: fmt(s.lo[k], true) + " – " + fmt(s.hi[k], true), name: "mín – máx" });
        });
        return tipRows(fmtTs(o.t[k], o.gid) + (o.n ? " · " + fmtInt(o.n[k]) + " registros" : ""), rows);
      }, e.clientX, e.clientY);
    });
    overlay.addEventListener("pointerleave", function () { cross.style.display = "none"; dots.forEach(function (d) { d.style.display = "none"; }); tipHide(); });
    return svg;
  }

  function devBars(items, o) { // barras desde cero: desviación respecto al promedio general
    var valid = items.filter(function (i) { return i.value !== null; });
    if (!valid.length) return emptyState("Sin datos suficientes.");
    var W = CURW, H = 190, padL = 46, padR = 8, padT = 10, padB = 26, plotW = W - padL - padR, plotH = H - padT - padB, band = plotW / items.length;
    var m = Math.max.apply(null, valid.map(function (i) { return Math.abs(i.value); })) || 1, sc = niceScale(-m, m, 4);
    function Y(v) { return padT + plotH - plotH * (v - sc.min) / (sc.max - sc.min); }
    var digits = sc.step >= 1 ? 0 : sc.step >= 0.1 ? 1 : sc.step >= 0.01 ? 2 : 3, devFmt = new Intl.NumberFormat("es", { minimumFractionDigits: digits, maximumFractionDigits: digits });
    var svg = sv("svg", { viewBox: "0 0 " + W + " " + H, role: "img", "aria-label": o.aria });
    sc.ticks.forEach(function (v) {
      svg.appendChild(sv("line", { class: "grid-line", x1: padL, x2: W - padR, y1: Y(v), y2: Y(v) }));
      svg.appendChild(sv("text", { x: padL - 6, y: Y(v), "text-anchor": "end", "dominant-baseline": "middle", text: (v > 0 ? "+" : "") + devFmt.format(v) + o.unit }));
    });
    svg.appendChild(sv("line", { x1: padL, x2: W - padR, y1: Y(0), y2: Y(0), stroke: "var(--ink-2)", "stroke-width": 1.5 }));
    var every = Math.ceil(items.length / Math.max(4, Math.floor(plotW / 34)));
    items.forEach(function (it, i) {
      var bw = Math.min(22, band * 0.7), x = padL + band * i + (band - bw) / 2, g = sv("g", { class: "hoverable" });
      if (it.value !== null) {
        var pos = it.value >= 0, h = Math.max(1.5, Math.abs(Y(it.value) - Y(0))), color = pos ? "var(--div-pos)" : "var(--div-neg)";
        g.appendChild(sv("path", { class: "mark", d: pos ? barPathV(x, Y(0) - h, bw, h, 3) : "M" + x + "," + Y(0) + "h" + bw + "v" + (h - 3) + "a3,3 0 0 1 -3,3h" + (-(bw - 6)) + "a3,3 0 0 1 -3,-3z", fill: color }));
        attachTip(g, function () { return tipRows(it.label, [{ key: color, value: (it.value > 0 ? "+" : "") + nf2.format(it.value) + o.unit, name: "frente al promedio general" }, { value: fmt(it.raw, true), name: "promedio del grupo" }, { value: fmtInt(it.n), name: "registros" }]); }, false);
      }
      g.appendChild(sv("rect", { class: "hit", x: padL + band * i, y: padT, width: band, height: plotH }));
      svg.appendChild(g);
      if (i % every === 0) svg.appendChild(sv("text", { x: padL + band * i + band / 2, y: padT + plotH + 16, "text-anchor": "middle", text: it.label }));
    });
    return svg;
  }

  function renderSeries(root) {
    var TS = DATA.timeseries, state = { di: 0, cols: TS.default_columns.slice(), agg: "mean", gid: null, range: "all", ma: 0, base: false, seas: null };
    state.gid = TS.date_columns[0].default_grain;
    root.appendChild(panelHead("Series de tiempo", "Cómo cambia el valor de cada variable a lo largo del tiempo: tendencia, media móvil, estacionalidad y huecos. Cada variable conserva siempre el mismo color."));
    var controls = el("section", { class: "card" }), kpiBox = el("div", {}), chartBox = el("div", {}), seasonBox = el("div", {}), gapBox = el("div", {});
    root.appendChild(controls); root.appendChild(el("div", { style: "height:16px" })); root.appendChild(kpiBox); root.appendChild(chartBox);
    root.appendChild(el("div", { style: "height:16px" })); root.appendChild(seasonBox); root.appendChild(el("div", { style: "height:16px" })); root.appendChild(gapBox);

    function ds() { return TS.date_columns[state.di]; }
    function grain() { var d = ds(); return d.grains.filter(function (g) { return g.id === state.gid; })[0] || d.grains[0]; }
    var RANGE_DAYS = { "365": 365, "90": 90, "30": 30 };
    function startIndex(g, range) {
      if (range === "all") return 0;
      var cutoff = g.t[g.t.length - 1] - RANGE_DAYS[range] * 86400000, i = 0;
      while (i < g.t.length && g.t[i] < cutoff) i++;
      return i;
    }
    function view() {
      var g = grain(), i0 = startIndex(g, state.range), t = g.t.slice(i0), n = g.n.slice(i0), series = [];
      state.cols.forEach(function (name) {
        var c = g.cols[name], v = c[state.agg].slice(i0), ma = movingAverage(v, state.ma), lo = null, hi = null;
        if (state.agg === "mean" && state.cols.length === 1) { lo = c.min.slice(i0); hi = c.max.slice(i0); }
        if (state.base) {
          var base = null; for (var k = 0; k < v.length; k++) if (v[k] !== null && v[k] !== undefined) { base = v[k]; break; }
          if (base) { var f = function (a) { return a ? a.map(function (x) { return x === null || x === undefined ? null : x / base * 100; }) : a; }; v = f(v); ma = f(ma); lo = f(lo); hi = f(hi); }
        }
        series.push({ name: name, color: seriesColor(name), v: v, ma: ma, lo: lo, hi: hi });
      });
      return { gid: g.id, t: t, n: n, series: series };
    }

    function seg(label, opts, get, set) {
      var s = el("div", { class: "seg", role: "group", "aria-label": label });
      opts.forEach(function (o) {
        var b = el("button", { type: "button", "aria-pressed": String(get() === o.v), text: o.t, disabled: o.disabled ? true : null });
        b.addEventListener("click", function () { set(o.v); refresh(); }); s.appendChild(b);
      });
      return s;
    }
    function select(label, opts, get, set) {
      var s = el("select", { class: "field", "aria-label": label });
      opts.forEach(function (o) { s.appendChild(el("option", { value: o.v, text: o.t, selected: String(get()) === String(o.v) })); });
      s.addEventListener("change", function () { set(s.value); refresh(); });
      return s;
    }
    function field(label, node) { return el("div", { class: "ctl" }, el("span", { class: "muted", text: label }), node); }

    function buildControls() {
      clear(controls);
      var d = ds(), g0 = grain(), row1 = el("div", { class: "table-tools" }), row2 = el("div", { class: "table-tools" });
      if (TS.date_columns.length > 1) row1.appendChild(field("Columna de fecha", select("Columna de fecha", TS.date_columns.map(function (x, i) { return { v: i, t: x.name }; }), function () { return state.di; }, function (v) { state.di = +v; state.gid = ds().default_grain; state.range = "all"; })));
      var chips = el("div", { class: "chips", role: "group", "aria-label": "Variables" });
      TS.value_columns.forEach(function (name) {
        var on = state.cols.indexOf(name) >= 0, full = !on && state.cols.length >= 4;
        var b = el("button", { class: "chip ser" + (on ? " on" : ""), type: "button", "aria-pressed": String(on), disabled: full ? true : null, title: full ? "Máximo 4 variables a la vez" : "Mostrar u ocultar" }, el("span", { class: "kind-dot", style: "background:" + seriesColor(name) }), name);
        b.addEventListener("click", function () {
          if (on) { if (state.cols.length > 1) state.cols = state.cols.filter(function (c) { return c !== name; }); } else state.cols = state.cols.concat([name]);
          state.seas = null; refresh();
        });
        chips.appendChild(b);
      });
      row1.appendChild(field("Variables (hasta 4)", chips));
      if (TS.total_numeric > TS.value_columns.length) row1.appendChild(el("span", { class: "muted", text: "Se muestran " + TS.value_columns.length + " de " + TS.total_numeric + " variables numéricas (dashboard.time_series)." }));
      row2.appendChild(field("Valor", select("Tipo de valor", Object.keys(AGG_LABEL).map(function (k) { return { v: k, t: AGG_LABEL[k] }; }), function () { return state.agg; }, function (v) { state.agg = v; })));
      row2.appendChild(field("Frecuencia", seg("Frecuencia", d.grains.map(function (g) { return { v: g.id, t: g.label }; }), function () { return state.gid; }, function (v) { state.gid = v; })));
      var ranges = [["all", "Todo"], ["365", "Último año"], ["90", "90 días"], ["30", "30 días"]].map(function (r) {
        var ok = r[0] === "all" || (g0.t.length - startIndex(g0, r[0])) >= 3 && d.span_days > RANGE_DAYS[r[0]] * 1.1;
        return { v: r[0], t: r[1], disabled: !ok };
      });
      row2.appendChild(field("Rango", seg("Rango", ranges, function () { return state.range; }, function (v) { state.range = v; })));
      row2.appendChild(field("Media móvil", select("Media móvil", [{ v: 0, t: "Ninguna" }, { v: 3, t: "3 períodos" }, { v: 7, t: "7 períodos" }, { v: 14, t: "14 períodos" }, { v: 30, t: "30 períodos" }], function () { return state.ma; }, function (v) { state.ma = +v; })));
      row2.appendChild(field("Escala", seg("Escala", [{ v: false, t: "Valores" }, { v: true, t: "Base 100" }], function () { return state.base; }, function (v) { state.base = v; })));
      controls.appendChild(row1); controls.appendChild(row2);
      var hint = el("div", { class: "muted", style: "font-size:12px;margin-top:6px" });
      hint.textContent = "La media móvil se calcula sobre los períodos de la frecuencia elegida. “Base 100” muestra cada variable relativa a su primer valor del rango (útil para comparar variables de escalas distintas).";
      controls.appendChild(hint);
    }

    function drawKpis() {
      clear(kpiBox);
      var d = ds(), gd = d.grains.filter(function (g) { return g.id === d.default_grain; })[0], grid = el("div", { class: "grid g-auto", style: "margin-bottom:16px" });
      state.cols.forEach(function (name) {
        var st = d.stats[name]; if (!st) { grid.appendChild(el("section", { class: "card" }, el("h3", { text: name }), el("div", { class: "muted", text: "Muy pocos datos para estimar tendencia." }))); return; }
        var dir = { up: ["▲", "Creciente"], down: ["▼", "Decreciente"], flat: ["▬", "Sin tendencia clara"] }[st.direction];
        var stats = el("div", { class: "stat-grid", style: "margin-top:10px;grid-template-columns:repeat(2,minmax(0,1fr))" });
        [["Variación total", st.change_pct === null ? "—" : (st.change_pct > 0 ? "+" : "") + nf1.format(st.change_pct) + " %"], ["Desde → hasta", fmt(st.first, true) + " → " + fmt(st.last, true)],
          ["Máximo", fmt(st.max.v, true) + " · " + fmtTs(st.max.t, gd.id)], ["Mínimo", fmt(st.min.v, true) + " · " + fmtTs(st.min.t, gd.id)],
          ["Volatilidad", st.volatility_pct === null ? "—" : nf2.format(st.volatility_pct) + " % por " + gd.label.toLowerCase()], ["Ajuste lineal (R²)", nf2.format(st.r2)]].forEach(function (s) { stats.appendChild(statBox(s[0], s[1])); });
        grid.appendChild(el("section", { class: "card" }, el("div", { class: "card-head" }, el("div", {}, el("h3", {}, el("span", { class: "kind-dot", style: "background:" + seriesColor(name) }), name), el("div", { class: "sub", text: "resumen sobre el promedio por " + gd.label.toLowerCase() }))),
          el("div", { class: "hero-value num", style: "font-size:34px" }, fmt(st.last, true)), el("div", { class: "strong", style: "margin-top:2px" }, dir[0] + " " + dir[1]), stats));
      });
      kpiBox.appendChild(grid);
    }

    function drawChart() {
      clear(chartBox);
      var v = view(), d = ds(), ratio = null;
      var means = state.cols.map(function (c) { var s = d.stats[c]; return s ? Math.abs(s.last) || 0 : 0; }).filter(function (x) { return x > 0; });
      if (means.length > 1 && Math.max.apply(null, means) / Math.min.apply(null, means) > 10 && !state.base) ratio = true;
      var legend = el("div", { class: "legend" });
      state.cols.forEach(function (c) { legend.appendChild(el("span", { class: "key" }, el("span", { class: "sw", style: "background:" + seriesColor(c) }), c)); });
      var sub = AGG_LABEL[state.agg] + " por " + grain().label.toLowerCase() + " · " + d.name + (state.base ? " · base 100" : "") + (state.ma ? " · media móvil " + state.ma : "") + (state.agg === "mean" && state.cols.length === 1 ? " · banda = mínimo–máximo" : "");
      var dl = el("button", { class: "mini-btn", type: "button", text: "Descargar CSV", onclick: function () {
        downloadCSV("serie_de_tiempo.csv", ["periodo"].concat(v.series.map(function (s) { return s.name; })), v.t.map(function (t, i) { return [new Date(t).toISOString().slice(0, v.gid === "H" ? 16 : 10)].concat(v.series.map(function (s) { return s.v[i]; })); }));
      } });
      var c = card("Evolución en el tiempo", sub, function () { return multiLine({ t: v.t, n: v.n, gid: v.gid, series: v.series, aria: "Evolución de " + state.cols.join(", ") }); }, function () {
        var rows = v.t.map(function (t, i) { return [fmtTs(t, v.gid)].concat(v.series.map(function (s) { var x = s.v[i]; return x === null || x === undefined ? null : fmt(x, true); })); });
        return { headers: ["Período"].concat(v.series.map(function (s) { return s.name; })), rows: rows.slice(-400), numeric: v.series.map(function (_, i) { return i + 1; }) };
      }, dl);
      chartBox.appendChild(c);
      if (state.cols.length > 1) c.insertBefore(legend, c.children[1]);
      if (ratio) chartBox.appendChild(el("div", { class: "callout", style: "margin-top:12px", text: "Las variables seleccionadas tienen escalas muy distintas: la más pequeña se ve casi plana. Cambia la escala a “Base 100” para compararlas." }));
    }

    function drawSeason() {
      clear(seasonBox);
      var d = ds(), keys = Object.keys(d.seasonal);
      if (!keys.length) return;
      if (!state.seas || state.cols.indexOf(state.seas) < 0) state.seas = state.cols[0];
      var sel = select("Variable", state.cols.map(function (c) { return { v: c, t: c }; }), function () { return state.seas; }, function (v) { state.seas = v; });
      seasonBox.appendChild(el("div", { class: "table-tools" }, el("h3", { text: "Estacionalidad", style: "margin:0" }), el("span", { class: "muted", text: "Variable" }), sel));
      var grid = el("div", { class: "grid g-3" });
      var defs = { month: ["Por mes del año", MONTH_LABELS], weekday: ["Por día de la semana", WEEKDAY_LABELS], hour: ["Por hora del día", null] };
      keys.forEach(function (k) {
        var s = d.seasonal[k], vals = s.values[state.seas], num = 0, den = 0;
        vals.forEach(function (x, i) { if (x !== null && x !== undefined) { num += x * s.n[i]; den += s.n[i]; } });
        var overall = den ? num / den : 0, rel = Math.abs(overall) > 1e-9;
        var items = vals.map(function (x, i) { return { label: defs[k][1] ? defs[k][1][i] : String(s.keys[i]), value: x === null || x === undefined ? null : (rel ? (x / overall - 1) * 100 : x - overall), raw: x, n: s.n[i] }; });
        grid.appendChild(card(defs[k][0], "desviación frente al promedio general" + (rel ? " (%)" : ""), function () { return devBars(items, { unit: rel ? " %" : "", aria: defs[k][0] + " de " + state.seas }); },
          { headers: [defs[k][0], "Promedio", "Registros"], rows: items.map(function (i) { return [i.label, i.raw === null || i.raw === undefined ? null : fmt(i.raw, true), fmtInt(i.n)]; }), numeric: [1, 2] }));
      });
      seasonBox.appendChild(grid);
      seasonBox.appendChild(el("div", { class: "callout", style: "margin-top:12px", text: "Ojo: si la serie tiene tendencia o cambios de nivel, estas barras pueden reflejar la tendencia y no un patrón que se repite. Para afirmar estacionalidad hace falta observar varios ciclos completos (por ejemplo, varios años para el patrón mensual)." }));
    }

    function drawGaps() {
      clear(gapBox);
      var g = ds().gaps, rows = g.largest.map(function (x) { return [x.from, x.to, nf1.format(x.days) + " días"]; });
      gapBox.appendChild(el("section", { class: "card" }, el("div", { class: "card-head" }, el("div", {}, el("h3", { text: "Regularidad y huecos" }), el("div", { class: "sub", text: "Paso típico entre registros: " + fmtStep(g.median_step_seconds) + " · " + fmtInt(ds().rows) + " registros con fecha" }))),
        rows.length ? dataTable(["Desde", "Hasta", "Duración del hueco"], rows, { numeric: [2] }) : emptyState("No se detectaron huecos relevantes: los registros son continuos para su frecuencia típica.")));
    }

    function refresh() { buildControls(); drawKpis(); drawChart(); drawSeason(); drawGaps(); }
    refresh();
  }

  /* ----------------------------------------------------------------- navegación */
  var TABS = [
    { id: "resumen", label: "Resumen", render: renderResumen, show: true },
    { id: "calidad", label: "Calidad", render: renderCalidad, show: true, count: DATA.alerts.filter(function (a) { return a.severity !== "good"; }).length },
    { id: "variables", label: "Variables", render: renderVariables, show: COLS.length > 0, count: COLS.length },
    { id: "numericas", label: "Numéricas", render: renderNumericas, show: NUM_COLS.length > 0, count: NUM_COLS.length },
    { id: "categoricas", label: "Categóricas", render: renderCategoricas, show: CAT_COLS.length > 0, count: CAT_COLS.length },
    { id: "fechas", label: "Fechas", render: renderFechas, show: DATE_COLS.length > 0, count: DATE_COLS.length },
    { id: "series", label: "Series de tiempo", render: renderSeries, show: !!(DATA.timeseries && DATA.timeseries.date_columns.length) },
    { id: "relaciones", label: "Relaciones", render: renderRelaciones, show: !!(DATA.correlation || DATA.scatter) },
    { id: "datos", label: "Datos", render: renderDatos, show: DATA.preview.columns.length > 0 },
    { id: "metodo", label: "Metodología", render: renderMetodo, show: true }
  ].filter(function (t) { return t.show; });
  var rendered = {}, panels = {}, tabBtns = {};

  function parseHash() { var p = new URLSearchParams(location.hash.replace(/^#/, "")); return { tab: p.get("tab"), col: p.get("col") }; }
  function go(id, col) {
    var hash = "#tab=" + id + (col ? "&col=" + encodeURIComponent(col) : "");
    if (location.hash !== hash) history.replaceState(null, "", hash);
    show(id);
  }
  function openColumn(name) { explorerState.selected = name; explorerState.search = ""; explorerState.kind = "all"; delete rendered.variables; if (panels.variables) clear(panels.variables); go("variables", name); }
  function show(id) {
    if (!panels[id]) id = TABS[0].id;
    TABS.forEach(function (t) {
      var on = t.id === id; panels[t.id].hidden = !on; tabBtns[t.id].setAttribute("aria-selected", String(on)); tabBtns[t.id].tabIndex = on ? 0 : -1;
    });
    if (!rendered[id]) { rendered[id] = true; TABS.filter(function (t) { return t.id === id; })[0].render(panels[id]); }
    tipHide(); window.scrollTo({ top: 0 });
  }

  /* ----------------------------------------------------------------- tema */
  function applyTheme(mode) {
    if (mode === "auto") document.documentElement.removeAttribute("data-theme"); else document.documentElement.setAttribute("data-theme", mode);
    try { localStorage.setItem("eda-dashboard-theme", mode); } catch (e) { /* almacenamiento no disponible */ }
    Array.prototype.forEach.call(document.querySelectorAll("#theme-seg button"), function (b) { b.setAttribute("aria-pressed", String(b.dataset.mode === mode)); });
  }

  /* ----------------------------------------------------------------- arranque */
  function init() {
    document.title = DATA.meta.title;
    document.getElementById("dash-title").textContent = DATA.meta.title;
    document.getElementById("dash-sub").textContent = [DATA.meta.dataset, fmtInt(DATA.kpis.rows) + " filas × " + fmtInt(DATA.kpis.cols) + " columnas", DATA.meta.generated_at].filter(Boolean).join(" · ");
    var nav = document.getElementById("tabs"), main = document.getElementById("main");
    TABS.forEach(function (t, i) {
      var b = el("button", { class: "tab", role: "tab", id: "tab-" + t.id, "aria-controls": "panel-" + t.id, "aria-selected": "false", type: "button" }, t.label, t.count !== undefined ? el("span", { class: "count", text: String(t.count) }) : null);
      b.addEventListener("click", function () { go(t.id); });
      b.addEventListener("keydown", function (e) {
        var idx = TABS.indexOf(t), nx = e.key === "ArrowRight" ? idx + 1 : e.key === "ArrowLeft" ? idx - 1 : null;
        if (nx !== null) { nx = (nx + TABS.length) % TABS.length; go(TABS[nx].id); tabBtns[TABS[nx].id].focus(); }
      });
      nav.appendChild(b); tabBtns[t.id] = b;
      var p = el("div", { class: "panel", role: "tabpanel", id: "panel-" + t.id, "aria-labelledby": "tab-" + t.id, hidden: true }); main.appendChild(p); panels[t.id] = p;
    });
    var saved = "auto"; try { saved = localStorage.getItem("eda-dashboard-theme") || DATA.meta.default_theme || "auto"; } catch (e) { saved = DATA.meta.default_theme || "auto"; }
    applyTheme(["auto", "light", "dark"].indexOf(saved) >= 0 ? saved : "auto");
    Array.prototype.forEach.call(document.querySelectorAll("#theme-seg button"), function (b) { b.addEventListener("click", function () { applyTheme(b.dataset.mode); }); });
    document.getElementById("print-btn").addEventListener("click", function () { window.print(); });
    window.addEventListener("hashchange", function () { var h = parseHash(); if (h.col && BY_NAME[h.col]) { explorerState.selected = h.col; delete rendered.variables; clear(panels.variables || document.createElement("div")); } show(h.tab || TABS[0].id); });
    var h = parseHash();
    var forced = new URLSearchParams(location.hash.replace(/^#/, "")).get("theme");
    if (forced === "light" || forced === "dark") applyTheme(forced);
    if (h.col && BY_NAME[h.col]) explorerState.selected = h.col;
    show(h.tab && panels[h.tab] ? h.tab : TABS[0].id);
    document.documentElement.setAttribute("data-ready", "1");
  }
  init();
})();
