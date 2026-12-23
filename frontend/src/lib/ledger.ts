import type { CartItem, CartSummary, OrderPreview } from '../types'

/** Format current wall-clock time strictly in Asia/Kolkata (IST) for header status strip. */
export function formatIstClock(date: Date = new Date()): string {
  return new Intl.DateTimeFormat('en-IN', {
    timeZone: 'Asia/Kolkata',
    hour: '2-digit',
    minute: '2-digit',
    second: '2-digit',
    hour12: false,
  }).format(date)
}

/** Short deterministic FNV-1a hex fingerprint computed from real cart contents & version. */
export function computeSnapshotHash(
  version: number,
  restaurantId: string | null,
  items: Pick<CartItem, 'dish_id' | 'quantity' | 'unit_price'>[],
): string {
  const payload = [
    `v${version}`,
    restaurantId || 'empty',
    ...items
      .map((i) => `${i.dish_id}:${i.quantity}@${i.unit_price}`)
      .sort(),
  ].join('|')

  let hash = 0x811c9dc5
  for (let i = 0; i < payload.length; i++) {
    hash ^= payload.charCodeAt(i)
    hash = Math.imul(hash, 0x01000193)
  }
  return (hash >>> 0).toString(16).padStart(8, '0')
}

export function getSnapshotDiff(preview: OrderPreview, cart: CartSummary) {
  const previewHash = computeSnapshotHash(preview.cart_version, preview.restaurant_id, preview.items)
  const liveHash = computeSnapshotHash(cart.version, cart.restaurant_id, cart.items)
  const inSync = preview.cart_version === cart.version && previewHash === liveHash
  return { previewHash, liveHash, inSync }
}
