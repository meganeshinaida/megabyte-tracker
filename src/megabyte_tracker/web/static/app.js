// SPDX-License-Identifier: GPL-3.0-or-later
import { formatBytes, pct, prettyName } from "./names.js";

const SVG = "http://www.w3.org/2000/svg";
const state = { days: "30", network: "mobile" };

const $ = (id) => document.getElementById(id);
const api = (path) => fetch(path).then((r) => {
  if (!r.ok) throw new Error(`${path} failed (${r.status})`);
  return r.json();
});

function svg(tag, attrs = {}, text) {
  const el = document.createElementNS(SVG, tag);
  for (const [k, v] of Object.entries(attrs)) el.setAttribute(k, v);
  if (text !== undefined) el.textContent = text;
  return el;
}

function columnChart(container, series, labels, { colors, tip }) {
  const W = 640, H = 200, pad = 22;
  const n = labels.length;
  const max = Math.max(1, ...series.flatMap((s) => s));
  const groupW = (W - pad) / n;
  const barW = Math.max(2, (groupW * 0.8) / series.length);
  const root = svg("svg", { viewBox: `0 0 ${W} ${H + pad}`, role: "img" });
  labels.forEach((label, i) => {
    series.forEach((values, s) => {
      const h = (values[i] / max) * (H - 10);
      const x = pad + i * groupW + s * barW + groupW * 0.1;
      const rect = svg("rect", { x, y: H - h, width: barW - 1, height: Math.max(h, 0), rx: 2,
        class: colors[s] });
      rect.append(svg("title", {}, tip(i, s, values[i])));
      root.append(rect);
    });
    if (n <= 12 || i % 3 === 0) {
      root.append(svg("text", { x: pad + i * groupW + groupW / 2, y: H + 16, class: "axis",
        "text-anchor": "middle" }, label));
    }
  });
  container.replaceChildren(root);
}

function renderTop(apps) {
  const list = $("top");
  list.replaceChildren();
  if (!apps.length) {
    list.innerHTML = `<li class="muted">No data in this range yet.</li>`;
    return;
  }
  const max = apps[0].total;
  for (const app of apps) {
    const li = document.createElement("li");
    const fg = app.total - app.background;
    li.innerHTML = `
      <span class="name"></span>
      <span class="track"><span class="fill fg"></span><span class="fill bg"></span></span>
      <span class="val"></span>`;
    li.querySelector(".name").textContent = prettyName(app.label);
    li.querySelector(".name").title = app.label;
    li.querySelector(".fg").style.width = `${(fg / max) * 100}%`;
    li.querySelector(".bg").style.width = `${(app.background / max) * 100}%`;
    li.querySelector(".val").textContent =
      `${formatBytes(app.total)} · ${pct(app.total ? app.background / app.total : 0)} bg`;
    list.append(li);
  }
}

function renderDays({ top, spikes }) {
  const spikeDates = new Set(spikes.map((s) => s.date));
  const list = $("days");
  list.replaceChildren();
  if (!top.length) list.innerHTML = `<li class="muted">No data in this range yet.</li>`;
  for (const day of top) {
    const li = document.createElement("li");
    const d = new Date(`${day.date}T12:00:00`);
    li.innerHTML = `<span></span><span class="val"></span>`;
    li.firstChild.textContent = d.toLocaleDateString(undefined,
      { weekday: "short", day: "numeric", month: "short" });
    li.lastChild.textContent = formatBytes(day.bytes);
    if (spikeDates.has(day.date)) {
      const b = document.createElement("span");
      b.className = "badge";
      b.textContent = "spike";
      li.firstChild.append(" ", b);
    }
    list.append(li);
  }
}

