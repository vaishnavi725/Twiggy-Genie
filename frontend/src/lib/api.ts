import type {
  Address,
  AgentStep,
  CartSummary,
  ContextualSuggestionsResponse,
  ConversationSummary,
  Dish,
  GroupOrder,
  OrderPreview,
  OrderRecord,
  Profile,
  RecommendationSummary,
  Restaurant,
  StreamEvent,
  ToolTraceStep,
} from '../types'

const TOKEN_KEY = 'twiggy_genie_token'
const API_BASE = (import.meta.env.VITE_API_BASE_URL || '').replace(/\/+$/, '')

function apiUrl(path: string): string {
  return `${API_BASE}${path}`
}

export function getStoredToken(): string | null {
  return localStorage.getItem(TOKEN_KEY)
}

export function setStoredToken(token: string | null): void {
  if (token) localStorage.setItem(TOKEN_KEY, token)
  else localStorage.removeItem(TOKEN_KEY)
}

export class ApiError extends Error {
  status: number
  constructor(message: string, status: number) {
    super(message)
    this.name = 'ApiError'
    this.status = status
  }
}

async function parseErrorResponse(resp: Response, fallbackPrefix: string): Promise<ApiError> {
  let msg = `${fallbackPrefix} (${resp.status})`
  try {
    const data = await resp.json()
    if (typeof data?.error?.message === 'string') {
      msg = data.error.message
    } else if (typeof data?.detail === 'string') {
      msg = data.detail
    } else if (Array.isArray(data?.detail) && data.detail.length > 0) {
      msg = data.detail
        .map((item: { msg?: string }) => item?.msg || '')
        .filter(Boolean)
        .join('; ') || msg
    }
  } catch {
    // ignore json parse error
  }
  return new ApiError(msg, resp.status)
}

// Deduplicate only concurrent identical in-flight catalog GETs (NEVER carts, orders, or profiles).
const inflightCatalogGets = new Map<string, Promise<unknown>>()

function dedupCatalogGet<T>(key: string, fetcher: () => Promise<T>): Promise<T> {
  const existing = inflightCatalogGets.get(key)
  if (existing) return existing as Promise<T>
  const promise = fetcher().finally(() => {
    inflightCatalogGets.delete(key)
  })
  inflightCatalogGets.set(key, promise)
  return promise
}

async function apiFetch<T>(path: string, init: RequestInit = {}): Promise<T> {
  const token = getStoredToken()
  const headers: Record<string, string> = {
    'Content-Type': 'application/json',
    ...((init.headers as Record<string, string>) || {}),
  }
  if (token) headers['Authorization'] = `Bearer ${token}`
  const resp = await fetch(apiUrl(path), { ...init, headers })
  if (!resp.ok) {
    throw await parseErrorResponse(resp, 'Request failed')
  }
  if (resp.status === 204) return undefined as T
  return resp.json() as Promise<T>
}

