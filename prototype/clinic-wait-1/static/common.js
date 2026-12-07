const $ = (id) => document.getElementById(id);
function el(tag, text, attrs) {
  const node = document.createElement(tag);
  if (text !== undefined && text !== null) node.textContent = text;
  Object.assign(node, attrs || {});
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
