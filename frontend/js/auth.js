/* Gestion de la connexion et de l'inscription (Module 1) */
import { api, setCsrfToken } from "./api.js";
import { hideAlert, showAlert } from "./utils.js";

const loginForm = document.getElementById("login-form");
const registerForm = document.getElementById("register-form");
const feedbackBox = document.getElementById("auth-feedback");

if (loginForm) {
  loginForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    hideAlert(feedbackBox);

    const identifier = document.getElementById("identifier").value.trim();
    const password = document.getElementById("password").value;

    try {
      const res = await api.post("/api/auth/login", { identifier, password });
      setCsrfToken(res.data?.csrf_token);
      window.location.href = "/dashboard";
    } catch (err) {
      showAlert(feedbackBox, err.message, "error");
    }
  });
}

if (registerForm) {
  registerForm.addEventListener("submit", async (event) => {
    event.preventDefault();
    hideAlert(feedbackBox);

    const full_name = document.getElementById("full_name").value.trim();
    const username = document.getElementById("username").value.trim();
    const email = document.getElementById("email").value.trim();
    const field_of_study = document.getElementById("field_of_study").value.trim();
    const password = document.getElementById("password").value;
    const confirmPassword = document.getElementById("confirm_password").value;

    if (password !== confirmPassword) {
      showAlert(feedbackBox, "Les mots de passe ne correspondent pas.", "error");
      return;
    }

    try {
      const res = await api.post("/api/auth/register", {
        full_name,
        username,
        email,
        field_of_study,
        password,
      });
      setCsrfToken(res.data?.csrf_token);
      window.location.href = "/dashboard";
    } catch (err) {
      showAlert(feedbackBox, err.message, "error");
    }
  });
}