export const api = {
  register: (body: {
    email: string
    password: string
    full_name: string
    city: string
    diet: string
    allergens: string[]
    default_budget: number
  }) => apiFetch<{ access_token: string; user_id: string; email: string }>('/api/auth/register', { method: 'POST', body: JSON.stringify(body) }),

  login: (email: string, password: string) =>
    apiFetch<{ access_token: string; user_id: string; email: string }>('/api/auth/login', {
      method: 'POST',
      body: JSON.stringify({ email, password }),
    }),

  quickEvalToken: (body: { diet: string; allergens: string[]; city: string; budget: number }) =>
    apiFetch<{ token: string }>('/api/eval/token', { method: 'POST', body: JSON.stringify(body) }),

  getMe: () => apiFetch<Profile>('/api/users/me'),
  updateMe: (body: Partial<Profile>) => apiFetch<Profile>('/api/users/me', { method: 'PATCH', body: JSON.stringify(body) }),
  listAddresses: () => apiFetch<Address[]>('/api/users/me/addresses'),
  addAddress: (body: { label: string; line1: string; city: string; is_default?: boolean }) =>
    apiFetch<Address>('/api/users/me/addresses', { method: 'POST', body: JSON.stringify(body) }),
  deleteAddress: (id: string) => apiFetch<void>(`/api/users/me/addresses/${id}`, { method: 'DELETE' }),

  searchRestaurants: (params: Record<string, string>) => {
    const qs = new URLSearchParams(params).toString()
    const path = `/api/restaurants?${qs}`
    return dedupCatalogGet(path, () =>
      apiFetch<{ items: Restaurant[]; total: number; page: number; page_size: number; has_more: boolean }>(path),
    )
  },

  getMenu: (restaurantId: string, includeExcluded = true) => {
    const path = `/api/restaurants/${restaurantId}/menu?include_excluded=${includeExcluded}`
    return dedupCatalogGet(path, () =>
      apiFetch<{ restaurant: Restaurant; dishes: Dish[]; excluded_count: number; excluded_summary: { dish_id: string; name: string; reason: string }[] }>(path),
    )
  },

  getCart: () => apiFetch<CartSummary>('/api/cart'),
  addToCart: (dish_id: string, quantity = 1, replace_restaurant = false) =>
    apiFetch<CartSummary>('/api/cart/items', { method: 'POST', body: JSON.stringify({ dish_id, quantity, replace_restaurant }) }),
  updateCartItem: (dish_id: string, quantity: number) =>
    apiFetch<CartSummary>(`/api/cart/items/${dish_id}`, { method: 'PATCH', body: JSON.stringify({ quantity }) }),
  clearCart: () => apiFetch<CartSummary>('/api/cart', { method: 'DELETE' }),

  previewOrder: (address_id?: string | null) =>
    apiFetch<OrderPreview>('/api/orders/preview', { method: 'POST', body: JSON.stringify({ address_id: address_id || null }) }),
  placeOrder: (confirmation_id: string, high_value_confirmed = false) =>
    apiFetch<OrderRecord>('/api/orders', { method: 'POST', body: JSON.stringify({ confirmation_id, high_value_confirmed }) }),
  listOrders: () => apiFetch<OrderRecord[]>('/api/orders'),
  cancelOrder: (orderId: string, reason = 'Cancelled by user') =>
    apiFetch<OrderRecord>(`/api/orders/${orderId}/cancel`, { method: 'POST', body: JSON.stringify({ reason }) }),

  getSuggestions: (params: { city?: string; weather?: string; limit?: number } = {}) => {
    const qs = new URLSearchParams()
    if (params.city) qs.set('city', params.city)
    if (params.weather) qs.set('weather', params.weather)
    if (params.limit) qs.set('limit', String(params.limit))
    return apiFetch<ContextualSuggestionsResponse>(`/api/suggestions?${qs.toString()}`)
  },

  createGroupOrder: (restaurant_id: string, title = 'Group Order') =>
    apiFetch<GroupOrder>('/api/group-orders', {
      method: 'POST',
      body: JSON.stringify({ restaurant_id, title }),
    }),
  listGroupOrders: () => apiFetch<GroupOrder[]>('/api/group-orders'),
  getGroupOrder: (shareCode: string) => apiFetch<GroupOrder>(`/api/group-orders/${shareCode}`),
  addGroupOrderItem: (shareCode: string, dish_id: string, quantity = 1) =>
    apiFetch<GroupOrder>(`/api/group-orders/${shareCode}/items`, {
      method: 'POST',
      body: JSON.stringify({ dish_id, quantity }),
    }),
  removeGroupOrderItem: (shareCode: string, itemId: string) =>
    apiFetch<GroupOrder>(`/api/group-orders/${shareCode}/items/${itemId}`, { method: 'DELETE' }),
  importGroupToCart: (shareCode: string) =>
    apiFetch<{ group: GroupOrder; cart: CartSummary }>(`/api/group-orders/${shareCode}/import-to-cart`, {
      method: 'POST',
    }),
  cancelGroupOrder: (shareCode: string) =>
    apiFetch<GroupOrder>(`/api/group-orders/${shareCode}/cancel`, { method: 'POST' }),

  async streamOrders(handlers: {
    signal: AbortSignal
    onOpen?: () => void
    onSnapshot: (orders: OrderRecord[]) => void
    onOrderUpdate: (order: OrderRecord) => void
  }): Promise<void> {
    const token = getStoredToken()
    const resp = await fetch(apiUrl('/api/orders/stream'), {
      method: 'GET',
      headers: {
        Accept: 'text/event-stream',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      signal: handlers.signal,
    })
    if (!resp.ok || !resp.body) {
      throw await parseErrorResponse(resp, 'Order stream failed')
    }
    handlers.onOpen?.()

    const reader = resp.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''

    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const blocks = buffer.split('\n\n')
      buffer = blocks.pop() || ''
      for (const block of blocks) {
        if (!block || block.startsWith(':')) continue
        const lines = block.split('\n')
        let eventType = 'message'
        let dataRaw = ''
        for (const line of lines) {
          if (line.startsWith('event:')) eventType = line.slice(6).trim()
          if (line.startsWith('data:')) dataRaw += line.slice(5).trim()
        }
        if (!dataRaw) continue
        const parsed = JSON.parse(dataRaw)
        if (eventType === 'order_snapshot' && Array.isArray(parsed?.orders)) {
          handlers.onSnapshot(parsed.orders as OrderRecord[])
        } else if (eventType === 'order_update' && parsed?.id) {
          handlers.onOrderUpdate(parsed as OrderRecord)
        }
      }
    }
    if (!handlers.signal.aborted) {
      throw new Error('Order stream disconnected.')
    }
  },

  listConversations: () => apiFetch<ConversationSummary[]>('/api/chat/conversations'),
  createConversation: () => apiFetch<ConversationSummary>('/api/chat/conversations', { method: 'POST' }),
  getMessages: (convId: string) =>
    apiFetch<{ id: string; role: 'user' | 'assistant'; content: string; tool_trace: ToolTraceStep[]; metadata: { preview?: OrderPreview; agent_steps?: AgentStep[] } }[]>(
      `/api/chat/conversations/${convId}/messages`,
    ),

  async streamChat(
    message: string,
    conversationId: string | null,
    onEvent: (ev: StreamEvent) => void,
    language?: string,
  ): Promise<{
    conversation_id: string
    language?: string
    reply: string
    agent_steps?: AgentStep[]
    tool_trace: ToolTraceStep[]
    preview: OrderPreview | null
    order: OrderRecord | null
    cart: CartSummary | null
    recommendations?: RecommendationSummary[]
  }> {
    const token = getStoredToken()
    const resp = await fetch(apiUrl('/api/chat/stream'), {
      method: 'POST',
      headers: {
        'Content-Type': 'application/json',
        ...(token ? { Authorization: `Bearer ${token}` } : {}),
      },
      body: JSON.stringify({ message, conversation_id: conversationId, language: language || null }),
    })
    if (!resp.ok || !resp.body) {
      throw await parseErrorResponse(resp, 'Chat stream failed')
    }

    const reader = resp.body.getReader()
    const decoder = new TextDecoder()
    let buffer = ''
    let finalData: unknown = null

    while (true) {
      const { value, done } = await reader.read()
      if (done) break
      buffer += decoder.decode(value, { stream: true })
      const blocks = buffer.split('\n\n')
      buffer = blocks.pop() || ''
      for (const block of blocks) {
        const lines = block.split('\n')
        let eventType = 'message'
        let dataRaw = ''
        for (const line of lines) {
          if (line.startsWith('event:')) eventType = line.slice(6).trim()
          if (line.startsWith('data:')) dataRaw += line.slice(5).trim()
        }
        if (!dataRaw) continue
        const parsed = JSON.parse(dataRaw)
        if (eventType === 'done') finalData = parsed
        else onEvent(parsed as StreamEvent)
      }
    }
    if (!finalData) throw new Error('Stream ended without final response.')
    return finalData as {
      conversation_id: string
      reply: string
      agent_steps?: AgentStep[]
      tool_trace: ToolTraceStep[]
      preview: OrderPreview | null
      order: OrderRecord | null
      cart: CartSummary | null
      recommendations?: RecommendationSummary[]
    }
  },
}
