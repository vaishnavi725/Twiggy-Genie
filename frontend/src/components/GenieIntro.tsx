import { useCallback, useEffect, useRef, useState } from 'react'

const WORD = 'GENIE'
const ZOOM_INDEX = 3 // zoom goes through the letter "I"
const DEFAULT_IMAGE = '/images/biryani-1.jpg'

const clamp = (v: number) => Math.min(1, Math.max(0, v))

const bounce = (t: number) => {
  const n = 7.5625
  const d = 2.75
  if (t < 1 / d) return n * t * t
  if (t < 2 / d) {
    const u = t - 1.5 / d
    return n * u * u + 0.75
  }
  if (t < 2.5 / d) {
    const u = t - 2.25 / d
    return n * u * u + 0.9375
  }
  const u = t - 2.625 / d
  return n * u * u + 0.984375
}

interface Props {
  imageSrc?: string
  onDone: () => void
}

/**
 * Full-screen canvas intro converted faithfully from genie-intro.html.
 * Preserves exact timing (5.2s + 0.5s fade), bounce physics, photo-masked
 * "GENIE" typography, zoom through "I", Skip intro button, and reduced-motion check.
 */
export function GenieIntro({ imageSrc = DEFAULT_IMAGE, onDone }: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const doneRef = useRef(false)
  const timerRef = useRef<number | null>(null)
  const [fading, setFading] = useState(false)
  const onDoneRef = useRef(onDone)
  onDoneRef.current = onDone

  const finish = useCallback(() => {
    if (doneRef.current) return
    doneRef.current = true
    setFading(true)
    timerRef.current = window.setTimeout(() => {
      window.dispatchEvent(new Event('intro:done'))
      onDoneRef.current()
    }, 500)
  }, [])

  useEffect(() => {
    if (window.matchMedia('(prefers-reduced-motion: reduce)').matches) {
      finish()
      return () => {
        if (timerRef.current !== null) window.clearTimeout(timerRef.current)
      }
    }

    const cv = canvasRef.current
    if (!cv) return
    const c = cv.getContext('2d')
    if (!c) return

    const mask = document.createElement('canvas')
    const m = mask.getContext('2d')
    if (!m) return

    const photo = new Image()
    let loaded = false
    photo.onload = () => {
      loaded = true
    }
    photo.src = imageSrc

    let W = 0
    let H = 0
    const size = () => {
      W = cv.width = mask.width = window.innerWidth
      H = cv.height = mask.height = window.innerHeight
    }
    window.addEventListener('resize', size)
    size()

    const drawPicture = (ctx: CanvasRenderingContext2D) => {
      if (loaded) {
        const s = Math.max(W / photo.width, H / photo.height)
        ctx.drawImage(
          photo,
          (W - photo.width * s) / 2,
          (H - photo.height * s) / 2,
          photo.width * s,
          photo.height * s,
        )
        return
      }
      const g = ctx.createLinearGradient(0, H * 0.25, 0, H * 0.75)
      g.addColorStop(0, '#7a2410')
      g.addColorStop(0.5, '#ff6a1f')
      g.addColorStop(1, '#ffc04d')
      ctx.fillStyle = g
      ctx.fillRect(0, 0, W, H)
    }

    let rafId = 0
    let start: number | undefined

    const frame = (now: number) => {
      if (doneRef.current) return
      if (start === undefined) start = now
      const t = (now - start) / 1000
      const fs = Math.min(W / 4.2, H / 2)

      m.setTransform(1, 0, 0, 1, 0, 0)
      m.globalCompositeOperation = 'source-over'
      m.clearRect(0, 0, W, H)
      m.font = `900 ${fs}px "Arial Black", Arial, sans-serif`

      const letters = [...WORD]
      const widths = letters.map((l) => m.measureText(l).width)
      const x0 = (W - widths.reduce((a, b) => a + b, 0)) / 2
      const cap = m.measureText('I').actualBoundingBoxAscent
      const base = H / 2 + cap / 2
      const px = x0 + widths.slice(0, ZOOM_INDEX).reduce((a, b) => a + b, 0) + widths[ZOOM_INDEX] / 2
      const py = H / 2

      const z = clamp((t - 2.4) / 1.8)
      const scale = Math.pow(90, z * z)
      const cx = px + (W / 2 - px) * z
      const cy = py

      m.translate(cx, cy)
      m.scale(scale, scale)
      m.translate(-px, -py)
      m.fillStyle = '#fff'

      let x = x0
      letters.forEach((l, i) => {
        const p = clamp((t - i * 0.22) / 0.8)
        if (p > 0) m.fillText(l, x, base - (1 - bounce(p)) * H * 0.7)
        x += widths[i]
      })

      m.setTransform(1, 0, 0, 1, 0, 0)
      m.globalCompositeOperation = 'source-in'
      drawPicture(m)

      c.clearRect(0, 0, W, H)
      c.drawImage(mask, 0, 0)
      c.globalAlpha = clamp((t - 3.9) / 0.5)
      drawPicture(c)
      c.globalAlpha = 1

      if (t > 5.2) finish()
      else rafId = window.requestAnimationFrame(frame)
    }

    rafId = window.requestAnimationFrame(frame)

    return () => {
      window.removeEventListener('resize', size)
      window.cancelAnimationFrame(rafId)
      if (timerRef.current !== null) window.clearTimeout(timerRef.current)
    }
  }, [imageSrc, finish])

  return (
    <div
      id="intro"
      data-testid="genie-intro-overlay"
      role="img"
      aria-label="Twiggy Genie intro animation"
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 9999,
        background: '#000',
        opacity: fading ? 0 : 1,
        transition: 'opacity 0.5s',
        pointerEvents: fading ? 'none' : 'auto',
      }}
    >
      <canvas ref={canvasRef} style={{ width: '100%', height: '100%', display: 'block' }} />
      <button
        type="button"
        onClick={finish}
        style={{
          position: 'absolute',
          right: '20px',
          bottom: '20px',
          padding: '10px 18px',
          border: 0,
          borderRadius: '8px',
          background: '#ff5a1f',
          color: '#fff',
          font: '600 14px sans-serif',
          cursor: 'pointer',
        }}
      >
        Skip intro
      </button>
    </div>
  )
}
