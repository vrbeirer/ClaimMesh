const element = id => document.getElementById(id);
const status = element("auth-status");
const email = element("email");
const password = element("password");
const name = element("name");
const verifyAddress = element("verify-address");
const emailCode = element("email-code");
const resetPassword = element("reset-password");
const codeEntry = element("code-entry");
const codeSlots = [...element("code-slots").children];
const auth = globalThis.claimMeshAuth;
const origin = globalThis.claimMeshBetaOrigin;
let creating = false;
let busy = false;
let recovering = false;
let recoveryToken;

function show(section) {
  for (const id of ["signed-out", "verify-email", "signed-in"]) element(id).hidden = id !== section;
}

function setStatus(message = "", isError = false) {
  status.toggleAttribute("data-error", isError);
  status.textContent = message;
}

function setPasswordVisible(visible, field = password, toggle = element("toggle-password")) {
  field.type = visible ? "text" : "password";
  toggle.textContent = visible ? "Hide" : "Show";
  toggle.setAttribute("aria-pressed", String(visible));
}

function setMode(value) {
  creating = value;
  element("name-field").hidden = !value;
  name.required = value;
  password.minLength = value ? 8 : 1;
  password.autocomplete = value ? "new-password" : "current-password";
  element("password-hint").hidden = !value;
  if (value) password.setAttribute("aria-describedby", "password-hint");
  else password.removeAttribute("aria-describedby");
  setPasswordVisible(false);
  element("account-heading").textContent = value ? "Create an account" : "Sign in";
  element("account-intro").textContent = value ? "Set up your account to check posts from your feed."
    : "Resume checking posts on LinkedIn and X.";
  element("submit-credentials").textContent = value ? "Create account" : "Sign in";
  element("switch-mode").textContent = value ? "Back to sign in" : "Create an account";
  element("forgot-password").hidden = value;
  element("show-verification").hidden = !value;
}

async function task(action, pending = "Working…") {
  if (busy) return;
  busy = true;
  setStatus(pending);
  const buttons = document.querySelectorAll("button");
  buttons.forEach(button => { button.disabled = true; });
  try {
    setStatus(await action());
  } catch (error) {
    const messages = {
      invalid_credentials: "That email and password did not match. Use Forgot password or continue with Google if you signed up with Google.",
      user_already_exists: "If you already have an account, go back to sign in or reset your password.",
      email_exists: "If you already have an account, go back to sign in or reset your password.",
      otp_expired: "That code is invalid or expired. Request a new code.",
      weak_password: "Choose a stronger password and try again.",
      over_email_send_rate_limit: "Wait a moment before requesting another email.",
      email_address_invalid: "Enter a valid email address.",
      email_address_not_authorized: "ClaimMesh can’t send account email to this address right now. Try Google sign-in or contact support.",
      same_password: "Choose a password different from your current password.",
      unexpected_failure: "The sign-in service couldn’t complete the request. Try again in a moment.",
    };
    const message = error.name === "TypeError" || error.name === "TimeoutError"
      ? "Couldn’t reach the sign-in service. Check your connection and try again."
      : messages[error.code] ?? (error.status === 429 ? "Too many requests. Wait a moment and try again."
        : error.message || "Sign-in failed. Try again.");
    setStatus(message, true);
  } finally {
    password.value = "";
    resetPassword.value = "";
    setPasswordVisible(false);
    setPasswordVisible(false, resetPassword, element("toggle-reset-password"));
    busy = false;
    buttons.forEach(button => { button.disabled = false; });
    element("resend").disabled = Boolean(recoveryToken);
  }
}

async function eligible(address) {
  const response = await fetch(`${origin}/beta/email-eligibility`, {
    method: "POST", headers: { "Content-Type": "application/json" }, body: JSON.stringify({ email: address }),
    credentials: "omit", redirect: "error", signal: AbortSignal.timeout(12000),
  });
  if (!response.ok) {
    const result = await response.json().catch(() => ({}));
    throw new Error(typeof result.detail === "string" ? result.detail : "Could not check that email address. Try again.");
  }
}

async function complete(data) {
  if (!data.user?.email) throw new Error("The sign-in service did not return an email address.");
  await eligible(data.user.email);
  await auth.saveSession(data);
  element("signed-in-email").textContent = data.user.email;
  show("signed-in");
  element("success-heading").focus();
}

function renderCode() {
  const digits = emailCode.value.replace(/[^0-9]/g, "").slice(0, emailCode.maxLength || 10);
  if (emailCode.value !== digits) emailCode.value = digits;
  const visible = Math.max(6, digits.length);
  codeEntry.style.setProperty("--slots", String(visible));
  const current = Math.min(emailCode.selectionStart ?? digits.length, visible - 1);
  codeSlots.forEach((slot, index) => {
    slot.hidden = index >= visible;
    slot.textContent = digits[index] ?? "";
    slot.toggleAttribute("data-current", index === current);
  });
}

