const $ = (id) => document.getElementById(id);
function el(tag, text, attrs) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  Object.assign(node, attrs || {});
  return node;
}
/* Status icons (static markup): a tick for on-time, an exclamation mark in a circle for delays. */
const ICONS = {
  ok: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="3.2" stroke-linecap="round" stroke-linejoin="round" aria-hidden="true"><path d="M4.5 12.5l5 5L19.5 6.5"/></svg>',
  late: '<svg viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2.6" stroke-linecap="round" aria-hidden="true"><circle cx="12" cy="12" r="10"/><path d="M12 6.8v6.4"/><circle cx="12" cy="17.2" r="0.6" fill="currentColor"/></svg>',
};
function icon(name) {
  const node = el("span", null, { className: "icon" });
  node.innerHTML = ICONS[name];
  return node;
}
async function getJson(url) {
  const response = await fetch(url);
  if (!response.ok) throw new Error(response.status);
  return response.json();
}
async function post(action, body) {
  const response = await fetch("/api/staff/" + action, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify(body || {}) });
  const data = await response.json();
  if (!response.ok) alert(data.error);
  return data.result;
}
/* Run now and every 3 s; show a warning rather than silently keeping stale times. */
function poll(fn) {
  const run = async () => {
    try { await fn(); $("offline").hidden = true; }
    catch (e) { $("offline").hidden = false; }
  };
  run(); setInterval(run, 3000);
}

/* Texts: T and LANG come from /i18n.js. A list is a set of plural forms. */
function pluralIndex(n) {
  if (LANG === "pl") return n === 1 ? 0 : (n % 10 >= 2 && n % 10 <= 4 && (n % 100 < 12 || n % 100 > 14)) ? 1 : 2;
  return n === 1 ? 0 : 1;
}
function fmt(key, values) {
  return T[key].replace(/\{(\w+)\}/g, (_, name) => values[name]);
}
function plural(key, n) {
  const forms = T[key];
  return forms[Math.min(pluralIndex(n), forms.length - 1)].replace("{n}", n);
}
/* "On-time" with a green tick, or "Delayed by N minutes" with a red alert icon. */
function delayLabel(delay) {
  const node = el("span", null, { className: delay === 0 ? "ok" : "late" });
  node.append(icon(delay === 0 ? "ok" : "late"), delay === 0 ? T.status_on_time : plural("status_delayed", delay));
  return node;
}
/* The patient screen is built for a 1024 x 768 tablet; previews show it scaled into a frame. */
function fitTablets() {
  document.querySelectorAll(".tablet-screen").forEach((box) => box.style.setProperty("--scale", box.clientWidth / 1024));
}
window.addEventListener("resize", fitTablets);
window.addEventListener("DOMContentLoaded", fitTablets);
