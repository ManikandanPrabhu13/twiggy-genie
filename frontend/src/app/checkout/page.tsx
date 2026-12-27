"use client";

import Link from "next/link";
import { CheckCircle2, Loader2, ShieldCheck } from "lucide-react";
import { useEffect, useState } from "react";
import { useApp } from "@/components/AppContext";
import { EmptyState, ErrorBanner, formatRupees } from "@/components/Badges";
import { ApiError, api } from "@/lib/api";
import type { CheckoutPreview, Order } from "@/lib/types";

function generateKey(): string {
  return `web-${Date.now()}-${Math.random().toString(36).slice(2, 10)}`;
}

export default function CheckoutPage() {
  const { cart, cartUnavailable, resetCartState, toast } = useApp();

  const [preview, setPreview] = useState<CheckoutPreview | null>(null);
  const [loadingPreview, setLoadingPreview] = useState(false);
  const [addresses, setAddresses] = useState<
    Array<{ id: number; label: string; address_line1: string; city: string; is_default: boolean }>
  >([]);
  const [loadingAddresses, setLoadingAddresses] = useState(false);
  const [addressId, setAddressId] = useState("");
  const [explicitApproval, setExplicitApproval] = useState(false);
  const [idempotencyKey] = useState<string>(() => generateKey());
  const [confirming, setConfirming] = useState(false);
  const [placedOrder, setPlacedOrder] = useState<Order | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!cart || cart.items.length === 0 || placedOrder) return;
    setLoadingPreview(true);
    setLoadingAddresses(true);
    setError(null);
    api
      .previewCheckout(cart.id)
      .then((data) => setPreview(data))
      .catch((err) => {
        setError(
          err instanceof ApiError
            ? err.detail
            : err instanceof Error
              ? err.message
              : "Failed to load checkout preview."
        );
      })
      .finally(() => setLoadingPreview(false));
    api
      .getAddresses()
      .then((list) => {
        setAddresses(list);
        if (list.length > 0) {
          const def = list.find((a) => a.is_default) ?? list[0];
          setAddressId(String(def.id));
        } else {
          setAddressId("");
        }
      })
      .catch(() => {
        setAddresses([]);
        setAddressId("");
      })
      .finally(() => setLoadingAddresses(false));
  }, [cart, placedOrder]);

  const handleConfirm = async () => {
    if (!cart || !preview || !explicitApproval) return;
    const numericAddress = Number(addressId);
    if (!Number.isInteger(numericAddress) || numericAddress < 1) {
      setError("Please enter a valid positive numeric Address ID.");
      return;
    }

    setConfirming(true);
    setError(null);
    try {
      const order = await api.confirmOrder(cart.id, {
        idempotency_key: idempotencyKey,
        explicit_confirmation: true,
        address_id: numericAddress,
      });
      setPlacedOrder(order);
      resetCartState();
      toast(`Simulated order #${order.id} placed`, "success");
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : err instanceof Error
            ? err.message
            : "Order confirmation failed."
      );
    } finally {
      setConfirming(false);
    }
  };

  if (placedOrder) {
    return (
      <div className="mx-auto max-w-2xl px-5 py-10 lg:px-8">
        <div className="card p-6 text-center">
          <div className="mx-auto mb-3 flex h-12 w-12 items-center justify-center rounded-full bg-[#ebf5ee] text-[#2e6f40]">
            <CheckCircle2 className="h-6 w-6" />
          </div>
          <h1 className="font-serif-editorial text-2xl font-semibold">
            Simulated Order Confirmed
          </h1>
          <p className="mt-1 text-sm text-[#5A6660]">
            Order #{placedOrder.id} · Status:{" "}
            <strong className="capitalize text-[#303B36]">{placedOrder.status}</strong>
          </p>
          <p className="mt-3 text-lg font-bold">{formatRupees(placedOrder.total)}</p>
          <p className="mt-1 text-xs text-[#5A6660]">
            No real payment was charged. This is a simulated commerce order.
          </p>
          <div className="mt-6 flex justify-center gap-3">
            <Link href="/orders" className="btn-primary px-5 py-2.5 text-sm">
              View My Orders
            </Link>
            <Link href="/discover" className="btn-secondary px-5 py-2.5 text-sm">
              Back to Discover
            </Link>
          </div>
        </div>
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-3xl px-5 py-6 lg:px-8 lg:py-8">
      <h1 className="font-serif-editorial text-2xl font-semibold lg:text-3xl">
        Checkout Preview
      </h1>
      <p className="mt-1 text-sm text-[#5A6660]">
        Review every item and total before explicitly confirming. No order is placed automatically.
      </p>

      {cartUnavailable && (
        <div className="mt-5">
          <ErrorBanner
            title="PostgreSQL required for checkout"
            message="DATABASE_URL is not configured on the backend, so persistent carts and orders return 503."
          />
        </div>
      )}

      {error && (
        <div className="mt-5">
          <ErrorBanner message={error} />
        </div>
      )}

      {!cart || cart.items.length === 0 ? (
        <div className="mt-6">
          <EmptyState
            title="No active cart to preview"
            description="Add a dish from Discover or Food Intelligence first."
            action={
              <Link href="/discover" className="btn-primary inline-block px-4 py-2 text-sm">
                Browse Dishes
              </Link>
            }
          />
        </div>
      ) : loadingPreview ? (
        <div className="flex items-center gap-2 py-12 text-sm text-[#5A6660]">
          <Loader2 className="h-4 w-4 animate-spin text-[#24584B]" />
          Generating checkout preview…
        </div>
      ) : (
        preview && (
          <div className="mt-6 space-y-5">
            <div className="card p-5">
              <div className="mb-3 flex items-center justify-between">
                <h2 className="text-base font-semibold">Order Items</h2>
                <span className="rounded-full bg-[#fff5ed] px-2.5 py-0.5 text-xs font-medium text-[#24584B]">
                  order_created: false
                </span>
              </div>

              <div className="divide-y divide-[#DCE6D9]">
                {preview.items.map((item) => (
                  <div
                    key={item.id ?? item.dish_id}
                    className="flex items-center justify-between py-3 text-sm"
                  >
                    <div>
                      <p className="font-medium">{item.name || item.dish_id}</p>
                      <p className="text-xs text-[#5A6660]">
                        {item.quantity} × {formatRupees(item.unit_price)}
                      </p>
                    </div>
                    <p className="font-semibold">{formatRupees(item.line_total)}</p>
                  </div>
                ))}
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-[#D6D2C6] pt-4">
                <span className="text-sm text-[#5A6660]">Catalogue subtotal</span>
                <span className="text-xl font-bold">{formatRupees(preview.total)}</span>
              </div>
              <p className="mt-1.5 text-xs text-[#5A6660]">
                Delivery fees, ETAs, and payment gateways are not fabricated or included in this demo.
              </p>
            </div>

            {preview.warnings.length > 0 && (
              <div className="card-subtle p-4 text-xs text-[#43504A]">
                {preview.warnings.map((w) => (
                  <p key={w}>• {w}</p>
                ))}
              </div>
            )}

            <div className="card p-5">
              <div className="flex items-center gap-2 text-sm font-semibold">
                <ShieldCheck className="h-4 w-4 text-[#24584B]" />
                Explicit Order Confirmation
              </div>

              <div className="mt-4 grid gap-4 sm:grid-cols-2">
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#43504A]">
                    Delivery Address (must belong to your signed-in account)
                  </label>
                  {loadingAddresses ? (
                    <p className="py-2 text-xs text-[#5A6660]">Loading saved addresses…</p>
                  ) : addresses.length > 0 ? (
                    <select
                      value={addressId}
                      onChange={(e) => setAddressId(e.target.value)}
                      className="input-field w-full px-3 py-2 text-sm"
                    >
                      {addresses.map((a) => (
                        <option key={a.id} value={String(a.id)}>
                          {a.label} — {a.address_line1}, {a.city}
                        </option>
                      ))}
                    </select>
                  ) : (
                    <p className="rounded-lg border border-[#D6D2C6] bg-[#F4F1E8] px-3 py-2 text-xs text-[#43504A]">
                      No saved addresses found for your account. Add a delivery address during
                      session onboarding before confirming an order.
                    </p>
                  )}
                </div>
                <div>
                  <label className="mb-1 block text-xs font-medium text-[#43504A]">
                    Idempotency Key
                  </label>
                  <input
                    readOnly
                    value={idempotencyKey}
                    className="input-field w-full bg-[#F4F1E8] px-3 py-2 font-mono text-xs text-[#5A6660]"
                  />
                </div>
              </div>

              <label className="mt-4 flex cursor-pointer items-start gap-2.5 text-sm text-[#303B36]">
                <input
                  type="checkbox"
                  checked={explicitApproval}
                  onChange={(e) => setExplicitApproval(e.target.checked)}
                  className="mt-1 h-4 w-4 accent-[#24584B]"
                />
                <span>
                  I have reviewed the items, total, and allergen warnings and explicitly
                  confirm placing this simulated order.
                </span>
              </label>

              <button
                disabled={!explicitApproval || !addressId.trim() || confirming}
                onClick={() => void handleConfirm()}
                className="btn-primary mt-5 w-full py-3 text-sm"
              >
                {confirming ? "Confirming order…" : "Confirm & Place Simulated Order"}
              </button>
            </div>
          </div>
        )
      )}
    </div>
  );
}
