/* Composants JS partages pour l'affichage des taches et des commentaires */
import { api } from "./api.js";
import { renderMemberChips } from "./layout.js";
import { escapeHtml, formatDate, formatDateTime } from "./utils.js";

export const PRIORITY_BADGES = {
  basse: { label: "Basse", cls: "badge-muted" },
  moyenne: { label: "Moyenne", cls: "badge-info" },
  haute: { label: "Haute", cls: "badge-warning" },
  urgente: { label: "Urgente", cls: "badge-danger" },
};

export const STATUS_BADGES = {
  a_faire: { label: "A faire", cls: "badge-warning" },
  en_cours: { label: "En cours", cls: "badge-primary" },
  terminee: { label: "Terminee", cls: "badge-success" },
};

export function renderAssigneeCheckboxes(container, members, selectedIds = [], taskType = "individuelle") {
  const inputType = taskType === "individuelle" ? "radio" : "checkbox";
  container.innerHTML = members
    .map((m) => {
      const checked = selectedIds.includes(m.id) ? "checked" : "";
      return `
        <label class="assignee-option">
          <input type="${inputType}" name="task_assignee_choice" value="${escapeHtml(m.id)}" ${checked}>
          <span>${escapeHtml(m.full_name || m.username)}</span>
        </label>
      `;
    })
    .join("");
}

export function getSelectedAssigneeIds(container) {
  return Array.from(container.querySelectorAll('input[name="task_assignee_choice"]:checked')).map(
    (el) => el.value
  );
}

export function renderTaskCard(task, options = {}) {
  const prio = PRIORITY_BADGES[task.priority] || PRIORITY_BADGES.moyenne;
  const status = STATUS_BADGES[task.status] || STATUS_BADGES.a_faire;
  const cardClasses = [
    "task-card",
    task.is_overdue ? "task-overdue" : "",
    task.status === "terminee" ? "task-done" : "",
  ]
    .filter(Boolean)
    .join(" ");

  const claimBtn =
    task.is_unassigned && task.status !== "terminee"
      ? `<button class="btn btn-success btn-sm" data-action="claim" data-id="${escapeHtml(task.id)}" type="button">Reprendre</button>`
      : "";

  const editBtn = options.allowEdit
    ? `<button class="btn btn-secondary btn-sm" data-action="edit" data-id="${escapeHtml(task.id)}" type="button">Modifier</button>`
    : "";

  const deleteBtn = `<button class="btn btn-danger btn-sm" data-action="delete" data-id="${escapeHtml(task.id)}" type="button">Supprimer</button>`;

  const projectLink = options.showProject
    ? task.project_title
      ? `<a href="/project?id=${encodeURIComponent(task.project_id)}" class="badge badge-muted">${escapeHtml(task.project_title)}</a>`
      : '<span class="badge badge-muted">Personnel</span>'
    : "";

  const overdueBadge = task.is_overdue ? '<span class="badge badge-danger">En retard</span>' : "";
  const typeLabel = task.task_type === "collective" ? "Collective" : "Individuelle";

  return `
    <article class="${cardClasses}" data-task-id="${escapeHtml(task.id)}">
      <div class="task-top">
        <div>
          <h3 style="margin: 0 0 6px; font-size: 1.02rem;">${escapeHtml(task.title)}</h3>
          <div class="task-badges">
            ${projectLink}
            <span class="badge ${status.cls}">${status.label}</span>
            <span class="badge ${prio.cls}">Priorite : ${prio.label}</span>
            <span class="badge badge-primary">${typeLabel}</span>
            ${overdueBadge}
          </div>
        </div>
        <div class="task-actions">
          <select class="form-control" style="width: auto; padding: 5px 8px; font-size: 0.84rem;" data-action="status" data-id="${escapeHtml(task.id)}" aria-label="Changer statut">
            <option value="a_faire" ${task.status === "a_faire" ? "selected" : ""}>A faire</option>
            <option value="en_cours" ${task.status === "en_cours" ? "selected" : ""}>En cours</option>
            <option value="terminee" ${task.status === "terminee" ? "selected" : ""}>Terminee</option>
          </select>
          ${claimBtn}
          <button class="btn btn-secondary btn-sm" data-action="comments" data-id="${escapeHtml(task.id)}" data-title="${escapeHtml(task.title)}" type="button">
            Commentaires (${task.comment_count || 0})
          </button>
          ${editBtn}
          ${deleteBtn}
        </div>
      </div>
      ${task.description ? `<p style="margin: 0; color: var(--text-muted); font-size: 0.9rem;">${escapeHtml(task.description)}</p>` : ""}
      <div class="task-footer">
        <div>Responsables : ${renderMemberChips(task.assignees)}</div>
        <div>
          Echeance : <strong>${formatDate(task.due_date)}</strong>
          ${task.completed_by_name ? ` • Terminee par ${escapeHtml(task.completed_by_name)}` : ""}
        </div>
      </div>
    </article>
  `;
}

