/* Client HTTP centralise utilisant fetch() avec gestion CSRF et erreurs API */

const CSRF_STORAGE_KEY = "studentflow_csrf_token";

export function setCsrfToken(token) {
  if (token) {
    sessionStorage.setItem(CSRF_STORAGE_KEY, token);
  }
}

export function clearCsrfToken() {
  sessionStorage.removeItem(CSRF_STORAGE_KEY);
}

export function getCsrfToken() {
  return sessionStorage.getItem(CSRF_STORAGE_KEY) || "";
}

async function ensureCsrfToken() {
  let token = getCsrfToken();
  if (token) return token;

  const res = await fetch("/api/auth/me", { credentials: "same-origin" });
  if (res.ok) {
    const body = await res.json();
    token = body?.data?.csrf_token || "";
    setCsrfToken(token);
  }
  return token;
}

export async function apiRequest(url, options = {}) {
  const method = (options.method || "GET").toUpperCase();
  const headers = {
    Accept: "application/json",
    ...(options.headers || {}),
  };

  if (options.body && !(options.body instanceof FormData)) {
    headers["Content-Type"] = "application/json";
  }

  const isPublicAuth = url === "/api/auth/login" || url === "/api/auth/register";
  if (["POST", "PUT", "PATCH", "DELETE"].includes(method) && !isPublicAuth) {
    const csrf = await ensureCsrfToken();
    if (csrf) {
      headers["X-CSRF-Token"] = csrf;
    }
  }

  const response = await fetch(url, {
    ...options,
    method,
    headers,
    credentials: "same-origin",
    body:
      options.body && typeof options.body !== "string" && !(options.body instanceof FormData)
        ? JSON.stringify(options.body)
        : options.body,
  });

  const payload = await response.json().catch(() => ({
    success: false,
    error: "Reponse invalide du serveur.",
  }));

  if (response.status === 401 && !isPublicAuth) {
    clearCsrfToken();
    window.location.href = "/login";
    throw new Error(payload.error || "Session expiree.");
  }

  if (!response.ok || payload.success === false) {
    throw new Error(payload.error || `Erreur HTTP ${response.status}`);
  }

  return payload;
}

export const api = {
  get: (url) => apiRequest(url, { method: "GET" }),
  post: (url, body) => apiRequest(url, { method: "POST", body }),
  put: (url, body) => apiRequest(url, { method: "PUT", body }),
  patch: (url, body) => apiRequest(url, { method: "PATCH", body }),
  delete: (url, body) => apiRequest(url, { method: "DELETE", body }),
};
