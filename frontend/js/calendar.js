/* Calendrier personnel : vues Mensuelle, Hebdomadaire et Quotidienne (Module 8) */
import { api } from "./api.js";
import { initAppLayout } from "./layout.js";
import { escapeHtml, formatDate, showAlert } from "./utils.js";

const feedbackBox = document.getElementById("calendar-feedback");
const stageEl = document.getElementById("calendar-stage");
const periodTitleEl = document.getElementById("cal-period-title");
const overdueBanner = document.getElementById("calendar-overdue-banner");
const overdueListEl = document.getElementById("calendar-overdue-list");

let currentView = "month";
let currentDate = new Date();

function toIsoDate(d) {
  const y = d.getFullYear();
  const m = String(d.getMonth() + 1).padStart(2, "0");
  const day = String(d.getDate()).padStart(2, "0");
  return `${y}-${m}-${day}`;
}

function eventPill(task) {
  const cls =
    task.status === "terminee"
      ? "cal-event-pill is-done"
      : task.is_overdue
      ? "cal-event-pill is-overdue"
      : "cal-event-pill";
  const href = task.project_id ? `/project?id=${encodeURIComponent(task.project_id)}` : "/tasks";
  const context = task.project_title || "Tache personnelle";
  return `<a class="${cls}" href="${href}" title="${escapeHtml(task.title)} (${escapeHtml(context)})">${escapeHtml(task.title)}</a>`;
}

function groupByDate(tasks) {
  const map = new Map();
  for (const t of tasks) {
    if (!map.has(t.due_date)) map.set(t.due_date, []);
    map.get(t.due_date).push(t);
  }
  return map;
}

function renderMonthView(data) {
  const year = currentDate.getFullYear();
  const month = currentDate.getMonth();
  const firstOfMonth = new Date(year, month, 1);
  const startOffset = (firstOfMonth.getDay() + 6) % 7; // Lundi = 0
  const gridStart = new Date(year, month, 1 - startOffset);
  const todayIso = toIsoDate(new Date());
  const byDate = groupByDate(data.tasks);

  periodTitleEl.textContent = firstOfMonth.toLocaleDateString("fr-FR", {
    month: "long",
    year: "numeric",
  });

  const weekdays = ["Lun", "Mar", "Mer", "Jeu", "Ven", "Sam", "Dim"];
  let html = '<div class="calendar-month-grid">';
  html += weekdays.map((w) => `<div class="calendar-weekday-head">${w}</div>`).join("");

  for (let i = 0; i < 42; i++) {
    const cellDate = new Date(gridStart);
    cellDate.setDate(gridStart.getDate() + i);
    const iso = toIsoDate(cellDate);
    const isOther = cellDate.getMonth() !== month;
    const isToday = iso === todayIso;
    const dayTasks = byDate.get(iso) || [];

    const cellCls = [
      "calendar-day-cell",
      isOther ? "is-other-month" : "",
      isToday ? "is-today" : "",
    ]
      .filter(Boolean)
      .join(" ");

    html += `
      <div class="${cellCls}">
        <span class="calendar-day-num">${cellDate.getDate()}</span>
        ${dayTasks.map(eventPill).join("")}
      </div>
    `;
  }
  html += "</div>";
  stageEl.innerHTML = html;
}

function renderWeekView(data) {
  const start = new Date(`${data.range_start}T00:00:00`);
  const end = new Date(`${data.range_end}T00:00:00`);
  const byDate = groupByDate(data.tasks);

  periodTitleEl.textContent = `Semaine du ${formatDate(data.range_start)} au ${formatDate(data.range_end)}`;

  let html = '<div class="calendar-week-grid">';
  for (let i = 0; i < 7; i++) {
    const d = new Date(start);
    d.setDate(start.getDate() + i);
    const iso = toIsoDate(d);
    const dayTasks = byDate.get(iso) || [];
    const label = d.toLocaleDateString("fr-FR", { weekday: "short", day: "2-digit", month: "short" });

    html += `
      <div class="calendar-week-col">
        <h4>${escapeHtml(label)}</h4>
        ${dayTasks.length ? dayTasks.map(eventPill).join("") : '<span style="color:var(--text-muted); font-size:0.8rem;">Aucune echeance</span>'}
      </div>
    `;
  }
  html += "</div>";
  stageEl.innerHTML = html;
}

