"use client";

import Link from "next/link";
import { Minus, Plus, ShoppingBag, Trash2, X } from "lucide-react";
import { useApp } from "./AppContext";
import { EmptyState, ErrorBanner, formatRupees } from "./Badges";

export function CartDrawer() {
  const {
    cart,
    cartError,
    cartUnavailable,
    cartLoading,
    cartDrawerOpen,
    setCartDrawerOpen,
    updateCartItem,
    removeCartItem,
    clearCart,
  } = useApp();

  if (!cartDrawerOpen) return null;

  return (
    <div className="fixed inset-0 z-50 flex justify-end">
      <button
        aria-label="Close cart overlay"
        className="absolute inset-0 bg-black/25 backdrop-blur-[1px]"
        onClick={() => setCartDrawerOpen(false)}
      />
      <aside className="relative z-10 flex h-full w-full max-w-md flex-col border-l border-[#e7dfd4] bg-[#faf8f5] shadow-xl">
        <div className="flex items-center justify-between border-b border-[#e7dfd4] bg-white px-5 py-4">
          <div className="flex items-center gap-2.5">
            <ShoppingBag className="h-5 w-5 text-[#d94f2a]" />
            <div>
              <h2 className="text-base font-semibold">Your Cart</h2>
              {cart && (
                <p className="text-xs text-[#6b6159]">
                  Restaurant {cart.restaurant_id} · Cart #{cart.id}
                </p>
              )}
            </div>
          </div>
          <button
            onClick={() => setCartDrawerOpen(false)}
            className="rounded-lg p-1.5 text-[#6b6159] hover:bg-[#f4efe8]"
            aria-label="Close cart"
          >
            <X className="h-5 w-5" />
          </button>
        </div>

        <div className="flex-1 overflow-y-auto p-5">
          {cartUnavailable && (
            <div className="mb-4">
              <ErrorBanner
                title="Persistent cart unavailable"
                message={
                  cartError ||
                  "PostgreSQL is not configured on the backend (DATABASE_URL unset)."
                }
                hint="Discovery, intelligence, and chat UI remain available. Configure PostgreSQL to enable persistent carts and orders."
              />
            </div>
          )}

          {!cartUnavailable && cartError && (
            <div className="mb-4">
              <ErrorBanner message={cartError} />
            </div>
          )}

          {!cart || cart.items.length === 0 ? (
            <EmptyState
              title="Your cart is empty"
              description="Discover dishes or ask Twiggy Genie to recommend something, then add items here to preview checkout."
              action={
                <Link
                  href="/discover"
                  onClick={() => setCartDrawerOpen(false)}
                  className="btn-primary inline-block px-4 py-2 text-sm"
                >
                  Browse Menu
                </Link>
              }
            />
          ) : (
            <div className="space-y-3">
              {cart.items.map((item) => (
                <div key={item.id ?? item.dish_id} className="card p-4">
                  <div className="flex items-start justify-between gap-3">
                    <div>
                      <p className="text-sm font-semibold text-[#1a1614]">
                        {item.name || item.dish_id}
                      </p>
                      <p className="text-xs text-[#6b6159]">
                        {item.dish_id} · {formatRupees(item.unit_price)} each
                      </p>
                    </div>
                    <p className="text-sm font-semibold">{formatRupees(item.line_total)}</p>
                  </div>

                  <div className="mt-3 flex items-center justify-between">
                    <div className="inline-flex items-center gap-1 rounded-lg border border-[#e7dfd4] bg-[#faf8f5] p-0.5">
                      <button
                        disabled={cartLoading || item.id === null || item.quantity <= 1}
                        onClick={() =>
                          item.id !== null && void updateCartItem(item.id, item.quantity - 1)
                        }
                        className="rounded-md p-1 hover:bg-white disabled:opacity-40"
                        aria-label="Decrease quantity"
                      >
                        <Minus className="h-3.5 w-3.5" />
                      </button>
                      <span className="min-w-7 text-center text-xs font-semibold">
                        {item.quantity}
                      </span>
                      <button
                        disabled={cartLoading || item.id === null || item.quantity >= 50}
                        onClick={() =>
                          item.id !== null && void updateCartItem(item.id, item.quantity + 1)
                        }
                        className="rounded-md p-1 hover:bg-white disabled:opacity-40"
                        aria-label="Increase quantity"
                      >
                        <Plus className="h-3.5 w-3.5" />
                      </button>
                    </div>

                    <button
                      disabled={cartLoading || item.id === null}
                      onClick={() => item.id !== null && void removeCartItem(item.id)}
                      className="inline-flex items-center gap-1 text-xs font-medium text-[#b42318] hover:underline disabled:opacity-40"
                    >
                      <Trash2 className="h-3.5 w-3.5" /> Remove
                    </button>
                  </div>
                </div>
              ))}

              {cart.warnings.length > 0 && (
                <div className="card-subtle p-3 text-xs text-[#6b6159]">
                  {cart.warnings.map((w) => (
                    <p key={w}>{w}</p>
                  ))}
                </div>
              )}
            </div>
          )}
        </div>

        {cart && cart.items.length > 0 && (
          <div className="border-t border-[#e7dfd4] bg-white p-5">
            <div className="mb-3 flex items-center justify-between text-sm">
              <span className="text-[#6b6159]">Catalogue subtotal</span>
              <span className="text-lg font-bold">{formatRupees(cart.subtotal)}</span>
            </div>
            <p className="mb-4 text-[11px] text-[#6b6159]">
              Delivery fees, ETAs, and payments are not simulated or fabricated in this demo.
            </p>
            <div className="flex gap-2">
              <button
                disabled={cartLoading}
                onClick={() => void clearCart()}
                className="btn-secondary px-3.5 py-2.5 text-sm"
              >
                Clear
              </button>
              <Link
                href="/checkout"
                onClick={() => setCartDrawerOpen(false)}
                className="btn-primary flex-1 py-2.5 text-center text-sm"
              >
                Preview Checkout
              </Link>
            </div>
          </div>
        )}
      </aside>
    </div>
  );
}
