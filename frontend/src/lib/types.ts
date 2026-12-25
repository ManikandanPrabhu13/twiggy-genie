export type VegType = "veg" | "egg" | "nonveg";

export const CITIES = [
  "Bengaluru",
  "Mumbai",
  "Delhi",
  "Hyderabad",
  "Chennai",
  "Pune",
] as const;

export const KNOWN_ALLERGENS = [
  "dairy",
  "egg",
  "gluten",
  "peanut",
  "shellfish",
  "soy",
  "tree_nut",
] as const;

export interface Restaurant {
  id: string;
  name: string;
  city: string;
  cuisine: string;
  description: string;
  lat: number;
  lng: number;
  rating: number;
  open_hours: string;
  is_open: boolean;
  price_band: number;
}

export interface Dish {
  id: string;
  restaurant_id: string;
  name: string;
  veg_type: VegType;
  jain_friendly: boolean;
  spice_level: number;
  allergens: string[];
  price: number;
  prep_minutes: number;
  rating: number;
}

export interface ListResponse<T> {
  items: T[];
  source: string;
}

export interface RankedItem<T = Restaurant | Dish> {
  item: T;
  score: number;
  explanation: string[];
  preference_matches?: string[];
  allergen_status?: string | null;
  source?: string;
}

export interface RankingsResponse {
  items: RankedItem<Restaurant>[];
  metric: string;
  unavailable_metrics: string[];
  source: string;
}

export interface TopDishesResponse {
  items: RankedItem<Dish>[];
  metric: string;
  unavailable_metrics: string[];
  source: string;
}

export interface ComparisonCandidate {
  dish: Dish;
  restaurant: Restaurant;
  confidence: number;
  equivalence: string;
  explanation: string[];
  value_score: number;
  value_formula: string;
  comparison: {
    price: { query: number; candidate: number };
    rating: { query: number; candidate: number };
    spice_level: { query: number; candidate: number };
    veg_type: { query: VegType; candidate: VegType };
  };
}

export interface ComparisonResponse {
  query_dish: Dish;
  candidates: ComparisonCandidate[];
  unavailable_metrics: string[];
  source: string;
}

export interface RecommendationRequest {
  veg_type?: VegType | null;
  cuisines?: string[];
  city?: string | null;
  min_budget?: number | null;
  max_budget?: number | null;
  max_spice?: number | null;
  jain_friendly?: boolean;
  allergens?: string[];
  dietary_restrictions?: string[];
  avoided_ingredients?: string[];
  limit?: number;
}

export interface RecommendationEntry {
  item: {
    dish: Dish;
    restaurant: Restaurant;
  };
  score: number;
  explanation: string[];
  preference_matches: string[];
  allergen_status: string | null;
  source: string;
}

export interface RecommendationResponse {
  recommendations: RecommendationEntry[];
  excluded_count: number;
  warnings: string[];
  source: string;
}

export interface CartItem {
  id: number | null;
  dish_id: string;
  name?: string;
  quantity: number;
  unit_price: number;
  line_total: number;
}

export interface Cart {
  id: number;
  user_id: number;
  restaurant_id: string;
  status: string;
  items: CartItem[];
  subtotal: number;
  warnings: string[];
}

export interface CheckoutPreview {
  cart_id: number;
  items: CartItem[];
  subtotal: number;
  total: number;
  requires_explicit_confirmation: boolean;
  order_created: boolean;
  simulated: boolean;
  warnings: string[];
}

export interface OrderStatusEvent {
  previous_status?: string | null;
  status: string;
  source?: string | null;
  at: string;
}

export interface Order {
  id: number;
  cart_id: number;
  user_id: number;
  status: string;
  subtotal: number;
  total: number;
  simulated: boolean;
  items: {
    dish_id: string;
    quantity: number;
    unit_price: number;
    item_total: number;
  }[];
  status_history: OrderStatusEvent[];
}

export interface ChatRequest {
  message: string;
  conversation_id?: string | null;
}

export interface ToolExecutionSummary {
  name: string;
  args: Record<string, unknown>;
  ok: boolean;
}

export interface ChatResponse {
  conversation_id: string;
  reply: string;
  tool_calls: ToolExecutionSummary[];
  warnings: string[];
  pending_checkout: CheckoutPreview | null;
  active_cart_id: number | null;
  clarification_needed: boolean;
}

export interface ConversationDetailResponse {
  conversation_id: string;
  user_id: number;
  messages: { role: string; content: string; at: string }[];
  hard_dietary_restrictions: Record<string, unknown>;
  preferences: Record<string, unknown>;
  last_restaurants: Partial<Restaurant>[];
  last_dishes: Partial<Dish>[];
  active_cart_id: number | null;
  pending_checkout: CheckoutPreview | null;
  updated_at: string;
}

export interface ReadinessResponse {
  status: string;
  database: string;
  catalogue: string;
}

export interface UserPreferences {
  // Hard dietary restrictions — kept strictly separate from soft preferences.
  veg_type: VegType | "";
  jain_friendly: boolean;
  allergens: string[];
  // Soft preferences
  city: string;
  max_budget: number | "";
  cuisines: string[];
  max_spice: number | "";
}