export function createCommentsController({ modal, closeBtn, titleEl, threadEl, formEl, inputEl, onError, onChanged }) {
  let activeTaskId = null;

  async function refreshComments() {
    if (!activeTaskId) return;
    const res = await api.get(`/api/tasks/${activeTaskId}/comments`);
    const comments = res.data.comments || [];

    if (comments.length === 0) {
      threadEl.innerHTML = '<div class="empty-state">Aucun commentaire pour cette tache.</div>';
      return;
    }

    threadEl.innerHTML = comments
      .map(
        (c) => `
        <div class="comment-item" data-comment-id="${escapeHtml(c.id)}">
          <div class="comment-header">
            <span><strong>${escapeHtml(c.author_name)}</strong> • ${formatDateTime(c.created_at)}</span>
            ${
              c.can_edit
                ? `<span>
                    <button class="btn btn-secondary btn-sm" data-caction="edit" data-cid="${escapeHtml(c.id)}" type="button">Modifier</button>
                    <button class="btn btn-danger btn-sm" data-caction="delete" data-cid="${escapeHtml(c.id)}" type="button">Supprimer</button>
                  </span>`
                : ""
            }
          </div>
          <p class="comment-content">${escapeHtml(c.content)}</p>
        </div>`
      )
      .join("");
  }

  closeBtn.addEventListener("click", () => {
    modal.classList.add("hidden");
    activeTaskId = null;
  });

  formEl.addEventListener("submit", async (event) => {
    event.preventDefault();
    if (!activeTaskId) return;
    const content = inputEl.value.trim();
    if (!content) return;
    try {
      await api.post(`/api/tasks/${activeTaskId}/comments`, { content });
      inputEl.value = "";
      await refreshComments();
      if (typeof onChanged === "function") await onChanged();
    } catch (err) {
      onError(err.message);
    }
  });

  threadEl.addEventListener("click", async (event) => {
    const btn = event.target.closest("button[data-caction]");
    if (!btn) return;
    const cid = btn.dataset.cid;
    const action = btn.dataset.caction;

    try {
      if (action === "delete") {
        await api.delete(`/api/comments/${cid}`);
        await refreshComments();
        if (typeof onChanged === "function") await onChanged();
      } else if (action === "edit") {
        const currentText = btn.closest(".comment-item").querySelector(".comment-content").textContent;
        const nextText = window.prompt("Modifier votre commentaire :", currentText);
        if (nextText !== null && nextText.trim()) {
          await api.put(`/api/comments/${cid}`, { content: nextText.trim() });
          await refreshComments();
        }
      }
    } catch (err) {
      onError(err.message);
    }
  });

  return {
    async open(taskId, taskTitle) {
      activeTaskId = taskId;
      titleEl.textContent = `Commentaires — ${taskTitle}`;
      modal.classList.remove("hidden");
      await refreshComments();
    },
  };
}
