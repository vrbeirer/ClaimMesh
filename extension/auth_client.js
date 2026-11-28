globalThis.claimMeshAuth = (() => {
  const config = globalThis.claimMeshAuthConfig;
  const storageKey = "betaSession";
  const lastEmailKey = "betaLastEmail";
  let refreshing;

  async function request(path, { method = "POST", body, token } = {}) {
    const response = await fetch(`${config.origin}/auth/v1/${path}`, {
      method,
      headers: { apikey: config.key, "Content-Type": "application/json",
        ...(token ? { Authorization: `Bearer ${token}` } : {}) },
      body: body ? JSON.stringify(body) : undefined,
      cache: "no-store",
      credentials: "omit",
      redirect: "error",
      signal: AbortSignal.timeout(15000),
    });
    const data = await response.json().catch(() => ({}));
    if (!response.ok) {
      const error = new Error("The sign-in service could not complete your request.");
      error.status = response.status;
      error.code = data.error_code ?? data.code;
      throw error;
    }
    return data;
  }

  async function readSession() {
    const { [storageKey]: session } = await chrome.storage.local.get(storageKey);
    return session;
  }

  async function lastEmail() {
    const { [lastEmailKey]: email } = await chrome.storage.local.get(lastEmailKey);
    return email || "";
  }

  async function saveSession(data) {
    if (!data.access_token || !data.refresh_token || !data.user?.email || !data.user?.email_confirmed_at) {
      throw new Error("Verify your email address before signing in.");
    }
    await chrome.storage.local.setAccessLevel({ accessLevel: "TRUSTED_CONTEXTS" });
    await chrome.storage.local.set({ [lastEmailKey]: data.user.email, [storageKey]: {
      accessToken: data.access_token,
      refreshToken: data.refresh_token,
      expiresAt: Date.now() + 1000 * (Number(data.expires_in) || 0),
      email: data.user.email,
    } });
  }

  async function refresh(session) {
    try {
      const data = await request("token?grant_type=refresh_token", { body: { refresh_token: session.refreshToken } });
      if ((await readSession())?.refreshToken !== session.refreshToken) return null;
      await saveSession(data);
      return data.access_token;
    } catch (error) {
      if (error.status === 400 || error.status === 401) {
        if ((await readSession())?.refreshToken === session.refreshToken) await chrome.storage.local.remove(storageKey);
        return null;
      }
      throw error;
    }
  }

  async function accessToken() {
    const session = await readSession();
    if (!session) return null;
    if (Date.now() + 30000 < session.expiresAt) return session.accessToken;
    refreshing ??= refresh(session).finally(() => { refreshing = undefined; });
    return refreshing;
  }

  async function signOut() {
    const session = await readSession();
    if (session?.email) await chrome.storage.local.set({ [lastEmailKey]: session.email });
    await chrome.storage.local.remove(storageKey);
    if (session) await request("logout?scope=local", { token: session.accessToken }).catch(() => {});
  }

  return { request, readSession, lastEmail, saveSession, accessToken, signOut };
})();
