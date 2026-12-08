/* Page Details du projet : membres, invitations, taches, commentaires et activite */
import { api } from "./api.js";
import { initAppLayout } from "./layout.js";
import {
  createCommentsController,
  getSelectedAssigneeIds,
  renderAssigneeCheckboxes,
  renderTaskCard,
} from "./task_ui.js";
import { escapeHtml, formatDate, formatDateTime, hideAlert, showAlert } from "./utils.js";

const params = new URLSearchParams(window.location.search);
const projectId = params.get("id");

const feedbackBox = document.getElementById("project-detail-feedback");
const tasksListEl = document.getElementById("project-tasks-list");
const membersListEl = document.getElementById("project-members-list");
const activityListEl = document.getElementById("project-activity-list");

const editProjectModal = document.getElementById("edit-project-modal");
const taskModal = document.getElementById("task-modal");
const taskForm = document.getElementById("task-form");
const taskTypeSelect = document.getElementById("task-type");
const assigneesBox = document.getElementById("task-assignees-box");

let currentUser = null;
let currentProject = null;
let currentTasks = [];

const commentsCtrl = createCommentsController({
  modal: document.getElementById("comments-modal"),
  closeBtn: document.getElementById("close-comments-modal"),
  titleEl: document.getElementById("comments-modal-title"),
  threadEl: document.getElementById("comments-thread"),
  formEl: document.getElementById("add-comment-form"),
  inputEl: document.getElementById("new-comment-content"),
  onError: (msg) => showAlert(feedbackBox, msg, "error"),
  onChanged: () => loadTasks(),
});

async function loadProject() {
  const res = await api.get(`/api/projects/${projectId}`);
  currentProject = res.data.project;

  document.getElementById("project-header-title").textContent = currentProject.title;
  document.getElementById("proj-title-display").textContent = currentProject.title;
  document.getElementById("proj-desc-display").textContent =
    currentProject.description || "Aucune description renseignee.";
  document.getElementById("proj-dates-display").innerHTML = `
    <span>Debut : <strong>${formatDate(currentProject.start_date)}</strong></span>
    <span>Date limite : <strong>${formatDate(currentProject.due_date)}</strong></span>
    <span>Membres : <strong>${currentProject.member_count}</strong></span>
  `;
  document.getElementById("proj-progress-label").textContent =
    `${currentProject.progress}% (${currentProject.completed_tasks}/${currentProject.total_tasks})`;
  document.getElementById("proj-progress-bar").style.width = `${currentProject.progress}%`;

  // Membres
  membersListEl.innerHTML = currentProject.members
    .map(
      (m) => `
      <div class="member-row">
        <div>
          <strong>${escapeHtml(m.full_name || m.username)}</strong>
          <div style="font-size:0.82rem; color:var(--text-muted);">@${escapeHtml(m.username)} • ${escapeHtml(m.email)}</div>
        </div>
        ${m.id === currentUser.id ? '<span class="badge badge-primary">Vous</span>' : '<span class="badge badge-muted">Membre</span>'}
      </div>`
    )
    .join("");

  // Activite recente
  const activity = currentProject.activity || [];
  if (!activity.length) {
    activityListEl.innerHTML = '<div class="empty-state">Aucune activite enregistree.</div>';
  } else {
    activityListEl.innerHTML = activity
      .map(
        (ev) => `
        <div class="activity-item">
          <div>${escapeHtml(ev.details)}</div>
          <small>${escapeHtml(ev.actor_name)} • ${formatDateTime(ev.timestamp)}</small>
        </div>`
      )
      .join("");
  }
}

async function loadTasks() {
  const res = await api.get(`/api/projects/${projectId}/tasks`);
  currentTasks = res.data.tasks || [];

  if (!currentTasks.length) {
    tasksListEl.innerHTML = '<div class="empty-state">Aucune tache dans ce projet. Ajoutez-en une !</div>';
    return;
  }

  tasksListEl.innerHTML = currentTasks
    .map((task) => renderTaskCard(task, { allowEdit: true, showProject: false }))
    .join("");
}

async function reloadAll() {
  await Promise.all([loadProject(), loadTasks()]);
}

// Edition projet
document.getElementById("open-edit-project-btn").addEventListener("click", () => {
  if (!currentProject) return;
  document.getElementById("edit-proj-title").value = currentProject.title;
  document.getElementById("edit-proj-desc").value = currentProject.description || "";
  document.getElementById("edit-proj-start").value = currentProject.start_date;
  document.getElementById("edit-proj-due").value = currentProject.due_date;
  editProjectModal.classList.remove("hidden");
});

document.getElementById("close-edit-project-modal").addEventListener("click", () => {
  editProjectModal.classList.add("hidden");
});

