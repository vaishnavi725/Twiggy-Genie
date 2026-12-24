import { useEffect, useRef, useState } from 'react'

const WORD = 'GENIE'
const SLIDE_ORDER = [0, 1, 2, 3, 4]
const INTRO_IMAGES = [
  '/images/biryani-1.jpg',
  '/images/hero-pizza.jpg',
  '/images/chinese-1.jpg',
  '/images/desserts-3.jpg',
  '/images/street-food-1.jpg',
]

const clamp = (v: number) => Math.min(1, Math.max(0, v))

function prefersReducedMotion(): boolean {
  if (typeof window === 'undefined' || !window.matchMedia) return false
  return window.matchMedia('(prefers-reduced-motion: reduce)').matches
}

function isImageReady(img: HTMLImageElement | undefined): img is HTMLImageElement {
  return Boolean(img && img.complete && img.naturalWidth > 0 && img.naturalHeight > 0)
}

interface Props {
  onDone: () => void
  onOrderNow?: () => void
}

/**
 * Full-screen post-login canvas intro converted from genie-words.html.
 * Loads illustrative CC-licensed food photos from /images/ instead of base64.
 * Exact timing:
 * - 0.2s–2.3s: letter-by-letter photo-masked "GENIE" reveal with spinning circular food badges
 * - 2.0s–2.8s: subtle zoom-in on the masked word
 * - 2.8s–4.4s: exponential zoom through the letter "I"
 * - 3.9s+: crossfading 2.2s food slideshow with "Twiggy" / "Genie" title reveal
 * - Reduced motion: static frame at t = 2.4s
 */
