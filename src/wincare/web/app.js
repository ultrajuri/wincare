"use strict";

const params = new URLSearchParams(location.search);
const token = params.get("token") || sessionStorage.getItem("wincare-token") || "";
sessionStorage.setItem("wincare-token", token);
if (params.has("token")) history.replaceState(null, "", "/");

const ui = {apps: [], conflicts: [], tasks: [], notices: [], lastScan: null, warning: null, filter: "all", query: "", selected: null, timer: null, stopped: false,
  seen: new Map(), dismissed: new Set(JSON.parse(sessionStorage.getItem("wincare-dismissed") || "[]"))};
const LABELS = {upgrade: "Aktualisierung", uninstall: "Deinstallation"};
const RUNNING_LABELS = {upgrade: "Wird aktualisiert …", uninstall: "Wird deinstalliert …"};
const RESULTS = {complete: ["ok", "✓"], partial: ["warn", "!"], warning: ["warn", "!"], cancelled: ["info", "–"], failed: ["error", "✕"]};
const MAX_FINISHED = 2;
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

let noticeCounter = 0;
function notify(text, {kind = "error", sticky = false} = {}) {
  ui.notices.push({id: `notice-${++noticeCounter}`, kind, text, sticky, at: new Date().toISOString()});
  renderActivity();
}

function dismiss(ids) {
  for (const id of ids) ui.dismissed.add(id);
  ui.notices = ui.notices.filter(notice => !ui.dismissed.has(notice.id));
  sessionStorage.setItem("wincare-dismissed", JSON.stringify([...ui.dismissed].slice(-200)));
  renderActivity();
}

function runningTask() {
  return ui.tasks.find(task => task.state === "running" || task.state === "cancelling");
}

function taskTitle(task) {
  return task.kind === "scan" ? "Scan" : `${LABELS[task.action] || "Aktion"} von ${task.name}`;
}

function duration(task) {
  if (!task.started_at) return "";
  const end = task.finished_at ? new Date(task.finished_at) : new Date();
  const seconds = Math.max(0, Math.round((end - new Date(task.started_at)) / 1000));
  return `${Math.floor(seconds / 60)}:${String(seconds % 60).padStart(2, "0")}`;
}

function clock(iso) {
  return iso ? new Date(iso).toLocaleTimeString("de-DE", {hour: "2-digit", minute: "2-digit"}) : "";
}

function renderRunning(task) {
  const cancel = task.state === "running"
    ? `<button class="button button-small" type="button" data-cancel="${esc(task.id)}" title="Beendet den WinGet-Prozess; ein bereits gestarteter Installer kann weiterlaufen.">Abbrechen</button>` : "";
  return `<div class="activity-item activity-running">
      <span class="spinner" aria-hidden="true"></span>
      <div class="activity-body">
        <div class="activity-head"><b>${esc(taskTitle(task))}</b><span class="muted small" data-field="elapsed"></span></div>
        <div class="activity-step"><span data-field="step"></span> <b data-field="percent"></b></div>
        <progress max="100" aria-label="Fortschritt"></progress>
        <small class="activity-detail" data-field="detail"></small>
      </div>
      ${cancel}
    </div>`;
}

// Patch the changing parts in place, so buttons stay clickable during the heartbeat.
function updateRunning(container, task) {
  const progress = task.progress || {};
  const percent = Number.isInteger(progress.percent) ? progress.percent : null;
  const hint = task.kind === "action" && progress.number === 1 ? "Eine Windows-Rückfrage (UAC) erscheint ggf. in der Taskleiste." : "";
  const detail = [progress.detail, hint].filter(Boolean).join(" · ");
  const field = name => container.querySelector(`[data-field="${name}"]`);
  field("elapsed").textContent = `läuft seit ${duration(task)}`;
  field("step").textContent = task.state === "cancelling" ? "Abbruch wird angefordert …"
    : progress.total ? `Schritt ${progress.number} von ${progress.total}: ${progress.step}` : (progress.step || "Wird gestartet");
  field("percent").textContent = percent === null ? "" : `· ${percent} %`;
  field("detail").textContent = detail;
  field("detail").title = detail;
  const bar = container.querySelector("progress");
  if (percent === null) bar.removeAttribute("value");
  else bar.value = percent;
}
function renderFinished({id, kind, title, text, meta, sticky}) {
  const icon = {ok: "✓", warn: "!", info: "i", error: "✕"}[kind] || "i";
  return `<div class="activity-item activity-${kind}">
      <span class="activity-icon" aria-hidden="true">${icon}</span>
      <div class="activity-body">
        <div class="activity-head"><b>${esc(title)}</b><span class="muted small">${esc(meta)}</span></div>
        <div class="activity-text" title="${esc(text)}">${esc(text)}</div>
      </div>
      ${sticky ? "" : `<button class="activity-close" type="button" data-dismiss="${esc(id)}" aria-label="Meldung schließen">×</button>`}
    </div>`;
}

