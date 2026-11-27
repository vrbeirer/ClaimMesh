try {
  if (localStorage.getItem('claimmesh-theme') === 'dark') {
    document.documentElement.classList.add('dark')
    document.querySelector('meta[name="theme-color"]').content = '#1a1a1a'
  }
} catch {
  // Storage can be unavailable, including when Chrome blocks it by policy.
}
