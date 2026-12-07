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
