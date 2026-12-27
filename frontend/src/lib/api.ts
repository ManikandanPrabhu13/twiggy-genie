import type {
  Cart,
  ChatRequest,
  ChatResponse,
  CheckoutPreview,
  ComparisonResponse,
  ConversationDetailResponse,
  Dish,
  ListResponse,
  Order,
  RankingsResponse,
  ReadinessResponse,
  RecommendationRequest,
  RecommendationResponse,
  Restaurant,
  TopDishesResponse,
  VegType,
} from "./types";

/**
 * Backend base URL configured via NEXT_PUBLIC_API_BASE_URL.
 * Never place Gemini API keys or database credentials in frontend env vars.
 */
export const API_BASE_URL = (
  process.env.NEXT_PUBLIC_API_BASE_URL || "http://localhost:8000"
).replace(/\/$/, "");

const AUTH_TOKEN_KEY = "twiggy_genie_auth_token";

export function getAuthToken(): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(AUTH_TOKEN_KEY);
  } catch {
    return null;
  }
}

export function setAuthToken(token: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (token) {
      window.localStorage.setItem(AUTH_TOKEN_KEY, token);
    } else {
      window.localStorage.removeItem(AUTH_TOKEN_KEY);
    }
  } catch {
    // Ignore storage errors.
  }
}

/**
 * Legacy label preserved for UI display only. Authenticated requests use the
 * user's verified Bearer token — never a hardcoded shared user ID.
 */
export const DEMO_USER_ID = 1;
export const DEMO_USER_LABEL = "Bearer Auth Session";

export class ApiError extends Error {
  status: number;
  detail: string;

  constructor(status: number, detail: string) {
    super(detail);
    this.name = "ApiError";
    this.status = status;
    this.detail = detail;
  }

  get isServiceUnavailable(): boolean {
    return this.status === 503;
  }

  get isForbidden(): boolean {
    return this.status === 403;
  }

  get isNotFound(): boolean {
    return this.status === 404;
  }
}

function buildQuery(params: Record<string, string | number | undefined | null>): string {
  const sp = new URLSearchParams();
  for (const [key, value] of Object.entries(params)) {
    if (value !== undefined && value !== null && value !== "") {
      sp.set(key, String(value));
    }
  }
  const qs = sp.toString();
  return qs ? `?${qs}` : "";
}

async function request<T>(
  path: string,
  options: RequestInit & { includeUser?: boolean } = {}
): Promise<T> {
  const { includeUser = false, headers, ...rest } = options;
  const token = includeUser ? getAuthToken() : null;
  if (includeUser && !token) {
    throw new ApiError(
      401,
      "Authentication required. Sign in or mint a session token via POST /api/eval/token."
    );
  }
  const mergedHeaders: Record<string, string> = {
    Accept: "application/json",
    ...(rest.body ? { "Content-Type": "application/json" } : {}),
    ...(token ? { Authorization: `Bearer ${token}` } : {}),
    ...(headers as Record<string, string> | undefined),
  };

  let res: Response;
  try {
    res = await fetch(`${API_BASE_URL}${path}`, {
      ...rest,
      headers: mergedHeaders,
      cache: "no-store",
    });
  } catch {
    throw new ApiError(
      0,
      `Unable to reach Twiggy Genie API at ${API_BASE_URL}. Ensure the FastAPI backend is running.`
    );
  }

  if (!res.ok) {
    let detail = `Request failed (${res.status})`;
    try {
      const data = await res.json();
      if (typeof data?.detail === "string") {
        detail = data.detail;
      } else if (Array.isArray(data?.detail) && data.detail[0]?.msg) {
        detail = data.detail[0].msg;
      }
    } catch {
      // Keep default status-based detail message.
    }
    throw new ApiError(res.status, detail);
  }

  return (await res.json()) as T;
}

