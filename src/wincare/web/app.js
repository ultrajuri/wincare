const token = new URLSearchParams(location.search).get("token") || "";
const state = {applications: [], upgrades: [], tasks: [], taskStates: {}, candidates: [], sort: "name", reverse: false, lastScan: null, matchTarget: null};
const $ = (id) => document.getElementById(id);
const escapeHtml = (value) => String(value ?? "").replace(/[&<>"']/g, ch => ({"&":"&amp;","<":"&lt;",">":"&gt;",'"':"&quot;","'":"&#39;"}[ch]));
const api = async (path, options = {}) => {
  const response = await fetch(path, {
    ...options,
    headers: {"X-Wincare-Token": token, ...(options.headers || {})},
    cache: "no-store"
  });
  const data = await response.json();
  if (!response.ok) throw new Error(data.error || `HTTP ${response.status}`);
  return data;
};
function status(message, error = false) {
  $("status-banner").classList.remove("hidden", "error");
  if (error) $("status-banner").classList.add("error");
  $("status-message").textContent = message;
}
function setBusy(isBusy) {
  for (const id of ["top-scan", "hero-scan", "apps-scan", "check-updates"]) {
    const button = $(id);
    if (button) button.disabled = isBusy;
  }
}
function showPage(name) {
  document.querySelectorAll(".view").forEach(el => el.classList.add("hidden"));
  const view = $(`view-${name}`);
  if (view) view.classList.remove("hidden");
  document.querySelectorAll(".nav-link").forEach(el => el.classList.toggle("active", el.dataset.page === name));
  const titles = {dashboard:"Übersicht",apps:"Anwendungen",updates:"Updates",unmanaged:"Nicht verwaltet",cleanup:"Deinstallieren",history:"Verlauf",settings:"Einstellungen"};
  $("page-title").textContent = titles[name] || name;
  if (name === "apps") renderApps();
  if (name === "unmanaged") renderUnmanaged();
  if (name === "cleanup") renderCleanup();
  if (name === "updates") renderUpdates();
  if (name === "history") loadHistory();
  if (name === "settings") diagnoseWinget();
}
function scanTime(value) {
  if (!value) return "Noch nicht analysiert";
  return `Zuletzt analysiert: ${new Date(value).toLocaleString("de-DE")}`;
}
function renderState(data) {
  const previousTaskStates = state.taskStates;
  state.applications = data.applications || [];
  state.upgrades = data.upgrades || [];
  state.tasks = data.tasks || [];
  state.taskStates = {...previousTaskStates, ...Object.fromEntries(state.tasks.map(task => [task.id, task.state]))};
  state.candidates = data.candidates || [];
  state.lastScan = data.last_scan;
  $("last-scan").textContent = scanTime(state.lastScan);
  $("metric-apps").textContent = state.lastScan ? state.applications.length : "—";
  $("metric-managed").textContent = state.lastScan ? state.applications.filter(a => a.source === "winget" || a.confirmed_match).length : "—";
  $("metric-updates").textContent = state.upgrades.length || (state.lastScan ? "0" : "—");
  $("nav-update-count").textContent = state.upgrades.length;
  $("nav-update-count").classList.toggle("hidden", !state.upgrades.length);
  $("quality-title").textContent = state.lastScan ? `${state.applications.length} Einträge erfasst` : "Noch kein Scan";
  $("quality-copy").textContent = state.lastScan
    ? `${state.applications.filter(a => a.source === "winget" || a.confirmed_match).length} bestätigte Zuordnungen · ${state.applications.filter(a => a.source !== "winget" && !a.confirmed_match).length} ohne Zuordnung.`
    : "Analysiere dein Inventar, um deine Anwendungen hier zu sehen.";
  if (state.lastScan) $("last-scan").textContent = scanTime(state.lastScan);
  renderApps();
  renderUpdates();
  renderUnmanaged();
  renderCleanup();
  const running = state.tasks.find(t => ["running", "cancelling"].includes(t.state));
  setBusy(Boolean(running));
  $("status-cancel").classList.toggle("hidden", !running || running.state === "cancelling");
  $("status-cancel").disabled = running?.state === "cancelling";
  if (running) {
    status(running.state === "cancelling"
      ? "Abbruch wird angefordert …"
      : `${running.kind === "scan" ? "Inventar-Scan" : running.kind === "updates" ? "Update-Prüfung" : "Aktion"} läuft …`);
    window.setTimeout(pollState, 700);
  } else {
    const finished = [...state.tasks].reverse().find(task =>
      ["complete", "partial", "failed", "cancelled"].includes(task.state) &&
      ["running", "submitted"].includes(previousTaskStates[task.id])
    );
    if (finished) {
      status(finished.message, finished.state === "failed" || finished.state === "partial");
      if (finished.kind === "actions" && finished.result?.results) {
        finished.result.results.filter(item => !item.success).forEach(item =>
          status(`${item.name}: ${item.message || `WinGet Exitcode ${item.exit_code}`}`, true)
        );
      }
      if (document.getElementById("view-history") && !$("view-history").classList.contains("hidden")) loadHistory();
      if (finished.kind === "search") renderCandidates();
    }
  }
  if (state.matchTarget) renderCandidates();
}
async function pollState() {
  try { renderState(await api("/api/state")); }
  catch (error) { status(error.message, true); setBusy(false); }
}
async function startTask(path, body = {}) {
  setBusy(true);
  try {
    const response = await api(path, {method:"POST", headers:{"Content-Type":"application/json"}, body:JSON.stringify(body)});
    state.taskStates[response.task_id] = "submitted";
    await pollState();
  } catch (error) { setBusy(false); status(error.message, true); }
}
async function cancelTask() {
  const task = state.tasks.find(item => item.state === "running");
  if (!task) return;
  $("status-cancel").disabled = true;
  try {
    await api("/api/cancel", {
      method:"POST",
      headers:{"Content-Type":"application/json"},
      body:JSON.stringify({task_id:task.id})
    });
    status("Abbruch angefordert. Bereits gestartete Installer können trotzdem weiterlaufen.");
    await pollState();
  } catch (error) {
    $("status-cancel").disabled = false;
    status(error.message, true);
  }
}
function renderApps() {
  if (!$("apps-body")) return;
  const query = $("apps-search").value.trim().toLocaleLowerCase();
  const source = $("apps-source").value;
  const rows = state.applications.filter(app => {
    const matchesText = `${app.name} ${app.publisher || ""}`.toLocaleLowerCase().includes(query);
    const matchesSource = source === "all" || (source === "winget" ? app.source === "winget" || app.confirmed_match : app.source !== "winget" && !app.confirmed_match);
    return matchesText && matchesSource;
  }).sort((a,b) => {
    const result = String(a[state.sort] || a.name).localeCompare(String(b[state.sort] || b.name), "de", {numeric:true,sensitivity:"base"});
    return state.reverse ? -result : result;
  });
  const sameNameCounts = new Map();
  state.applications.forEach(app => {
    const key = app.name.toLocaleLowerCase();
    sameNameCounts.set(key, (sameNameCounts.get(key) || 0) + 1);
  });
  $("apps-body").innerHTML = rows.map(app => `<tr>
    <td class="app-name">${escapeHtml(app.name)} ${sameNameCounts.get(app.name.toLocaleLowerCase()) > 1 ? '<span class="tag">Mehrere Einträge</span>' : ""}</td><td class="publisher">${escapeHtml(app.publisher || "Unbekannt")}</td>
    <td>${escapeHtml(app.installed_version || "Unbekannt")}</td>
    <td>${escapeHtml((state.upgrades.find(update => update.package_id === app.package_id) || {}).available_version || app.available_version || "Unbekannt")}</td>
    <td><span class="tag ${app.source === "winget" ? "tag-managed" : ""}">${app.source === "winget" ? "WinGet" : app.source === "registry" ? "Windows-Registry" : "Unbekannt"}</span></td>
    <td>${app.source === "winget" ? "WinGet erkannt" : app.confirmed_match ? "Manuell bestätigt" : "Keine WinGet-Zuordnung"}</td>
    <td><button class="row-action" data-detail="${escapeHtml(app.package_id || "")}" data-name="${escapeHtml(app.name)}">Details</button></td>
  </tr>`).join("");
  const empty = rows.length === 0;
  $("apps-empty").classList.toggle("hidden", !empty);
  $("apps-empty-title").textContent = state.lastScan ? "Keine Treffer" : "Noch keine Anwendungen";
  $("apps-empty-copy").textContent = state.lastScan ? "Passe Suche oder Filter an." : "Starte eine Analyse, damit WinCare dein Inventar einlesen kann.";
  $("apps-count").textContent = `${rows.length} von ${state.applications.length} Anwendungen`;
}
function renderUnmanaged() {
  if (!$("unmanaged-body")) return;
  const rows = state.applications.filter(app => app.source !== "winget" && !app.confirmed_match);
  $("unmanaged-body").innerHTML = rows.map(app => `<tr><td class="app-name">${escapeHtml(app.name)}</td><td class="publisher">${escapeHtml(app.publisher || "Unbekannt")}</td><td>${escapeHtml(app.installed_version || "Unbekannt")}</td><td>${escapeHtml((app.observations || []).join(", ") || "Windows-Registry")}</td><td><span class="tag ${app.confirmed_match ? "tag-managed" : ""}">${app.confirmed_match ? "Manuell bestätigt" : "Keine Zuordnung"}</span></td><td>${app.confirmed_match ? "✓" : `<button class="row-action" data-match="${escapeHtml(app.name)}">Zuordnung suchen</button>`}</td></tr>`).join("");
  $("unmanaged-empty").classList.toggle("hidden", rows.length > 0);
}
function renderUpdates() {
  if (!$("updates-body")) return;
  const rows = state.upgrades;
  $("updates-body").innerHTML = rows.map(app => `<tr>
    <td class="check-cell"><input class="update-check" type="checkbox" value="${escapeHtml(app.package_id)}" ${app.pinned ? "disabled" : ""} aria-label="${escapeHtml(app.name)} auswählen"></td>
    <td class="app-name">${escapeHtml(app.name)}</td><td>${escapeHtml(app.package_id)}</td>
    <td>${escapeHtml(app.installed_version || "Unbekannt")}</td><td>${escapeHtml(app.available_version || "Unbekannt")}</td>
    <td><button class="pin-button" data-pin="${escapeHtml(app.package_id)}" data-action="${app.pinned ? "unpin" : "pin"}">${app.pinned ? "Lösen" : "Anheften"}</button></td>
  </tr>`).join("");
  $("updates-empty").classList.toggle("hidden", rows.length > 0);
  $("updates-summary").textContent = state.upgrades.length
    ? `${state.upgrades.length} Updates verfügbar. Angeheftete Pakete sind von der Auswahl ausgeschlossen.`
    : state.lastScan ? "Noch keine Updates geprüft oder keine Updates gefunden." : "Die Update-Prüfung wurde noch nicht ausgeführt.";
  updateSelection();
}
function renderCleanup() {
  if (!$("cleanup-body")) return;
  const rows = state.applications.filter(app => app.package_id && (app.source === "winget" || app.confirmed_match));
  $("cleanup-body").innerHTML = rows.map(app => `<tr>
    <td class="check-cell"><input class="uninstall-check" type="checkbox" value="${escapeHtml(app.package_id)}" ${app.protected ? "disabled" : ""} aria-label="${escapeHtml(app.name)} zur Deinstallation auswählen"></td>
    <td class="app-name">${escapeHtml(app.name)}</td><td class="publisher">${escapeHtml(app.publisher || "Unbekannt")}</td>
    <td>${escapeHtml(app.installed_version || "Unbekannt")}</td>
    <td><span class="tag ${app.protected ? "tag-protected" : "tag-managed"}">${app.protected ? "Geschützt" : app.confirmed_match ? "Manuell bestätigt" : "WinGet-Zuordnung"}</span></td>
  </tr>`).join("");
  $("cleanup-empty").classList.toggle("hidden", rows.length > 0);
  updateSelection();
}
function updateSelection() {
  const updates = document.querySelectorAll(".update-check:checked").length;
  const removals = document.querySelectorAll(".uninstall-check:checked").length;
  $("update-selection").textContent = `${updates} ausgewählt`;
  $("install-selected").disabled = updates === 0;
  $("uninstall-selection").textContent = `${removals} ausgewählt`;
  $("prepare-uninstall").disabled = removals === 0;
}
function openMatchDialog(app) {
  state.matchTarget = app;
  $("match-title").textContent = `Paket für ${app.name} suchen`;
  $("match-query").value = app.name;
  $("match-results").innerHTML = "";
  $("match-confirm").disabled = true;
  $("match-dialog").showModal();
}
function renderCandidates() {
  if (!state.matchTarget || !$("match-results")) return;
  $("match-results").innerHTML = state.candidates.map((candidate, index) => `
    <label class="candidate">
      <input type="radio" name="candidate" value="${index}">
      <span><b>${escapeHtml(candidate.name)}</b><small>${escapeHtml(candidate.package_id)} · ${escapeHtml(candidate.version || "Version unbekannt")} · Treffer: ${escapeHtml(candidate.match || "unbekannt")}</small></span>
    </label>`).join("") || "<p class='subtitle'>Keine Kandidaten gefunden. Passe den Suchbegriff an.</p>";
  $("match-results").querySelectorAll('input[name="candidate"]').forEach(radio =>
    radio.addEventListener("change", () => $("match-confirm").disabled = false)
  );
}
async function loadHistory() {
  try {
    const {history} = await api("/api/history");
    $("history-body").innerHTML = history.map(item => `<tr>
      <td>${escapeHtml(new Date(item.requested_at).toLocaleString("de-DE"))}</td>
      <td>${escapeHtml(item.action)}</td><td class="app-name">${escapeHtml(item.package_name)}</td>
      <td>${escapeHtml(item.package_id)}</td>
      <td><span class="tag ${item.state === "success" ? "tag-managed" : "tag-danger"}">${escapeHtml(item.state)}</span></td>
      <td>${escapeHtml(item.message || `Exitcode ${item.exit_code}`)}</td>
    </tr>`).join("");
    $("history-empty").classList.toggle("hidden", history.length > 0);
  } catch (error) { status(error.message, true); }
}
async function diagnoseWinget() {
  if (!$("diagnose-result")) return;
  $("diagnose-result").textContent = "Prüfung läuft …";
  try {
    const task = await api("/api/diagnostic", {
      method:"POST", headers:{"Content-Type":"application/json"}, body:"{}",
    });
    const check = async () => {
      try {
        const current = await api("/api/state");
        const completed = current.tasks.find(item => item.id === task.task_id);
        if (!completed || completed.state === "running") return window.setTimeout(check,700);
        $("diagnose-result").textContent = completed.message;
        if (completed.result?.version) $("diagnose-result").textContent += ` · ${completed.result.version}`;
      } catch (error) { $("diagnose-result").textContent = error.message; }
    };
    check();
  } catch (error) { $("diagnose-result").textContent = error.message; }
}
function confirmAction({title, copy, button, items, action}) {
  const dialog = $("confirm-dialog");
  $("dialog-title").textContent = title;
  $("dialog-copy").textContent = copy;
  $("dialog-confirm").textContent = button;
  $("dialog-items").innerHTML = items.map(item => `<li>${escapeHtml(item)}</li>`).join("");
  dialog.returnValue = "";
  dialog.showModal();
  dialog.addEventListener("close", async function onClose() {
    dialog.removeEventListener("close", onClose);
    if (dialog.returnValue === "confirm") await action();
  });
}
function selected(type) {
  return [...document.querySelectorAll(`.${type}:checked`)].map(input => input.value);
}
async function perform(action, packageIds) {
  await startTask("/api/actions", {action, package_ids:packageIds});
}
document.querySelectorAll("[data-page]").forEach(button => button.addEventListener("click", event => {
  event.preventDefault();
  showPage(button.dataset.page);
}));
["top-scan","hero-scan","apps-scan","empty-scan"].forEach(id => $(id)?.addEventListener("click", () => startTask("/api/scan")));
$("check-updates").addEventListener("click", () => startTask("/api/updates"));
$("apps-search").addEventListener("input", renderApps);
$("apps-source").addEventListener("change", renderApps);
$("status-dismiss").addEventListener("click", () => $("status-banner").classList.add("hidden"));
$("status-cancel").addEventListener("click", cancelTask);
$("select-all-updates").addEventListener("change", event => {
  document.querySelectorAll(".update-check:not(:disabled)").forEach(box => box.checked = event.target.checked);
  updateSelection();
});
document.addEventListener("change", event => {
  if (event.target.matches(".update-check,.uninstall-check")) updateSelection();
});
document.querySelectorAll("[data-sort]").forEach(button => button.addEventListener("click", () => {
  state.reverse = state.sort === button.dataset.sort ? !state.reverse : false;
  state.sort = button.dataset.sort;
  renderApps();
}));
$("apps-body").addEventListener("click", event => {
  const button = event.target.closest("[data-detail]");
  if (!button) return;
  const app = state.applications.find(item => item.name === button.dataset.name && (item.package_id || "") === button.dataset.detail);
  if (app) status(`${app.name} · Paket-ID: ${app.package_id || "unbekannt"} · ${app.uncertainty || "Status unbekannt"}${app.protected ? " · Geschützte Komponente" : ""}`);
});
$("unmanaged-body").addEventListener("click", event => {
  const button = event.target.closest("[data-match]");
  if (!button) return;
  const app = state.applications.find(item => item.name === button.dataset.match && item.source !== "winget");
  if (app) openMatchDialog(app);
});
$("match-search-button").addEventListener("click", () => {
  state.candidates = [];
  renderCandidates();
  startTask("/api/search", {query:$("match-query").value});
});
$("match-confirm").addEventListener("click", () => {
  const selectedCandidate = $("match-results").querySelector('input[name="candidate"]:checked');
  if (!selectedCandidate || !state.matchTarget) return;
  const candidate = state.candidates[Number(selectedCandidate.value)];
  const app = state.matchTarget;
  $("match-dialog").close();
  confirmAction({
    title:"Paketzuordnung endgültig bestätigen?",
    copy:"Diese Zuordnung wird lokal gespeichert und ist Voraussetzung für spätere Paketaktionen.",
    button:"Zuordnung speichern",
    items:[`${app.name} · ${app.publisher || "Hersteller unbekannt"}`,`${candidate.name} · ${candidate.package_id} · ${candidate.version || "Version unbekannt"}`],
    action:async () => {
      await startTask("/api/mapping", {app_name:app.name,publisher:app.publisher || "",installed_version:app.installed_version || "",package_id:candidate.package_id});
      state.matchTarget = null;
    }
  });
});
$("updates-body").addEventListener("click", async event => {
  const button = event.target.closest("[data-pin]");
  if (!button) return;
  const action = button.dataset.action;
  const app = state.upgrades.find(item => item.package_id === button.dataset.pin);
  if (!app) return;
  confirmAction({
    title: action === "pin" ? "Paket anheften?" : "Pin entfernen?",
    copy: action === "pin" ? "Angeheftete Pakete werden bei automatischen Update-Auswahlen ausgelassen." : "Dieses Paket wird bei zukünftigen Update-Prüfungen wieder auswählbar.",
    button: action === "pin" ? "Paket anheften" : "Pin entfernen",
    items: [`${app.name} (${app.package_id})`],
    action: () => perform(action, [app.package_id])
  });
});
$("install-selected").addEventListener("click", () => {
  const ids = selected("update-check");
  const apps = state.upgrades.filter(app => ids.includes(app.package_id));
  confirmAction({
    title: `${ids.length} Update${ids.length === 1 ? "" : "s"} installieren?`,
    copy: "WinGet führt die ausgewählten Installer aus. Einige Updates können Programme schließen oder einen Neustart erfordern.",
    button: "Updates installieren",
    items: apps.map(app => `${app.name}: ${app.installed_version || "unbekannt"} → ${app.available_version || "neue Version"} · ${app.package_id}`),
    action: () => perform("upgrade", ids)
  });
});
$("prepare-uninstall").addEventListener("click", () => {
  const ids = selected("uninstall-check");
  const apps = state.applications.filter(app => ids.includes(app.package_id));
  confirmAction({
    title: `${ids.length} Anwendung${ids.length === 1 ? "" : "en"} deinstallieren?`,
    copy: "Das ist eine endgültige Bestätigung. WinCare entfernt die ausgewählten Programme über ihre exakte WinGet-Paket-ID.",
    button: "Endgültig deinstallieren",
    items: apps.map(app => `${app.name} ${app.installed_version || ""} · ${app.package_id}`),
    action: () => perform("uninstall", ids)
  });
});
$("csv-export").addEventListener("click", () => {
  const query = $("apps-search").value.trim().toLocaleLowerCase();
  const source = $("apps-source").value;
  const apps = state.applications.filter(app =>
    `${app.name} ${app.publisher || ""}`.toLocaleLowerCase().includes(query) &&
    (source === "all" || (source === "winget" ? app.source === "winget" || app.confirmed_match : app.source !== "winget" && !app.confirmed_match))
  );
  const headings = ["Name","Hersteller","Installierte Version","Verfügbare Version","Quelle","Zuordnungsstatus","Paket-ID","Unsicherheit"];
  const quote = value => `"${String(value ?? "unbekannt").replaceAll('"','""')}"`;
  const csv = [headings, ...apps.map(app => [app.name,app.publisher,app.installed_version,app.available_version,app.source,app.source === "winget" ? "WinGet-Zuordnung" : "keine WinGet-Zuordnung",app.package_id,app.uncertainty])].map(row => row.map(quote).join(",")).join("\r\n");
  const link = document.createElement("a");
  link.href = URL.createObjectURL(new Blob(["\ufeff",csv],{type:"text/csv;charset=utf-8"}));
  link.download = "wincare-inventar.csv";
  link.click();
  URL.revokeObjectURL(link.href);
});
$("quit-button").addEventListener("click", async () => {
  try { await api(`/api/shutdown?token=${encodeURIComponent(token)}`, {method:"POST"}); }
  finally {
    document.body.innerHTML = "";
    const notice = document.createElement("main");
    notice.className = "shutdown-notice";
    notice.textContent = "WinCare wurde beendet. Dieses Browserfenster kann geschlossen werden.";
    document.body.appendChild(notice);
  }
});
$("diagnose-winget").addEventListener("click", diagnoseWinget);
window.addEventListener("DOMContentLoaded", pollState);
