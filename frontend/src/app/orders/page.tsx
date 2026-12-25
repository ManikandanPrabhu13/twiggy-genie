"use client";

import Link from "next/link";
import { Loader2, RefreshCw } from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useApp } from "@/components/AppContext";
import { EmptyState, ErrorBanner, formatRupees } from "@/components/Badges";
import { ApiError, api } from "@/lib/api";
import type { Order } from "@/lib/types";

export default function OrdersPage() {
  const { toast } = useApp();
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [unavailable, setUnavailable] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const [cancelTarget, setCancelTarget] = useState<Order | null>(null);
  const [cancelling, setCancelling] = useState(false);

  const loadOrders = useCallback(async () => {
    setLoading(true);
    setError(null);
    setUnavailable(false);
    try {
      const data = await api.getOrders();
      setOrders(data);
    } catch (err) {
      if (err instanceof ApiError && err.isServiceUnavailable) {
        setUnavailable(true);
        setError(err.detail);
      } else {
        setError(err instanceof Error ? err.message : "Failed to load orders.");
      }
    } finally {
      setLoading(false);
    }
  }, []);

  useEffect(() => {
    void loadOrders();
  }, [loadOrders]);

  const confirmCancel = async () => {
    if (!cancelTarget) return;
    setCancelling(true);
    try {
      await api.cancelOrder(cancelTarget.id);
      toast(`Order #${cancelTarget.id} cancelled`, "info");
      setCancelTarget(null);
      await loadOrders();
    } catch (err) {
      toast(err instanceof Error ? err.message : "Cancellation failed", "error");
    } finally {
      setCancelling(false);
    }
  };

  return (
    <div className="mx-auto max-w-4xl px-5 py-6 lg:px-8 lg:py-8">
      <div className="flex items-center justify-between">
        <div>
          <h1 className="font-serif-editorial text-2xl font-semibold lg:text-3xl">
            My Orders
          </h1>
          <p className="mt-1 text-sm text-[#6b6159]">
            Order history, persisted status timeline, and explicit cancellation
          </p>
        </div>
        <button
          onClick={() => void loadOrders()}
          className="btn-secondary inline-flex items-center gap-1.5 px-3 py-1.5 text-xs"
        >
          <RefreshCw className="h-3.5 w-3.5" /> Refresh
        </button>
      </div>

      {unavailable && (
        <div className="mt-6">
          <ErrorBanner
            title="Order history unavailable (PostgreSQL not configured)"
            message={error || "DATABASE_URL is not configured on the backend."}
            hint="Configure a PostgreSQL development database and run Alembic migrations + seeding to persist and retrieve orders."
          />
        </div>
      )}

      {!unavailable && error && (
        <div className="mt-6">
          <ErrorBanner message={error} onRetry={() => void loadOrders()} />
        </div>
      )}

      {loading ? (
        <div className="flex items-center gap-2 py-12 text-sm text-[#6b6159]">
          <Loader2 className="h-4 w-4 animate-spin text-[#d94f2a]" />
          Loading orders…
        </div>
      ) : unavailable ? null : orders.length === 0 ? (
        <div className="mt-6">
          <EmptyState
            title="No orders yet"
            description="Orders placed after checkout preview and explicit confirmation will appear here."
            action={
              <Link href="/discover" className="btn-primary inline-block px-4 py-2 text-sm">
                Discover Food
              </Link>
            }
          />
        </div>
      ) : (
        <div className="mt-6 space-y-4">
          {orders.map((order) => {
            const canCancel = ["placed", "accepted", "preparing"].includes(
              order.status.toLowerCase()
            );
            return (
              <div key={order.id} className="card p-5">
                <div className="flex flex-wrap items-start justify-between gap-3">
                  <div>
                    <h2 className="text-base font-semibold">Order #{order.id}</h2>
                    <p className="text-xs text-[#6b6159]">
                      Cart #{order.cart_id} · Simulated order
                    </p>
                  </div>
                  <div className="flex items-center gap-2">
                    <span className="rounded-full bg-[#fdf0eb] px-3 py-1 text-xs font-semibold capitalize text-[#d94f2a]">
                      {order.status.replace(/_/g, " ")}
                    </span>
                    <span className="text-base font-bold">{formatRupees(order.total)}</span>
                  </div>
                </div>

                <div className="mt-4 divide-y divide-[#efe9e0] border-t border-[#efe9e0] text-sm">
                  {order.items.map((item) => (
                    <div
                      key={`${order.id}-${item.dish_id}`}
                      className="flex justify-between py-2"
                    >
                      <span>
                        {item.quantity} × {item.dish_id}
                      </span>
                      <span className="font-medium">{formatRupees(item.item_total)}</span>
                    </div>
                  ))}
                </div>

                <div className="mt-4 rounded-xl bg-[#faf8f5] p-3 text-xs">
                  <p className="mb-1.5 font-semibold text-[#544a42]">Status History</p>
                  <div className="space-y-1">
                    {order.status_history.map((ev, idx) => (
                      <div key={idx} className="flex items-center justify-between text-[#6b6159]">
                        <span className="capitalize">{ev.status.replace(/_/g, " ")}</span>
                        <span>{new Date(ev.at).toLocaleString()}</span>
                      </div>
                    ))}
                  </div>
                </div>

                {canCancel && (
                  <div className="mt-4 flex justify-end">
                    <button
                      onClick={() => setCancelTarget(order)}
                      className="btn-secondary px-3.5 py-1.5 text-xs text-[#b42318]"
                    >
                      Cancel order
                    </button>
                  </div>
                )}
              </div>
            );
          })}
        </div>
      )}

      {/* Explicit cancellation modal */}
      {cancelTarget && (
        <div className="fixed inset-0 z-50 flex items-center justify-center bg-black/30 p-4">
          <div className="card w-full max-w-md p-6 shadow-xl">
            <h3 className="text-lg font-semibold">Cancel Order #{cancelTarget.id}?</h3>
            <p className="mt-2 text-sm text-[#6b6159]">
              This action explicitly cancels your order and records a terminal status
              transition in order history.
            </p>
            <div className="mt-5 flex justify-end gap-2">
              <button
                onClick={() => setCancelTarget(null)}
                className="btn-secondary px-4 py-2 text-sm"
              >
                Keep order
              </button>
              <button
                disabled={cancelling}
                onClick={() => void confirmCancel()}
                className="rounded-xl bg-[#b42318] px-4 py-2 text-sm font-semibold text-white hover:bg-[#912018] disabled:opacity-50"
              >
                {cancelling ? "Cancelling…" : "Confirm cancellation"}
              </button>
            </div>
          </div>
        </div>
      )}
    </div>
  );
}