function showRecoveryFields(enterCode) {
  element("verify-email").toggleAttribute("data-request-code", !enterCode);
  element("code-field").hidden = !enterCode;
  emailCode.disabled = !enterCode;
  element("reset-password-field").hidden = !enterCode;
  resetPassword.disabled = !enterCode;
  resetPassword.required = enterCode;
  element("submit-verification").hidden = !enterCode;
  element("have-reset-code").hidden = enterCode;
  const request = element("resend");
  request.classList.toggle("primary", !enterCode);
  request.classList.toggle("text-action", enterCode);
  request.textContent = enterCode ? "Send another code" : "Send reset code";
  element("verify-intro").textContent = enterCode
    ? "Enter the code from your email and choose a new password."
    : "Enter your account email to request a password reset code.";
}

function verify(address, recovery = false) {
  recovering = recovery;
  recoveryToken = undefined;
  verifyAddress.value = address;
  verifyAddress.readOnly = false;
  emailCode.value = "";
  renderCode();
  element("verify-email").toggleAttribute("data-request-code", false);
  emailCode.disabled = false;
  element("code-field").hidden = false;
  resetPassword.disabled = !recovery;
  resetPassword.required = recovery;
  element("reset-password-field").hidden = !recovery;
  element("verify-heading").textContent = recovery ? "Reset password" : "Check your email";
  element("verify-intro").textContent = "Enter the code from your verification email. Already verified? Go back to sign in.";
  element("code-label").textContent = recovery ? "Reset code" : "Verification code";
  element("submit-verification").textContent = recovery ? "Set new password" : "Verify and sign in";
  element("submit-verification").hidden = false;
  element("have-reset-code").hidden = true;
  element("resend").classList.remove("primary");
  element("resend").classList.add("text-action");
  element("resend").textContent = "Resend code";
  if (recovery) showRecoveryFields(false);
  show("verify-email");
  (recovery && address ? element("resend") : address ? emailCode : verifyAddress).focus();
}

function base64Url(bytes) {
  return btoa(String.fromCharCode(...bytes)).replace(/\+/g, "-").replace(/\//g, "_").replace(/=+$/, "");
}

async function withGoogle() {
  const verifier = base64Url(crypto.getRandomValues(new Uint8Array(32)));
  const challenge = base64Url(new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(verifier))));
  const callback = new URL(chrome.identity.getRedirectURL("supabase"));
  const authorize = new URL("/auth/v1/authorize", globalThis.claimMeshAuthConfig.origin);
  authorize.search = new URLSearchParams({ provider: "google", redirect_to: callback.href,
    code_challenge: challenge, code_challenge_method: "s256" });
  let redirect;
  try {
    redirect = await chrome.identity.launchWebAuthFlow({ url: authorize.href, interactive: true });
  } catch (error) {
    if (/did not approve|cancel|closed/i.test(error.message)) {
      return "Google sign-in was canceled. You can try again or use email.";
    }
    throw new Error("Couldn’t open Google sign-in. Try again or use email.");
  }
  if (!redirect) return "Google sign-in ended. You can try again or use email.";
  const returned = new URL(redirect);
  const code = returned.searchParams.get("code");
  if (returned.origin !== callback.origin || returned.pathname !== callback.pathname) {
    throw new Error("Google sign-in returned to an unexpected address. Use email to sign in.");
  }
  if (!code) {
    throw new Error("Google didn’t authorize sign-in. Try another Google account or use email.");
  }
  const data = await auth.request("token?grant_type=pkce", { body: { auth_code: code, code_verifier: verifier } });
  await complete(data);
}

