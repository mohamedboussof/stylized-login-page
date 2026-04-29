const form = document.getElementById("loginForm");
const email = document.getElementById("email");
const password = document.getElementById("password");
const remember = document.getElementById("remember");
const submitBtn = document.getElementById("submitBtn");
const togglePassword = document.getElementById("togglePassword");
const statusEl = document.getElementById("status");

const STORAGE_KEY = "nebula_login_email";

function fieldWrap(el) {
  return el?.closest(".field");
}

function setStatus(text, type = "") {
  statusEl.textContent = text || "";
  statusEl.classList.remove("is-ok", "is-bad");
  if (type === "ok") statusEl.classList.add("is-ok");
  if (type === "bad") statusEl.classList.add("is-bad");
}

function setFieldState(input, state) {
  const wrap = fieldWrap(input);
  if (!wrap) return;
  wrap.classList.remove("is-valid", "is-invalid");
  if (state === "valid") wrap.classList.add("is-valid");
  if (state === "invalid") wrap.classList.add("is-invalid");
}

function isValidEmail(value) {
  const v = String(value || "").trim();
  if (!v) return false;
  return /^[^\s@]+@[^\s@]+\.[^\s@]{2,}$/i.test(v);
}

function validate() {
  const eOk = isValidEmail(email.value);
  const pOk = (password.value || "").length >= 8;

  setFieldState(email, eOk ? "valid" : "invalid");
  setFieldState(password, pOk ? "valid" : "invalid");

  if (!eOk) setStatus("Check your email.", "bad");
  else if (!pOk) setStatus("Password is too short.", "bad");
  else setStatus("");

  return eOk && pOk;
}

function setLoading(isLoading) {
  submitBtn.disabled = isLoading;
  submitBtn.classList.toggle("is-loading", isLoading);
  email.readOnly = isLoading;
  password.readOnly = isLoading;
  togglePassword.disabled = isLoading;
}

function fakeLoginRequest() {
  return new Promise((resolve, reject) => {
    const ms = 900 + Math.floor(Math.random() * 700);
    setTimeout(() => {
      const ok = Math.random() > 0.12;
      if (!ok) reject(new Error("Invalid credentials"));
      else resolve({ token: "demo-token" });
    }, ms);
  });
}

function syncRememberedEmail() {
  try {
    const saved = localStorage.getItem(STORAGE_KEY);
    if (saved) {
      email.value = saved;
      remember.checked = true;
    }
  } catch {
    // ignore storage failures
  }
}

togglePassword?.addEventListener("click", () => {
  const showing = password.type === "text";
  password.type = showing ? "password" : "text";
  togglePassword.setAttribute("aria-pressed", String(!showing));
  togglePassword.setAttribute("aria-label", showing ? "Show password" : "Hide password");
  password.focus();
});

email.addEventListener("input", () => {
  if (statusEl.classList.contains("is-bad")) setStatus("");
  if (email.value.length === 0) setFieldState(email, "");
  else setFieldState(email, isValidEmail(email.value) ? "valid" : "invalid");
});

password.addEventListener("input", () => {
  if (statusEl.classList.contains("is-bad")) setStatus("");
  if (password.value.length === 0) setFieldState(password, "");
  else setFieldState(password, password.value.length >= 8 ? "valid" : "invalid");
});

form.addEventListener("submit", async (e) => {
  e.preventDefault();
  setStatus("");

  if (!validate()) return;

  setLoading(true);
  setStatus("Signing in…");

  try {
    await fakeLoginRequest();
    setStatus("Success. Redirecting…", "ok");

    try {
      if (remember.checked) localStorage.setItem(STORAGE_KEY, email.value.trim());
      else localStorage.removeItem(STORAGE_KEY);
    } catch {
      // ignore storage failures
    }

    setTimeout(() => {
      setStatus("You're in (demo).", "ok");
      setLoading(false);
    }, 650);
  } catch (err) {
    setStatus(err?.message || "Login failed.", "bad");
    setLoading(false);
  }
});

document.querySelectorAll("[data-provider]").forEach((btn) => {
  btn.addEventListener("click", () => {
    const name = btn.getAttribute("data-provider");
    setStatus(`Continue with ${name} (demo).`);
  });
});

document.getElementById("forgotLink")?.addEventListener("click", (e) => {
  e.preventDefault();
  setStatus("Password reset link sent (demo).");
});

document.getElementById("createLink")?.addEventListener("click", (e) => {
  e.preventDefault();
  setStatus("Account creation flow (demo).");
});

syncRememberedEmail();
