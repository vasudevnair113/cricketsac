(() => {
  const host = document.getElementById('sac-ball');
  if (!host) return;
  let loading = false;
  let onscreen = false;
  async function load() {
    if (loading || !onscreen || document.hidden) return;
    loading = true;
    visibility.disconnect(); document.removeEventListener('visibilitychange',load);
    // Prepare during the intro so the first visible brand is the actual 3D ball.
    // There is deliberately no image placeholder or old-logo fallback.
    try {
      const {mountBrandBall} = await import('/assets/brand/brand-ball.js');
      await mountBrandBall(host);
    } catch(error) { host.dataset.state = 'unavailable'; host.tabIndex = -1; }
  }
  const visibility = new IntersectionObserver(entries => { onscreen = entries[0].isIntersecting; load(); });
  visibility.observe(host);
  document.addEventListener('visibilitychange',load);
})();
