globalThis.claimMeshCheck = function check(message, signal) {
  return new Promise(resolve => {
    if (signal?.aborted) {
      resolve(null);
      return;
    }
    let port;
    try {
      port = chrome.runtime.connect({ name: "claimmesh:check" });
    } catch (error) {
      resolve(staleContext(error.message) ? { refresh: true }
        : { error: "Couldn’t start ClaimMesh. Try again." });
      return;
    }

    const heartbeat = setInterval(() => send({ type: "ping" }), 15000);
    const timeout = setTimeout(() => finish({
      error: "This check took longer than two minutes. Try a shorter excerpt.",
    }), 125000);

    function finish(result) {
      clearInterval(heartbeat);
      clearTimeout(timeout);
      port.onDisconnect.removeListener(disconnected);
      signal?.removeEventListener("abort", cancelled);
      resolve(result);
      port.disconnect();
    }

    function cancelled() {
      finish(null);
    }

    function disconnected() {
      // Reading lastError also consumes Chrome's diagnostic for a closed port.
      const message = chrome.runtime?.lastError?.message;
      finish(staleContext(message)
        ? { refresh: true }
        : { error: "The connection to ClaimMesh ended before a verdict arrived. Try again." });
    }

    function staleContext(message) {
      return !chrome.runtime?.id || /context invalidated/i.test(message ?? "");
    }

    function send(packet) {
      try {
        port.postMessage(packet);
      } catch {
        disconnected();
      }
    }

    port.onMessage.addListener(finish);
    port.onDisconnect.addListener(disconnected);
    signal?.addEventListener("abort", cancelled, { once: true });
    send({ ...message, type: "check" });
  });
};
