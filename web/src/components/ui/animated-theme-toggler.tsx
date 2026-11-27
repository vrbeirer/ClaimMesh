// Adapted from Magic UI's Animated Theme Toggler. See LICENSE.magic-ui.md.
import { useRef, useState } from 'react'
import { flushSync } from 'react-dom'
import { Moon, Sun } from 'lucide-react'

export function AnimatedThemeToggler() {
  const root = document.documentElement
  const [dark, setDark] = useState(() => root.classList.contains('dark'))
  const transitioning = useRef(false)

  function toggle(button: HTMLButtonElement) {
    if (transitioning.current) return
    const next = !dark
    const applyTheme = () => {
      root.classList.toggle('dark', next)
      setDark(next)
      try { localStorage.setItem('claimmesh-theme', next ? 'dark' : 'light') } catch { /* Storage is optional. */ }
      document.querySelector('meta[name="theme-color"]')?.setAttribute('content', next ? '#1a1a1a' : '#f5f0e6')
    }
    if (!document.startViewTransition || matchMedia('(prefers-reduced-motion: reduce)').matches) {
      applyTheme()
      return
    }

    const { left, top, width, height } = button.getBoundingClientRect()
    const x = left + width / 2
    const y = top + height / 2
    const viewportWidth = window.innerWidth
    const viewportHeight = window.innerHeight
    const radius = Math.hypot(Math.max(x, viewportWidth - x), Math.max(y, viewportHeight - y))
    const center = `${x / viewportWidth * 100}% ${y / viewportHeight * 100}%`
    const size = radius / (Math.hypot(viewportWidth, viewportHeight) / Math.SQRT2) * 100
    const from = `circle(0% at ${center})`
    const to = `circle(${size}% at ${center})`
    transitioning.current = true
    root.dataset.themeTransition = 'active'
    root.style.setProperty('--theme-reveal-from', from)
    const transition = document.startViewTransition(() => flushSync(applyTheme))
    transition.ready.then(() => {
      root.animate({ clipPath: [from, to] }, {
        duration: 380, easing: 'cubic-bezier(.22, 1, .36, 1)', fill: 'forwards',
        pseudoElement: '::view-transition-new(root)',
      })
    }).catch(() => {})
    const cleanUp = () => {
      delete root.dataset.themeTransition
      root.style.removeProperty('--theme-reveal-from')
      transitioning.current = false
    }
    transition.finished.then(cleanUp, cleanUp)
  }

  return (
    <button type="button" className="theme-toggle" aria-label={dark ? 'Switch to light mode' : 'Switch to dark mode'}
      onClick={event => toggle(event.currentTarget)}>
      {dark ? <Sun size={18} aria-hidden="true" /> : <Moon size={18} aria-hidden="true" />}
    </button>
  )
}
