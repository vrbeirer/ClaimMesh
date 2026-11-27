// Adapted from Magic UI's Highlighter. See LICENSE.magic-ui.md.
import { useEffect, useRef, useState, type ReactNode } from 'react'

export function Highlighter({ children, action }: {
  children: ReactNode
  action: 'underline' | 'highlight'
}) {
  const anchor = useRef<HTMLSpanElement>(null)
  const [drawn, setDrawn] = useState(false)

  useEffect(() => {
    const element = anchor.current
    if (!element) return
    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting) return
      setDrawn(true)
      observer.disconnect()
    })
    observer.observe(element)
    return () => observer.disconnect()
  }, [])

  return <span ref={anchor} className="highlighted-text" data-action={action} data-drawn={drawn}>{children}</span>
}