async function renderToday() {
  const t = await api("/api/today");
  $("today-mobile").textContent = `${formatBytes(t.mobile)} of mobile data`;
  $("today-normal").textContent = t.typical_day
    ? `A normal day: ${formatBytes(t.typical_day)}` : "";
  const b = t.bundle;
  $("bundle").hidden = !b;
  if (b) {
    $("bundle-fill").style.width = `${Math.min(100, (b.used / b.size) * 100)}%`;
    $("bundle-fill").classList.toggle("warn", !b.on_track);
    $("bundle-text").textContent = `Bundle: ${formatBytes(b.remaining)} left · ${b.days_left} days to go · `
      + (b.on_track ? "on track" : `runs out around ${b.runs_out} at this pace`);
  }
  $("alerts").replaceChildren(...t.alerts.map((a) => {
    const li = document.createElement("li");
    const strong = document.createElement("strong");
    strong.textContent = a.title;
    li.append(strong, ` ${a.body}`);
    return li;
  }));
}

async function refresh() {
  const q = `days=${state.days}`;
  const [summary, top, hours, days, months] = await Promise.all([
    api(`/api/summary?${q}`),
    api(`/api/top?${q}&network=${state.network}`),
    api(`/api/hours?${q}`),
    api(`/api/days?${q}`),
    api(`/api/months`),
  ]);
  api(`/api/laptop?${q}`).then(renderLaptop).catch(showError);

  $("window").textContent = summary.measured_from
    ? `Measured from ${summary.measured_from} to ${summary.measured_to}`
    : "No data yet — run `mbt collect` with your phone connected.";
  $("t-mobile").textContent = formatBytes(summary.mobile);
  $("t-wifi").textContent = formatBytes(summary.wifi);
  $("t-hotspot").textContent = formatBytes(summary.hotspot);
  $("t-hotspot-share").textContent = summary.mobile
    ? `${pct(summary.hotspot_share)} of your mobile data` : "";

  renderTop(top);
  renderDays(days);
  columnChart($("hours"), [hours], hours.map((_, h) => `${h}h`), {
    colors: ["mobile"],
    tip: (i, _s, v) => `${i}:00–${i + 1}:00 · ${formatBytes(v)}`,
  });

  const monthKeys = [...new Set(months.map((m) => m.month))];
  const pick = (net) => monthKeys.map((k) =>
    months.find((m) => m.month === k && m.network === net)?.bytes ?? 0);
  const monthLabel = (k) => new Date(`${k}-15T12:00:00`).toLocaleDateString(undefined,
    { month: "short" });
  columnChart($("months"), [pick("mobile"), pick("wifi")], monthKeys.map(monthLabel), {
    colors: ["mobile", "wifi"],
    tip: (i, s, v) => `${monthKeys[i]} · ${s ? "Wi-Fi" : "mobile"} · ${formatBytes(v)}`,
  });
}

function tabs(id, key) {
  $(id).addEventListener("click", (e) => {
    const btn = e.target.closest("button");
    if (!btn) return;
    for (const b of $(id).querySelectorAll("button")) b.setAttribute("aria-pressed", b === btn);
    state[key] = btn.dataset[key];
    refresh().catch(showError);
  });
}

function renderLaptop({ networks, clients }) {
  const list = (id, rows, label) => {
    $(id).replaceChildren(...rows.map((row) => {
      const li = document.createElement("li");
      li.innerHTML = `<span></span><span class="val"></span>`;
      li.firstChild.textContent = label(row);
      li.lastChild.textContent = formatBytes(row.total);
      return li;
    }));
  };
  $("laptop-card").hidden = !networks.length && !clients.length;
  list("laptop-networks", networks, (n) => n.network + (n.metered ? " · metered" : ""));
  list("laptop-clients", clients, (c) => c.name);
  $("laptop-clients-box").hidden = !clients.length;
}

const showError = (err) => { $("window").textContent = `Something went wrong: ${err.message}`; };

renderToday().catch(showError);
setInterval(() => renderToday().catch(showError), 5 * 60 * 1000);
tabs("range", "days");
tabs("network", "network");
refresh().catch(showError);