function renderDayView(data) {
  const d = new Date(`${data.reference_date}T00:00:00`);
  periodTitleEl.textContent = d.toLocaleDateString("fr-FR", {
    weekday: "long",
    day: "2-digit",
    month: "long",
    year: "numeric",
  });

  if (!data.tasks.length) {
    stageEl.innerHTML = '<div class="card empty-state">Aucune tache prevue pour cette journee.</div>';
    return;
  }

  stageEl.innerHTML = `<div class="card" style="display:flex; flex-direction:column; gap:10px;">
    ${data.tasks
      .map(
        (t) => `
      <a class="cal-day-row" href="${t.project_id ? `/project?id=${encodeURIComponent(t.project_id)}` : "/tasks"}">
        <div>
          <strong>${escapeHtml(t.title)}</strong>
          <div style="font-size:0.84rem; color:var(--text-muted);">
            ${escapeHtml(t.project_title || "Tache personnelle")} • ${t.task_type === "collective" ? "Collective" : "Individuelle"}
          </div>
        </div>
        <span class="badge ${t.status === "terminee" ? "badge-success" : t.is_overdue ? "badge-danger" : "badge-primary"}">
          ${t.status === "terminee" ? "Terminee" : t.is_overdue ? "En retard" : escapeHtml(t.priority)}
        </span>
      </a>`
      )
      .join("")}
  </div>`;
}

async function loadCalendar() {
  document.querySelectorAll(".cal-view-btn").forEach((btn) => {
    btn.classList.toggle("btn-primary", btn.dataset.view === currentView);
    btn.classList.toggle("btn-secondary", btn.dataset.view !== currentView);
  });

  const res = await api.get(`/api/calendar?view=${currentView}&date=${toIsoDate(currentDate)}`);
  const data = res.data;

  // Taches en retard
  if (data.overdue_tasks && data.overdue_tasks.length) {
    overdueBanner.classList.remove("hidden");
    overdueListEl.innerHTML = data.overdue_tasks
      .slice(0, 5)
      .map(
        (t) => `
        <div style="display:flex; justify-content:space-between; padding:6px 0; border-bottom:1px solid var(--border);">
          <a href="/project?id=${encodeURIComponent(t.project_id)}"><strong>${escapeHtml(t.title)}</strong> (${escapeHtml(t.project_title)})</a>
          <span class="badge badge-danger">Echeance : ${formatDate(t.due_date)}</span>
        </div>`
      )
      .join("");
  } else {
    overdueBanner.classList.add("hidden");
  }

  if (currentView === "month") renderMonthView(data);
  else if (currentView === "week") renderWeekView(data);
  else renderDayView(data);
}

function shiftPeriod(delta) {
  if (currentView === "month") {
    currentDate = new Date(currentDate.getFullYear(), currentDate.getMonth() + delta, 1);
  } else if (currentView === "week") {
    currentDate.setDate(currentDate.getDate() + delta * 7);
  } else {
    currentDate.setDate(currentDate.getDate() + delta);
  }
  loadCalendar().catch((err) => showAlert(feedbackBox, err.message, "error"));
}

document.getElementById("cal-prev-btn").addEventListener("click", () => shiftPeriod(-1));
document.getElementById("cal-next-btn").addEventListener("click", () => shiftPeriod(1));
document.getElementById("cal-today-btn").addEventListener("click", () => {
  currentDate = new Date();
  loadCalendar().catch((err) => showAlert(feedbackBox, err.message, "error"));
});

document.querySelectorAll(".cal-view-btn").forEach((btn) => {
  btn.addEventListener("click", () => {
    currentView = btn.dataset.view;
    loadCalendar().catch((err) => showAlert(feedbackBox, err.message, "error"));
  });
});

async function init() {
  await initAppLayout("calendar");
  await loadCalendar();
}

init().catch((err) => showAlert(feedbackBox, err.message, "error"));
