const verdictLabels = { verified: "Verified", false: "False", unverified: "Unverified" };

function node(tag, text) {
  const element = document.createElement(tag);
  if (text) element.textContent = text;
  return element;
}

export function createClaimBadge(claims) {
  const results = claims.filter(claim => Object.hasOwn(verdictLabels, claim.verdict));
  if (!results.length) return null;

  const host = node("span");
  const shadow = host.attachShadow({ mode: "open" });
  const style = node("style", `
    :host { display:inline-block; --cream:#f5f0e6; --ink:#1a1a1a; --charcoal:#4a4a47; }
    details { position:relative; overflow:visible; color:var(--ink); font:14px/1.45 system-ui,sans-serif; }
    summary { cursor:pointer; display:inline-flex; align-items:center; gap:6px; min-height:32px;
      list-style:none; border:1px solid var(--charcoal); color:var(--ink); background:var(--cream);
      border-radius:999px; padding:0 10px; font-size:12px; }
    summary::-webkit-details-marker { display:none; }
    summary:focus-visible, a:focus-visible { outline:2px solid var(--ink); outline-offset:2px; }
    .panel { position:absolute; inset-block-start:calc(100% + 5px); inset-inline-start:0; z-index:20;
      box-sizing:border-box; width:min(310px, 80vw); max-height:260px; overflow:auto; overflow-wrap:anywhere;
      border:1px solid var(--charcoal); border-radius:8px; background:var(--cream); padding:12px; }
    article + article { border-top:1px solid #bbb7ae; padding-top:10px; margin-top:10px; }
    .status { border-radius:999px; display:inline-block; padding:2px 7px; font-size:11px; line-height:1.4; font-weight:600; }
    .verified { color:#215437; background:#e1ebdf; }
    .false { color:#7c2929; background:#f2e0dc; }
    .unverified { color:var(--charcoal); background:#e8e5df; }
    .confidence { color:var(--charcoal); font-size:11px; margin-inline-start:6px; }
    p { margin:7px 0 5px; }
    a { display:block; color:var(--charcoal); text-decoration:underline; margin-top:4px; }
  `);
  const details = node("details");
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
  for (const claim of results) {
    const article = node("article");
    const confidence = node("span", `${Math.round(claim.confidence * 100)}% confidence`);
    confidence.className = "confidence";
    article.append(status(claim.verdict), confidence, node("p", claim.claim));
    for (const source of claim.sources) {
      if (!/^https?:\/\//i.test(source.url)) continue;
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
  shadow.append(style, details);
  return host;
}
