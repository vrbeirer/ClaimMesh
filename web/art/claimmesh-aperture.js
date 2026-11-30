// Copy to PixelFX's src/fx/ui and render ui/claimmesh-aperture with --sheet.
import { clamp, ease, hex, lerp, smooth, TAU } from '../../core/index.js'

export const meta = {
  name: 'ClaimMesh Aperture',
  desc: 'Three pairs of signals converge on a six-blade aperture, which turns and settles.',
  tags: ['ui', 'logo', 'aperture'],
  size: [144, 48],
  origin: [72, 24],
  duration: 3.2,
  loop: true,
  fps: 60,
  bg: 'light',
  options: { palette: ['#1a1a1a'] },
}

const rails = [
  { outer: 60, bend: 33, inner: 14, y: -14, end: -5, delay: 0.12 },
  { outer: 65, bend: 65, inner: 15, y: 0, end: 0, delay: 0.27 },
  { outer: 50, bend: 28, inner: 14, y: 12, end: 5, delay: 0.41 },
]

export function draw(p, t, { palette }) {
  const ink = hex(palette[0])
  const sweep = smooth(0.86, 1.85, t) % 1
  const angle = sweep * TAU / 6
  const halo = smooth(0.94, 1.22, t) * (1 - smooth(1.36, 2.03, t))

  for (const side of [-1, 1]) {
    for (const { outer, bend, inner, y, end, delay } of rails) {
      const diagonal = Math.abs(y - end)
      const length = outer - inner
      const time = t - delay - (side === 1 ? 0.09 : 0)
      const head = ease.inOutSine(clamp(time / 0.9)) * length
      const signal = smooth(0, 0.14, time) * (1 - smooth(0.72, 0.99, time))
      const echoTime = t - 1.48 - delay * 0.45
      const echoHead = (1 - ease.outSine(clamp(echoTime / 0.92))) * length
      const echo = smooth(0, 0.16, echoTime) * (1 - smooth(0.61, 0.92, echoTime))

      for (let distance = 0; distance <= length; distance++) {
        const x = outer - distance
        const row = lerp(y, end, diagonal ? clamp((bend - x) / diagonal) : 1)
        const tail = head - distance
        const pulse = signal * clamp(1 - tail / 14) * smooth(-3, 0, tail)
        const returnTail = distance - echoHead
        const reply = echo * clamp(1 - returnTail / 10) * smooth(-2, 0, returnTail)
        p.blend(side * x, side * row, ink, 0.16 + pulse * 0.84 + reply * 0.5)
        if (pulse > 0.65) p.blend(side * x, side * row + side, ink, (pulse - 0.65) * 1.8)
      }
      p.blend(side * outer, side * y - 1, ink, 0.33 + signal * 0.45)
      p.blend(side * outer, side * y + 1, ink, 0.33 + signal * 0.45)
    }
  }

  for (let blade = 0; blade < 6; blade++) {
    const a = blade * TAU / 6 + angle
    const cos = Math.cos(a)
    const sin = Math.sin(a)
    // Rotate one blade from the favicon to draw the full mark.
    p.beam(2.77 * cos + 4.8 * sin, 2.77 * sin - 4.8 * cos,
      9.66 * cos - 7.13 * sin, 9.66 * sin + 7.13 * cos, 1.65, ink)

    if (halo > 0) {
      const radius = 14 + 8 * smooth(1.13, 1.95, t)
      const spoke = a + 0.32
      p.blend(Math.cos(spoke) * radius, Math.sin(spoke) * radius, ink, halo * 0.8)
      p.blend(Math.cos(spoke - 0.12) * (radius - 1), Math.sin(spoke - 0.12) * (radius - 1), ink, halo * 0.4)
    }
  }
  p.ring(0, 0, 12.6, 1.8, ink)
}
