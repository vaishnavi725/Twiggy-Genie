import { motion } from 'framer-motion'

interface Props {
  reducedMotion?: boolean
  className?: string
}

/**
 * Original inline SVG friendly AI chef robot with blinking eyes and waving arm.
 * Respects `prefers-reduced-motion` when `reducedMotion` is true.
 */
export function ChefRobotSvg({ reducedMotion = false, className = 'h-36 w-36' }: Props) {
  return (
    <svg
      viewBox="0 0 180 180"
      className={className}
      role="img"
      aria-label="Friendly Twiggy Genie AI Chef Robot"
    >
      <defs>
        <radialGradient id="chefHeadGrad" cx="40%" cy="32%" r="68%">
          <stop offset="0%" stopColor="#353C49" />
          <stop offset="100%" stopColor="#161A20" />
        </radialGradient>
        <radialGradient id="chefGlow" cx="50%" cy="50%" r="50%">
          <stop offset="0%" stopColor="#FF5C1A" stopOpacity="0.32" />
          <stop offset="100%" stopColor="#FF5C1A" stopOpacity="0" />
        </radialGradient>
      </defs>

      {/* Soft ambient glow behind chef */}
      <circle cx="90" cy="96" r="76" fill="url(#chefGlow)" />

      {/* Ground shadow */}
      <ellipse cx="90" cy="164" rx="34" ry="6" fill="#000000" opacity="0.35" />

      {/* Left arm (holding tiny spoon) */}
      <g transform="translate(46, 118)">
        <path d="M 0 0 Q -18 10 -14 28" fill="none" stroke="#2A2F38" strokeWidth="10" strokeLinecap="round" />
        <circle cx="-14" cy="28" r="6" fill="#FF5C1A" />
        <line x1="-14" y1="24" x2="-22" y2="-4" stroke="#B3BAC5" strokeWidth="3.5" strokeLinecap="round" />
        <ellipse cx="-23" cy="-8" rx="5.5" ry="7.5" fill="#D5DBE5" transform="rotate(-12 -23 -8)" />
      </g>

      {/* Right arm (waving!) */}
      <motion.g
        style={{ originX: '134px', originY: '116px' }}
        animate={reducedMotion ? undefined : { rotate: [0, -24, 8, -22, 0] }}
        transition={{ duration: 2.4, repeat: Infinity, repeatDelay: 1.8, ease: 'easeInOut' }}
      >
        <path d="M 134 116 Q 152 102 150 78" fill="none" stroke="#2A2F38" strokeWidth="10" strokeLinecap="round" />
        <circle cx="150" cy="76" r="7.5" fill="#FF5C1A" />
        <rect x="145" y="65" width="4" height="9" rx="2" fill="#F2F4F7" />
        <rect x="150" y="63" width="4" height="10" rx="2" fill="#F2F4F7" />
        <rect x="155" y="66" width="4" height="8" rx="2" fill="#F2F4F7" />
      </motion.g>

      {/* Chef Apron / Torso */}
      <rect x="56" y="106" width="68" height="48" rx="18" fill="#F2F4F7" stroke="#2A2F38" strokeWidth="2.5" />
      {/* Saffron neckerchief */}
      <path d="M 68 107 L 90 124 L 112 107 Z" fill="#FF5C1A" />
      {/* Buttons */}
      <circle cx="90" cy="133" r="3" fill="#2A2F38" />
      <circle cx="90" cy="144" r="3" fill="#2A2F38" />
      {/* Verified badge on apron */}
      <circle cx="110" cy="134" r="6" fill="#00D084" />
      <path d="M 107 134 L 109.2 136.5 L 113.2 132" fill="none" stroke="#0E1012" strokeWidth="1.8" strokeLinecap="round" strokeLinejoin="round" />

      {/* Head */}
      <rect x="50" y="54" width="80" height="54" rx="22" fill="url(#chefHeadGrad)" stroke="#3D4655" strokeWidth="2.5" />

      {/* Visor screen */}
      <rect x="59" y="66" width="62" height="30" rx="11" fill="#0E1012" stroke="#2A2F38" strokeWidth="1.5" />

      {/* Blinking emerald eyes */}
      <motion.g
        style={{ originY: '79px' }}
        animate={reducedMotion ? undefined : { scaleY: [1, 1, 0.12, 1, 1] }}
        transition={{ duration: 4.2, times: [0, 0.44, 0.47, 0.51, 1], repeat: Infinity }}
      >
        <circle cx="76" cy="79" r="5.5" fill="#00D084" />
        <circle cx="104" cy="79" r="5.5" fill="#00D084" />
        <circle cx="78" cy="77" r="1.8" fill="#E3FFF4" />
        <circle cx="106" cy="77" r="1.8" fill="#E3FFF4" />
      </motion.g>

      {/* Warm friendly smile */}
      <path d="M 81 88 Q 90 94 99 88" fill="none" stroke="#FFB020" strokeWidth="2.2" strokeLinecap="round" />

      {/* Chef Toque Hat */}
      <g>
        <circle cx="68" cy="36" r="15" fill="#F2F4F7" />
        <circle cx="90" cy="28" r="18" fill="#F2F4F7" />
        <circle cx="112" cy="36" r="15" fill="#F2F4F7" />
        <rect x="58" y="38" width="64" height="19" rx="5" fill="#F2F4F7" stroke="#CBD2DD" strokeWidth="1.5" />
        <rect x="58" y="51" width="64" height="6" rx="2" fill="#FF5C1A" />
      </g>
    </svg>
  )
}
