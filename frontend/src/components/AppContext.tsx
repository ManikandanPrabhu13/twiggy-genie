"use client";

import {
  createContext,
  useCallback,
  useContext,
  useEffect,
  useMemo,
  useState,
} from "react";
import { ApiError, api } from "@/lib/api";
import {
  DEFAULT_PREFERENCES,
  loadPreferences,
  loadStoredCartId,
  loadStoredConversationId,
  savePreferences,
  saveStoredCartId,
  saveStoredConversationId,
} from "@/lib/storage";
import type { Cart, ReadinessResponse, UserPreferences } from "@/lib/types";

interface Toast {
  id: number;
  message: string;
  kind: "info" | "success" | "error";
}

interface AppContextValue {
  preferences: UserPreferences;
  updatePreferences: (next: UserPreferences) => void;
  cart: Cart | null;
  cartError: string | null;
  cartUnavailable: boolean;
  cartLoading: boolean;
  cartDrawerOpen: boolean;
  setCartDrawerOpen: (open: boolean) => void;
  refreshCart: () => Promise<void>;
  addToCart: (restaurantId: string, dishId: string, quantity?: number) => Promise<boolean>;
  updateCartItem: (itemId: number, quantity: number) => Promise<void>;
  removeCartItem: (itemId: number) => Promise<void>;
  clearCart: () => Promise<void>;
  resetCartState: () => void;
  conversationId: string | null;
  setConversationId: (id: string | null) => void;
  readiness: ReadinessResponse | null;
  toast: (message: string, kind?: Toast["kind"]) => void;
}

const AppContext = createContext<AppContextValue | null>(null);

