(() => {
  const { platformFor, sourceFor, postSelectors, readPost } = claimMeshPlatforms;
  const { createClaimBadge, createNotice } = claimMeshBadge;
  const source = platformFor(new URL(location.href));
  if (!source) return;

  const posts = new Map();
  let activeCheck;
  let lastResult;
  let scanTimer;

  function placeBadge(state) {
    if (source === "linkedin") {
      if (state.data.body.nextElementSibling !== state.badge) state.data.body.after(state.badge);
    } else if (state.badge.parentNode !== state.post) {
      state.post.append(state.badge);
    }
  }

  function show(state, badge) {
    state.badge?.remove();
    state.badge = badge;
    if (badge) placeBadge(state);
  }

  function offerCheck(state, label, explanation) {
    if (state.badge) return;
    if (state.data.collapsed) {
      show(state, createNotice("Expand the post to check all its text.", null, null, true));
      return;
    }
    show(state, createNotice(label, () => {
      if (!activeCheck) void check(state);
    }, explanation));
  }

  function matchesPost(data, original) {
    return data?.text === original.text && data.url === original.url && data.collapsed === original.collapsed;
  }

  async function check(state) {
    if (sourceFor(new URL(location.href)) !== source || posts.get(state.post) !== state) return;
    const current = readPost(state.post, source);
    if (!matchesPost(current, state.data) || current.collapsed) return;
    if (current.text.length > 12000) {
      lastResult = "This post exceeds 12,000 characters. Paste a shorter excerpt in the ClaimMesh popup.";
      show(state, createNotice(lastResult, null, null, true));
      return;
    }
    const controller = new AbortController();
    activeCheck = { state, controller, route: location.pathname };
    state.checked = true;
    show(state, createNotice("Checking with ClaimMesh…"));
    const { text, url } = current;
    let response;
    try {
      response = await claimMeshCheck({ text, source, url }, controller.signal);
    } finally {
      activeCheck = undefined;
    }
    const latest = state.post.isConnected && readPost(state.post, source);
    if (!controller.signal.aborted && posts.get(state.post) === state &&
        matchesPost(latest, current) && sourceFor(new URL(location.href)) === source) {
      if (Array.isArray(response?.claims)) {
        const onContinue = response.notice ? () => {
          if (!activeCheck) void check(state);
        } : undefined;
        const badge = createClaimBadge(response.claims, { notice: response.notice, onContinue });
        lastResult = response.notice ?? (badge ? "Open the badge below the checked post to see its verdict." :
          "No checkable text claims found.");
        show(state, badge ?? createNotice(lastResult, null, null, true));
      } else if (response.refresh) {
        lastResult = "ClaimMesh was reloaded. Refresh this tab to reconnect.";
        show(state, createNotice("Refresh tab", () => location.reload(), lastResult));
      } else {
        lastResult = response.error;
        show(state, null);
        offerCheck(state, "Retry ClaimMesh", lastResult);
      }
    }
    checkVisible();
  }

  function checkVisible() {
    if (activeCheck || document.hidden || sourceFor(new URL(location.href)) !== source) return;
    for (const state of posts.values()) {
      if (!state.visible || state.checked || !state.post.isConnected) continue;
      offerCheck(state, "Check with ClaimMesh");
    }
  }

  const visibility = new IntersectionObserver(entries => {
    for (const entry of entries) {
      const state = posts.get(entry.target);
      if (state) state.visible = entry.isIntersecting;
    }
    checkVisible();
  });

  function removeState(state) {
    if (activeCheck?.state === state) activeCheck.controller.abort();
    visibility.unobserve(state.post);
    show(state, null);
    posts.delete(state.post);
  }

  function scan() {
    scanTimer = undefined;
    const allowed = sourceFor(new URL(location.href)) === source;
    for (const state of posts.values()) {
      const routedAway = activeCheck?.state === state && activeCheck.route !== location.pathname;
      if (!allowed || routedAway || !state.post.isConnected || !state.post.matches(postSelectors[source])) removeState(state);
    }
    if (!allowed) return;
    for (const post of document.querySelectorAll(postSelectors[source])) {
      const data = readPost(post, source);
      const old = posts.get(post);
      if (old && matchesPost(data, old.data)) {
        old.data = data;
        if (old.badge) placeBadge(old);
        continue;
      }
      if (old) removeState(old);
      if (!data) continue;
      posts.set(post, { post, data, visible: false, checked: false, badge: null });
      visibility.observe(post);
    }
    checkVisible();
  }

  function scheduleScan() {
    if (scanTimer === undefined) scanTimer = setTimeout(scan, 120);
  }
  new MutationObserver(scheduleScan).observe(document.body, {
    childList: true,
    subtree: true,
    characterData: true,
    attributes: true,
    attributeFilter: ["aria-hidden", "aria-expanded", "data-testid", "data-urn", "data-id", "role"],
  });
  window.navigation?.addEventListener("currententrychange", scheduleScan);
  document.addEventListener("visibilitychange", checkVisible);
  chrome.runtime.onMessage.addListener((message, sender, respond) => {
    if (message?.type !== "claimmesh:status" || sender.id !== chrome.runtime.id) return;
    if (sourceFor(new URL(location.href)) !== source) {
      respond("Open a LinkedIn or X feed to check posts.");
    } else if (activeCheck) {
      respond("Checking a post now…");
    } else if (!posts.size) {
      respond("No post text detected on this page yet. Scroll to a post with text.");
    } else {
      respond(lastResult ?? "Click Check with ClaimMesh below a post to check it.");
    }
  });
  scan();
})();
