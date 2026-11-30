import { useEffect, useRef } from 'react'
import spriteUrl from '../../art/claimmesh-aperture.png'

// The PixelFX sheet in web/art returns to its resting frame at frame 155.
const width = 144
const height = 48
const fps = 60
const activeFrameCount = 156
const pauseMs = 4500

export function FooterAperture() {
  const canvasRef = useRef<HTMLCanvasElement>(null)

  useEffect(() => {
    const canvas = canvasRef.current
    const context = canvas?.getContext('2d')
    if (!canvas || !context) return

    const motion = window.matchMedia('(prefers-reduced-motion: reduce)')
    const sprite = new Image()
    let observer: IntersectionObserver | undefined
    let animation = 0
    let pause = 0
    let visible = false
    let disposed = false

    const draw = (frame: number) => {
      const columns = sprite.naturalWidth / width
      const x = (frame % columns) * width
      const y = Math.floor(frame / columns) * height
      context.clearRect(0, 0, width, height)
      context.drawImage(sprite, x, y, width, height, 0, 0, width, height)
    }

    const play = () => {
      let start: number | undefined
      let previousFrame = 0
      const tick = (now: number) => {
        start ??= now
        const frame = Math.floor((now - start) * fps / 1000)
        if (frame >= activeFrameCount) {
          draw(0)
          pause = window.setTimeout(play, pauseMs)
          return
        }
        if (frame !== previousFrame) draw(frame)
        previousFrame = frame
        animation = requestAnimationFrame(tick)
      }
      animation = requestAnimationFrame(tick)
    }

    const stop = () => {
      cancelAnimationFrame(animation)
      window.clearTimeout(pause)
    }

    const syncPlayback = () => {
      stop()
      draw(0)
      if (visible && !motion.matches) play()
    }

    sprite.onload = () => {
      if (disposed) return
      draw(0)
      if (!('IntersectionObserver' in window)) return

      motion.addEventListener('change', syncPlayback)
      observer = new IntersectionObserver(([entry]) => {
        const inView = entry.intersectionRatio >= 0.5
        if (disposed || inView === visible) return
        visible = inView
        syncPlayback()
      }, { threshold: 0.5 })
      observer.observe(canvas)
    }
    sprite.src = spriteUrl

    return () => {
      disposed = true
      sprite.onload = null
      observer?.disconnect()
      motion.removeEventListener('change', syncPlayback)
      stop()
    }
  }, [])

  return <div className="footer-aperture" aria-hidden="true">
    <canvas ref={canvasRef} width={width} height={height} />
  </div>
}
