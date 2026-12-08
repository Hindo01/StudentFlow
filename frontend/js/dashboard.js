/* Tableau de bord complet avec statistiques et graphiques Chart.js (Module 9) */
import { api } from "./api.js";
import { initAppLayout } from "./layout.js";
import { escapeHtml, formatDate, formatDateTime, showAlert } from "./utils.js";

const feedbackBox = document.getElementById("dashboard-feedback");
let statusChartInstance = null;
let projectsChartInstance = null;

function renderCharts(charts) {
  if (typeof window.Chart !== "function") return;

  const statusCtx = document.getElementById("status-chart").getContext("2d");
  const dist = charts.status_distribution;
  if (statusChartInstance) statusChartInstance.destroy();
  statusChartInstance = new window.Chart(statusCtx, {
    type: "doughnut",
    data: {
      labels: ["A faire", "En cours", "Terminees", "En retard"],
      datasets: [
        {
          data: [dist.a_faire, dist.en_cours, dist.terminee, dist.en_retard],
          backgroundColor: ["#d97706", "#4f46e5", "#16a34a", "#dc2626"],
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      plugins: { legend: { position: "bottom" } },
    },
  });

  const projCtx = document.getElementById("projects-chart").getContext("2d");
  const projItems = charts.project_progress || [];
  if (projectsChartInstance) projectsChartInstance.destroy();
  projectsChartInstance = new window.Chart(projCtx, {
    type: "bar",
    data: {
      labels: projItems.length ? projItems.map((p) => p.title) : ["Aucun projet"],
      datasets: [
        {
          label: "Progression (%)",
          data: projItems.length ? projItems.map((p) => p.progress) : [0],
          backgroundColor: "#4f46e5",
          borderRadius: 6,
        },
      ],
    },
    options: {
      responsive: true,
      maintainAspectRatio: false,
      scales: { y: { beginAtZero: true, max: 100 } },
      plugins: { legend: { display: false } },
    },
  });
}

async function loadDashboard() {
  const res = await api.get("/api/statistics/dashboard");
  const data = res.data;

  document.getElementById("kpi-total").textContent = data.kpi.total_tasks;
  document.getElementById("kpi-todo").textContent = data.kpi.todo_tasks;
  document.getElementById("kpi-progress").textContent = data.kpi.in_progress_tasks;
  document.getElementById("kpi-done").textContent = data.kpi.completed_tasks;
  document.getElementById("kpi-overdue").textContent = data.kpi.overdue_tasks;

  renderCharts(data.charts);

  const upcomingEl = document.getElementById("upcoming-list");
  if (!data.upcoming_deadlines.length) {
    upcomingEl.innerHTML = '<div class="empty-state">Aucune echeance a venir.</div>';
  } else {
    upcomingEl.innerHTML = data.upcoming_deadlines
      .map(
        (t) => `
        <a class="list-item" href="/project?id=${encodeURIComponent(t.project_id)}">
          <div class="list-item-main">
            <strong>${escapeHtml(t.title)}</strong>
            <small>${escapeHtml(t.project_title)} • Echeance : ${formatDate(t.due_date)}</small>
          </div>
          <span class="badge ${t.is_overdue ? "badge-danger" : "badge-primary"}">
            ${t.is_overdue ? "En retard" : escapeHtml(t.priority)}
          </span>
        </a>`
      )
      .join("");
  }

  const projectsEl = document.getElementById("dashboard-projects-list");
  if (!data.projects.length) {
    projectsEl.innerHTML = '<div class="empty-state">Aucun projet rejoint pour le moment.</div>';
  } else {
    projectsEl.innerHTML = data.projects
      .slice(0, 5)
      .map(
        (p) => `
        <a class="list-item" href="/project?id=${encodeURIComponent(p.id)}" style="display: block;">
          <div style="display:flex; justify-content:space-between; align-items:center;">
            <strong>${escapeHtml(p.title)}</strong>
            <span class="badge badge-primary">${p.progress}%</span>
          </div>
          <small style="color: var(--text-muted);">${p.completed_tasks}/${p.total_tasks} taches terminees • ${p.member_count} membre(s)</small>
          <div class="progress-track">
            <div class="progress-fill" style="width: ${p.progress}%;"></div>
          </div>
        </a>`
      )
      .join("");
  }

  const notifsEl = document.getElementById("dashboard-notifs-list");
  if (!data.recent_notifications.length) {
    notifsEl.innerHTML = '<div class="empty-state">Aucune notification recente.</div>';
  } else {
    notifsEl.innerHTML = data.recent_notifications
      .map(
        (n) => `
        <div class="list-item">
          <div class="list-item-main">
            <strong>${escapeHtml(n.title)}</strong>
            <small>${escapeHtml(n.message)} • ${formatDateTime(n.created_at)}</small>
          </div>
          <span class="badge ${n.is_read ? "badge-muted" : "badge-primary"}">${n.is_read ? "Lue" : "Nouvelle"}</span>
        </div>`
      )
      .join("");
  }
}

async function init() {
  await initAppLayout("dashboard", {
    onRealtimeNotification: () => {
      loadDashboard().catch(() => {});
    },
  });
  await loadDashboard();
}

init().catch((err) => showAlert(feedbackBox, err.message, "error"));
