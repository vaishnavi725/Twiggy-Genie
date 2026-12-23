import type { Dish } from '../types'

export const MENU_SECTIONS = [
  'Biryani & Rice',
  'Mains',
  'South Indian',
  'Chinese',
  'Street Food',
  'Healthy',
  'Desserts',
] as const

export type MenuSection = (typeof MENU_SECTIONS)[number]
export type MenuSortOption = 'recommended' | 'price_asc' | 'price_desc' | 'rating_desc'

export interface DishVariant {
  label: string
  dish: Dish
}

export interface GroupedDish {
  baseKey: string
  baseName: string
  section: MenuSection
  variants: DishVariant[]
  defaultDishId: string
}

export interface MenuSectionGroup {
  section: MenuSection
  slug: string
  dishes: GroupedDish[]
}

export function slugifyDish(text: string): string {
  return text
    .toLowerCase()
    .replace(/[^a-z0-9]+/g, '-')
    .replace(/^-+|-+$/g, '')
}

/**
 * Strip trailing parenthetical qualifiers such as `(Special)`, `(Combo)`, `(Large)`,
 * `(Regular)`, or `(Coastal)` so variants collapse cleanly under one base dish card.
 */
export function parseDishBaseAndVariant(fullName: string): {
  baseName: string
  baseKey: string
  variantLabel: string
} {
  const tags: string[] = []
  let current = fullName.trim()
  while (true) {
    const match = current.match(/^(.*?)\s*\(([^()]+)\)\s*$/)
    if (!match) break
    tags.unshift(match[2].trim())
    current = match[1].trim()
  }
  const baseName = current || fullName.trim()
  const baseKey = slugifyDish(baseName)
  const variantLabel = tags.length > 0 ? tags.join(' • ') : 'Standard'
  return { baseName, baseKey, variantLabel }
}

/** Map any base dish name deterministically to one of the 7 sticky menu sections. */
export function classifyDishSection(baseName: string, fallbackCuisine?: string): MenuSection {
  const n = baseName.toLowerCase()

  if (/biryani|jeera rice|lemon rice|pulao/.test(n)) return 'Biryani & Rice'
  if (/fried rice|noodle|manchurian|chilli paneer|kung pao|schezwan|hakka|chow/.test(n)) return 'Chinese'
  if (/dosa|idli|vada\b|upma|uttapam|pongal|appam/.test(n) && !/vada pav/.test(n)) return 'South Indian'
  if (/pani puri|bhel|pav bhaji|vada pav|dabeli|kathi roll|chaat|samosa/.test(n) && !/sprouts/.test(n)) {
    return 'Street Food'
  }
  if (/salad|quinoa|sprouts|khichdi|grilled chicken bowl|bowl/.test(n)) return 'Healthy'
  if (/brownie|custard|gulab jamun|jamun|rasmalai|chikki|kulfi|dessert|halwa/.test(n)) return 'Desserts'
  if (/paratha|butter chicken|chole|dal |kadai|paneer butter|rogan josh|crab|fish|prawn|thali|chettinad/.test(n)) {
    return 'Mains'
  }

  const c = (fallbackCuisine || '').toLowerCase()
  if (c.includes('biryani')) return 'Biryani & Rice'
  if (c.includes('chinese')) return 'Chinese'
  if (c.includes('south')) return 'South Indian'
  if (c.includes('street')) return 'Street Food'
  if (c.includes('healthy')) return 'Healthy'
  if (c.includes('dessert')) return 'Desserts'
  return 'Mains'
}

const VARIANT_ORDER_RANK: Record<string, number> = {
  standard: 0,
  regular: 1,
  coastal: 2,
  special: 3,
  combo: 4,
  large: 5,
}

function variantSortRank(v: DishVariant): number {
  const first = v.label.split('•')[0].trim().toLowerCase()
  return VARIANT_ORDER_RANK[first] ?? 9
}

/**
 * Group raw menu `Dish[]` into one `GroupedDish` per base dish, preserving each option's
 * exact `dish_id`, price, diet, allergens, and blocked state.
 */
