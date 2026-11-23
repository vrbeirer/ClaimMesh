(() => {
  const demo = 3.2666667;
  const verdict = 8.7333333;
  const end = 16.9333333;
  const click = 6.5333333;
  const timeline = gsap.timeline({ paused: true });

  timeline
    .fromTo('.paper-light', { opacity: 0.88 }, { opacity: 1, duration: 2.3, ease: 'sine.inOut' }, 0)
    .fromTo('.social-post', { y: 0, rotation: -5 }, { y: -9, rotation: -3.5, duration: 2.42, ease: 'sine.inOut' }, 0.18)
    .to('.social-post', { x: -62, y: 78, rotation: 0, opacity: 0, duration: 0.31, ease: 'power2.in' }, 2.9566667)
    .to('.dossier', { x: 45, rotation: 10, opacity: 0, duration: 0.31, ease: 'power2.in' }, 2.9566667)
    .set('#hook', { opacity: 0 }, demo)
    .set('#demo', { opacity: 1 }, demo)
    .fromTo('.workbench', { y: 57, scale: 0.968 }, { y: 0, scale: 1, duration: 0.62, ease: 'power4.out' }, demo)
    .fromTo('.demo-title', { y: 12 }, { y: 0, duration: 0.45, ease: 'power3.out' }, demo)
    .set('.filled', { opacity: 1 }, 4.53)
    .fromTo('.pointer', { x: 196, y: 58, opacity: 0 }, { x: 0, y: 0, opacity: 1, duration: 0.68, ease: 'power3.out' }, 5.84)
    .fromTo('.tap', { scale: 0.45, opacity: 0.75 }, { scale: 1.06, opacity: 0, duration: 0.37, ease: 'power2.out', immediateRender: false }, click)
    .to('.pointer', { scale: 0.83, duration: 0.07, repeat: 1, yoyo: true }, click)
    .set('.checking', { opacity: 1 }, click + 0.08)
    .set('.loading-progress', { opacity: 1 }, click + 0.08)
    .to('.loading-progress div', { width: '96%', duration: 2.08, ease: 'power1.inOut' }, click + 0.08)
    .to('.pointer', { x: 42, y: 44, opacity: 0, duration: 0.38, ease: 'power2.in' }, click + 0.38)
    .set('#demo', { opacity: 0 }, verdict)
    .set('#evidence', { opacity: 1 }, verdict)
    .fromTo('.result', { scale: 1.052, x: 14 }, { scale: 1, x: 0, duration: 0.76, ease: 'power4.out' }, verdict)
    .fromTo('.source-a', { scaleX: 0 }, { scaleX: 1, duration: 0.48, ease: 'power3.out' }, 10.37)
    .fromTo('.source-b', { scaleX: 0 }, { scaleX: 1, duration: 0.48, ease: 'power3.out' }, 12.02)
    .fromTo('.field-note', { y: 13, opacity: 0 }, { y: 0, opacity: 1, duration: 0.48, ease: 'power3.out' }, 12.09)
    .set('#evidence', { opacity: 0 }, end)
    .set('#end', { opacity: 1 }, end)
    .fromTo('.end-stack', { scale: 1.1, y: 18 }, { scale: 1, y: 0, duration: 0.71, ease: 'power4.out' }, end)
    .fromTo('.end-copy', { y: 17 }, { y: 0, duration: 0.68, ease: 'power4.out' }, end + 0.04)
    .to('.paper-light', { opacity: 0.88, duration: 1.2, ease: 'sine.inOut' }, 19.8);

  window.__timelines = window.__timelines || {};
  window.__timelines.claimmesh = timeline;
})();
