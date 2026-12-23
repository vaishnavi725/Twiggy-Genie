export const en = {
  // Brand & common
  brand: 'Twiggy Genie',
  tagline: "Tell me what you're craving.",
  safeOrderingBadge: 'Safe AI Food Ordering',
  languageLabel: 'Language',
  illustrativeNote: 'Photos are illustrative (freely licensed Wikimedia Commons — see ATTRIBUTION.md).',
  booting: 'Booting Kitchen Core...',
  logout: 'Log out',

  // Navigation
  navHome: 'Home',
  navGenie: 'Genie',
  navDiscover: 'Discover',
  navOrders: 'Orders',
  navProfile: 'Profile',

  // Login / AuthPage
  welcomeBack: 'Welcome back',
  loginSubtitle: 'Sign in to your isolated cart, orders, and Genie session.',
  emailLabel: 'Email',
  passwordLabel: 'Password',
  emailPlaceholder: 'you@example.com',
  passwordPlaceholder: 'Enter your password',
  showPassword: 'Show password',
  hidePassword: 'Hide password',
  signIn: 'Sign in',
  signingIn: 'Signing in...',
  emptyCredentialsError: 'Please enter both your email address and password.',
  tryDemo: 'Try a demo account',

  // Genie Chat
  newChat: 'New Genie chat',
  kitchenFeed: 'Kitchen Feed',
  all: 'All',
  sessionLog: 'Session Log',
  restaurantsBtn: 'Restaurants',
  ordersBtn: 'Orders',
  engineOnline: 'Constraint Engine Online',
  whatCraving: 'What are you craving?',
  chatIntro:
    'Every request passes hard backend checks for diet, allergens (UNKNOWN excluded), budget, and IST open hours before previewing an order.',
  example1: 'order something spicy under 300 that arrives in 30 minutes, no peanuts, I am vegetarian',
  example2: 'get me a light jain lunch',
  example3: 'chinese food, I am allergic to soy',
  example4: 'show my cart',
  chatPlaceholder: 'Ask Genie: e.g. spicy veg under ₹300, no peanuts...',
  sendLabel: 'Send message',
  msgTooLong: 'Message is too long ({len}/{max} characters). Please shorten it.',
  confirmPlaceOrder: 'Yes, place order (₹{total})',
  confirmHighValue: 'Confirm (>₹2,000 extra check)',
  highValueAckText: 'High-Value Hold Gate: I confirm this order total (₹{total}) exceeds ₹2,000.',
  notNow: 'Not now',
  pipelineActive: 'SSE Pipeline Active...',
  toolTraceTitle: 'Real tool trace',
  agentPipeline: 'Agent pipeline',
  mcpToolCalls: 'MCP tool calls',

  // Live Cart
  liveCart: 'Live Cart',
  clearCart: 'Clear',
  emptyCart: 'Empty cart. Ask Genie or browse restaurants to add dishes.',
  subtotal: 'Subtotal',
  deliveryFee: 'Delivery fee',
  total: 'Total',
  open: 'OPEN',
  closed: 'CLOSED',
  holdGateNote: 'Hold Gate: Total > ₹2,000 requires checkbox confirmation before placing.',

  // Discover Page
  discoverTitle: 'Discover Restaurants',
  discoverSubtitle:
    'Guardrail overlays on every restaurant & dish. Photos are illustrative (freely licensed Wikimedia Commons — see ATTRIBUTION.md).',
  searchPlaceholder: 'Search name...',
  openNow: 'OPEN NOW',
  add: 'Add',
  illustrative: 'Illustrative',
  loadingRestaurants: 'Loading restaurants...',
  noMatchingRestaurants: 'No matching restaurants.',
  selectRestaurantHint: 'Select a restaurant to inspect its safety-audited menu.',
  switchRestaurantTitle: 'Switch restaurant and replace cart?',
  keepCart: 'Keep current cart',
  replaceCart: 'Replace cart',

  // Orders Page
  ordersTitle: 'Orders & Live Tracking',
  ordersSubtitle: 'Cancellation permitted only in PLACED or ACCEPTED state.',
  refresh: 'Refresh',
  cancel: 'Cancel',
  loadingOrders: 'Loading orders...',
  noOrders: 'No orders yet. Ask Genie to prepare your first Safe Basket!',

  // Profile Page
  profileEyebrow: 'Hard Safety Baseline',
  profileTitle: 'Profile & Safety Preferences',
  dietLabel: 'Diet',
  cityLabel: 'City',
  defaultBudgetLabel: 'Default Budget (₹)',
  declaredAllergensLabel: 'Declared Allergens (UNKNOWN dishes excluded automatically)',
  saveSafetyRules: 'Save safety rules',
  profileSaved: 'Safety profile saved.',
  deliveryAddressesTitle: 'Delivery Addresses',
  addressLabelPlaceholder: 'Label',
  streetAddressPlaceholder: 'Street address',
  noSavedAddress: 'No saved address — ETA uses documented default centroid for {city}.',
  defaultBadge: '(DEFAULT)',

  // Chef Home
  skip: 'Skip',
  askGenie: 'Ask Genie',
  safeFor: 'Safe for',
  loadingSafeDishes: 'Loading verified safe dishes for {city}...',
  orbitPaused: 'Orbit paused',
  hoverInspect: 'Hover any dish to inspect',
  afterHoursPreview: 'after-hours preview',
  swipeLabel: 'Safe picks in {city} • Swipe →',
} as const

export type TranslationKey = keyof typeof en
export type TranslationDict = Record<TranslationKey, string>