export function GenieIntro({ onDone, onOrderNow }: Props) {
  const canvasRef = useRef<HTMLCanvasElement | null>(null)
  const [stillMode] = useState<boolean>(() => prefersReducedMotion())

  useEffect(() => {
    const cv = canvasRef.current
    if (!cv) return
    let c: CanvasRenderingContext2D | null = null
    try {
      c = cv.getContext('2d')
    } catch {
      c = null
    }
    if (!c) return

    const layer = document.createElement('canvas')
    let m: CanvasRenderingContext2D | null = null
    try {
      m = layer.getContext('2d')
    } catch {
      m = null
    }

    let W = 0
    let H = 0
    let start: number | null = null
    let rafId = 0
    let disposed = false
    let readyToStart = false

    const size = () => {
      W = cv.width = window.innerWidth
      H = cv.height = window.innerHeight
      layer.width = W
      layer.height = H
      if (stillMode && !disposed) {
        drawFrame(performance.now())
      }
    }

    const cover = (
      img: HTMLImageElement | undefined,
      x: number,
      y: number,
      w: number,
      h: number,
      z: number,
    ) => {
      if (!c || !isImageReady(img)) return
      const s = Math.max(w / img.width, h / img.height) * z
      c.drawImage(
        img,
        x + (w - img.width * s) / 2,
        y + (h - img.height * s) / 2,
        img.width * s,
        img.height * s,
      )
    }

    const pics: HTMLImageElement[] = []

    const drawFrame = (now: number) => {
      if (disposed || !c) return
      c.setTransform(1, 0, 0, 1, 0, 0)
      c.globalAlpha = 1
      c.fillStyle = '#000'
      c.fillRect(0, 0, W, H)

      if (!readyToStart) return

      if (start === null) start = now
      const t = stillMode ? 2.4 : (now - start) / 1000
      const fs = Math.min(W / 4.2, H / 2.6)
      c.font = `900 ${fs}px "Arial Black",Arial,sans-serif`

      const letters = [...WORD]
      const wd = letters.map((l) => c!.measureText(l).width)
      const totalWidth = wd.reduce((a, b) => a + b, 0)
      const x0 = (W - totalWidth) / 2
      const metrics = c.measureText('I')
      const cap = metrics.actualBoundingBoxAscent > 0 ? metrics.actualBoundingBoxAscent : fs * 0.72
      const base = H / 2 + cap / 2

      const z = clamp((t - 2.8) / 1.6)
      const scale = Math.pow(90, z * z)
      const px = x0 + wd[0] + wd[1] + wd[2] + wd[3] / 2
      const py = H / 2

      if (t < 4.4 && m) {
        const sc = (1 + 0.12 * clamp((t - 2) / 0.8)) * scale
        const cx = px + (W / 2 - px) * z

        m.setTransform(1, 0, 0, 1, 0, 0)
        m.globalCompositeOperation = 'source-over'
        m.clearRect(0, 0, W, H)
        m.translate(cx, py)
        m.scale(sc, sc)
        m.translate(-px, -py)
        m.font = c.font
        m.fillStyle = '#fff'

        let x = x0
        let fly: { i: number; p: number; x: number } | null = null
        letters.forEach((l, i) => {
          const p = clamp((t - 0.2 - i * 0.42) / 0.42)
          if (p > 0) {
            m!.save()
            m!.beginPath()
            m!.rect(x - fs * 0.05, base - cap * p - 1, wd[i] + fs * 0.1, cap * p + fs * 0.05)
            m!.clip()
            m!.fillText(l, x, base)
            m!.restore()
            if (p < 1) fly = { i, p, x: x + wd[i] / 2 }
          }
          x += wd[i]
        })

        m.setTransform(1, 0, 0, 1, 0, 0)
        m.globalCompositeOperation = 'source-in'
        const img = pics[0]
        if (isImageReady(img)) {
          const s = Math.max(W / img.width, H / img.height) * 1.05
          m.drawImage(
            img,
            (W - img.width * s) / 2,
            (H - img.height * s) / 2,
            img.width * s,
            img.height * s,
          )
        } else {
          m.fillStyle = '#ff5a1f'
          m.fillRect(0, 0, W, H)
        }

        c.drawImage(layer, 0, 0)

        if (fly) {
          const badge = fly as { i: number; p: number; x: number }
          const r = fs * 0.22
          const f = pics[1 + (badge.i % 4)]
          if (isImageReady(f)) {
            c.save()
            c.translate(badge.x, base - cap - r * 1.5 - (1 - badge.p) * H * 0.12)
            c.rotate(badge.p * 4)
            c.beginPath()
            c.arc(0, 0, r, 0, 7)
            c.clip()
            c.globalAlpha = 0.85
            cover(f, -r, -r, 2 * r, 2 * r, 1)
            c.restore()
            c.globalAlpha = 1
          }
        }
      }

      if (t > 3.9) {
        const u = t - 3.9
        const k = Math.floor(u / 2.2)
        const f = (u % 2.2) / 2.2
        const at = (n: number) => pics[SLIDE_ORDER[n % SLIDE_ORDER.length]]

        c.globalAlpha = clamp(u / 0.5)
        cover(at(k), 0, 0, W, H, 1 + 0.12 * f)
        if (f > 0.75) {
          c.globalAlpha = (f - 0.75) * 4
          cover(at(k + 1), 0, 0, W, H, 1)
        }
        c.globalAlpha = clamp(u / 0.5)
        c.fillStyle = '#0007'
        c.fillRect(0, 0, W, H)

        c.fillStyle = '#fff'
        c.textAlign = 'center'
        ;['Twiggy', 'Genie'].forEach((w, i) => {
          const p = clamp((u - 0.3 - i * 0.45) / 0.5)
          const s = Math.min(W / 8, H / 8, 72)
          c!.globalAlpha = p
          c!.font = `900 ${s}px "Arial Black",Arial`
          c!.fillText(w, W / 2, H / 2 + (i - 0.3) * s * 1.25 + (1 - p) * 30)
        })
        c.textAlign = 'left'
        c.globalAlpha = 1
      }
    }

    const frame = (now: number) => {
      if (disposed) return
      drawFrame(now)
      if (!stillMode) {
        rafId = window.requestAnimationFrame(frame)
      }
    }

    window.addEventListener('resize', size)
    size()

    const loadPromises = INTRO_IMAGES.map(
      (src) =>
        new Promise<HTMLImageElement>((resolve) => {
          const img = new Image()
          img.decoding = 'async'
          img.onload = () => resolve(img)
          img.onerror = () => resolve(img)
          img.src = src
        }),
    )

    void Promise.all(loadPromises).then((loaded) => {
      if (disposed) return
      pics.push(...loaded)
      readyToStart = true
      if (stillMode) {
        drawFrame(performance.now())
      } else {
        rafId = window.requestAnimationFrame(frame)
      }
    })

    return () => {
      disposed = true
      window.removeEventListener('resize', size)
      if (rafId) window.cancelAnimationFrame(rafId)
    }
  }, [stillMode])

  const handleOrder = () => {
    window.dispatchEvent(new Event('intro:done'))
    if (onOrderNow) onOrderNow()
    else onDone()
  }

  const handleSkip = () => {
    window.dispatchEvent(new Event('intro:done'))
    onDone()
  }

  return (
    <div
      id="intro"
      data-testid="genie-intro-overlay"
      data-still-mode={stillMode ? 'true' : 'false'}
      style={{
        position: 'fixed',
        inset: 0,
        zIndex: 9999,
        background: '#000',
        fontFamily: 'system-ui, sans-serif',
      }}
    >
      <canvas
        ref={canvasRef}
        role="img"
        aria-label="Twiggy Genie food intro"
        style={{ width: '100%', height: '100%', display: 'block' }}
      />
      <nav
        aria-label="Intro actions"
        style={{
          position: 'absolute',
          left: 0,
          right: 0,
          bottom: '8%',
          display: 'flex',
          gap: '14px',
          justifyContent: 'center',
        }}
      >
        <button
          type="button"
          data-go=""
          onClick={handleOrder}
          style={{
            border: 0,
            borderRadius: '10px',
            padding: '12px 24px',
            font: '700 16px system-ui, sans-serif',
            cursor: 'pointer',
            background: '#ff5a1f',
            color: '#fff',
          }}
        >
          Order Now →
        </button>
        <button
          type="button"
          className="skip"
          data-go=""
          onClick={handleSkip}
          style={{
            border: '1px solid #fff8',
            borderRadius: '10px',
            padding: '12px 24px',
            font: '700 16px system-ui, sans-serif',
            cursor: 'pointer',
            background: '#0008',
            color: '#fff',
          }}
        >
          Skip
        </button>
      </nav>
    </div>
  )
}
