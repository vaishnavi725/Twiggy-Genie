/**
 * Deterministic food imagery mapper backed by 24 freely licensed Wikimedia Commons
 * photographs saved locally in `frontend/public/images/` (see `ATTRIBUTION.md`).
 *
 * Photos are ILLUSTRATIVE ONLY — the supplied dataset contains no real restaurant
 * or dish images. An inline SVG data-URI fallback renders if any file fails to load.
 */

const CUISINE_IMAGE_SETS: Record<string, readonly string[]> = {
  'south indian': ['/images/south-indian-1.jpg', '/images/south-indian-2.jpg', '/images/south-indian-3.jpg'],
  'north indian': ['/images/north-indian-1.jpg', '/images/north-indian-2.jpg', '/images/north-indian-3.jpg'],
  biryani: ['/images/biryani-1.jpg', '/images/biryani-2.jpg', '/images/biryani-3.jpg'],
  chinese: ['/images/chinese-1.jpg', '/images/chinese-2.jpg', '/images/chinese-3.jpg'],
  seafood: ['/images/seafood-1.jpg', '/images/seafood-2.jpg', '/images/seafood-3.jpg'],
  'street food': ['/images/street-food-1.jpg', '/images/street-food-2.jpg', '/images/street-food-3.jpg'],
  healthy: ['/images/healthy-1.jpg', '/images/healthy-2.jpg', '/images/healthy-3.jpg'],
  desserts: ['/images/desserts-1.jpg', '/images/desserts-2.jpg', '/images/desserts-3.jpg'],
}

export const ILLUSTRATIVE_PHOTO_NOTE = 'Illustrative photo (freely licensed Wikimedia Commons)'

function pickVariantIndex(seedKey: string | undefined, length: number): number {
  if (!seedKey || length <= 1) return 0
  const digits = seedKey.match(/(\d+)/)
  if (digits) return Number(digits[1]) % length
  let hash = 0
  for (let i = 0; i < seedKey.length; i += 1) {
    hash = (hash * 31 + seedKey.charCodeAt(i)) >>> 0
  }
  return hash % length
}

export function buildFoodSvgFallback(label: string): string {
  const safe = label.replace(/[<>&"]/g, '').slice(0, 18).toUpperCase()
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">
    <defs>
      <radialGradient id="g" cx="50%" cy="42%" r="65%">
        <stop offset="0%" stop-color="#2A2F38"/>
        <stop offset="100%" stop-color="#0E1012"/>
      </radialGradient>
    </defs>
    <rect width="400" height="300" fill="url(#g)"/>
    <circle cx="200" cy="145" r="68" fill="none" stroke="#FF5C1A" stroke-width="2" stroke-dasharray="6 6" opacity="0.65"/>
    <circle cx="200" cy="145" r="46" fill="#171A1F" stroke="#00D084" stroke-width="2" opacity="0.8"/>
    <text x="200" y="150" text-anchor="middle" fill="#F2F4F7" font-family="monospace" font-size="14" letter-spacing="2">${safe}</text>
    <text x="200" y="255" text-anchor="middle" fill="#7A8392" font-family="monospace" font-size="10" letter-spacing="3">ILLUSTRATIVE PLATE</text>
  </svg>`
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

export function getCuisineImage(cuisine?: string | null, restaurantId?: string): string {
  if (!cuisine) return buildFoodSvgFallback('TWIGGY GENIE')
  const key = cuisine.trim().toLowerCase()
  const exact = CUISINE_IMAGE_SETS[key]
  if (exact) return exact[pickVariantIndex(restaurantId, exact.length)]
  for (const [k, pool] of Object.entries(CUISINE_IMAGE_SETS)) {
    if (key.includes(k)) return pool[pickVariantIndex(restaurantId, pool.length)]
  }
  return buildFoodSvgFallback(cuisine)
}

export function getDishImage(dishName: string, fallbackCuisine?: string, seedKey?: string): string {
  const n = dishName.toLowerCase()
  if (/dosa|upma|lemon rice|thali/.test(n)) return '/images/south-indian-1.jpg'
  if (/idli/.test(n)) return '/images/south-indian-2.jpg'
  if (/vada/.test(n) && !/vada pav/.test(n)) return '/images/south-indian-3.jpg'
  if (/veg.*biryani|paneer biryani/.test(n)) return '/images/biryani-2.jpg'
  if (/mutton biryani|egg biryani/.test(n)) return '/images/biryani-3.jpg'
  if (/biryani/.test(n)) return '/images/biryani-1.jpg'
  if (/noodle/.test(n)) return '/images/chinese-1.jpg'
  if (/manchurian|chilli paneer|kung pao/.test(n)) return '/images/chinese-2.jpg'
  if (/fried rice|schezwan/.test(n)) return '/images/chinese-3.jpg'
  if (/prawn/.test(n)) return '/images/seafood-1.jpg'
  if (/fish/.test(n)) return '/images/seafood-2.jpg'
  if (/crab/.test(n)) return '/images/seafood-3.jpg'
  if (/pani puri/.test(n)) return '/images/street-food-1.jpg'
  if (/pav bhaji|vada pav|dabeli/.test(n)) return '/images/street-food-2.jpg'
  if (/bhel|chikki/.test(n)) return '/images/street-food-3.jpg'
  if (/salad|quinoa|grilled chicken/.test(n)) return '/images/healthy-1.jpg'
  if (/sprouts/.test(n)) return '/images/healthy-2.jpg'
  if (/khichdi/.test(n)) return '/images/healthy-3.jpg'
  if (/custard|jamun/.test(n)) return '/images/desserts-1.jpg'
  if (/rasmalai/.test(n)) return '/images/desserts-2.jpg'
  if (/brownie/.test(n)) return '/images/desserts-3.jpg'
  if (/dal|jeera/.test(n)) return '/images/north-indian-2.jpg'
  if (/chole|paratha/.test(n)) return '/images/north-indian-3.jpg'
  if (/paneer|butter chicken|rogan|chettinad|kathi/.test(n)) return '/images/north-indian-1.jpg'
  return getCuisineImage(fallbackCuisine || dishName, seedKey || dishName)
}
