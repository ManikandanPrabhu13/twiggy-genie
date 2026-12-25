"use client";

import Link from "next/link";
import { Loader2, Plus, Star } from "lucide-react";
import { Suspense, useCallback, useEffect, useState } from "react";
import { useSearchParams } from "next/navigation";
import { useApp } from "@/components/AppContext";
import {
  AllergenNotice,
  DietBadge,
  EmptyState,
  ErrorBanner,
  MetricHonestyBanner,
  PriceBand,
  SpiceIndicator,
  formatRupees,
} from "@/components/Badges";
import { api } from "@/lib/api";
import {
  CITIES,
  type ComparisonResponse,
  type RankingsResponse,
  type RecommendationResponse,
} from "@/lib/types";

function IntelligenceContent() {
  const searchParams = useSearchParams();
  const initialCompare = searchParams.get("compare") || "";
  const { preferences, addToCart, cartLoading } = useApp();

  const [tab, setTab] = useState<"rankings" | "compare" | "recommendations">(
    initialCompare ? "compare" : "rankings"
  );

  // Rankings state
  const [rankCity, setRankCity] = useState(preferences.city || "");
  const [rankings, setRankings] = useState<RankingsResponse | null>(null);
  const [rankLoading, setRankLoading] = useState(false);

  // Compare state — separate input draft from submitted ID to avoid firing
  // a comparison request on every keystroke.
  const [compareDishId, setCompareDishId] = useState(initialCompare || "D0001");
  const [activeCompareId, setActiveCompareId] = useState(initialCompare || "D0001");
  const [comparison, setComparison] = useState<ComparisonResponse | null>(null);
  const [compareLoading, setCompareLoading] = useState(false);

  // Recommendations state
  const [recs, setRecs] = useState<RecommendationResponse | null>(null);
  const [recsLoading, setRecsLoading] = useState(false);

  const [error, setError] = useState<string | null>(null);

  const loadRankings = useCallback(async () => {
    setRankLoading(true);
    setError(null);
    try {
      const data = await api.getRestaurantRankings({
        city: rankCity || undefined,
        limit: 12,
      });
      setRankings(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load rankings.");
    } finally {
      setRankLoading(false);
    }
  }, [rankCity]);

  const loadComparison = useCallback(async (id: string) => {
    if (!id.trim()) return;
    setCompareLoading(true);
    setError(null);
    try {
      const data = await api.compareDish(id.trim(), 8);
      setComparison(data);
    } catch (err) {
      setComparison(null);
      setError(err instanceof Error ? err.message : "Failed to compare dish.");
    } finally {
      setCompareLoading(false);
    }
  }, []);

  const loadRecommendations = useCallback(async () => {
    setRecsLoading(true);
    setError(null);
    try {
      const data = await api.getRecommendations({
        veg_type: preferences.veg_type || undefined,
        city: preferences.city || undefined,
        cuisines: preferences.cuisines,
        max_budget: preferences.max_budget !== "" ? Number(preferences.max_budget) : undefined,
        max_spice: preferences.max_spice !== "" ? Number(preferences.max_spice) : undefined,
        jain_friendly: preferences.jain_friendly,
        allergens: preferences.allergens,
        limit: 12,
      });
      setRecs(data);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Failed to load recommendations.");
    } finally {
      setRecsLoading(false);
    }
  }, [preferences]);

  useEffect(() => {
    if (tab === "rankings") void loadRankings();
    if (tab === "compare") void loadComparison(activeCompareId);
    if (tab === "recommendations") void loadRecommendations();
  }, [tab, loadRankings, loadComparison, loadRecommendations, activeCompareId]);

  return (
    <div className="mx-auto max-w-6xl px-5 py-6 lg:px-8 lg:py-8">
      <div>
        <h1 className="font-serif-editorial text-2xl font-semibold lg:text-3xl">
          Food Intelligence
        </h1>
        <p className="mt-1 text-sm text-[#6b6159]">
          Deterministic catalogue rankings, confidence-scored comparisons, and dietary-aware recommendations
        </p>
      </div>

      <div className="mt-5">
        <MetricHonestyBanner
          unavailable={
            tab === "rankings"
              ? rankings?.unavailable_metrics
              : tab === "compare"
                ? comparison?.unavailable_metrics
                : ["popularity", "revenue", "trending"]
          }
        />
      </div>

      <div className="mt-5 inline-flex flex-wrap gap-1 rounded-xl border border-[#e7dfd4] bg-white p-1">
        {(
          [
            ["rankings", "Restaurant Rankings"],
            ["compare", "Dish Comparison"],
            ["recommendations", "Recommendations"],
          ] as const
        ).map(([key, label]) => (
          <button
            key={key}
            onClick={() => setTab(key)}
            className={`rounded-lg px-4 py-1.5 text-sm font-medium transition-colors ${
              tab === key
                ? "bg-[#1a1614] text-white"
                : "text-[#544a42] hover:bg-[#f4efe8]"
            }`}
          >
            {label}
          </button>
        ))}
      </div>

      {error && (
        <div className="mt-5">
          <ErrorBanner message={error} />
        </div>
      )}

      {/* Rankings */}
      {tab === "rankings" && (
        <div className="mt-6">
          <div className="mb-4 flex items-center gap-3">
            <label className="text-sm font-medium text-[#544a42]">City:</label>
            <select
              value={rankCity}
              onChange={(e) => setRankCity(e.target.value)}
              className="input-field px-3 py-2 text-sm"
            >
              <option value="">All cities</option>
              {CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
            <span className="text-xs text-[#6b6159]">
              Sorted strictly by catalogue satisfaction rating
            </span>
          </div>

          {rankLoading ? (
            <div className="flex items-center gap-2 py-12 text-sm text-[#6b6159]">
              <Loader2 className="h-4 w-4 animate-spin text-[#d94f2a]" />
              Loading rankings…
            </div>
          ) : (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {rankings?.items.map((entry, idx) => (
                <Link
                  key={entry.item.id}
                  href={`/restaurants/${entry.item.id}`}
                  className="card p-5 transition-colors hover:border-[#d94f2a]"
                >
                  <div className="flex items-start justify-between">
                    <span className="rounded-full bg-[#fdf0eb] px-2.5 py-0.5 text-xs font-semibold text-[#d94f2a]">
                      #{idx + 1}
                    </span>
                    <span className="inline-flex items-center gap-1 text-sm font-semibold">
                      <Star className="h-4 w-4 fill-[#e59a28] text-[#e59a28]" />
                      {entry.score.toFixed(1)}
                    </span>
                  </div>
                  <h3 className="mt-3 text-base font-semibold">{entry.item.name}</h3>
                  <p className="mt-0.5 text-xs text-[#6b6159]">
                    {entry.item.cuisine} · {entry.item.city}
                  </p>
                  <div className="mt-3 flex items-center justify-between border-t border-[#efe9e0] pt-3 text-xs text-[#6b6159]">
                    <span>{entry.explanation[0]}</span>
                    <PriceBand band={entry.item.price_band} />
                  </div>
                </Link>
              ))}
            </div>
          )}
        </div>
      )}

      {/* Comparison */}
      {tab === "compare" && (
        <div className="mt-6">
          <form
            onSubmit={(e) => {
              e.preventDefault();
              setActiveCompareId(compareDishId.trim());
            }}
            className="mb-6 flex max-w-md gap-2"
          >
            <input
              value={compareDishId}
              onChange={(e) => setCompareDishId(e.target.value)}
              placeholder="Dish ID (e.g. D0001)"
              className="input-field flex-1 px-3.5 py-2.5 text-sm"
            />
            <button type="submit" className="btn-primary px-5 py-2.5 text-sm">
              Compare
            </button>
          </form>

          {compareLoading ? (
            <div className="flex items-center gap-2 py-12 text-sm text-[#6b6159]">
              <Loader2 className="h-4 w-4 animate-spin text-[#d94f2a]" />
              Comparing dishes…
            </div>
          ) : !comparison ? (
            <EmptyState
              title="Enter a dish ID to compare"
              description="Try D0001 or click Compare on any dish from the Discover page."
            />
          ) : (
            <div>
              <div className="card mb-5 p-5">
                <span className="text-xs font-semibold uppercase tracking-wide text-[#d94f2a]">
                  Query dish
                </span>
                <div className="mt-1.5 flex flex-wrap items-center justify-between gap-3">
                  <div>
                    <h2 className="text-lg font-semibold">
                      {comparison.query_dish.name} ({comparison.query_dish.id})
                    </h2>
                    <p className="text-xs text-[#6b6159]">
                      Restaurant {comparison.query_dish.restaurant_id} ·{" "}
                      {formatRupees(comparison.query_dish.price)} · Rating{" "}
                      {comparison.query_dish.rating.toFixed(1)}/5 · Spice{" "}
                      {comparison.query_dish.spice_level}/5
                    </p>
                  </div>
                  <DietBadge vegType={comparison.query_dish.veg_type} />
                </div>
              </div>

              <div className="grid gap-4 md:grid-cols-2">
                {comparison.candidates.map((cand) => (
                  <div key={cand.dish.id} className="card p-5">
                    <div className="flex items-start justify-between gap-2">
                      <div>
                        <h3 className="text-base font-semibold">{cand.dish.name}</h3>
                        <p className="text-xs text-[#6b6159]">
                          {cand.restaurant.name} · {cand.restaurant.city}
                        </p>
                      </div>
                      <span
                        className={`rounded-full px-2.5 py-0.5 text-[11px] font-medium ${
                          cand.equivalence === "probable"
                            ? "bg-[#ebf5ee] text-[#2e6f40]"
                            : "bg-[#f4efe8] text-[#6b6159]"
                        }`}
                      >
                        {cand.equivalence} ({Math.round(cand.confidence * 100)}%)
                      </span>
                    </div>

                    <div className="mt-3 grid grid-cols-3 gap-2 rounded-xl bg-[#faf8f5] p-3 text-center text-xs">
                      <div>
                        <p className="text-[#6b6159]">Price</p>
                        <p className="font-semibold">{formatRupees(cand.dish.price)}</p>
                      </div>
                      <div>
                        <p className="text-[#6b6159]">Rating</p>
                        <p className="font-semibold">{cand.dish.rating.toFixed(1)}/5</p>
                      </div>
                      <div>
                        <p className="text-[#6b6159]">Value Score</p>
                        <p className="font-semibold">{cand.value_score.toFixed(2)}</p>
                      </div>
                    </div>

                    <p className="mt-2 text-[11px] text-[#6b6159]">{cand.value_formula}</p>

                    <div className="mt-3">
                      <AllergenNotice allergens={cand.dish.allergens} />
                    </div>
                  </div>
                ))}
              </div>
            </div>
          )}
        </div>
      )}

      {/* Recommendations */}
      {tab === "recommendations" && (
        <div className="mt-6">
          <div className="mb-4 flex flex-wrap items-center justify-between gap-3">
            <p className="text-sm text-[#6b6159]">
              Using your saved preferences.{" "}
              <Link href="/preferences" className="text-[#d94f2a] underline">
                Edit dietary &amp; taste preferences
              </Link>
            </p>
            <button
              onClick={() => void loadRecommendations()}
              className="btn-secondary px-3.5 py-1.5 text-xs"
            >
              Refresh
            </button>
          </div>

          {recs && recs.warnings.length > 0 && (
            <div className="card-subtle mb-5 space-y-1 p-3.5 text-xs text-[#544a42]">
              {recs.warnings.map((w) => (
                <p key={w}>• {w}</p>
              ))}
              <p className="pt-1 font-medium">
                Excluded by hard filters: {recs.excluded_count} dishes
              </p>
            </div>
          )}

          {recsLoading ? (
            <div className="flex items-center gap-2 py-12 text-sm text-[#6b6159]">
              <Loader2 className="h-4 w-4 animate-spin text-[#d94f2a]" />
              Computing recommendations…
            </div>
          ) : !recs || recs.recommendations.length === 0 ? (
            <EmptyState
              title="No dishes match your current filters"
              description="Try adjusting your budget, city, or spice preferences."
            />
          ) : (
            <div className="grid gap-4 md:grid-cols-2 lg:grid-cols-3">
              {recs.recommendations.map((rec) => {
                const { dish, restaurant } = rec.item;
                return (
                  <div key={dish.id} className="card flex flex-col justify-between p-5">
                    <div>
                      <div className="flex items-center justify-between gap-2">
                        <DietBadge vegType={dish.veg_type} />
                        <span className="text-xs font-semibold text-[#d94f2a]">
                          Score {rec.score.toFixed(2)}
                        </span>
                      </div>
                      <h3 className="mt-2.5 text-base font-semibold">{dish.name}</h3>
                      <p className="text-xs text-[#6b6159]">
                        {restaurant.name} · {restaurant.city}
                      </p>
                      <div className="mt-2.5 flex items-center gap-3 text-xs text-[#6b6159]">
                        <span className="inline-flex items-center gap-1 font-medium text-[#1a1614]">
                          <Star className="h-3.5 w-3.5 fill-[#e59a28] text-[#e59a28]" />
                          {dish.rating.toFixed(1)}
                        </span>
                        <SpiceIndicator level={dish.spice_level} />
                      </div>
                      <div className="mt-2.5">
                        <AllergenNotice allergens={dish.allergens} />
                      </div>
                    </div>

                    <div className="mt-4 flex items-center justify-between border-t border-[#efe9e0] pt-3">
                      <span className="text-base font-bold">{formatRupees(dish.price)}</span>
                      <button
                        disabled={cartLoading}
                        onClick={() => void addToCart(restaurant.id, dish.id, 1)}
                        className="btn-primary inline-flex items-center gap-1 px-3 py-1.5 text-xs"
                      >
                        <Plus className="h-3.5 w-3.5" /> Add
                      </button>
                    </div>
                  </div>
                );
              })}
            </div>
          )}
        </div>
      )}
    </div>
  );
}

export default function IntelligencePage() {
  return (
    <Suspense
      fallback={
        <div className="flex items-center justify-center gap-2 py-20 text-sm text-[#6b6159]">
          <Loader2 className="h-4 w-4 animate-spin text-[#d94f2a]" />
          Loading intelligence…
        </div>
      }
    >
      <IntelligenceContent />
    </Suspense>
  );
}
