importScripts("platforms.js", "beta_config.js", "auth_client.js");

const betaOrigin = globalThis.claimMeshBetaOrigin;
const beta = betaOrigin !== null;
const CHECK_URL = beta ? `${betaOrigin}/beta/check` : "http://127.0.0.1:8000/check?stream=true";
const MAX_ACTIVE_CHECKS = 2;
let activeChecks = 0;

if (beta && globalThis.claimMeshAuthConfig) {
  void chrome.storage.local.setAccessLevel({ accessLevel: "TRUSTED_CONTEXTS" }).catch(() => {});
}

function senderContext(sender) {
  if (sender?.id !== chrome.runtime.id) return null;
  if (sender.url === chrome.runtime.getURL("popup.html")) return { popup: true };
  if (sender.frameId !== 0) return null;
  // Chrome's sender metadata identifies the document. LinkedIn can change
  // its route within that document, so the content script checks the live route.
  const origin = URL.parse(sender.origin ?? sender.url);
  const source = origin && claimMeshPlatforms.platformFor(origin);
  return source ? { source } : null;
}

function validateCheck(message, context) {
  if (!context) return { error: "ClaimMesh couldn’t connect to this tab. Use the toolbar popup or reopen the post." };
  const source = context.popup ? message.source : context.source;
  if (!["linkedin", "twitter"].includes(source) || message.source !== source) {
    return { error: "Choose LinkedIn or X to check this text." };
  }
  const text = typeof message.text === "string" ? message.text.trim() : "";
  if (!text || text.length > 12000) return { error: "Post text must contain between 1 and 12,000 characters." };
  return { payload: { text, source, url: context.popup ? undefined : claimMeshPlatforms.postUrl(message.url, source) } };
}

async function checkPost(payload, signal) {
  if (activeChecks >= MAX_ACTIVE_CHECKS) return { error: "Two checks are already running. Try again when one finishes." };
  activeChecks++;
  try {
    const headers = { "Content-Type": "application/json" };
    if (beta) {
      if (!betaOrigin) return { error: "This preview needs to be packaged with the ClaimMesh server URL." };
      const token = await claimMeshAuth.accessToken();
      if (!token) return { error: "Sign in to ClaimMesh from the extension popup to check a post." };
      headers.Authorization = `Bearer ${token}`;
    }
    const response = await fetch(CHECK_URL, {
      method: "POST",
      headers,
      body: JSON.stringify(payload),
      credentials: "omit",
      redirect: "error",
      signal: AbortSignal.any([signal, AbortSignal.timeout(120000)]),
    });
    if (response.status === 422 || (beta && [401, 403, 429].includes(response.status))) {
      const body = await response.json().catch(() => null);
      if (typeof body?.detail === "string") return { error: body.detail };
      if (response.status === 401 || response.status === 403) return { error: "Sign in with a verified email address to check a post." };
      if (response.status === 429) return { error: "Your extension check limit is reached. Try again later." };
      return { error: "There’s no readable post text to check." };
    }
    if (!response.ok) return { error: "The ClaimMesh server returned an error. Try again shortly." };
    const result = await response.json();
    if (typeof result.error === "string") return { error: result.error };
    if (!Array.isArray(result.claims)) return { error: "The ClaimMesh server returned an invalid verdict." };
    return { claims: result.claims, notice: result.notice };
  } catch (error) {
    if (error.name === "TimeoutError") return { error: "This check took longer than two minutes. Try a shorter excerpt." };
    return { error: beta ? "Couldn’t reach the ClaimMesh server. Try again shortly." :
      "Couldn’t reach the local backend. Make sure ClaimMesh is running on port 8000." };
  } finally {
    activeChecks--;
  }
}

chrome.runtime.onConnect.addListener(port => {
  if (port.name !== "claimmesh:check") return;
  const context = senderContext(port.sender);
  const connection = new AbortController();
  port.onDisconnect.addListener(() => connection.abort());
  let started = false;
  port.onMessage.addListener(async message => {
    if (message?.type !== "check" || started) return;
    started = true;
    const { payload, error } = validateCheck(message, context);
    const result = payload ? await checkPost(payload, connection.signal) : { error };
    if (!connection.signal.aborted) port.postMessage(result);
  });
});
