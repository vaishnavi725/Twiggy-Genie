import { useEffect, useRef, useState } from 'react'
import * as THREE from 'three'

function detectWebGL(): boolean {
  try {
    const canvas = document.createElement('canvas')
    return Boolean(
      window.WebGLRenderingContext &&
        (canvas.getContext('webgl2') || canvas.getContext('webgl')),
    )
  } catch {
    return false
  }
}

function KitchenCoreFallback() {
  return (
    <div
      data-testid="kitchen-core-fallback"
      className="relative flex h-[320px] w-full items-center justify-center overflow-hidden rounded-2xl border border-steel bg-surface md:h-[380px]"
    >
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_50%_45%,rgba(255,92,26,0.22),transparent_58%)]" />
      <svg viewBox="0 0 280 280" className="relative h-64 w-64">
        <defs>
          <radialGradient id="clocheGrad" cx="40%" cy="30%" r="70%">
            <stop offset="0%" stopColor="#3B4250" />
            <stop offset="65%" stopColor="#1B1F27" />
            <stop offset="100%" stopColor="#0E1012" />
          </radialGradient>
        </defs>
        <ellipse cx="140" cy="140" rx="118" ry="44" fill="none" stroke="#00D084" strokeWidth="2.5" opacity="0.85" transform="rotate(-18 140 140)" />
        <ellipse cx="140" cy="140" rx="108" ry="38" fill="none" stroke="#FF5C1A" strokeWidth="2.5" opacity="0.9" transform="rotate(24 140 140)" />
        <path d="M 78 158 C 78 102, 202 102, 202 158 Z" fill="url(#clocheGrad)" stroke="#495161" strokeWidth="2" />
        <circle cx="140" cy="100" r="9" fill="#FF5C1A" />
        <rect x="64" y="158" width="152" height="10" rx="5" fill="#2A2F38" stroke="#4F5868" strokeWidth="1.5" />
        <circle cx="242" cy="112" r="4" fill="#00D084" />
        <circle cx="42" cy="166" r="4" fill="#FF5C1A" />
      </svg>
      <div className="tabular-mono absolute bottom-3 left-3 border border-steel bg-canvas/85 px-2.5 py-1 text-[10px] uppercase tracking-[0.1em] text-bone-muted">
        Core v2 • Static Vector Mode
      </div>
    </div>
  )
}

