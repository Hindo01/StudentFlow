/* Page Profil etudiant (Module 2) */
import { api, clearCsrfToken } from "./api.js";
import { initAppLayout } from "./layout.js";
import { hideAlert, showAlert } from "./utils.js";

const feedbackBox = document.getElementById("profile-feedback");
const profileForm = document.getElementById("profile-form");
const passwordForm = document.getElementById("password-form");
const deleteForm = document.getElementById("delete-account-form");

async function loadProfile() {
  const user = await initAppLayout("profile");
  document.getElementById("full_name").value = user.full_name || "";
  document.getElementById("username").value = user.username || "";
  document.getElementById("email").value = user.email || "";
  document.getElementById("field_of_study").value = user.field_of_study || "";
}

profileForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideAlert(feedbackBox);

  try {
    const res = await api.put("/api/users/profile", {
      full_name: document.getElementById("full_name").value.trim(),
      username: document.getElementById("username").value.trim(),
      email: document.getElementById("email").value.trim(),
      field_of_study: document.getElementById("field_of_study").value.trim(),
    });
    const updated = res.data.user;
    document.getElementById("sidebar-user-name").textContent = updated.full_name || updated.username;
    document.getElementById("sidebar-user-handle").textContent = `@${updated.username}`;
    showAlert(feedbackBox, res.message || "Profil mis a jour.", "success");
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

passwordForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideAlert(feedbackBox);

  try {
    const res = await api.put("/api/users/password", {
      current_password: document.getElementById("current_password").value,
      new_password: document.getElementById("new_password").value,
    });
    passwordForm.reset();
    showAlert(feedbackBox, res.message || "Mot de passe modifie.", "success");
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

deleteForm.addEventListener("submit", async (event) => {
  event.preventDefault();
  hideAlert(feedbackBox);

  const password = document.getElementById("delete_password").value;
  if (!window.confirm("Confirmer la suppression definitive de votre compte ?")) {
    return;
  }

  try {
    await api.delete("/api/users/account", { password });
    clearCsrfToken();
    window.location.href = "/register";
  } catch (err) {
    showAlert(feedbackBox, err.message, "error");
  }
});

loadProfile().catch((err) => showAlert(feedbackBox, err.message, "error"));