element("google").addEventListener("click", () => void task(withGoogle, "Waiting for Google…"));
element("toggle-password").addEventListener("click", () => setPasswordVisible(password.type === "password"));
element("toggle-reset-password").addEventListener("click", () => {
  setPasswordVisible(resetPassword.type === "password", resetPassword, element("toggle-reset-password"));
});
for (const event of ["input", "focus", "click", "keyup", "select"]) emailCode.addEventListener(event, renderCode);
emailCode.addEventListener("paste", event => {
  const pasted = event.clipboardData?.getData("text");
  if (!pasted || !/^[\d\s-]+$/.test(pasted)) return;
  const digits = pasted.replace(/\D/g, "");
  if (digits.length < 6 || digits.length > 10) return;
  event.preventDefault();
  emailCode.value = digits;
  renderCode();
});
element("switch-mode").addEventListener("click", () => {
  setMode(!creating);
  setStatus();
  (creating ? name : email).focus();
});
element("show-verification").addEventListener("click", () => { verify(email.value.trim()); setStatus(); });
element("forgot-password").addEventListener("click", () => { verify(email.value.trim(), true); setStatus(); });
element("have-reset-code").addEventListener("click", () => {
  showRecoveryFields(true);
  setStatus();
  (verifyAddress.value ? emailCode : verifyAddress).focus();
});
element("return-to-sign-in").addEventListener("click", () => {
  recoveryToken = undefined;
  emailCode.value = "";
  resetPassword.value = "";
  email.value = verifyAddress.value.trim();
  setMode(false);
  show("signed-out");
  setStatus();
  email.focus();
});
element("credentials").addEventListener("submit", event => {
  event.preventDefault();
  if (creating && !name.value.trim()) {
    setStatus("Enter your name to create an account.", true);
    name.focus();
    return;
  }
  void task(async () => {
    const address = email.value.trim();
    const credentials = { email: address, password: password.value };
    if (creating) {
      const fullName = name.value.trim();
      await eligible(address);
      let existing;
      try {
        existing = await auth.request("token?grant_type=password", { body: credentials });
      } catch (error) {
        if (error.code === "email_not_confirmed") {
          verify(address);
          return "Your account still needs email verification. Enter your code or request a new one.";
        }
        if (error.code !== "invalid_credentials") throw error;
      }
      if (existing) {
        await complete(existing);
        return "This email already has a ClaimMesh account. You’re signed in.";
      }
      const data = await auth.request("signup", { body: { ...credentials, data: { full_name: fullName } } });
      if (data.access_token) return complete(data);
      verify(address);
      return "If this address needs verification, check your inbox or spam. If it’s already verified, go back to sign in or reset your password.";
    }
    try {
      await complete(await auth.request("token?grant_type=password", { body: credentials }));
    } catch (error) {
      if (error.code !== "email_not_confirmed") throw error;
      verify(address);
      return "Verify your email before signing in. You can request a new code here.";
    }
  }, creating ? "Creating your account…" : "Signing in…");
});

element("verification").addEventListener("submit", event => {
  event.preventDefault();
  if (recovering && emailCode.disabled && !recoveryToken) {
    sendCode();
    return;
  }
  void task(async () => {
    const address = verifyAddress.value.trim();
    if (recovering) {
      if (!recoveryToken) {
        const data = await auth.request("verify", { body: { email: address, token: emailCode.value, type: "recovery" } });
        if (!data.access_token) throw new Error("Couldn’t verify the reset code. Request a new code.");
        recoveryToken = data.access_token;
        verifyAddress.readOnly = true;
        emailCode.value = "";
        emailCode.disabled = true;
        element("code-field").hidden = true;
      }
      try {
        await auth.request("user", { method: "PUT", token: recoveryToken, body: { password: resetPassword.value } });
      } catch (error) {
        if (error.status === 401 || error.code === "session_not_found") verify(address, true);
        throw error;
      }
      const token = recoveryToken;
      recoveryToken = undefined;
      await auth.request("logout?scope=local", { token }).catch(() => {});
      email.value = address;
      setMode(false);
      show("signed-out");
      password.focus();
      return "Password updated. Sign in with your new password.";
    }
    await eligible(address);
    const data = await auth.request("verify", { body: { email: address, token: emailCode.value, type: "email" } });
    await complete(data);
    emailCode.value = "";
  }, "Checking your code…");
});

function sendCode() {
  if (!verifyAddress.reportValidity()) return;
  void task(async () => {
    const address = verifyAddress.value.trim();
    if (recovering) {
      await auth.request("recover", { body: { email: address } });
      emailCode.value = "";
      renderCode();
      showRecoveryFields(true);
      emailCode.focus();
      return "If a reset code is available for this address, check your inbox and spam.";
    }
    await eligible(address);
    await auth.request("resend", { body: { email: address, type: "signup" } });
    emailCode.value = "";
    renderCode();
    emailCode.focus();
    return "If this address still needs verification, check your inbox and spam for a new code.";
  }, "Sending a new code…");
}
element("resend").addEventListener("click", sendCode);

element("sign-out").addEventListener("click", () => void task(async () => {
  await auth.signOut();
  email.value = await auth.lastEmail();
  setMode(false);
  show("signed-out");
  (email.value ? password : email).focus();
}, "Signing out…"));

if (origin && globalThis.claimMeshAuthConfig) {
  void task(async () => {
    try {
      const previousSession = await auth.readSession();
      const session = await auth.accessToken() ? await auth.readSession() : null;
      if (session) element("signed-in-email").textContent = session.email;
      else email.value = await auth.lastEmail() || previousSession?.email || "";
      show(session ? "signed-in" : "signed-out");
      if (!session && email.value) password.focus();
    } catch {
      show("signed-out");
      throw new Error("Couldn’t load your saved sign-in. Try signing in again.");
    }
  }, "Loading your account…");
  if (chrome.identity?.launchWebAuthFlow) {
    void auth.request("settings", { method: "GET" })
      .then(settings => { element("google-option").hidden = settings.external?.google === false; })
      .catch(() => { element("google-option").hidden = false; });
  }
} else {
  setStatus("Sign-in will be available after the beta is configured for deployment.");
}
