import { useEffect, useRef } from 'react'

export function DemoVideo() {
  const player = useRef<HTMLVideoElement>(null)

  useEffect(() => {
    const video = player.current
    if (!video) return

    const observer = new IntersectionObserver(([entry]) => {
      if (!entry.isIntersecting || entry.intersectionRect.height === 0) video.pause()
    })
    observer.observe(video)

    function pauseWhenHidden() {
      if (document.hidden) video?.pause()
    }
    document.addEventListener('visibilitychange', pauseWhenHidden)
    return () => {
      observer.disconnect()
      document.removeEventListener('visibilitychange', pauseWhenHidden)
    }
  }, [])

  return (
    <section className="demo-video" aria-labelledby="demo-title">
      <h2 id="demo-title">See ClaimMesh in action</h2>
      <video ref={player} controls playsInline preload="none"
        poster="/media/claimmesh-demo.jpg" width={1920} height={1080} aria-labelledby="demo-title">
        <source src="/media/claimmesh-demo.mp4" type="video/mp4" />
        <a href="/media/claimmesh-demo.mp4">Open the ClaimMesh video</a>
      </video>
    </section>
  )
}
