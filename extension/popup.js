const feedStatus = document.getElementById("feed-status");
const form = document.getElementById("checker");
const postText = document.getElementById("post-text");
const platform = document.getElementById("platform");
const submit = form.querySelector("button");
const checkStatus = document.getElementById("check-status");
const result = document.getElementById("check-result");

if (globalThis.claimMeshBetaOrigin !== null) {
  const access = document.getElementById("beta-access");
  const message = document.getElementById("account-status");
  const button = document.getElementById("open-account");
  access.hidden = false;
  form.hidden = true;
  button.disabled = !globalThis.claimMeshBetaOrigin;
  message.textContent = button.disabled ? "This preview needs the deployed ClaimMesh and sign-in URLs."
    : "Sign in to check posts with ClaimMesh.";
  button.addEventListener("click", () => {
    void chrome.tabs.create({ url: chrome.runtime.getURL("auth.html") });
  });
  if (!button.disabled) {
    async function updateAccount() {
      const session = await claimMeshAuth.readSession();
      form.hidden = !session;
      button.textContent = session ? "Manage account" : "Sign in";
      message.textContent = session ? `Signed in as ${session.email}` : "Sign in to check posts with ClaimMesh.";
    }
    void updateAccount();
    chrome.storage.onChanged.addListener((changes, area) => {
      if (area === "local" && changes.betaSession) void updateAccount();
    });
  }
}

form.addEventListener("submit", async event => {
  event.preventDefault();
  if (submit.disabled) return;
  const text = postText.value.trim();
  if (!text) {
    checkStatus.textContent = "Paste some post text first.";
    postText.focus();
    return;
  }
  submit.disabled = true;
  postText.readOnly = true;
  platform.disabled = true;
  checkStatus.textContent = "Checking claims and sources…";
  result.replaceChildren();
  try {
    const response = await claimMeshCheck({ text, source: platform.value });
    if (!Array.isArray(response?.claims)) {
      checkStatus.textContent = response.refresh ? "Close and reopen the ClaimMesh popup." : response.error;
      return;
    }
    const badge = claimMeshBadge.createClaimBadge(response.claims, { expanded: true });
    if (!badge) {
      checkStatus.textContent = "No checkable claims found in this text.";
      return;
    }
    checkStatus.textContent = response.notice ?? "Check complete";
    result.replaceChildren(badge);
  } finally {
    submit.disabled = false;
    postText.readOnly = false;
    platform.disabled = false;
  }
});

async function updateStatus() {
  let status;
  try {
    const [tab] = await chrome.tabs.query({ active: true, currentWindow: true });
    if (tab?.id !== undefined) {
      status = await chrome.tabs.sendMessage(tab.id, { type: "claimmesh:status" });
    }
  } catch {
    // Chrome cannot reach the content script until a supported tab has loaded it.
  }
  const text = status || "Open a LinkedIn or X feed. If it is already open, refresh that tab.";
  if (feedStatus.textContent !== text) feedStatus.textContent = text;
  setTimeout(updateStatus, 750);
}

void updateStatus();
