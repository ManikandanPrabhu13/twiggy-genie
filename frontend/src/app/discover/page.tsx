"use client";

import Link from "next/link";
import {
  Clock,
  Loader2,
  MapPin,
  Plus,
  Search,
  Star,
} from "lucide-react";
import { useCallback, useEffect, useState } from "react";
import { useApp } from "@/components/AppContext";
import {
  AllergenNotice,
  DietBadge,
  EmptyState,
  ErrorBanner,
  PriceBand,
  SpiceIndicator,
  formatRupees,
} from "@/components/Badges";
import { api } from "@/lib/api";
import { CITIES, type Dish, type Restaurant, type VegType } from "@/lib/types";

export default function DiscoverPage() {
  const { addToCart, cartLoading, preferences } = useApp();
  const [tab, setTab] = useState<"restaurants" | "dishes">("restaurants");

  // Restaurant filters
  const [query, setQuery] = useState("");
  const [city, setCity] = useState(preferences.city || "");
  const [cuisine, setCuisine] = useState("");
  const [priceBand, setPriceBand] = useState<string>("");

  // Dish filters
  const [vegType, setVegType] = useState<VegType | "">(preferences.veg_type || "");
  const [maxSpice, setMaxSpice] = useState<string>(
    preferences.max_spice !== "" ? String(preferences.max_spice) : ""
  );
  const [maxPrice, setMaxPrice] = useState<string>(
    preferences.max_budget !== "" ? String(preferences.max_budget) : ""
  );

  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [dishes, setDishes] = useState<Dish[]>([]);
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const loadData = useCallback(async () => {
    setLoading(true);
    setError(null);
    try {
      if (tab === "restaurants") {
        const res = await api.searchRestaurants({
          q: query || undefined,
          city: city || undefined,
          cuisine: cuisine || undefined,
          price_band: priceBand ? Number(priceBand) : undefined,
          limit: 60,
        });
        setRestaurants(res.items);
      } else {
        const res = await api.searchDishes({
          q: query || undefined,
          veg_type: vegType || undefined,
          max_spice: maxSpice !== "" ? Number(maxSpice) : undefined,
          max_price: maxPrice !== "" ? Number(maxPrice) : undefined,
          limit: 60,
        });
        setDishes(res.items);
      }
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load catalogue.");
    } finally {
      setLoading(false);
    }
  }, [tab, query, city, cuisine, priceBand, vegType, maxSpice, maxPrice]);

  useEffect(() => {
    const timer = window.setTimeout(() => {
      void loadData();
    }, 150);
    return () => window.clearTimeout(timer);
  }, [loadData]);

  return (
    <div className="mx-auto max-w-6xl px-5 py-6 lg:px-8 lg:py-8">
      <div className="flex flex-col gap-4 sm:flex-row sm:items-end sm:justify-between">
        <div>
          <h1 className="font-serif-editorial text-2xl font-semibold lg:text-3xl">
            Discover
          </h1>
          <p className="mt-1 text-sm text-[#6b6159]">
            Live synthetic catalogue · 120 restaurants &amp; 3,000 dishes across 6 Indian cities
          </p>
        </div>

        <div className="inline-flex rounded-xl border border-[#e7dfd4] bg-white p-1">
          <button
            onClick={() => setTab("restaurants")}
            className={`rounded-lg px-4 py-1.5 text-sm font-medium transition-colors ${
              tab === "restaurants"
                ? "bg-[#1a1614] text-white"
                : "text-[#544a42] hover:bg-[#f4efe8]"
            }`}
          >
            Restaurants
          </button>
          <button
            onClick={() => setTab("dishes")}
            className={`rounded-lg px-4 py-1.5 text-sm font-medium transition-colors ${
              tab === "dishes"
                ? "bg-[#1a1614] text-white"
                : "text-[#544a42] hover:bg-[#f4efe8]"
            }`}
          >
            Dishes
          </button>
        </div>
      </div>

      {/* Filters */}
      <div className="card mt-6 p-4">
        <div className="grid gap-3 md:grid-cols-2 lg:grid-cols-4">
          <div className="relative lg:col-span-2">
            <Search className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-[#9a8e84]" />
            <input
              value={query}
              onChange={(e) => setQuery(e.target.value)}
              placeholder={
                tab === "restaurants"
                  ? "Search restaurants by name or description…"
                  : "Search dishes (e.g. biryani, dosa, paneer)…"
              }
              className="input-field w-full py-2.5 pl-9 pr-3 text-sm"
            />
          </div>

          {tab === "restaurants" ? (
            <>
              <select
                value={city}
                onChange={(e) => setCity(e.target.value)}
                className="input-field px-3 py-2.5 text-sm"
              >
                <option value="">All cities</option>
                {CITIES.map((c) => (
                  <option key={c} value={c}>
                    {c}
                  </option>
                ))}
              </select>
              <div className="flex gap-2">
                <input
                  value={cuisine}
                  onChange={(e) => setCuisine(e.target.value)}
                  placeholder="Cuisine…"
                  className="input-field min-w-0 flex-1 px-3 py-2.5 text-sm"
                />
                <select
                  value={priceBand}
                  onChange={(e) => setPriceBand(e.target.value)}
                  className="input-field px-2.5 py-2.5 text-sm"
                >
                  <option value="">₹–₹₹₹</option>
                  <option value="1">₹</option>
                  <option value="2">₹₹</option>
                  <option value="3">₹₹₹</option>
                </select>
              </div>
            </>
          ) : (
            <>
              <select
                value={vegType}
                onChange={(e) => setVegType(e.target.value as VegType | "")}
                className="input-field px-3 py-2.5 text-sm"
              >
                <option value="">All diets</option>
                <option value="veg">Vegetarian</option>
                <option value="egg">Egg</option>
                <option value="nonveg">Non-Veg</option>
              </select>
              <div className="flex gap-2">
                <select
                  value={maxSpice}
                  onChange={(e) => setMaxSpice(e.target.value)}
                  className="input-field flex-1 px-2.5 py-2.5 text-sm"
                >
                  <option value="">Any spice</option>
                  {[0, 1, 2, 3, 4, 5].map((lvl) => (
                    <option key={lvl} value={lvl}>
                      Max {lvl}/5
                    </option>
                  ))}
                </select>
                <input
                  type="number"
                  min={0}
                  value={maxPrice}
                  onChange={(e) => setMaxPrice(e.target.value)}
                  placeholder="Max ₹"
                  className="input-field w-24 px-2.5 py-2.5 text-sm"
                />
              </div>
            </>
          )}
        </div>
      </div>

      {error && (
        <div className="mt-5">
          <ErrorBanner message={error} onRetry={() => void loadData()} />
        </div>
      )}

      {loading ? (
        <div className="mt-10 flex items-center justify-center gap-2 text-sm text-[#6b6159]">
          <Loader2 className="h-4 w-4 animate-spin text-[#d94f2a]" />
          Loading catalogue…
        </div>
      ) : tab === "restaurants" ? (
        restaurants.length === 0 ? (
          <div className="mt-6">
            <EmptyState
              title="No matching restaurants"
              description="Try clearing a filter or searching another city."
            />
          </div>
        ) : (
          <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
            {restaurants.map((r) => (
              <Link
                key={r.id}
                href={`/restaurants/${r.id}`}
                className="card group flex flex-col justify-between p-5 transition-colors hover:border-[#d94f2a]"
              >
                <div>
                  <div className="flex items-start justify-between gap-2">
                    <span className="text-[11px] font-medium uppercase tracking-wide text-[#9a8e84]">
                      {r.id} · {r.cuisine}
                    </span>
                    <span
                      className={`rounded-full px-2 py-0.5 text-[11px] font-medium ${
                        r.is_open
                          ? "bg-[#ebf5ee] text-[#2e6f40]"
                          : "bg-[#f4efe8] text-[#6b6159]"
                      }`}
                    >
                      {r.is_open ? "Open" : "Closed"}
                    </span>
                  </div>
                  <h2 className="mt-1.5 text-base font-semibold text-[#1a1614] group-hover:text-[#d94f2a]">
                    {r.name}
                  </h2>
                  <p className="mt-1.5 line-clamp-2 text-xs leading-relaxed text-[#6b6159]">
                    {r.description}
                  </p>
                </div>

                <div className="mt-4 flex items-center justify-between border-t border-[#efe9e0] pt-3 text-xs">
                  <span className="inline-flex items-center gap-1 font-medium text-[#1a1614]">
                    <Star className="h-3.5 w-3.5 fill-[#e59a28] text-[#e59a28]" />
                    {r.rating.toFixed(1)}
                  </span>
                  <span className="inline-flex items-center gap-1 text-[#6b6159]">
                    <MapPin className="h-3.5 w-3.5" />
                    {r.city}
                  </span>
                  <PriceBand band={r.price_band} />
                </div>
              </Link>
            ))}
          </div>
        )
      ) : dishes.length === 0 ? (
        <div className="mt-6">
          <EmptyState
            title="No matching dishes"
            description="Try relaxing your spice, diet, or budget filters."
          />
        </div>
      ) : (
        <div className="mt-6 grid gap-4 sm:grid-cols-2 lg:grid-cols-3">
          {dishes.map((d) => (
            <div key={d.id} className="card flex flex-col justify-between p-5">
              <div>
                <div className="flex items-center justify-between gap-2">
                  <DietBadge vegType={d.veg_type} />
                  {d.jain_friendly && (
                    <span className="rounded-full bg-[#ebf5ee] px-2 py-0.5 text-[11px] font-medium text-[#2e6f40]">
                      Jain-friendly
                    </span>
                  )}
                </div>
                <h2 className="mt-2.5 text-base font-semibold text-[#1a1614]">
                  {d.name}
                </h2>
                <p className="mt-0.5 text-xs text-[#6b6159]">
                  {d.id} ·{" "}
                  <Link
                    href={`/restaurants/${d.restaurant_id}`}
                    className="underline hover:text-[#d94f2a]"
                  >
                    {d.restaurant_id}
                  </Link>
                </p>

                <div className="mt-3 flex flex-wrap items-center gap-3 text-xs text-[#6b6159]">
                  <span className="inline-flex items-center gap-1 font-medium text-[#1a1614]">
                    <Star className="h-3.5 w-3.5 fill-[#e59a28] text-[#e59a28]" />
                    {d.rating.toFixed(1)}
                  </span>
                  <SpiceIndicator level={d.spice_level} />
                  <span className="inline-flex items-center gap-1">
                    <Clock className="h-3 w-3" />
                    {d.prep_minutes}m prep
                  </span>
                </div>

                <div className="mt-3">
                  <AllergenNotice allergens={d.allergens} />
                </div>
              </div>

              <div className="mt-4 flex items-center justify-between border-t border-[#efe9e0] pt-3">
                <span className="text-base font-bold text-[#1a1614]">
                  {formatRupees(d.price)}
                </span>
                <div className="flex items-center gap-2">
                  <Link
                    href={`/intelligence?compare=${d.id}`}
                    className="btn-secondary px-2.5 py-1.5 text-xs"
                  >
                    Compare
                  </Link>
                  <button
                    disabled={cartLoading}
                    onClick={() => void addToCart(d.restaurant_id, d.id, 1)}
                    className="btn-primary inline-flex items-center gap-1 px-3 py-1.5 text-xs"
                  >
                    <Plus className="h-3.5 w-3.5" /> Add
                  </button>
                </div>
              </div>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
