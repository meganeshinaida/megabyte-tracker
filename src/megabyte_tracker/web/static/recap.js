// SPDX-License-Identifier: GPL-3.0-or-later
import { formatBytes, pct, prettyName } from "./names.js";

const SLIDE_MS = 6000;
const PALETTE = [
  ["#3d1df3", "#ffffff"], ["#ff5c39", "#1b0a05"], ["#0bbf8a", "#03211a"],
  ["#ffd23f", "#2a2100"], ["#11131a", "#ffffff"], ["#ff3d8b", "#ffffff"],
  ["#2ec4ff", "#04202b"], ["#8a2be2", "#ffffff"], ["#f7f1e3", "#1d1a14"],
  ["#16181d", "#ffd23f"],
];
const reduceMotion = matchMedia("(prefers-reduced-motion: reduce)").matches;
const $ = (id) => document.getElementById(id);

const fmtDate = (iso, opts) => new Date(`${iso}T12:00:00`).toLocaleDateString(undefined, opts);

function buildSlides(r) {
  const slides = [];
  if (!r.measured_days) {
    return [{ kicker: `Your ${r.year} online`, big: "Nothing yet",
      lines: ["Connect your phone and run `mbt collect` to start your story."] }];
  }
  const from = fmtDate(r.measured_from, { day: "numeric", month: "long" });
  const to = fmtDate(r.measured_to, { day: "numeric", month: "long" });
  slides.push({ kicker: "megabyte-tracker presents", big: `Your ${r.year} online`,
    lines: [`${r.measured_days} days measured, ${from} to ${to}.`] });
  slides.push({ kicker: "You used", big: formatBytes(r.mobile_total), count: r.mobile_total,
    lines: ["of mobile data.", `Plus ${formatBytes(r.wifi_total)} on Wi-Fi.`] });
  if (r.hotspot_total) {
    slides.push({ kicker: "You shared", big: pct(r.hotspot_share),
      lines: [`of your mobile data through your hotspot.`,
        `That's ${formatBytes(r.hotspot_total)} for other devices.`] });
  }
  if (r.top_apps.length) {
    slides.push({ kicker: "Your top apps", big: prettyName(r.top_apps[0].label),
      list: r.top_apps.map((a, i) => `${i + 1}. ${prettyName(a.label)} · ${formatBytes(a.total)}`) });
  }
  if (r.night_owl_share >= 0.05) {
    slides.push({ kicker: "After midnight", big: pct(r.night_owl_share),
      lines: ["of your mobile data moved between midnight and 6 am."] });
  }
  if (r.biggest_day) {
    slides.push({ kicker: "Your biggest day",
      big: fmtDate(r.biggest_day.date, { weekday: "long", day: "numeric", month: "long" }),
      lines: [`${formatBytes(r.biggest_day.total)} of mobile data in one day.`] });
  }
  if (r.busiest_month) {
    slides.push({ kicker: "Your busiest month",
      big: new Date(`${r.busiest_month.month}-15T12:00:00`).toLocaleDateString(undefined,
        { month: "long" }),
      lines: [`${formatBytes(r.busiest_month.total)} of mobile data.`] });
  }
  slides.push({ kicker: "Your data personality", big: r.persona, lines: [personaLine(r.persona)] });
  if (r.year_estimate) {
    slides.push({ kicker: `The whole of ${r.year}`, big: formatBytes(r.year_estimate.mobile_total),
      lines: ["of mobile data, including your carrier's figures for",
        `${r.year_estimate.months_estimated.length} month(s) the phone no longer remembers.`],
      badge: "estimated" });
  }
  slides.push({ kicker: `My ${r.year} online`, big: formatBytes(r.mobile_total),
    list: [`Hotspot: ${pct(r.hotspot_share)}`,
      r.top_mobile_app ? `Top app: ${prettyName(r.top_mobile_app)}` : null,
      `I'm ${r.persona}`].filter(Boolean),
    share: true });
  return slides.map((s, i) => ({ ...s, colors: PALETTE[i % PALETTE.length] }));
}

function personaLine(p) {
  return {
    "The Generous Host": "Your hotspot kept everyone around you online.",
    "Night Owl": "Your phone does its best work after dark.",
    "Background Binger": "Your apps were busy even when you weren't looking.",
    "Wi-Fi Loyalist": "You save your mobile data like a pro.",
    "Everyday Scroller": "Steady, balanced, always connected.",
  }[p] ?? "";
}

let slides = [];
let index = 0;
let timer = null;
let startedAt = 0;
let elapsed = 0;

function countUp(el, target) {
  if (reduceMotion || !target) return;
  const owner = index;
  const t0 = performance.now();
  const step = (t) => {
    if (index !== owner) return; // slide changed: never write into another slide
    const k = Math.min(1, (t - t0) / 1200);
    el.textContent = formatBytes(target * (1 - (1 - k) ** 3));
    if (k < 1) requestAnimationFrame(step);
  };
  requestAnimationFrame(step);
}

