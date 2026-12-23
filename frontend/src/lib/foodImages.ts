/**
 * Deterministic dark-studio food imagery mapper keyed by cuisine or dish name.
 * Local generated images live in `frontend/public/images/*.png` (zero external 404s)
 * with an inline dark-studio SVG data-URI fallback on any load failure.
 */

const CUISINE_IMAGE_MAP: Record<string, string> = {
  'south indian': '/images/south-indian.jpg',
  'north indian': '/images/north-indian.jpg',
  biryani: '/images/biryani.jpg',
  chinese: '/images/chinese.jpg',
  seafood: '/images/seafood.jpg',
  'street food': '/images/street-food.jpg',
  healthy: '/images/healthy.jpg',
  desserts: '/images/desserts.jpg',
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
    <text x="200" y="255" text-anchor="middle" fill="#7A8392" font-family="monospace" font-size="10" letter-spacing="3">DARK STUDIO PLATE</text>
  </svg>`
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

export function getCuisineImage(cuisine?: string | null): string {
  if (!cuisine) return buildFoodSvgFallback('TWIGGY GENIE')
  const key = cuisine.trim().toLowerCase()
  if (CUISINE_IMAGE_MAP[key]) return CUISINE_IMAGE_MAP[key]
  for (const [k, path] of Object.entries(CUISINE_IMAGE_MAP)) {
    if (key.includes(k)) return path
  }
  return buildFoodSvgFallback(cuisine)
}

export function getDishImage(dishName: string, fallbackCuisine?: string): string {
  const n = dishName.toLowerCase()
  if (/dosa|idli|vada|upma|lemon rice|thali/.test(n)) return CUISINE_IMAGE_MAP['south indian']
  if (/biryani/.test(n)) return CUISINE_IMAGE_MAP.biryani
  if (/noodle|manchurian|fried rice|schezwan|chilli paneer|kung pao/.test(n)) return CUISINE_IMAGE_MAP.chinese
  if (/prawn|crab|fish/.test(n)) return CUISINE_IMAGE_MAP.seafood
  if (/pani puri|bhel|pav bhaji|vada pav|dabeli|chikki/.test(n)) return CUISINE_IMAGE_MAP['street food']
  if (/salad|khichdi|sprouts|grilled chicken/.test(n)) return CUISINE_IMAGE_MAP.healthy
  if (/brownie|jamun|rasmalai|custard/.test(n)) return CUISINE_IMAGE_MAP.desserts
  if (/paneer|paratha|dal|chole|butter chicken|rogan|chettinad|kathi|jeera/.test(n)) return CUISINE_IMAGE_MAP['north indian']
  return getCuisineImage(fallbackCuisine || dishName)
}