export function groupDishesByBase(dishes: Dish[], fallbackCuisine?: string): GroupedDish[] {
  const map = new Map<string, GroupedDish>()

  for (const d of dishes) {
    const { baseName, baseKey, variantLabel } = parseDishBaseAndVariant(d.name)
    let entry = map.get(baseKey)
    if (!entry) {
      entry = {
        baseKey,
        baseName,
        section: classifyDishSection(baseName, fallbackCuisine),
        variants: [],
        defaultDishId: d.id,
      }
      map.set(baseKey, entry)
    }
    entry.variants.push({ label: variantLabel, dish: d })
  }

  for (const group of map.values()) {
    group.variants.sort((a, b) => {
      const rankDiff = variantSortRank(a) - variantSortRank(b)
      if (rankDiff !== 0) return rankDiff
      const priceDiff = a.dish.price - b.dish.price
      if (priceDiff !== 0) return priceDiff
      return a.dish.id.localeCompare(b.dish.id)
    })
    // Disambiguate identical variant labels (duplicate rows with different price/prep)
    const labelCounts = new Map<string, number>()
    for (const v of group.variants) {
      labelCounts.set(v.label, (labelCounts.get(v.label) || 0) + 1)
    }
    const labelSeen = new Map<string, number>()
    group.variants = group.variants.map((v) => {
      if ((labelCounts.get(v.label) || 0) <= 1) return v
      const count = (labelSeen.get(v.label) || 0) + 1
      labelSeen.set(v.label, count)
      return {
        ...v,
        label: `${v.label} (${v.dish.prep_minutes}m)`,
      }
    })
    const firstAllowed = group.variants.find((v) => v.dish.allowed_for_user)
    group.defaultDishId = (firstAllowed ?? group.variants[0]).dish.id
  }

  return Array.from(map.values())
}

/** Filter, sort, and bucket grouped dishes into the 7 non-empty sticky menu sections. */
export function buildMenuSections(
  groups: GroupedDish[],
  opts: {
    search?: string
    vegOnly?: boolean
    sort?: MenuSortOption
  } = {},
): MenuSectionGroup[] {
  const q = (opts.search || '').trim().toLowerCase()
  const vegOnly = Boolean(opts.vegOnly)
  const sort = opts.sort || 'recommended'

  const filtered: GroupedDish[] = []
  for (const g of groups) {
    const matchingVariants = g.variants.filter((v) => {
      if (vegOnly && v.dish.veg_type !== 'veg') return false
      if (q) {
        const hay = `${g.baseName} ${g.section} ${v.dish.name} ${v.label}`.toLowerCase()
        return hay.includes(q)
      }
      return true
    })
    if (matchingVariants.length === 0) continue
    const defaultStillPresent = matchingVariants.some((v) => v.dish.id === g.defaultDishId)
    const firstAllowed = matchingVariants.find((v) => v.dish.allowed_for_user)
    filtered.push({
      ...g,
      variants: matchingVariants,
      defaultDishId: defaultStillPresent
        ? g.defaultDishId
        : (firstAllowed ?? matchingVariants[0]).dish.id,
    })
  }

  const representative = (g: GroupedDish): Dish =>
    (g.variants.find((v) => v.dish.id === g.defaultDishId) ?? g.variants[0]).dish

  const sorter = (a: GroupedDish, b: GroupedDish): number => {
    const da = representative(a)
    const db = representative(b)
    if (sort === 'price_asc') return da.price - db.price || a.baseName.localeCompare(b.baseName)
    if (sort === 'price_desc') return db.price - da.price || a.baseName.localeCompare(b.baseName)
    if (sort === 'rating_desc') return db.rating - da.rating || a.baseName.localeCompare(b.baseName)
    // recommended: allowed first, then rating desc, then name
    if (da.allowed_for_user !== db.allowed_for_user) return da.allowed_for_user ? -1 : 1
    return db.rating - da.rating || a.baseName.localeCompare(b.baseName)
  }

  const buckets = new Map<MenuSection, GroupedDish[]>()
  for (const g of filtered) {
    const list = buckets.get(g.section) || []
    list.push(g)
    buckets.set(g.section, list)
  }

  const sections: MenuSectionGroup[] = []
  for (const sec of MENU_SECTIONS) {
    const list = buckets.get(sec)
    if (!list || list.length === 0) continue
    list.sort(sorter)
    sections.push({ section: sec, slug: slugifyDish(sec), dishes: list })
  }
  return sections
}

/**
 * Guarantee zero duplicate `src` values on one screen.
 * Picks the first candidate URL not already in `usedUrls`, records it, and
 * falls back to a caller-supplied unique SVG placeholder if exhausted.
 */
export function allocateUniqueImageUrl(
  candidates: readonly string[],
  usedUrls: Set<string>,
  fallbackDataUri: string,
): string {
  for (const url of candidates) {
    if (url && !usedUrls.has(url)) {
      usedUrls.add(url)
      return url
    }
  }
  usedUrls.add(fallbackDataUri)
  return fallbackDataUri
}
