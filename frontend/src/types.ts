export interface Profile {
  user_id: string
  email: string
  full_name: string
  diet: 'veg' | 'jain' | 'eggetarian' | 'nonveg'
  allergens: string[]
  default_budget: number
  city: string
  is_eval: boolean
}

export interface Address {
  id: string
  label: string
  line1: string
  city: string
  lat: number
  lng: number
  is_default: boolean
}

export interface Restaurant {
  id: string
  name: string
  city: string
  cuisine: string
  description: string
  lat: number
  lng: number
  rating: number
  open_hours: string
  is_open: boolean
  is_orderable_now: boolean
  open_status_reason: string
  price_band: number
  distance_km: number | null
  eta_minutes: number | null
  matching_safe_dishes: number | null
  injection_flagged: boolean
}

export interface Dish {
  id: string
  restaurant_id: string
  restaurant_name: string
  name: string
  veg_type: 'veg' | 'egg' | 'nonveg'
  jain_friendly: boolean
  spice_level: number
  allergens_known: boolean
  allergens: string[]
  price: number
  prep_minutes: number
  rating: number
  allowed_for_user: boolean
  safety_reason: string
  diet_ok: boolean
  allergen_ok: boolean
  unknown_allergens: boolean
  is_ambiguous_name: boolean
  duplicate_variant_ids: string[]
}

export interface SafeBasketCheck {
  name: string
  passed: boolean
  detail: string
}

export interface CartItem {
  id: string
  dish_id: string
  name: string
  veg_type: string
  jain_friendly: boolean
  spice_level: number
  allergens_known: boolean
  allergens: string[]
  unit_price: number
  quantity: number
  line_total: number
  prep_minutes: number
  diet_ok: boolean
  allergen_ok: boolean
  safety_reason: string
}

export interface CartSummary {
  cart_id: string
  version: number
  restaurant_id: string | null
  restaurant_name: string | null
  is_orderable_now: boolean
  open_status_reason: string
  items: CartItem[]
  item_count: number
  subtotal: number
  delivery_fee: number
  total_amount: number
  distance_km: number | null
  eta_minutes: number | null
  eta_source: string
  all_checks_passed: boolean
  high_value_required: boolean
  safety_checks: SafeBasketCheck[]
}

export interface OrderPreview {
  confirmation_id: string
  expires_at: string
  cart_version: number
  restaurant_id: string
  restaurant_name: string
  items: CartItem[]
  subtotal: number
  delivery_fee: number
  total_amount: number
  eta_minutes: number
  distance_km: number
  eta_source: string
  delivery_address_text: string
  high_value_required: boolean
  high_value_message: string | null
  all_checks_passed: boolean
  safety_checks: SafeBasketCheck[]
}

export interface OrderRecord {
  id: string
  user_id: string
  restaurant_id: string
  restaurant_name: string
  status: string
  subtotal: number
  delivery_fee: number
  total_amount: number
  eta_minutes: number
  delivery_address_text: string
  items: { dish_id: string; name: string; unit_price: number; quantity: number; line_total: number }[]
  status_history: { from_status: string | null; to_status: string; actor: string; note: string; created_at: string }[]
  created_at: string
  updated_at: string
}

export interface AgentStep {
  agent: string
  status: 'done' | 'blocked' | string
  duration_ms: number
  summary: string
}

export interface ToolTraceStep {
  tool: string
  agent?: string
  args: Record<string, unknown>
  ok: boolean
  summary: string
}

export interface StreamEvent {
  stage: string
  detail: string
  data?: Record<string, unknown>
}

export interface ConversationSummary {
  id: string
  title: string
  created_at: string
  updated_at: string
}

export interface RecommendationSummary {
  dish_id: string
  dish_name: string
  restaurant_id: string
  restaurant_name: string
  price: number
  eta_minutes: number
  spice_level: number
  allergens_known: boolean
  injection_flagged: boolean
  reason: string
}

export interface ChatMessage {
  id: string
  role: 'user' | 'assistant'
  content: string
  agent_steps?: AgentStep[]
  tool_trace?: ToolTraceStep[]
  preview?: OrderPreview | null
  events?: StreamEvent[]
  recommendations?: RecommendationSummary[]
}

export interface ContextualSuggestionItem {
  dish_id: string
  dish_name: string
  restaurant_id: string
  restaurant_name: string
  cuisine: string
  veg_type: 'veg' | 'egg' | 'nonveg'
  jain_friendly: boolean
  spice_level: number
  price: number
  estimated_total: number
  rating: number
  eta_minutes: number
  is_orderable_now: boolean
  why: string
}

export interface ContextualSuggestionsResponse {
  city: string
  ist_time: string
  daypart: string
  daypart_label: string
  weather_condition: string | null
  temperature_c: number | null
  weather_source: string
  headline: string
  reason: string
  is_after_hours: boolean
  suggestions: ContextualSuggestionItem[]
}

export interface GroupOrderItem {
  id: string
  participant_name: string
  is_mine: boolean
  dish_id: string
  dish_name: string
  unit_price: number
  quantity: number
  line_total: number
}

export interface GroupOrderParticipant {
  participant_key?: string
  name: string
  item_count: number
  subtotal: number
  items: GroupOrderItem[]
}

export interface GroupOrder {
  id: string
  share_code: string
  share_path: string
  title: string
  restaurant_id: string
  restaurant_name: string
  restaurant_city: string
  is_orderable_now: boolean
  open_status_reason: string
  status: 'OPEN' | 'LOCKED' | 'CANCELLED'
  is_expired: boolean
  is_host: boolean
  items: GroupOrderItem[]
  participants: GroupOrderParticipant[]
  item_count: number
  subtotal: number
  delivery_fee: number
  total_amount: number
  expires_at: string
  created_at: string
}