export function AppProvider({ children }: { children: React.ReactNode }) {
  const [preferences, setPreferences] = useState<UserPreferences>(DEFAULT_PREFERENCES);
  const [cart, setCart] = useState<Cart | null>(null);
  const [cartError, setCartError] = useState<string | null>(null);
  const [cartUnavailable, setCartUnavailable] = useState(false);
  const [cartLoading, setCartLoading] = useState(false);
  const [cartDrawerOpen, setCartDrawerOpen] = useState(false);
  const [conversationId, setConversationIdState] = useState<string | null>(null);
  const [readiness, setReadiness] = useState<ReadinessResponse | null>(null);
  const [toasts, setToasts] = useState<Toast[]>([]);

  const toast = useCallback((message: string, kind: Toast["kind"] = "info") => {
    const id = Date.now() + Math.floor(Math.random() * 1000);
    setToasts((prev) => [...prev.slice(-2), { id, message, kind }]);
    window.setTimeout(() => {
      setToasts((prev) => prev.filter((t) => t.id !== id));
    }, 3500);
  }, []);

  const updatePreferences = useCallback((next: UserPreferences) => {
    setPreferences(next);
    savePreferences(next);
  }, []);

  const setConversationId = useCallback((id: string | null) => {
    setConversationIdState(id);
    saveStoredConversationId(id);
  }, []);

  const resetCartState = useCallback(() => {
    setCart(null);
    saveStoredCartId(null);
    setCartError(null);
  }, []);

  const refreshCart = useCallback(async () => {
    const storedId = loadStoredCartId();
    if (!storedId) {
      setCart(null);
      return;
    }
    setCartLoading(true);
    setCartError(null);
    try {
      const data = await api.getCart(storedId);
      setCart(data);
      setCartUnavailable(false);
    } catch (err) {
      if (err instanceof ApiError && err.isServiceUnavailable) {
        setCartUnavailable(true);
        setCartError(err.detail);
      } else if (err instanceof ApiError && (err.isNotFound || err.isForbidden)) {
        saveStoredCartId(null);
        setCart(null);
      } else {
        setCartError(err instanceof Error ? err.message : "Failed to load cart");
      }
    } finally {
      setCartLoading(false);
    }
  }, []);

  useEffect(() => {
    setPreferences(loadPreferences());
    setConversationIdState(loadStoredConversationId());
    api
      .getReady()
      .then((data) => {
        setReadiness(data);
        if (data.database !== "available") {
          setCartUnavailable(true);
        }
      })
      .catch(() => {
        setReadiness(null);
      });
    void refreshCart();
  }, [refreshCart]);

  const addToCart = useCallback(
    async (restaurantId: string, dishId: string, quantity = 1): Promise<boolean> => {
      setCartLoading(true);
      setCartError(null);
      try {
        let activeCart = cart;
        if (!activeCart || activeCart.status !== "OPEN" || activeCart.restaurant_id !== restaurantId) {
          activeCart = await api.createCart(restaurantId);
          saveStoredCartId(activeCart.id);
        }
        const updated = await api.addCartItem(activeCart.id, dishId, quantity);
        setCart(updated);
        setCartUnavailable(false);
        toast("Added to cart", "success");
        return true;
      } catch (err) {
        if (err instanceof ApiError && err.isServiceUnavailable) {
          setCartUnavailable(true);
          setCartError(err.detail);
          toast("Cart requires PostgreSQL (DATABASE_URL not configured)", "error");
        } else {
          const msg = err instanceof Error ? err.message : "Unable to add item to cart";
          setCartError(msg);
          toast(msg, "error");
        }
        return false;
      } finally {
        setCartLoading(false);
      }
    },
    [cart, toast]
  );

  const updateCartItem = useCallback(
    async (itemId: number, quantity: number) => {
      if (!cart) return;
      setCartLoading(true);
      try {
        const updated = await api.updateCartItem(cart.id, itemId, quantity);
        setCart(updated);
      } catch (err) {
        toast(err instanceof Error ? err.message : "Failed to update quantity", "error");
      } finally {
        setCartLoading(false);
      }
    },
    [cart, toast]
  );

  const removeCartItem = useCallback(
    async (itemId: number) => {
      if (!cart) return;
      setCartLoading(true);
      try {
        const updated = await api.removeCartItem(cart.id, itemId);
        setCart(updated);
        toast("Item removed", "info");
      } catch (err) {
        toast(err instanceof Error ? err.message : "Failed to remove item", "error");
      } finally {
        setCartLoading(false);
      }
    },
    [cart, toast]
  );

  const clearCart = useCallback(async () => {
    if (!cart) return;
    setCartLoading(true);
    try {
      const updated = await api.clearCart(cart.id);
      setCart(updated);
      toast("Cart cleared", "info");
    } catch (err) {
      toast(err instanceof Error ? err.message : "Failed to clear cart", "error");
    } finally {
      setCartLoading(false);
    }
  }, [cart, toast]);

  const contextValue = useMemo<AppContextValue>(
    () => ({
      preferences,
      updatePreferences,
      cart,
      cartError,
      cartUnavailable,
      cartLoading,
      cartDrawerOpen,
      setCartDrawerOpen,
      refreshCart,
      addToCart,
      updateCartItem,
      removeCartItem,
      clearCart,
      resetCartState,
      conversationId,
      setConversationId,
      readiness,
      toast,
    }),
    [
      preferences,
      updatePreferences,
      cart,
      cartError,
      cartUnavailable,
      cartLoading,
      cartDrawerOpen,
      refreshCart,
      addToCart,
      updateCartItem,
      removeCartItem,
      clearCart,
      resetCartState,
      conversationId,
      setConversationId,
      readiness,
      toast,
    ]
  );

  return (
    <AppContext.Provider value={contextValue}>
      {children}
      {toasts.length > 0 && (
        <div className="fixed bottom-4 right-4 z-50 flex flex-col gap-2">
          {toasts.map((t) => (
            <div
              key={t.id}
              className="rounded-xl border px-4 py-2.5 text-sm font-medium shadow-md"
              style={{
                background:
                  t.kind === "error"
                    ? "#fff5f2"
                    : t.kind === "success"
                      ? "#ebf5ee"
                      : "#ffffff",
                borderColor:
                  t.kind === "error"
                    ? "#f0c7be"
                    : t.kind === "success"
                      ? "#b9dfc4"
                      : "var(--border)",
                color:
                  t.kind === "error"
                    ? "#8a2d19"
                    : t.kind === "success"
                      ? "#1f5a30"
                      : "var(--ink)",
              }}
            >
              {t.message}
            </div>
          ))}
        </div>
      )}
    </AppContext.Provider>
  );
}

export function useApp() {
  const ctx = useContext(AppContext);
  if (!ctx) throw new Error("useApp must be used inside AppProvider");
  return ctx;
}
