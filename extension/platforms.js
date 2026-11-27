globalThis.claimMeshPlatforms = (() => {
  const linkedinHosts = new Set(["linkedin.com", "www.linkedin.com"]);
  const twitterHosts = new Set(["x.com", "www.x.com", "twitter.com", "www.twitter.com"]);
  const publicLinkedinPost = 'main#main-content .details > section > article:has(> .attributed-text-segment-list__container)';
  const postSelectors = {
    linkedin: '[data-testid="mainFeed"] [role="listitem"], .feed-shared-update-v2, [data-view-name="feed-full-update"], [data-urn^="urn:li:activity:"], ' + publicLinkedinPost,
    twitter: 'main article[data-testid="tweet"]',
  };
  const textSelectors = {
    linkedin: '[data-testid="expandable-text-box"], .feed-shared-update-v2__description, .update-components-update-v2__commentary, [data-test-id="main-feed-activity-card__commentary"], p.attributed-text-segment-list__content:not(.comment__text)',
    twitter: '[data-testid="tweetText"]',
  };

  function platformFor(url) {
    if (url.protocol !== "https:") return null;
    if (linkedinHosts.has(url.hostname)) return "linkedin";
    if (twitterHosts.has(url.hostname)) return "twitter";
    return null;
  }

  function sourceFor(url) {
    const platform = platformFor(url);
    if (platform === "linkedin" && /^\/(?:feed|posts|in\/[^/]+\/recent-activity|company\/[^/]+\/posts|search\/results\/content)(\/|$)/.test(url.pathname)) return platform;
    if (platform === "twitter" && !/^\/(messages|i\/chat|compose)(\/|$)/.test(url.pathname)) return platform;
    return null;
  }

  function postUrl(value, source) {
    let url;
    try {
      url = new URL(value);
    } catch {
      return undefined;
    }
    if (sourceFor(url) !== source || url.username || url.password || url.port) return undefined;
    const validPath = source === "linkedin"
      ? /^\/(feed\/update\/urn:li:(activity|share):\d+|posts\/[^/]+)\/?$/
      : /^\/(?:[^/]+|i\/web)\/status\/\d+\/?$/;
    if (!validPath.test(url.pathname)) return undefined;
    return url.origin + url.pathname;
  }

  function readPost(post, source) {
    const selector = postSelectors[source];
    if (post.closest('[role="dialog"], [aria-hidden="true"]')) return null;
    const body = [...post.querySelectorAll(textSelectors[source])].find(element =>
      element.closest(selector) === post &&
      !element.closest('[role="link"], [aria-hidden="true"]') &&
      element.checkVisibility({ visibilityProperty: true, opacityProperty: true })
    );
    const text = body?.innerText.trim();
    if (!text) return null;
    const disclosureSelector = source === "linkedin"
      ? '.feed-shared-inline-show-more-text__see-more-less-toggle, [data-testid="expandable-text-button"], [data-view-name="feed-expandable-text-button"], .see-more'
      : '[data-testid="tweet-text-show-more-link"]';
    const disclosure = [...post.querySelectorAll(disclosureSelector)].find(element =>
      element.closest(selector) === post && element.checkVisibility() &&
      element.getAttribute("aria-expanded") !== "true" &&
      (source === "twitter" || /^(?:…|\.\.\.)?\s*(?:see |show )?more(?:\s+of .+)?$/i
        .test((element.getAttribute("aria-label") || element.innerText).trim()))
    );

    let url;
    if (source === "linkedin") {
      const urn = post.getAttribute("data-urn") ?? post.getAttribute("data-id");
      if (/^urn:li:(?:activity|share):\d+$/.test(urn)) url = `https://www.linkedin.com/feed/update/${urn}/`;
      else if (post.matches(publicLinkedinPost)) url = postUrl(location.href, source);
    } else {
      const timestamp = [...post.querySelectorAll("a[href] time")].find(element =>
        element.closest(selector) === post && !element.closest('[role="link"]')
      );
      url = postUrl(timestamp?.closest("a").href, source);
    }
    return { text, url, body, collapsed: Boolean(disclosure) };
  }

  return { platformFor, sourceFor, postSelectors, postUrl, readPost };
})();
