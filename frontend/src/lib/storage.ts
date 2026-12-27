import type { UserPreferences } from "./types";

const PREFS_KEY = "twiggy_genie_demo_prefs_v1";
const CART_KEY = "twiggy_genie_demo_cart_id_v1";
const CONVERSATION_KEY = "twiggy_genie_demo_conv_id_v1";

export const DEFAULT_PREFERENCES: UserPreferences = {
  veg_type: "",
  jain_friendly: false,
  allergens: [],
  city: "",
  max_budget: "",
  cuisines: [],
  max_spice: "",
};

function safeRead(key: string): string | null {
  if (typeof window === "undefined") return null;
  try {
    return window.localStorage.getItem(key);
  } catch {
    return null;
  }
}

function safeWrite(key: string, value: string | null): void {
  if (typeof window === "undefined") return;
  try {
    if (value === null) {
      window.localStorage.removeItem(key);
    } else {
      window.localStorage.setItem(key, value);
    }
  } catch {
    // Ignore storage quota errors in restricted browsing contexts.
  }
}

export function loadPreferences(): UserPreferences {
  const raw = safeRead(PREFS_KEY);
  if (!raw) return DEFAULT_PREFERENCES;
  try {
    const parsed = JSON.parse(raw) as Partial<UserPreferences>;
    return { ...DEFAULT_PREFERENCES, ...parsed };
  } catch {
    return DEFAULT_PREFERENCES;
  }
}

export function savePreferences(prefs: UserPreferences): void {
  safeWrite(PREFS_KEY, JSON.stringify(prefs));
}

export function clearStoredPreferences(): void {
  safeWrite(PREFS_KEY, null);
}

export function loadStoredCartId(): number | null {
  const raw = safeRead(CART_KEY);
  if (!raw) return null;
  const parsed = Number(raw);
  return Number.isInteger(parsed) && parsed > 0 ? parsed : null;
}

export function saveStoredCartId(cartId: number | null): void {
  safeWrite(CART_KEY, cartId === null ? null : String(cartId));
}

export function loadStoredConversationId(): string | null {
  return safeRead(CONVERSATION_KEY);
}

export function saveStoredConversationId(id: string | null): void {
  safeWrite(CONVERSATION_KEY, id);
}

export function clearStoredConversationId(): void {
  safeWrite(CONVERSATION_KEY, null);
}