export function Hero3DKitchenCore() {
  const containerRef = useRef<HTMLDivElement | null>(null)
  const [fallback, setFallback] = useState(false)

  useEffect(() => {
    const prefersReduced =
      typeof window !== 'undefined' &&
      window.matchMedia?.('(prefers-reduced-motion: reduce)').matches

    if (prefersReduced || !detectWebGL()) {
      setFallback(true)
      return
    }

    const container = containerRef.current
    if (!container) return

    let renderer: THREE.WebGLRenderer | null = null
    let frameId = 0
    let disposed = false

    try {
      const width = container.clientWidth || 440
      const height = container.clientHeight || 380

      const scene = new THREE.Scene()
      const camera = new THREE.PerspectiveCamera(42, width / height, 0.1, 100)
      camera.position.set(0, 1.35, 5.1)

      renderer = new THREE.WebGLRenderer({ antialias: true, alpha: true, powerPreference: 'low-power' })
      renderer.setSize(width, height)
      renderer.setPixelRatio(Math.min(window.devicePixelRatio || 1, 2))
      renderer.toneMapping = THREE.ACESFilmicToneMapping
      renderer.toneMappingExposure = 1.15
      container.innerHTML = ''
      container.appendChild(renderer.domElement)

      // Lighting
      const ambient = new THREE.AmbientLight('#8f9cb3', 0.85)
      scene.add(ambient)

      const keyLight = new THREE.DirectionalLight('#ffffff', 2.0)
      keyLight.position.set(4, 6, 4)
      scene.add(keyLight)

      const saffronLight = new THREE.PointLight('#FF5C1A', 12, 16)
      saffronLight.position.set(-3.2, 1.2, 2.5)
      scene.add(saffronLight)

      const emeraldLight = new THREE.PointLight('#00D084', 10, 16)
      emeraldLight.position.set(3.2, -0.8, 2.2)
      scene.add(emeraldLight)

      // Root assembly
      const core = new THREE.Group()
      scene.add(core)

      // Metallic dark steel delivery cloche
      const steelMat = new THREE.MeshStandardMaterial({
        color: '#1E232B',
        metalness: 0.9,
        roughness: 0.24,
      })
      const dome = new THREE.Mesh(
        new THREE.SphereGeometry(1.18, 48, 32, 0, Math.PI * 2, 0, Math.PI / 2),
        steelMat,
      )
      dome.position.y = -0.35
      core.add(dome)

      const platter = new THREE.Mesh(
        new THREE.CylinderGeometry(1.42, 1.5, 0.14, 48),
        new THREE.MeshStandardMaterial({ color: '#2A2F38', metalness: 0.88, roughness: 0.3 }),
      )
      platter.position.y = -0.42
      core.add(platter)

      // Saffron glowing handle finial
      const handle = new THREE.Mesh(
        new THREE.SphereGeometry(0.18, 24, 24),
        new THREE.MeshStandardMaterial({
          color: '#FF5C1A',
          emissive: '#FF5C1A',
          emissiveIntensity: 1.5,
          roughness: 0.25,
          metalness: 0.4,
        }),
      )
      handle.position.y = 0.92
      core.add(handle)

      // Inner emissive safety seam ring
      const seam = new THREE.Mesh(
        new THREE.TorusGeometry(1.22, 0.025, 12, 64),
        new THREE.MeshStandardMaterial({
          color: '#00D084',
          emissive: '#00D084',
          emissiveIntensity: 1.4,
        }),
      )
      seam.rotation.x = Math.PI / 2
      seam.position.y = -0.33
      core.add(seam)

      // Orbital saffron guardrail ring
      const saffronRing = new THREE.Mesh(
        new THREE.TorusGeometry(1.92, 0.04, 16, 100),
        new THREE.MeshStandardMaterial({
          color: '#FF5C1A',
          emissive: '#FF5C1A',
          emissiveIntensity: 1.1,
          metalness: 0.6,
          roughness: 0.25,
        }),
      )
      saffronRing.rotation.set(Math.PI / 2.6, 0.38, 0)
      core.add(saffronRing)

      // Orbital emerald guardrail ring
      const emeraldRing = new THREE.Mesh(
        new THREE.TorusGeometry(2.26, 0.032, 16, 100),
        new THREE.MeshStandardMaterial({
          color: '#00D084',
          emissive: '#00D084',
          emissiveIntensity: 1.0,
          metalness: 0.65,
          roughness: 0.22,
        }),
      )
      emeraldRing.rotation.set(-Math.PI / 3.1, -0.45, 0.25)
      core.add(emeraldRing)

      // Orbiting telemetry node beads
      const nodeS = new THREE.Mesh(
        new THREE.SphereGeometry(0.085, 16, 16),
        new THREE.MeshBasicMaterial({ color: '#FFB020' }),
      )
      nodeS.position.set(1.92, 0, 0)
      saffronRing.add(nodeS)

      const nodeE = new THREE.Mesh(
        new THREE.SphereGeometry(0.085, 16, 16),
        new THREE.MeshBasicMaterial({ color: '#00D084' }),
      )
      nodeE.position.set(-2.26, 0, 0)
      emeraldRing.add(nodeE)

      // Subtle pointer parallax
      let targetX = 0
      let targetY = 0
      const onPointerMove = (e: MouseEvent) => {
        const rect = container.getBoundingClientRect()
        const nx = (e.clientX - rect.left) / rect.width - 0.5
        const ny = (e.clientY - rect.top) / rect.height - 0.5
        targetX = nx * 0.45
        targetY = ny * 0.3
      }
      container.addEventListener('mousemove', onPointerMove)

      const onResize = () => {
        if (!container || !renderer) return
        const w = container.clientWidth || 440
        const h = container.clientHeight || 380
        camera.aspect = w / h
        camera.updateProjectionMatrix()
        renderer.setSize(w, h)
      }
      window.addEventListener('resize', onResize)

      const clock = new THREE.Clock()
      const animate = () => {
        if (disposed || !renderer) return
        frameId = requestAnimationFrame(animate)
        const t = clock.getElapsedTime()
        saffronRing.rotation.z = t * 0.42
        emeraldRing.rotation.z = -t * 0.28
        core.position.y = Math.sin(t * 1.1) * 0.08
        core.rotation.y += (targetX - core.rotation.y) * 0.06
        core.rotation.x += (targetY - core.rotation.x) * 0.06
        renderer.render(scene, camera)
      }
      animate()

      return () => {
        disposed = true
        cancelAnimationFrame(frameId)
        container.removeEventListener('mousemove', onPointerMove)
        window.removeEventListener('resize', onResize)
        renderer?.dispose()
        if (renderer?.domElement.parentNode === container) {
          container.removeChild(renderer.domElement)
        }
      }
    } catch {
      setFallback(true)
      renderer?.dispose()
    }
  }, [])

  if (fallback) return <KitchenCoreFallback />

  return (
    <div className="relative h-[320px] w-full overflow-hidden rounded-2xl border border-steel bg-surface shadow-core md:h-[380px]">
      <div className="pointer-events-none absolute inset-0 bg-[radial-gradient(circle_at_50%_45%,rgba(255,92,26,0.16),transparent_58%)]" />
      <div ref={containerRef} className="h-full w-full" aria-label="Interactive 3D Industrial Kitchen Core" />
      <div className="tabular-mono pointer-events-none absolute left-3 top-3 flex items-center gap-2 border border-steel bg-canvas/85 px-2.5 py-1 text-[10px] uppercase tracking-[0.1em] text-bone-muted">
        <span className="h-1.5 w-1.5 rounded-full bg-emeraldv pulse-open" />
        Kitchen Core 3D • Guardrails Armed
      </div>
      <div className="tabular-mono pointer-events-none absolute bottom-3 right-3 border border-steel bg-canvas/85 px-2 py-0.5 text-[9px] uppercase tracking-[0.1em] text-bone-dim">
        Drag / Move Pointer for Parallax
      </div>
    </div>
  )
}
