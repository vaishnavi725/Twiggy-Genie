/**
 * Deterministic food imagery mapper backed by freely licensed Wikimedia Commons
 * photographs saved locally in `frontend/public/images/` (see `ATTRIBUTION.md`).
 *
 * - 24 compressed cuisine/restaurant photos (<=640px JPEG).
 * - 33 compressed base-dish photos (1 unique Wikimedia file per base dish, <=640px JPEG).
 * - Dishes without a verified unique photo render a clean SVG placeholder showing the
 *   exact dish name — NEVER reusing another dish's photograph.
 *
 * All photographs are ILLUSTRATIVE ONLY.
 */

import { parseDishBaseAndVariant, slugifyDish } from './menuGrouping'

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

/** Strictly 1 unique Wikimedia Commons photo per canonical base dish slug (33 verified). */
export const BASE_DISH_IMAGES: Readonly<Record<string, string>> = {
  'aloo-paratha': '/images/dishes/aloo-paratha.jpg',
  'bhel-puri': '/images/dishes/bhel-puri.jpg',
  'butter-chicken': '/images/dishes/butter-chicken.jpg',
  'chicken-kathi-roll': '/images/dishes/chicken-kathi-roll.jpg',
  'chilli-paneer': '/images/dishes/chilli-paneer.jpg',
  'chocolate-brownie': '/images/dishes/chocolate-brownie.jpg',
  'chole-bhature': '/images/dishes/chole-bhature.jpg',
  'dal-makhani': '/images/dishes/dal-makhani.jpg',
  'egg-biryani': '/images/dishes/egg-biryani.jpg',
  'fish-fry': '/images/dishes/fish-fry.jpg',
  'grilled-chicken-bowl': '/images/dishes/grilled-chicken-bowl.jpg',
  'hyderabadi-chicken-biryani': '/images/dishes/hyderabadi-chicken-biryani.jpg',
  'idli-sambar': '/images/dishes/idli-sambar.jpg',
  'jeera-rice': '/images/dishes/jeera-rice.jpg',
  'kadai-paneer': '/images/dishes/kadai-paneer.jpg',
  'kung-pao-chicken': '/images/dishes/kung-pao-chicken.jpg',
  'lemon-rice': '/images/dishes/lemon-rice.jpg',
  'masala-dosa': '/images/dishes/masala-dosa.jpg',
  'mutton-biryani': '/images/dishes/mutton-biryani.jpg',
  'mysore-masala-dosa': '/images/dishes/mysore-masala-dosa.jpg',
  'paneer-biryani': '/images/dishes/paneer-biryani.jpg',
  'paneer-butter-masala': '/images/dishes/paneer-butter-masala.jpg',
  'pani-puri': '/images/dishes/pani-puri.jpg',
  'peanut-chikki': '/images/dishes/peanut-chikki.jpg',
  'prawn-curry': '/images/dishes/prawn-curry.jpg',
  'quinoa-salad': '/images/dishes/quinoa-salad.jpg',
  rasmalai: '/images/dishes/rasmalai.jpg',
  'rava-upma': '/images/dishes/rava-upma.jpg',
  'sprouts-chaat': '/images/dishes/sprouts-chaat.jpg',
  'vada-pav': '/images/dishes/vada-pav.jpg',
  'veg-dum-biryani': '/images/dishes/veg-dum-biryani.jpg',
  'veg-manchurian': '/images/dishes/veg-manchurian.jpg',
  'veg-thali': '/images/dishes/veg-thali.jpg',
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

export function buildFoodSvgFallback(label: string, subtitle = 'ILLUSTRATIVE PLATE'): string {
  const clean = label.replace(/[<>&"]/g, '').trim()
  const words = clean.split(/\s+/)
  const line1 = words.slice(0, 2).join(' ').slice(0, 18).toUpperCase()
  const line2 = words.slice(2).join(' ').slice(0, 18).toUpperCase()
  const safeSub = subtitle.replace(/[<>&"]/g, '').slice(0, 24).toUpperCase()
  const textY = line2 ? 138 : 148
  const svg = `<svg xmlns="http://www.w3.org/2000/svg" viewBox="0 0 400 300">
    <defs>
      <radialGradient id="g" cx="50%" cy="42%" r="65%">
        <stop offset="0%" stop-color="#2A2F38"/>
        <stop offset="100%" stop-color="#0E1012"/>
      </radialGradient>
    </defs>
    <rect width="400" height="300" fill="url(#g)"/>
    <circle cx="200" cy="142" r="76" fill="none" stroke="#FF5C1A" stroke-width="2" stroke-dasharray="6 6" opacity="0.6"/>
    <circle cx="200" cy="142" r="56" fill="#171A1F" stroke="#00D084" stroke-width="1.5" opacity="0.85"/>
    <text x="200" y="${textY}" text-anchor="middle" fill="#F2F4F7" font-family="monospace" font-size="14" font-weight="700" letter-spacing="1.5">${line1}</text>
    ${line2 ? `<text x="200" y="${textY + 20}" text-anchor="middle" fill="#F2F4F7" font-family="monospace" font-size="13" font-weight="700" letter-spacing="1.5">${line2}</text>` : ''}
    <text x="200" y="258" text-anchor="middle" fill="#8C95A3" font-family="monospace" font-size="10" letter-spacing="2.5">${safeSub}</text>
  </svg>`
  return `data:image/svg+xml;charset=utf-8,${encodeURIComponent(svg)}`
}

export function getCuisineImageCandidates(cuisine?: string | null, restaurantId?: string): string[] {
  if (!cuisine) return []
  const key = cuisine.trim().toLowerCase()
  const pool =
    CUISINE_IMAGE_SETS[key] ||
    Object.entries(CUISINE_IMAGE_SETS).find(([k]) => key.includes(k))?.[1]
  if (!pool || pool.length === 0) return []
  const start = pickVariantIndex(restaurantId, pool.length)
  return pool.map((_, i) => pool[(start + i) % pool.length])
}

export function getCuisineImage(cuisine?: string | null, restaurantId?: string): string {
  const cands = getCuisineImageCandidates(cuisine, restaurantId)
  return cands[0] || buildFoodSvgFallback(cuisine || 'TWIGGY GENIE')
}

export function getBaseDishImageUrl(dishName: string): string | null {
  const { baseName } = parseDishBaseAndVariant(dishName)
  const slug = slugifyDish(baseName)
  return BASE_DISH_IMAGES[slug] || null
}

/**
 * Return the dish's own unique verified photo if available, otherwise a clean
 * SVG placeholder displaying the exact base dish name (never reusing another dish's photo).
 */
export function getDishImage(dishName: string, _fallbackCuisine?: string, _seedKey?: string): string {
  const { baseName } = parseDishBaseAndVariant(dishName)
  return getBaseDishImageUrl(dishName) || buildFoodSvgFallback(baseName, 'NO PHOTO • PLACEHOLDER')
}