document.getElementById("edit-project-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  hideAlert(feedbackBox);
  try {
    const res = await api.put(`/api/projects/${projectId}`, {
      title: document.getElementById("edit-proj-title").value.trim(),
      description: document.getElementById("edit-proj-desc").value.trim(),
      start_date: document.getElementById("edit-proj-start").value,
      due_date: document.getElementById("edit-proj-due").value,
    });
    editProjectModal.classList.add("hidden");
    showAlert(feedbackBox, res.message, "success");
    await reloadAll();
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

// Quitter le projet
document.getElementById("leave-project-btn").addEventListener("click", async () => {
  if (!window.confirm("Voulez-vous vraiment quitter ce projet ? Vos taches individuelles non terminees deviendront sans responsable.")) {
    return;
  }
  try {
    await api.post(`/api/projects/${projectId}/leave`);
    window.location.href = "/projects";
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

// Supprimer le projet
document.getElementById("delete-project-btn").addEventListener("click", async () => {
  if (!window.confirm("Supprimer definitivement ce projet et toutes ses taches ?")) {
    return;
  }
  try {
    await api.delete(`/api/projects/${projectId}`);
    window.location.href = "/projects";
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

// Inviter un membre par e-mail
document.getElementById("invite-member-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  hideAlert(feedbackBox);
  const emailInput = document.getElementById("invite-email");
  try {
    const res = await api.post(`/api/projects/${projectId}/invitations`, {
      email: emailInput.value.trim(),
    });
    emailInput.value = "";
    showAlert(feedbackBox, res.message, "success");
    await loadProject();
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

// Creation / Edition de tache
function openTaskModal(taskToEdit = null) {
  document.getElementById("task-edit-id").value = taskToEdit ? taskToEdit.id : "";
  document.getElementById("task-modal-title").textContent = taskToEdit ? "Modifier la tache" : "Nouvelle tache";
  document.getElementById("task-title").value = taskToEdit ? taskToEdit.title : "";
  document.getElementById("task-desc").value = taskToEdit ? taskToEdit.description || "" : "";
  document.getElementById("task-type").value = taskToEdit ? taskToEdit.task_type : "individuelle";
  document.getElementById("task-priority").value = taskToEdit ? taskToEdit.priority : "moyenne";
  document.getElementById("task-status").value = taskToEdit ? taskToEdit.status : "a_faire";
  document.getElementById("task-due").value = taskToEdit ? taskToEdit.due_date : currentProject.due_date;

  const selected = taskToEdit ? taskToEdit.assignee_ids : [currentUser.id];
  renderAssigneeCheckboxes(assigneesBox, currentProject.members, selected, taskTypeSelect.value);
  taskModal.classList.remove("hidden");
}

taskTypeSelect.addEventListener("change", () => {
  const currentSelected = getSelectedAssigneeIds(assigneesBox);
  renderAssigneeCheckboxes(assigneesBox, currentProject.members, currentSelected, taskTypeSelect.value);
});

document.getElementById("open-new-task-btn").addEventListener("click", () => openTaskModal(null));
document.getElementById("close-task-modal").addEventListener("click", () => taskModal.classList.add("hidden"));

taskForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideAlert(feedbackBox);
  const editId = document.getElementById("task-edit-id").value;
  const payload = {
    title: document.getElementById("task-title").value.trim(),
    description: document.getElementById("task-desc").value.trim(),
    task_type: taskTypeSelect.value,
    priority: document.getElementById("task-priority").value,
    status: document.getElementById("task-status").value,
    due_date: document.getElementById("task-due").value,
    assignee_ids: getSelectedAssigneeIds(assigneesBox),
  };

  try {
    const res = editId
      ? await api.put(`/api/tasks/${editId}`, payload)
      : await api.post(`/api/projects/${projectId}/tasks`, payload);
    taskModal.classList.add("hidden");
    showAlert(feedbackBox, res.message, "success");
    await reloadAll();
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

// Actions sur les cartes de taches
tasksListEl.addEventListener("change", async (event) => {
  const select = event.target.closest('select[data-action="status"]');
  if (!select) return;
  hideAlert(feedbackBox);
  try {
    const res = await api.patch(`/api/tasks/${select.dataset.id}/status`, { status: select.value });
    showAlert(feedbackBox, res.message, "success");
    await reloadAll();
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
    await loadTasks();
  }
});

tasksListEl.addEventListener("click", async (event) => {
  const btn = event.target.closest("button[data-action]");
  if (!btn) return;
  hideAlert(feedbackBox);
  const id = btn.dataset.id;
  const action = btn.dataset.action;

  try {
    if (action === "claim") {
      const res = await api.post(`/api/tasks/${id}/claim`);
      showAlert(feedbackBox, res.message, "success");
      await reloadAll();
    } else if (action === "edit") {
      const task = currentTasks.find((t) => t.id === id);
      if (task) openTaskModal(task);
    } else if (action === "delete") {
      if (!window.confirm("Supprimer cette tache ?")) return;
      const res = await api.delete(`/api/tasks/${id}`);
      showAlert(feedbackBox, res.message, "success");
      await reloadAll();
    } else if (action === "comments") {
      await commentsCtrl.open(id, btn.dataset.title || "Tache");
    }
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

async function init() {
  if (!projectId) {
    window.location.href = "/projects";
    return;
  }
  currentUser = await initAppLayout("projects", {
    onRealtimeNotification: () => {
      reloadAll().catch(() => {});
    },
  });
  await reloadAll();
}

init().catch((err) => showAlert(feedbackBox, err.message, "error"));