function render() {
  const s = slides[index];
  const story = $("story");
  story.style.setProperty("--bg", s.colors[0]);
  story.style.setProperty("--fg", s.colors[1]);
  $("kicker").textContent = s.kicker;
  $("big").textContent = s.big;
  const lines = $("lines");
  lines.replaceChildren(...(s.list ?? s.lines ?? []).map((t) => {
    const li = document.createElement("li");
    li.textContent = t;
    return li;
  }));
  lines.classList.toggle("list", Boolean(s.list));
  $("badge").hidden = !s.badge;
  $("badge").textContent = s.badge ?? "";
  const slide = $("slide");
  slide.classList.remove("in");
  void slide.offsetWidth;
  slide.classList.add("in");
  if (s.count) countUp($("big"), s.count);
  [...$("progress").children].forEach((bar, i) => {
    bar.className = i < index ? "done" : i === index ? "active" : "";
  });
  elapsed = 0;
  schedule();
}

function schedule() {
  clearTimeout(timer);
  startedAt = performance.now();
  $("progress").style.setProperty("--dur", `${SLIDE_MS - elapsed}ms`);
  if (index < slides.length - 1) timer = setTimeout(() => go(1), SLIDE_MS - elapsed);
}

function go(delta) {
  const next = Math.max(0, Math.min(slides.length - 1, index + delta));
  if (next !== index) {
    index = next;
    render();
  }
}

function pause() {
  clearTimeout(timer);
  elapsed += performance.now() - startedAt;
  $("story").classList.add("paused");
}

function resume() {
  $("story").classList.remove("paused");
  schedule();
}

function wrap(ctx, text, maxWidth) {
  const words = String(text).split(" ");
  const out = [];
  let line = "";
  for (const w of words) {
    const test = line ? `${line} ${w}` : w;
    if (ctx.measureText(test).width > maxWidth && line) {
      out.push(line);
      line = w;
    } else line = test;
  }
  if (line) out.push(line);
  return out;
}

function saveImage() {
  const s = slides[index];
  const W = 1080, H = 1920, pad = 96;
  const canvas = document.createElement("canvas");
  canvas.width = W;
  canvas.height = H;
  const ctx = canvas.getContext("2d");
  const font = getComputedStyle(document.body).fontFamily;
  ctx.fillStyle = s.colors[0];
  ctx.fillRect(0, 0, W, H);
  ctx.fillStyle = s.colors[1];
  ctx.textBaseline = "top";
  let y = 520;
  ctx.font = `600 52px ${font}`;
  for (const l of wrap(ctx, s.kicker, W - 2 * pad)) { ctx.fillText(l, pad, y); y += 70; }
  y += 30;
  ctx.font = `800 150px ${font}`;
  for (const l of wrap(ctx, s.big, W - 2 * pad)) { ctx.fillText(l, pad, y); y += 165; }
  y += 40;
  ctx.font = `500 50px ${font}`;
  for (const t of s.list ?? s.lines ?? []) {
    for (const l of wrap(ctx, t, W - 2 * pad)) { ctx.fillText(l, pad, y); y += 68; }
    y += 10;
  }
  if (s.badge) {
    ctx.font = `700 40px ${font}`;
    ctx.fillText(`● ${s.badge.toUpperCase()}`, pad, y + 30);
  }
  ctx.font = `700 40px ${font}`;
  ctx.globalAlpha = 0.75;
  ctx.fillText("megabyte-tracker", pad, H - 150);
  canvas.toBlob((blob) => {
    if (!blob) return;
    const a = document.createElement("a");
    a.href = URL.createObjectURL(blob);
    a.download = `my-year-online-${index + 1}.png`;
    a.click();
    setTimeout(() => URL.revokeObjectURL(a.href), 1000);
  }, "image/png");
}

async function init() {
  const year = new URLSearchParams(location.search).get("year") ?? new Date().getFullYear();
  const res = await fetch(`/api/recap?year=${encodeURIComponent(year)}`);
  const data = await res.json().catch(() => ({}));
  if (!res.ok) {
    $("kicker").textContent = data.error ?? "Could not load the recap.";
    return;
  }
  slides = buildSlides(data);
  $("progress").replaceChildren(...slides.map(() => {
    const bar = document.createElement("span");
    bar.append(document.createElement("i"));
    return bar;
  }));
  // A short tap moves; holding pauses, and letting go of a hold must not also move.
  let pressedAt = 0;
  let wasHold = false;
  const tap = (delta) => () => {
    if (wasHold) {
      wasHold = false;
      return;
    }
    go(delta);
  };
  $("prev").addEventListener("click", tap(-1));
  $("next").addEventListener("click", tap(1));
  $("save").addEventListener("click", saveImage);
  const story = $("story");
  story.addEventListener("pointerdown", (e) => {
    if (!e.target.closest(".nav")) return;
    pressedAt = performance.now();
    pause();
  });
  const release = () => {
    if (!pressedAt) return;
    wasHold = performance.now() - pressedAt > 250;
    pressedAt = 0;
    resume();
  };
  story.addEventListener("pointerup", release);
  story.addEventListener("pointercancel", release);
  addEventListener("keydown", (e) => {
    if (e.key === "ArrowRight") go(1);
    if (e.key === "ArrowLeft") go(-1);
  });
  render();
}

init();
