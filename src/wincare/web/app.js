"use strict";

const params = new URLSearchParams(location.search);
const token = params.get("token") || sessionStorage.getItem("wincare-token") || "";
sessionStorage.setItem("wincare-token", token);
if (params.has("token")) history.replaceState(null, "", "/");

const ui = {apps: [], conflicts: [], tasks: [], lastScan: null, warning: null, filter: "all", query: "", selected: null, seen: new Map(), timer: null, stopped: false};
const LABELS = {upgrade: "Aktualisierung", uninstall: "Deinstallation"};
const HINTS = {
  all: "",
  updates: "Updates werden einzeln und erst nach deiner Bestätigung installiert.",
  conflicts: "Dieselbe App ist mehrfach installiert. WinCare zeigt, welche Installation du behalten solltest – entfernt wird nur, was du bestätigst.",
  unmanaged: "WinGet konnte diese Apps keinem Paketkatalog zuordnen. Das heißt nicht, dass sie veraltet oder unsicher sind – WinCare kann für sie nur keine Updates prüfen."
};
const $ = (id) => document.getElementById(id);
const esc = (value) => String(value ?? "").replace(/[&<>"']/g, ch => ({"&": "&amp;", "<": "&lt;", ">": "&gt;", '"': "&quot;", "'": "&#39;"}[ch]));
const byUid = (uid) => ui.apps.find(app => app.uid === uid);

async function api(path, options = {}) {
  const response = await fetch(path, {...options, cache: "no-store", headers: {"X-Wincare-Token": token, "Content-Type": "application/json", ...(options.headers || {})}});
  if ((response.headers.get("Content-Type") || "").startsWith("text/csv")) return response.blob();
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
}

function showStatus(text, {kind = "info", busy = false, cancellable = false, autoHide = false} = {}) {
  const box = $("status");
  box.className = `status status-${kind}`;
  $("status-text").textContent = text;
  $("status-spinner").classList.toggle("hidden", !busy);
  $("status-cancel").classList.toggle("hidden", !cancellable);
  $("status-close").classList.toggle("hidden", busy);
  window.clearTimeout(showStatus.hideTimer);
  if (autoHide) showStatus.hideTimer = window.setTimeout(() => box.classList.add("hidden"), 8000);
}

function runningTask() {
  return ui.tasks.find(task => task.state === "running" || task.state === "cancelling");
}

function matchesQuery(app) {
  return !ui.query || `${app.name} ${app.publisher || ""} ${app.package_id || ""}`.toLocaleLowerCase("de").includes(ui.query);
}

function badges(app) {
  const list = [];
  if (app.update_available) list.push(`<span class="badge badge-update">Update ${esc(app.available_version || "")}</span>`);
  if (app.conflict) list.push('<span class="badge badge-conflict">Konflikt</span>');
  if (app.pinned) list.push('<span class="badge">Angeheftet</span>');
  if (app.protected) list.push('<span class="badge badge-protected">Geschützt</span>');
  if (!list.length) list.push(app.origin === "unmanaged" ? '<span class="badge">Nicht verwaltet</span>' : '<span class="badge badge-ok">Aktuell</span>');
  return list.join(" ");
}

function rowAction(app, busy) {
  if (app.can_update) return `<button class="button button-small button-primary" type="button" data-action="upgrade" data-uid="${esc(app.uid)}" ${busy ? "disabled" : ""}>Aktualisieren</button>`;
  return '<span class="chevron" aria-hidden="true">›</span>';
}

function renderTable(apps, busy) {
  if (!apps.length) return emptyState();
  return `<table><thead><tr><th>Anwendung</th><th>Version</th><th>Quelle</th><th>Status</th><th><span class="sr-only">Aktion</span></th></tr></thead><tbody>${apps.map(app => `
    <tr data-uid="${esc(app.uid)}" tabindex="0" class="${ui.selected === app.uid ? "selected" : ""}">
      <td><b class="app-name">${esc(app.name)}</b><small>${esc(app.publisher || "")}</small></td>
      <td>${esc(app.installed_version || "unbekannt")}</td>
      <td>${esc(app.origin_label)}</td>
      <td>${badges(app)}</td>
      <td class="row-action">${rowAction(app, busy)}</td>
    </tr>`).join("")}</tbody></table>`;
}

function memberLine(conflict, app, busy) {
  const keep = conflict.keep === app.uid;
  let action;
  if (keep) action = '<span class="badge badge-ok">Empfohlen: behalten</span>';
  else if (app.can_uninstall) action = `<button class="button button-small button-danger" type="button" data-action="uninstall" data-uid="${esc(app.uid)}" ${busy ? "disabled" : ""}>Deinstallieren</button>`;
  else action = `<span class="muted small">${esc(app.uninstall_blocked || "")}</span> <a class="link" href="ms-settings:appsfeatures">Windows-Einstellungen</a>`;
  return `<li data-uid="${esc(app.uid)}" tabindex="0"><span><b>${esc(app.name)}</b><small>${esc(app.installed_version || "Version unbekannt")} · ${esc(app.origin_label)}${app.package_id ? ` · ${esc(app.package_id)}` : ""}</small></span><span class="member-action">${action}</span></li>`;
}

function renderConflicts(busy) {
  const conflicts = ui.conflicts.filter(conflict => conflict.members.some(uid => { const app = byUid(uid); return app && matchesQuery(app); }));
  if (!conflicts.length) return emptyState();
  return conflicts.map(conflict => `<article class="conflict-card">
      <h3>${esc(conflict.title)}</h3>
      <p>${esc(conflict.explanation)}</p>
      <p class="recommendation"><b>Empfehlung:</b> ${esc(conflict.recommendation)}</p>
      <ul class="members">${conflict.members.map(byUid).filter(Boolean).map(app => memberLine(conflict, app, busy)).join("")}</ul>
    </article>`).join("");
}

function emptyState() {
  let text = "Keine Treffer.";
  if (!ui.lastScan) text = runningTask() ? "Scan läuft – gleich siehst du hier deine Apps." : "Noch kein Scan vorhanden. Klicke auf „Neu scannen“.";
  else if (!ui.query && ui.filter === "updates") text = "Alles aktuell – WinGet meldet keine Updates.";
  else if (!ui.query && ui.filter === "conflicts") text = "Keine Mehrfachinstallationen gefunden.";
  else if (!ui.query && ui.filter === "unmanaged") text = "Alle Apps sind einem WinGet-Paket zugeordnet.";
  return `<p class="empty">${esc(text)}</p>`;
}

function renderList() {
  const busy = Boolean(runningTask());
  $("filter-hint").textContent = HINTS[ui.filter];
  $("filter-hint").classList.toggle("hidden", !HINTS[ui.filter]);
  if (ui.filter === "conflicts") {
    $("list").innerHTML = renderConflicts(busy);
    return;
  }
  const apps = ui.apps.filter(app => matchesQuery(app) && (
    ui.filter === "all" || (ui.filter === "updates" && app.update_available) || (ui.filter === "unmanaged" && app.origin === "unmanaged")
  ));
  $("list").innerHTML = renderTable(apps, busy);
}

function renderDetail() {
  const app = ui.selected && byUid(ui.selected);
  $("detail").classList.toggle("hidden", !app);
  document.body.classList.toggle("with-detail", Boolean(app));
  if (!app) return;
  const busy = Boolean(runningTask());
  $("detail-name").textContent = app.name;
  $("detail-publisher").textContent = app.publisher || "Hersteller unbekannt";
  const facts = [
    ["Installiert", app.installed_version || "unbekannt"],
    ["Verfügbar", app.update_available ? app.available_version : "–"],
    ["Quelle", app.origin_label],
    ["Paket-ID", app.package_id || "unbekannt"],
    ["Erkennung", app.uncertainty]
  ];
  $("detail-facts").innerHTML = facts.map(([key, value]) => `<dt>${esc(key)}</dt><dd>${esc(value)}</dd>`).join("");
  const conflict = app.conflict && ui.conflicts.find(item => item.id === app.conflict);
  $("detail-conflict").classList.toggle("hidden", !conflict);
  if (conflict) {
    $("detail-conflict").innerHTML = `<h3>${esc(conflict.title)}</h3><p>${esc(conflict.explanation)}</p><p><b>Empfehlung:</b> ${esc(conflict.recommendation)}</p>
      <p class="small">${conflict.keep === app.uid ? "Diese Installation solltest du behalten." : "Diese Installation kannst du entfernen."}</p>`;
  }
  const actions = [];
  if (app.can_update) actions.push(`<button class="button button-primary" type="button" data-action="upgrade" data-uid="${esc(app.uid)}" ${busy ? "disabled" : ""}>Auf ${esc(app.available_version)} aktualisieren</button>`);
  else if (app.update_blocked) actions.push(`<p class="muted small">${esc(app.update_blocked)}</p>`);
  if (app.can_uninstall) actions.push(`<button class="button button-danger" type="button" data-action="uninstall" data-uid="${esc(app.uid)}" ${busy ? "disabled" : ""}>Deinstallieren</button>`);
  else actions.push(`<p class="muted small">${esc(app.uninstall_blocked || "")}</p><a class="link" href="ms-settings:appsfeatures">Windows-Einstellungen › Apps öffnen</a>`);
  $("detail-actions").innerHTML = actions.join("");
}

function renderTaskStatus() {
  const running = runningTask();
  for (const task of ui.tasks) {
    const before = ui.seen.get(task.id);
    if (before && ["running", "cancelling", "submitted"].includes(before) && !["running", "cancelling"].includes(task.state)) {
      const kind = task.state === "complete" ? "ok" : task.state === "cancelled" ? "info" : "error";
      showStatus(task.message, {kind, autoHide: kind === "ok"});
      if (task.kind === "action" && task.state === "complete" && ui.selected && !byUid(ui.selected)) ui.selected = null;
    }
    ui.seen.set(task.id, task.state);
  }
  if (running) {
    const text = running.state === "cancelling" ? "Abbruch wird angefordert …"
      : running.kind === "scan" ? "Scanne installierte Apps und verfügbare Updates …"
      : `${LABELS[running.action] || "Aktion"} von ${running.name} läuft … Eine Windows-Rückfrage (UAC) erscheint ggf. in der Taskleiste.`;
    showStatus(text, {busy: true, cancellable: running.state === "running"});
  } else if (ui.warning && $("status").classList.contains("hidden")) {
    showStatus(`Letzter Scan unvollständig: ${ui.warning}`, {kind: "warn"});
  }
}

function render(data) {
  ui.apps = data.applications || [];
  ui.conflicts = data.conflicts || [];
  ui.tasks = data.tasks || [];
  ui.lastScan = data.last_scan;
  ui.warning = data.scan_warning;
  const scanned = Boolean(ui.lastScan);
  $("count-all").textContent = scanned ? ui.apps.length : "–";
  $("count-updates").textContent = scanned ? ui.apps.filter(app => app.update_available).length : "–";
  $("count-conflicts").textContent = scanned ? ui.conflicts.length : "–";
  $("count-unmanaged").textContent = scanned ? ui.apps.filter(app => app.origin === "unmanaged").length : "–";
  $("scan-info").textContent = scanned ? `Zuletzt gescannt: ${new Date(ui.lastScan).toLocaleString("de-DE", {dateStyle: "medium", timeStyle: "short"})}` : "Noch nicht gescannt";
  $("version").textContent = `WinCare ${data.version || ""} · lokal, ohne Telemetrie`;
  $("scan-button").disabled = Boolean(runningTask());
  renderTaskStatus();
  // Re-render only on change, so the heartbeat does not reset focus or hover state.
  const signature = JSON.stringify([ui.apps, ui.conflicts, Boolean(runningTask())]);
  if (signature === ui.signature) return;
  ui.signature = signature;
  renderList();
  renderDetail();
}

async function refresh() {
  if (ui.stopped) return;
  window.clearTimeout(ui.timer);
  try {
    render(await api("/api/state"));
  } catch (error) {
    if (error instanceof TypeError) {
      ui.stopped = true;
      showStatus("WinCare wurde beendet. Du kannst dieses Fenster schließen.", {kind: "info"});
      document.querySelectorAll("button").forEach(button => { button.disabled = true; });
      return;
    }
    showStatus(error.message, {kind: "error"});
  }
  window.clearTimeout(ui.timer);
  ui.timer = window.setTimeout(refresh, runningTask() ? 800 : 15000);
}

async function startTask(path, body = {}) {
  try {
    const {task_id: taskId} = await api(path, {method: "POST", body: JSON.stringify(body)});
    ui.seen.set(taskId, "submitted");
  } catch (error) {
    showStatus(error.message, {kind: "error"});
  }
  await refresh();
}

function confirmAction(action, app) {
  const dialog = $("confirm-dialog");
  const upgrade = action === "upgrade";
  $("confirm-title").textContent = upgrade ? `${app.name} aktualisieren?` : `${app.name} deinstallieren?`;
  $("confirm-text").textContent = upgrade
    ? `Version ${app.installed_version || "unbekannt"} → ${app.available_version} über ${app.origin_label} (Paket-ID ${app.package_id}). Mit der Bestätigung akzeptierst du die Lizenzbedingungen des Pakets.`
    : `Version ${app.installed_version || "unbekannt"} (${app.origin_label}, Paket-ID ${app.package_id}) wird entfernt.`;
  $("confirm-button").textContent = upgrade ? "Jetzt aktualisieren" : "Endgültig deinstallieren";
  $("confirm-button").className = `button ${upgrade ? "button-primary" : "button-danger"}`;
  dialog.returnValue = "";
  dialog.onclose = () => {
    if (dialog.returnValue === "confirm") startTask("/api/action", {action, uid: app.uid});
  };
  dialog.showModal();
}

async function showHistory() {
  try {
    const {history: entries} = await api("/api/history");
    $("history-list").innerHTML = entries.length ? `<table><thead><tr><th>Zeitpunkt</th><th>Aktion</th><th>Anwendung</th><th>Ergebnis</th></tr></thead><tbody>${entries.map(item => `<tr>
      <td>${esc(new Date(item.requested_at).toLocaleString("de-DE"))}</td><td>${esc(LABELS[item.action] || item.action)}</td>
      <td><b>${esc(item.package_name)}</b><small>${esc(item.package_id)}</small></td>
      <td><span class="badge ${item.state === "success" ? "badge-ok" : "badge-conflict"}">${esc(item.state === "success" ? "Erfolgreich" : item.state === "cancelled" ? "Abgebrochen" : `Fehler (${item.exit_code})`)}</span><small>${esc(item.message || "")}</small></td>
    </tr>`).join("")}</tbody></table>` : '<p class="empty">Noch keine Aktionen ausgeführt.</p>';
    $("history-dialog").showModal();
  } catch (error) {
    showStatus(error.message, {kind: "error"});
  }
}

async function exportCsv() {
  try {
    const blob = await api("/api/export");
    const link = document.createElement("a");
    link.href = URL.createObjectURL(blob);
    link.download = "wincare-inventar.csv";
    link.click();
    URL.revokeObjectURL(link.href);
  } catch (error) {
    showStatus(error.message, {kind: "error"});
  }
}

function setFilter(filter) {
  ui.filter = filter;
  ui.selected = null;
  document.querySelectorAll(".tile").forEach(tile => {
    const active = tile.dataset.filter === filter;
    tile.classList.toggle("active", active);
    tile.setAttribute("aria-pressed", String(active));
  });
  renderList();
  renderDetail();
}

document.addEventListener("click", event => {
  const actionButton = event.target.closest("[data-action]");
  if (actionButton) {
    const app = byUid(actionButton.dataset.uid);
    if (app) confirmAction(actionButton.dataset.action, app);
    return;
  }
  const tile = event.target.closest(".tile");
  if (tile) return setFilter(tile.dataset.filter);
  const row = event.target.closest("#list [data-uid]");
  if (row && !event.target.closest("a")) {
    ui.selected = row.dataset.uid;
    renderList();
    renderDetail();
  }
});
document.addEventListener("keydown", event => {
  if (event.key === "Escape" && ui.selected) {
    ui.selected = null;
    renderList();
    renderDetail();
  } else if (event.key === "Enter" && event.target.matches("#list [data-uid]")) {
    event.target.click();
  }
});
$("search").addEventListener("input", event => { ui.query = event.target.value.trim().toLocaleLowerCase("de"); renderList(); });
$("scan-button").addEventListener("click", () => startTask("/api/scan"));
$("status-close").addEventListener("click", () => $("status").classList.add("hidden"));
$("status-cancel").addEventListener("click", async () => {
  const task = runningTask();
  if (!task) return;
  try { await api("/api/cancel", {method: "POST", body: JSON.stringify({task_id: task.id})}); }
  catch (error) { showStatus(error.message, {kind: "error"}); }
  await refresh();
});
$("detail-close").addEventListener("click", () => { ui.selected = null; renderList(); renderDetail(); });
$("history-button").addEventListener("click", showHistory);
$("export-button").addEventListener("click", exportCsv);

window.addEventListener("DOMContentLoaded", async () => {
  await refresh();
  if (!ui.stopped && !runningTask() && !sessionStorage.getItem("wincare-scanned")) {
    sessionStorage.setItem("wincare-scanned", "1");
    await startTask("/api/scan");
  }
});