function renderActivity() {
  const box = $("activity");
  const running = runningTask();
  const finished = [
    ...ui.notices.map(notice => ({id: notice.id, at: notice.at, kind: notice.kind, sticky: notice.sticky, title: notice.kind === "error" ? "Fehler" : "Hinweis", text: notice.text, meta: clock(notice.at)})),
    ...ui.tasks.filter(task => RESULTS[task.state]).map(task => ({
      id: task.id, at: task.finished_at || task.started_at, kind: RESULTS[task.state][0], title: taskTitle(task), text: task.message,
      meta: [clock(task.finished_at), duration(task) && `Dauer ${duration(task)}`].filter(Boolean).join(" · ")
    }))
  ].filter(item => !ui.dismissed.has(item.id)).sort((a, b) => String(b.at).localeCompare(String(a.at)));
  if (ui.warning && !running && !finished.some(item => item.kind === "warn")) {
    const id = `warning-${ui.lastScan}`;
    if (!ui.dismissed.has(id)) finished.push({id, kind: "warn", title: "Letzter Scan unvollständig", text: ui.warning, meta: ""});
  }
  const shown = finished.slice(0, MAX_FINISHED);
  const closable = finished.filter(item => !item.sticky).map(item => item.id);
  const more = finished.length - shown.length;
  const footer = closable.length > 1 || more > 0
    ? `<div class="activity-footer">${more > 0 ? `<span class="muted small">+${more} ältere Meldung${more === 1 ? "" : "en"}</span>` : "<span></span>"}<button class="link" type="button" data-dismiss="${esc(closable.join(" "))}">Alle Meldungen schließen</button></div>`
    : "";
  const runningKey = running ? `${running.id}:${running.state}` : "";
  if (runningKey !== ui.runningKey) {
    $("activity-running").innerHTML = running ? renderRunning(running) : "";
    ui.runningKey = runningKey;
  }
  if (running) updateRunning($("activity-running"), running);
  const html = shown.map(renderFinished).join("") + footer;
  if (html !== ui.resultsHtml) {
    $("activity-results").innerHTML = html;
    ui.resultsHtml = html;
  }
  box.classList.toggle("hidden", !running && !shown.length);
  document.body.style.setProperty("--dock-height", `${box.classList.contains("hidden") ? 0 : box.offsetHeight}px`);
  const percent = running && Number.isInteger(running.progress?.percent) ? `${running.progress.percent} % · ` : "";
  document.title = running ? `⟳ ${percent}${taskTitle(running)} – WinCare` : "WinCare";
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

function busyTitle() {
  const running = runningTask();
  return running ? ` title="${esc(`Es läuft bereits: ${taskTitle(running)}`)}"` : "";
}

function runningBadge(app) {
  const running = runningTask();
  if (!running || running.kind !== "action" || running.uid !== app.uid) return "";
  return `<span class="badge badge-running"><span class="spinner spinner-small" aria-hidden="true"></span> ${esc(RUNNING_LABELS[running.action] || "Läuft …")}</span>`;
}

function rowAction(app, busy) {
  const running = runningBadge(app);
  if (running) return running;
  if (app.can_update) return `<button class="button button-small button-primary" type="button" data-action="upgrade" data-uid="${esc(app.uid)}" ${busy ? `disabled${busyTitle()}` : ""}>Aktualisieren</button>`;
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
  else if (runningBadge(app)) action = runningBadge(app);
  else if (app.can_uninstall) action = `<button class="button button-small button-danger" type="button" data-action="uninstall" data-uid="${esc(app.uid)}" ${busy ? `disabled${busyTitle()}` : ""}>Deinstallieren</button>`;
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
  const disabled = busy ? `disabled${busyTitle()}` : "";
  if (runningBadge(app)) actions.push(`<p>${runningBadge(app)}</p>`);
  if (app.can_update) actions.push(`<button class="button button-primary" type="button" data-action="upgrade" data-uid="${esc(app.uid)}" ${disabled}>Auf ${esc(app.available_version)} aktualisieren</button>`);
  else if (app.update_blocked) actions.push(`<p class="muted small">${esc(app.update_blocked)}</p>`);
  if (app.can_uninstall) actions.push(`<button class="button button-danger" type="button" data-action="uninstall" data-uid="${esc(app.uid)}" ${disabled}>Deinstallieren</button>`);
  else actions.push(`<p class="muted small">${esc(app.uninstall_blocked || "")}</p><a class="link" href="ms-settings:appsfeatures">Windows-Einstellungen › Apps öffnen</a>`);
  $("detail-actions").innerHTML = actions.join("");
}

function renderTaskStatus() {
  for (const task of ui.tasks) {
    const before = ui.seen.get(task.id);
    if (before && ["running", "cancelling", "submitted"].includes(before) && !["running", "cancelling"].includes(task.state)
        && task.kind === "action" && ui.selected && !byUid(ui.selected)) ui.selected = null;
    ui.seen.set(task.id, task.state);
  }
  const running = runningTask();
  $("scan-button").disabled = Boolean(running);
  $("scan-button").textContent = running && running.kind === "scan" ? "⟳ Scan läuft …" : "⟳ Neu scannen";
  $("scan-button").title = running ? `Es läuft bereits: ${taskTitle(running)}` : "";
  renderActivity();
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
  renderTaskStatus();
  // Re-render only on change, so the heartbeat does not reset focus or hover state.
  const running = runningTask();
  const signature = JSON.stringify([ui.apps, ui.conflicts, running ? [running.id, running.state] : null]);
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
      notify("WinCare wurde beendet. Du kannst dieses Fenster schließen.", {kind: "info", sticky: true});
      document.querySelectorAll("button").forEach(button => { button.disabled = true; });
      return;
    }
    notify(error.message);
  }
  window.clearTimeout(ui.timer);
  ui.timer = window.setTimeout(refresh, runningTask() ? 800 : 15000);
}