export const api = {
  // Health & readiness
  getHealth: () => request<{ status: string; project: string }>("/health"),
  getReady: () => request<ReadinessResponse>("/ready"),

  // Evaluation / demo authentication (not production signup/login)
  mintEvalToken: (body: {
    diet: "veg" | "jain" | "eggetarian" | "nonveg";
    allergens: string[];
    city: string;
    budget: number;
    address?: string;
  }) =>
    request<{ token: string }>("/api/eval/token", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  getProfile: () =>
    request<{
      user_id: number;
      diet: string;
      allergens: string[];
      city: string;
      budget: number;
      address: string;
    }>("/api/profile", { includeUser: true }),

  getAddresses: () =>
    request<
      Array<{
        id: number;
        label: string;
        address_line1: string;
        city: string;
        postal_code: string;
        is_default: boolean;
      }>
    >("/api/addresses", { includeUser: true }),

  // Chat (Gemini + MCP orchestrator)
  sendChat: (body: ChatRequest) =>
    request<ChatResponse>("/api/chat", {
      method: "POST",
      body: JSON.stringify(body),
      includeUser: true,
    }),
  getConversation: (conversationId: string) =>
    request<ConversationDetailResponse>(
      `/api/chat/${encodeURIComponent(conversationId)}`,
      { includeUser: true }
    ),
  deleteConversation: (conversationId: string) =>
    request<{ deleted: boolean }>(
      `/api/chat/${encodeURIComponent(conversationId)}`,
      { method: "DELETE", includeUser: true }
    ),

  // Discovery
  searchRestaurants: (params: {
    q?: string;
    city?: string;
    cuisine?: string;
    price_band?: number;
    offset?: number;
    limit?: number;
  } = {}) => request<ListResponse<Restaurant>>(`/api/restaurants${buildQuery(params)}`),

  getRestaurant: (restaurantId: string) =>
    request<Restaurant>(`/api/restaurants/${encodeURIComponent(restaurantId)}`),

  getRestaurantMenu: (restaurantId: string, limit = 50, offset = 0) =>
    request<ListResponse<Dish>>(
      `/api/restaurants/${encodeURIComponent(restaurantId)}/menu${buildQuery({ limit, offset })}`
    ),

  searchDishes: (params: {
    q?: string;
    restaurant_id?: string;
    veg_type?: VegType | "";
    min_spice?: number;
    max_spice?: number;
    min_price?: number;
    max_price?: number;
    offset?: number;
    limit?: number;
  } = {}) => request<ListResponse<Dish>>(`/api/dishes${buildQuery(params)}`),

  getDish: (dishId: string) =>
    request<Dish>(`/api/dishes/${encodeURIComponent(dishId)}`),

  // Food Intelligence
  getRestaurantRankings: (params: {
    city?: string;
    cuisine?: string;
    price_band?: number;
    limit?: number;
  } = {}) =>
    request<RankingsResponse>(
      `/api/intelligence/restaurants/rankings${buildQuery(params)}`
    ),

  getRestaurantTopDishes: (
    restaurantId: string,
    params: {
      limit?: number;
      veg_type?: VegType | "";
      cuisine?: string;
      max_spice?: number;
    } = {}
  ) =>
    request<TopDishesResponse>(
      `/api/restaurants/${encodeURIComponent(restaurantId)}/top-dishes${buildQuery(params)}`
    ),

  compareDish: (dishId: string, limit = 10) =>
    request<ComparisonResponse>(
      `/api/intelligence/dishes/${encodeURIComponent(dishId)}/compare${buildQuery({ limit })}`
    ),

  getRecommendations: (body: RecommendationRequest) =>
    request<RecommendationResponse>("/api/recommendations", {
      method: "POST",
      body: JSON.stringify(body),
    }),

  // Commerce (requires PostgreSQL on backend)
  createCart: (restaurantId: string) =>
    request<Cart>("/api/carts", {
      method: "POST",
      body: JSON.stringify({ restaurant_id: restaurantId }),
      includeUser: true,
    }),

  getCart: (cartId: number) =>
    request<Cart>(`/api/carts/${cartId}`, { includeUser: true }),

  addCartItem: (cartId: number, dishId: string, quantity = 1) =>
    request<Cart>(`/api/carts/${cartId}/items`, {
      method: "POST",
      body: JSON.stringify({ dish_id: dishId, quantity }),
      includeUser: true,
    }),

  updateCartItem: (cartId: number, itemId: number, quantity: number) =>
    request<Cart>(`/api/carts/${cartId}/items/${itemId}`, {
      method: "PATCH",
      body: JSON.stringify({ quantity }),
      includeUser: true,
    }),

  removeCartItem: (cartId: number, itemId: number) =>
    request<Cart>(`/api/carts/${cartId}/items/${itemId}`, {
      method: "DELETE",
      includeUser: true,
    }),

  clearCart: (cartId: number) =>
    request<Cart>(`/api/carts/${cartId}/items`, {
      method: "DELETE",
      includeUser: true,
    }),

  previewCheckout: (cartId: number) =>
    request<CheckoutPreview>(`/api/carts/${cartId}/checkout`, {
      method: "POST",
      includeUser: true,
    }),

  confirmOrder: (
    cartId: number,
    payload: {
      idempotency_key: string;
      explicit_confirmation: boolean;
      address_id: number;
    }
  ) =>
    request<Order>(`/api/carts/${cartId}/confirm`, {
      method: "POST",
      body: JSON.stringify(payload),
      includeUser: true,
    }),

  getOrders: () => request<Order[]>("/api/orders", { includeUser: true }),

  getOrder: (orderId: number) =>
    request<Order>(`/api/orders/${orderId}`, { includeUser: true }),

  getOrderTracking: (orderId: number) =>
    request<Order>(`/api/orders/${orderId}/tracking`, { includeUser: true }),

  cancelOrder: (orderId: number) =>
    request<Order>(`/api/orders/${orderId}/cancel`, {
      method: "POST",
      includeUser: true,
    }),
};
