import fs from 'node:fs'
import path from 'node:path'
import { describe, expect, it } from 'vitest'
import { BASE_DISH_IMAGES, getDishImage } from './lib/foodImages'
import { parseDishBaseAndVariant } from './lib/menuGrouping'

describe('Discover menu image uniqueness (all 120 restaurants in dataset)', () => {
  it('assigns strictly unique URLs to every BASE_DISH_IMAGES entry and every file exists on disk', () => {
    const urls = Object.values(BASE_DISH_IMAGES)
    expect(new Set(urls).size).toBe(urls.length)
    for (const url of urls) {
      const diskPath = path.resolve(process.cwd(), 'public', url.replace(/^\/+/, ''))
      expect(fs.existsSync(diskPath), `Missing image file: ${diskPath}`).toBe(true)
    }
  })

  it('never repeats an image inside ANY of the 120 restaurant menus in data/dishes.csv', () => {
    const csvPath = path.resolve(process.cwd(), '..', 'data', 'dishes.csv')
    const rawLines = fs.readFileSync(csvPath, 'utf-8').trim().split(/\r?\n/)
    const byRestaurant = new Map()

    for (let i = 1; i < rawLines.length; i += 1) {
      const cols = rawLines[i].split(',')
      const restId = cols[1]
      const dishName = cols[2]
      const list = byRestaurant.get(restId) || []
      list.push(dishName)
      byRestaurant.set(restId, list)
    }

    expect(byRestaurant.size).toBe(120)

    for (const [restId, names] of byRestaurant.entries()) {
      const baseNames = Array.from(new Set(names.map((n) => parseDishBaseAndVariant(n).baseName)))
      const seenImages = new Set()
      for (const base of baseNames) {
        const img = getDishImage(base)
        expect(
          seenImages.has(img),
          `Duplicate image in restaurant ${restId} for base dish "${base}"`,
        ).toBe(false)
        seenImages.add(img)
      }
    }
  })
})