async function startTask(path, body = {}) {
  try {
    const {task_id: taskId} = await api(path, {method: "POST", body: JSON.stringify(body)});
    ui.seen.set(taskId, "submitted");
  } catch (error) {
    notify(error.message);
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
      <td><span class="badge ${item.state === "success" ? "badge-ok" : item.state === "unverified" ? "badge-update" : "badge-conflict"}">${esc(item.state === "success" ? "Erfolgreich" : item.state === "unverified" ? "Ohne Wirkung" : item.state === "cancelled" ? "Abgebrochen" : `Fehler (${item.exit_code})`)}</span><small>${esc(item.message || "")}</small></td>
    </tr>`).join("")}</tbody></table>` : '<p class="empty">Noch keine Aktionen ausgeführt.</p>';
    $("history-dialog").showModal();
  } catch (error) {
    notify(error.message);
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
    notify(error.message);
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
  const dismissButton = event.target.closest("[data-dismiss]");
  if (dismissButton) return dismiss(dismissButton.dataset.dismiss.split(" "));
  const cancelButton = event.target.closest("[data-cancel]");
  if (cancelButton) return cancelTask(cancelButton.dataset.cancel);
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
async function cancelTask(taskId) {
  try { await api("/api/cancel", {method: "POST", body: JSON.stringify({task_id: taskId})}); }
  catch (error) { notify(error.message); }
  await refresh();
}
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
