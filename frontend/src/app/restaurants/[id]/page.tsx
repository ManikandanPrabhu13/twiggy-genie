"use client";

import Link from "next/link";
import { useParams } from "next/navigation";
import { ArrowLeft, Clock, Loader2, MapPin, Plus, Star } from "lucide-react";
import { useEffect, useState } from "react";
import { useApp } from "@/components/AppContext";
import {
  AllergenNotice,
  DietBadge,
  ErrorBanner,
  PriceBand,
  SpiceIndicator,
  formatRupees,
} from "@/components/Badges";
import { api } from "@/lib/api";
import type { Dish, Restaurant } from "@/lib/types";

export default function RestaurantDetailPage() {
  const params = useParams<{ id: string }>();
  const restaurantId = params?.id || "";
  const { addToCart, cartLoading } = useApp();

  const [restaurant, setRestaurant] = useState<Restaurant | null>(null);
  const [menu, setMenu] = useState<Dish[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    if (!restaurantId) return;
    setLoading(true);
    setError(null);
    Promise.all([
      api.getRestaurant(restaurantId),
      api.getRestaurantMenu(restaurantId, 100),
    ])
      .then(([r, m]) => {
        setRestaurant(r);
        setMenu(m.items);
      })
      .catch((err) => {
        setError(err instanceof Error ? err.message : "Failed to load restaurant.");
      })
      .finally(() => setLoading(false));
  }, [restaurantId]);

  if (loading) {
    return (
      <div className="flex items-center justify-center gap-2 py-20 text-sm text-[#6b6159]">
        <Loader2 className="h-4 w-4 animate-spin text-[#d94f2a]" />
        Loading restaurant…
      </div>
    );
  }

  if (error || !restaurant) {
    return (
      <div className="mx-auto max-w-4xl px-5 py-8">
        <Link
          href="/discover"
          className="mb-4 inline-flex items-center gap-1.5 text-sm text-[#6b6159] hover:text-[#1a1614]"
        >
          <ArrowLeft className="h-4 w-4" /> Back to Discover
        </Link>
        <ErrorBanner message={error || "Restaurant not found."} />
      </div>
    );
  }

  return (
    <div className="mx-auto max-w-5xl px-5 py-6 lg:px-8 lg:py-8">
      <Link
        href="/discover"
        className="mb-4 inline-flex items-center gap-1.5 text-sm text-[#6b6159] hover:text-[#1a1614]"
      >
        <ArrowLeft className="h-4 w-4" /> Back to Discover
      </Link>

      <div className="card p-6">
        <div className="flex flex-wrap items-start justify-between gap-4">
          <div>
            <span className="text-xs font-medium uppercase tracking-wide text-[#9a8e84]">
              {restaurant.id} · {restaurant.cuisine}
            </span>
            <h1 className="font-serif-editorial mt-1 text-2xl font-semibold lg:text-3xl">
              {restaurant.name}
            </h1>
            <p className="mt-2 max-w-2xl text-sm leading-relaxed text-[#6b6159]">
              {restaurant.description}
            </p>
          </div>
          <span
            className={`rounded-full px-3 py-1 text-xs font-semibold ${
              restaurant.is_open
                ? "bg-[#ebf5ee] text-[#2e6f40]"
                : "bg-[#f4efe8] text-[#6b6159]"
            }`}
          >
            {restaurant.is_open ? "Open now" : "Closed — ordering unavailable"}
          </span>
        </div>

        <div className="mt-5 flex flex-wrap items-center gap-5 border-t border-[#efe9e0] pt-4 text-sm text-[#544a42]">
          <span className="inline-flex items-center gap-1 font-semibold text-[#1a1614]">
            <Star className="h-4 w-4 fill-[#e59a28] text-[#e59a28]" />
            {restaurant.rating.toFixed(1)} / 5
          </span>
          <span className="inline-flex items-center gap-1.5">
            <MapPin className="h-4 w-4 text-[#9a8e84]" />
            {restaurant.city}
          </span>
          <span className="inline-flex items-center gap-1.5">
            <Clock className="h-4 w-4 text-[#9a8e84]" />
            {restaurant.open_hours}
          </span>
          <PriceBand band={restaurant.price_band} />
        </div>
      </div>

      <h2 className="font-serif-editorial mt-8 text-xl font-semibold">
        Menu ({menu.length} dishes)
      </h2>

      <div className="mt-4 grid gap-4 md:grid-cols-2">
        {menu.map((dish) => (
          <div key={dish.id} className="card flex flex-col justify-between p-4">
            <div>
              <div className="flex items-center justify-between gap-2">
                <div className="flex items-center gap-2">
                  <DietBadge vegType={dish.veg_type} />
                  {dish.jain_friendly && (
                    <span className="rounded-full bg-[#ebf5ee] px-2 py-0.5 text-[11px] font-medium text-[#2e6f40]">
                      Jain-friendly
                    </span>
                  )}
                </div>
                <span className="text-xs text-[#9a8e84]">{dish.id}</span>
              </div>
              <h3 className="mt-2 text-base font-semibold">{dish.name}</h3>
              <div className="mt-2 flex flex-wrap items-center gap-3 text-xs text-[#6b6159]">
                <span className="inline-flex items-center gap-1 font-medium text-[#1a1614]">
                  <Star className="h-3.5 w-3.5 fill-[#e59a28] text-[#e59a28]" />
                  {dish.rating.toFixed(1)}
                </span>
                <SpiceIndicator level={dish.spice_level} />
                <span>{dish.prep_minutes}m prep</span>
              </div>
              <div className="mt-2.5">
                <AllergenNotice allergens={dish.allergens} />
              </div>
            </div>

            <div className="mt-4 flex items-center justify-between border-t border-[#efe9e0] pt-3">
              <span className="text-base font-bold">{formatRupees(dish.price)}</span>
              <div className="flex items-center gap-2">
                <Link
                  href={`/intelligence?compare=${dish.id}`}
                  className="btn-secondary px-2.5 py-1.5 text-xs"
                >
                  Compare
                </Link>
                <button
                  disabled={!restaurant.is_open || cartLoading}
                  onClick={() => void addToCart(restaurant.id, dish.id, 1)}
                  className="btn-primary inline-flex items-center gap-1 px-3 py-1.5 text-xs"
                >
                  <Plus className="h-3.5 w-3.5" /> Add
                </button>
              </div>
            </div>
          </div>
        ))}
      </div>
    </div>
  );
}
