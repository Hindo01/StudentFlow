/* Page Taches globale : filtres multi-criteres, creation, reprise et commentaires */
import { api } from "./api.js";
import { initAppLayout } from "./layout.js";
import {
  createCommentsController,
  getSelectedAssigneeIds,
  renderAssigneeCheckboxes,
  renderTaskCard,
} from "./task_ui.js";
import { escapeHtml, hideAlert, showAlert } from "./utils.js";

const feedbackBox = document.getElementById("tasks-feedback");
const listEl = document.getElementById("global-tasks-list");

const filterProject = document.getElementById("filter-project");
const filterStatus = document.getElementById("filter-status");
const filterPriority = document.getElementById("filter-priority");
const filterScope = document.getElementById("filter-scope");

const modal = document.getElementById("global-task-modal");
const gtProject = document.getElementById("gt-project");
const gtType = document.getElementById("gt-type");
const gtAssigneesBox = document.getElementById("gt-assignees-box");

let projects = [];
let currentUser = null;

const commentsCtrl = createCommentsController({
  modal: document.getElementById("global-comments-modal"),
  closeBtn: document.getElementById("close-global-comments-modal"),
  titleEl: document.getElementById("global-comments-title"),
  threadEl: document.getElementById("global-comments-thread"),
  formEl: document.getElementById("global-add-comment-form"),
  inputEl: document.getElementById("global-new-comment"),
  onError: (msg) => showAlert(feedbackBox, msg, "error"),
  onChanged: () => loadTasks(),
});

function refreshProjectAssignees() {
  const proj = projects.find((p) => p.id === gtProject.value);
  gtAssigneesBox.closest(".form-group").classList.toggle("hidden", !proj);
  if (!proj) {
    gtAssigneesBox.innerHTML = "";
    return;
  }
  renderAssigneeCheckboxes(gtAssigneesBox, proj.members, [currentUser.id], gtType.value);
}

async function loadProjects() {
  const res = await api.get("/api/projects");
  projects = res.data.projects || [];

  const optionsHtml = projects
    .map((p) => `<option value="${escapeHtml(p.id)}">${escapeHtml(p.title)}</option>`)
    .join("");

  filterProject.innerHTML = '<option value="">Tous les espaces</option><option value="personal">Taches personnelles</option>' + optionsHtml;
  gtProject.innerHTML = '<option value="">Tache personnelle (sans projet)</option>' + optionsHtml;
  refreshProjectAssignees();
}

async function loadTasks() {
  const qs = new URLSearchParams();
  if (filterProject.value) qs.set("project_id", filterProject.value);
  if (filterStatus.value) qs.set("status", filterStatus.value);
  if (filterPriority.value) qs.set("priority", filterPriority.value);
  if (filterScope.value === "mine") qs.set("mine", "true");
  if (filterScope.value === "unassigned") qs.set("unassigned", "true");

  const res = await api.get(`/api/tasks?${qs.toString()}`);
  const tasks = res.data.tasks || [];

  if (!tasks.length) {
    listEl.innerHTML = '<div class="card empty-state">Aucune tache ne correspond a ces criteres.</div>';
    return;
  }

  listEl.innerHTML = tasks
    .map((task) => renderTaskCard(task, { allowEdit: false, showProject: true }))
    .join("");
}

[filterProject, filterStatus, filterPriority, filterScope].forEach((sel) => {
  sel.addEventListener("change", () => {
    loadTasks().catch((err) => showAlert(feedbackBox, err.message, "error"));
  });
});

document.getElementById("open-global-task-btn").addEventListener("click", () => {
  refreshProjectAssignees();
  modal.classList.remove("hidden");
});

document.getElementById("close-global-task-modal").addEventListener("click", () => {
  modal.classList.add("hidden");
});

gtProject.addEventListener("change", refreshProjectAssignees);
gtType.addEventListener("change", refreshProjectAssignees);

document.getElementById("global-task-form").addEventListener("submit", async (event) => {
  event.preventDefault();
  hideAlert(feedbackBox);
  const pid = gtProject.value;
  try {
    const taskData = {
      title: document.getElementById("gt-title").value.trim(),
      description: document.getElementById("gt-desc").value.trim(),
      task_type: gtType.value,
      priority: document.getElementById("gt-priority").value,
      due_date: document.getElementById("gt-due").value,
      assignee_ids: getSelectedAssigneeIds(gtAssigneesBox),
    };
    const res = pid
      ? await api.post(`/api/projects/${pid}/tasks`, taskData)
      : await api.post("/api/tasks/personal", taskData);
    document.getElementById("global-task-form").reset();
    modal.classList.add("hidden");
    showAlert(feedbackBox, res.message, "success");
    await loadTasks();
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

listEl.addEventListener("change", async (event) => {
  const select = event.target.closest('select[data-action="status"]');
  if (!select) return;
  hideAlert(feedbackBox);
  try {
    const res = await api.patch(`/api/tasks/${select.dataset.id}/status`, { status: select.value });
    showAlert(feedbackBox, res.message, "success");
    await loadTasks();
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

listEl.addEventListener("click", async (event) => {
  const btn = event.target.closest("button[data-action]");
  if (!btn) return;
  hideAlert(feedbackBox);
  const id = btn.dataset.id;
  const action = btn.dataset.action;

  try {
    if (action === "claim") {
      const res = await api.post(`/api/tasks/${id}/claim`);
      showAlert(feedbackBox, res.message, "success");
      await loadTasks();
    } else if (action === "delete") {
      if (!window.confirm("Supprimer cette tache ?")) return;
      const res = await api.delete(`/api/tasks/${id}`);
      showAlert(feedbackBox, res.message, "success");
      await loadTasks();
    } else if (action === "comments") {
      await commentsCtrl.open(id, btn.dataset.title || "Tache");
    }
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

async function init() {
  currentUser = await initAppLayout("tasks", {
    onRealtimeNotification: () => loadTasks().catch(() => {}),
  });
  await loadProjects();
  await loadTasks();
}

init().catch((err) => showAlert(feedbackBox, err.message, "error"));
