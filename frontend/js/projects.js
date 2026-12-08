/* Page Projets et Invitations (Modules 3 & 4) */
import { api } from "./api.js";
import { initAppLayout } from "./layout.js";
import { escapeHtml, formatDate, hideAlert, showAlert } from "./utils.js";

const feedbackBox = document.getElementById("projects-feedback");
const projectsGrid = document.getElementById("projects-grid");
const invitationsList = document.getElementById("invitations-received-list");
const modal = document.getElementById("project-modal");
const createForm = document.getElementById("create-project-form");

document.getElementById("open-create-project-btn").addEventListener("click", () => {
  modal.classList.remove("hidden");
});

document.getElementById("close-project-modal").addEventListener("click", () => {
  modal.classList.add("hidden");
});

async function loadInvitations() {
  const res = await api.get("/api/invitations");
  const pending = (res.data.received || []).filter((inv) => inv.status === "pending");

  if (!pending.length) {
    invitationsList.innerHTML = '<div class="empty-state" style="padding: 12px;">Aucune invitation en attente.</div>';
    return;
  }

  invitationsList.innerHTML = pending
    .map(
      (inv) => `
      <div class="member-row" style="margin-bottom: 8px;">
        <div>
          <strong>${escapeHtml(inv.project_title)}</strong>
          <div style="font-size: 0.85rem; color: var(--text-muted);">
            Invite par ${escapeHtml(inv.sender_name)} (${escapeHtml(inv.sender_email)})
          </div>
        </div>
        <div style="display: flex; gap: 8px;">
          <button class="btn btn-success btn-sm" data-inv-action="accept" data-id="${escapeHtml(inv.id)}" type="button">Accepter</button>
          <button class="btn btn-secondary btn-sm" data-inv-action="decline" data-id="${escapeHtml(inv.id)}" type="button">Refuser</button>
        </div>
      </div>`
    )
    .join("");
}

async function loadProjects() {
  const res = await api.get("/api/projects");
  const projects = res.data.projects || [];

  if (!projects.length) {
    projectsGrid.innerHTML = '<div class="card empty-state">Aucun projet pour le moment. Creez votre premier projet !</div>';
    return;
  }

  projectsGrid.innerHTML = projects
    .map(
      (p) => `
      <article class="card project-card">
        <div>
          <div class="card-header" style="margin-bottom: 8px;">
            <h3 class="card-title">${escapeHtml(p.title)}</h3>
            <span class="badge badge-primary">${p.member_count} membre(s)</span>
          </div>
          <p class="project-card-desc">${escapeHtml(p.description || "Aucune description.")}</p>
        </div>
        <div>
          <div class="project-meta" style="margin-bottom: 10px;">
            <span>Debut : ${formatDate(p.start_date)}</span>
            <span>Limite : ${formatDate(p.due_date)}</span>
          </div>
          <div class="progress-row">
            <span>Progression (${p.completed_tasks}/${p.total_tasks})</span>
            <span>${p.progress}%</span>
          </div>
          <div class="progress-track" style="height: 8px; background: var(--bg-muted); border-radius: 999px; overflow: hidden; margin-bottom: 14px;">
            <div style="height: 100%; width: ${p.progress}%; background: var(--primary);"></div>
          </div>
          <a class="btn btn-primary btn-sm btn-block" href="/project?id=${encodeURIComponent(p.id)}">Ouvrir le projet</a>
        </div>
      </article>`
    )
    .join("");
}

invitationsList.addEventListener("click", async (event) => {
  const btn = event.target.closest("button[data-inv-action]");
  if (!btn) return;
  hideAlert(feedbackBox);

  const id = btn.dataset.id;
  const action = btn.dataset.invAction;

  try {
    const res = await api.post(`/api/invitations/${id}/${action}`);
    showAlert(feedbackBox, res.message, "success");
    await Promise.all([loadInvitations(), loadProjects()]);
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

createForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideAlert(feedbackBox);

  try {
    const res = await api.post("/api/projects", {
      title: document.getElementById("proj-title").value.trim(),
      description: document.getElementById("proj-description").value.trim(),
      start_date: document.getElementById("proj-start").value,
      due_date: document.getElementById("proj-due").value,
    });
    createForm.reset();
    modal.classList.add("hidden");
    showAlert(feedbackBox, res.message, "success");
    await loadProjects();
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

async function init() {
  await initAppLayout("projects", {
    onRealtimeNotification: () => {
      loadInvitations().catch(() => {});
    },
  });
  await Promise.all([loadInvitations(), loadProjects()]);
}

init().catch((err) => showAlert(feedbackBox, err.message, "error"));
