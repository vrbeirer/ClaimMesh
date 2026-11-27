globalThis.claimMeshBadge = (() => {
  const verdictLabels = { verified: "Verified", false: "False", unverified: "Unverified" };

  function node(tag, text) {
    const element = document.createElement(tag);
    if (text) element.textContent = text;
    return element;
  }

  function aperture() {
    const namespace = "http://www.w3.org/2000/svg";
    const svg = document.createElementNS(namespace, "svg");
    const ring = document.createElementNS(namespace, "circle");
    const blades = document.createElementNS(namespace, "path");
    svg.setAttribute("viewBox", "0 0 24 24");
    svg.setAttribute("aria-hidden", "true");
    ring.setAttribute("cx", "12");
    ring.setAttribute("cy", "12");
    ring.setAttribute("r", "10");
    blades.setAttribute("d", "m14.31 8 5.74 9.94M9.69 8h11.48M7.38 12l5.74-9.94M9.69 16l3.95 6.06M14.31 16H2.83M16.62 12l-5.74 9.94");
    svg.append(ring, blades);
    return svg;
  }

  function badgeSurface() {
    const host = node("span");
    const shadow = host.attachShadow({ mode: "open" });
    const style = node("style", `
      :host { display:block; margin:4px 8px 6px; color:var(--ink); font:14px/1.45 system-ui,sans-serif;
        --cream:#f5f0e6; --ink:#1a1a1a; --charcoal:#4a4a47; }
      details { position:relative; overflow:visible; }
      summary, .notice { box-sizing:border-box; display:inline-flex; align-items:center; gap:6px; min-height:32px;
        list-style:none; border:1px solid var(--charcoal); color:var(--ink); background:var(--cream);
        border-radius:999px; padding:0 10px; font:12px/1.4 system-ui,sans-serif; }
      summary, button.notice { cursor:pointer; }
      summary svg, .notice svg { width:16px; height:16px; flex:none; fill:none; stroke:currentColor;
        stroke-width:1.8; stroke-linecap:round; stroke-linejoin:round; }
      summary::-webkit-details-marker { display:none; }
      summary:focus-visible, button:focus-visible, a:focus-visible {
        outline:2px solid var(--ink); outline-offset:2px; box-shadow:0 0 0 5px var(--cream); }
      .panel { margin-top:5px; color:var(--ink);
        box-sizing:border-box; width:min(310px, 80vw); max-height:260px; overflow:auto; overflow-wrap:anywhere;
        border:1px solid var(--charcoal); border-radius:8px; background:var(--cream); padding:12px; }
      :host(.popup-result) { margin:0; }
      :host(.popup-result) .panel { width:100%; max-height:none; }
      article + article { border-top:1px solid #bbb7ae; padding-top:10px; margin-top:10px; }
      .status { border-radius:999px; display:inline-block; padding:2px 7px; font-size:11px; line-height:1.4; font-weight:600; }
      .verified { color:#215437; background:#e1ebdf; }
      .false { color:#7c2929; background:#f2e0dc; }
      .unverified { color:var(--charcoal); background:#e8e5df; }
      .confidence { color:var(--charcoal); font-size:11px; margin-inline-start:6px; }
      p { margin:7px 0 5px; }
      .explanation { max-width:40ch; color:var(--charcoal); font-size:12px; }
      a { display:block; color:var(--charcoal); text-decoration:underline; margin-top:4px; }
    `);
    shadow.append(style);
    return { host, shadow };
  }

  function createNotice(text, action, explanation, plain = false) {
    const { host, shadow } = badgeSurface();
    const notice = node(action ? "button" : "span", text);
    notice.className = plain ? "explanation" : "notice";
    if (!plain) notice.prepend(aperture());
    if (action) {
      notice.type = "button";
      notice.addEventListener("click", event => {
        if (event.isTrusted) action();
      });
    } else {
      notice.setAttribute("role", "status");
    }
    shadow.append(notice);
    if (explanation) {
      const message = node("p", explanation);
      message.className = "explanation";
      message.id = "claimmesh-explanation";
      notice.setAttribute("aria-describedby", message.id);
      shadow.append(message);
    }
    return host;
  }

  function createClaimBadge(claims, { expanded = false, notice, onContinue } = {}) {
    const results = claims.filter(claim => claim && Object.hasOwn(verdictLabels, claim.verdict) &&
      typeof claim.claim === "string" && Number.isFinite(claim.confidence) && Array.isArray(claim.sources));
    if (!results.length) return null;

    const { host, shadow } = badgeSurface();
    const details = node("details");
    if (expanded) {
      host.className = "popup-result";
      details.open = true;
    }
    const summary = node("summary");
    const panel = node("div");
    panel.className = "panel";

    function status(verdict) {
      const label = node("span", verdictLabels[verdict]);
      label.className = `status ${verdict}`;
      return label;
    }

    if (results.length === 1) {
      summary.append(status(results[0].verdict), node("span", `${Math.round(results[0].confidence * 100)}%`));
    } else {
      summary.textContent = `${results.length} claims checked`;
    }
    summary.prepend(aperture());
    for (const claim of results) {
      const article = node("article");
      const confidence = node("span", `${Math.round(claim.confidence * 100)}% confidence`);
      confidence.className = "confidence";
      article.append(status(claim.verdict), confidence, node("p", claim.claim));
      for (const source of claim.sources) {
        if (typeof source?.url !== "string" || !/^https?:\/\//i.test(source.url)) continue;
        const link = node("a", source.title);
        link.href = source.url;
        link.target = "_blank";
        link.rel = "noopener noreferrer";
        article.append(link);
      }
      panel.append(article);
    }
    details.addEventListener("keydown", event => {
      if (event.key === "Escape" && details.open) {
        details.open = false;
        summary.focus();
      }
    });
    details.append(summary, panel);
    shadow.append(details);
    if (typeof notice === "string") {
      const message = node("p", notice);
      message.className = "explanation";
      shadow.append(message);
    }
    if (onContinue) {
      const button = node("button", "Continue check");
      button.type = "button";
      button.className = "notice";
      button.addEventListener("click", event => {
        if (event.isTrusted) onContinue();
      });
      shadow.append(button);
    }
    return host;
  }

  return { createClaimBadge, createNotice };
})();
