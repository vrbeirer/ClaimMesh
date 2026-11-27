# ClaimMesh — Design

## Web app

The landing page is the checker. Put post text and public post links in the hero tool, with results beside the form on desktop and below it on narrow screens. Render claim text, a labeled verdict, confidence and cited links. Show loading, empty and error states beside the action.

Use cream `#F5F0E6`, ink `#1A1A1A` and charcoal `#4A4A47`. Controls use outlines or underlines, including a flat bordered platform selector. Green, red and gray badges communicate verified, false and unverified verdicts. The supplied blue Uiverse loader retains its original colors. The requested hero face is Burntilldead's Purgatory and requires a licensed webfont file. Use the requested Qwigley fallback for the title. Use Spectral for body and controls. IBM Plex Mono serves small data labels. The favicon uses the header aperture on a transparent background.

Use a compact case folder beside the title. Hovering or activating it fans out five illustrated avatars from the VengeanceUI Ravi folder preview and reveals a celebratory caption. Each process step fades and rises in sequence as its row scrolls into view. The checker contains a ten-case evaluation picker. While a check runs, the verdict panel shows the credited Uiverse striped bar and text status. Respect reduced motion for the hero, loader, reveal and Lenis scrolling. Below the process, use VengeanceUI-inspired cards with a soft wash, halftone details, and inset icon tiles. Order them Verified (green), Unverified (neutral), and False (red). The loader repeats its original fill and stripe animations while the request is pending.

Use the same cream, ink and charcoal tokens in the extension badge and panel. Keep the verdict colors, native disclosure behavior, system fonts and motion-free styling.

The web navigation places a Magic UI theme toggle beside How it works. It saves the light or dark preference and uses a circular reveal when motion is enabled. Use the cream and ink palette in light mode and reverse their roles in dark mode. Leave generous gaps around the process, demo and evidence sections. Center the demo heading and use Magic UI to underline “a post” in orange and highlight “claim to verdict” in blue, following the supplied reference. Only the Verdict panel’s border pulses, three times in green for Verified or red for False. For mixed results, False takes priority. Unverified alone leaves the border still. Disable the pulse when reduced motion is enabled.

## What needs designing
This is a Chrome extension badge + expandable panel that gets injected into someone else's page (LinkedIn or Twitter/X feed). The design challenge is narrow but real: it has to look intentional and clean sitting inside a feed it doesn't control, not like a browser-extension afterthought.

## UI requirements
1. **Inline badge**: small, unobtrusive element placed near each post that had a checkable claim. Color-coded:
   - Green = Verified
   - Red = False
   - Gray = Unverified
   No badge at all if the Extractor found no checkable claims — don't clutter posts that don't need it.
2. **Expandable panel**: clicking the badge opens a small panel (popover or inline expansion, your call based on what looks best against LinkedIn/Twitter's actual layout) showing:
   - The claim(s) that were checked
   - Verdict + confidence score
   - Sources used (clickable links)
3. **Must not break the host page's layout.** Inject carefully, use scoped styles (shadow DOM is worth considering here specifically to avoid LinkedIn/Twitter's CSS bleeding into the badge or vice versa).
4. **Dark mode aware**: both platforms support dark mode, the badge should look right in both.
5. **Fast perceived performance**: show a lightweight loading state on the badge while the backend pipeline runs (this can take a few seconds), don't leave a dead gap.

## Frontend/design skills — pick the best one, don't install all of them
The user has flagged these candidate skills:
- https://github.com/garrytan/gstack
- https://github.com/dickwu/apple-design-skill
- https://github.com/Leonxlnx/taste-skill
- https://github.com/emilkowalski/skills
- https://github.com/pbakaus/impeccable
- https://github.com/nextlevelbuilder/ui-ux-pro-max-skill

**Instructions:**
1. Check `SKILLS.md` for how to verify each one installs/works in this environment (Codex CLI).
2. Of the ones that actually work, pick the single best fit for *this specific UI problem*: a small injected badge/panel component, not a full web app, full landing page, or native mobile app. A skill oriented purely around native iOS/Apple HIG design (e.g. apple-design-skill) is probably the wrong fit unless it also covers general web component polish — check before assuming either way.
3. You do not need to use more than one. If two are both viable and genuinely complementary (e.g. one for general UI polish/slop detection, one for interaction/motion), it's fine to use two, but justify it in one line rather than defaulting to using all of them.
4. If none of them are a good fit for a browser-extension-injected component specifically, say so and build the badge/panel using sound general UI principles instead (clear hierarchy, restrained color use, enough contrast, no layout shift) — don't force a mismatched skill just because it was on the list.

## Visual direction (if no skill strongly dictates otherwise)
- Use the Apple Design skill as the primary design reference for the extension. Show the verdict and confidence in a compact system-font disclosure button. Open the checked claims and sources in an anchored panel with a legible surface in both feed themes. Preserve keyboard focus and give each verdict a text label alongside its color.
- Minimal, not flashy. The badge is a trust signal — it should feel calm and credible, not like a sales popup.
- One accent color per verdict state (green/red/gray) is enough. Don't over-decorate.
- System font stack or whatever the chosen design skill recommends — don't hand-pick a display font for a tiny inline badge.
- Confidence score can be a simple percentage or a subtle bar, not a flashy gauge.

## Explicitly avoid
- Anything that looks like an ad or a sponsored-content card — this needs to read as neutral tooling, not promotional.
- Heavy animation. A subtle fade-in for the badge and panel is enough.
- Anything that requires external image assets hosted on a CDN the free-tier backend doesn't control.
