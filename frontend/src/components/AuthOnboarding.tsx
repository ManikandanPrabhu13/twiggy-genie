"use client";

import { useEffect, useState } from "react";
import { Loader2, LogOut, ShieldCheck, Sparkles } from "lucide-react";
import { ApiError, api, getAuthToken, setAuthToken } from "@/lib/api";
import {
  DEFAULT_PREFERENCES,
  clearStoredConversationId,
  clearStoredPreferences,
} from "@/lib/storage";
import { CITIES, KNOWN_ALLERGENS, type VegType } from "@/lib/types";
import { useApp } from "./AppContext";

interface ProfileSummary {
  user_id: number;
  diet: string;
  allergens: string[];
  city: string;
  budget: number;
  address: string;
}

export function AuthOnboarding({
  onAuthenticated,
}: {
  onAuthenticated?: (profile: ProfileSummary) => void;
}) {
  const { setConversationId, resetCartState, updatePreferences } = useApp();
  const [checking, setChecking] = useState(true);
  const [profile, setProfile] = useState<ProfileSummary | null>(null);
  const [diet, setDiet] = useState<"veg" | "jain" | "eggetarian" | "nonveg">("veg");
  const [allergens, setAllergens] = useState<string[]>([]);
  const [city, setCity] = useState<string>(CITIES[0]);
  const [budget, setBudget] = useState("500");
  const [address, setAddress] = useState("");
  const [submitting, setSubmitting] = useState(false);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    const existing = getAuthToken();
    if (!existing) {
      setChecking(false);
      return;
    }
    api
      .getProfile()
      .then((loaded) => {
        setProfile(loaded);
        const mappedVeg: VegType | "" =
          loaded.diet === "eggetarian"
            ? "egg"
            : loaded.diet === "veg" || loaded.diet === "nonveg"
              ? loaded.diet
              : "";
        updatePreferences({
          ...DEFAULT_PREFERENCES,
          veg_type: mappedVeg,
          jain_friendly: loaded.diet === "jain",
          allergens: loaded.allergens ?? [],
          city: loaded.city ?? "",
          max_budget: loaded.budget ?? "",
        });
        onAuthenticated?.(loaded);
      })
      .catch(() => {
        // Clear invalid or expired token, stale conversation ID, cached cart, and profile prefs.
        setAuthToken(null);
        clearStoredConversationId();
        clearStoredPreferences();
        setConversationId(null);
        resetCartState();
        updatePreferences(DEFAULT_PREFERENCES);
        setProfile(null);
      })
      .finally(() => setChecking(false));
  }, [onAuthenticated, resetCartState, setConversationId, updatePreferences]);

  const toggleAllergen = (a: string) => {
    setAllergens((prev) =>
      prev.includes(a) ? prev.filter((x) => x !== a) : [...prev, a]
    );
  };

  const handleSubmit = async (e: React.FormEvent) => {
    e.preventDefault();
    setSubmitting(true);
    setError(null);
    try {
      const numericBudget = Number(budget);
      if (!Number.isFinite(numericBudget) || numericBudget < 0) {
        setError("Budget must be a non-negative number.");
        return;
      }
      const { token } = await api.mintEvalToken({
        diet,
        allergens,
        city,
        budget: numericBudget,
        address: address.trim(),
      });
      setAuthToken(token);
      // Always start a new evaluation session with fresh conversation, cart, and preferences.
      clearStoredConversationId();
      clearStoredPreferences();
      setConversationId(null);
      resetCartState();
      const loaded = await api.getProfile();
      const mappedVeg: VegType | "" =
        loaded.diet === "eggetarian"
          ? "egg"
          : loaded.diet === "veg" || loaded.diet === "nonveg"
            ? loaded.diet
            : "";
      updatePreferences({
        ...DEFAULT_PREFERENCES,
        veg_type: mappedVeg,
        jain_friendly: loaded.diet === "jain",
        allergens: loaded.allergens ?? [],
        city: loaded.city ?? "",
        max_budget: loaded.budget ?? "",
      });
      setProfile(loaded);
      onAuthenticated?.(loaded);
    } catch (err) {
      setError(
        err instanceof ApiError
          ? err.detail
          : err instanceof Error
            ? err.message
            : "Failed to start session."
      );
    } finally {
      setSubmitting(false);
    }
  };

  const handleLogout = () => {
    setAuthToken(null);
    clearStoredConversationId();
    clearStoredPreferences();
    setConversationId(null);
    resetCartState();
    updatePreferences(DEFAULT_PREFERENCES);
    setProfile(null);
    setError(null);
  };

  if (checking) {
    return (
      <div className="card flex items-center gap-2 p-5 text-sm text-[#5A6660]">
        <Loader2 className="h-4 w-4 animate-spin text-[#24584B]" />
        Validating session…
      </div>
    );
  }

  if (profile) {
    return (
      <div className="card flex flex-wrap items-center justify-between gap-3 p-4 text-sm">
        <div className="flex items-center gap-2.5">
          <ShieldCheck className="h-5 w-5 text-[#2e6f40]" />
          <div>
            <p className="font-semibold text-[#303B36]">
              Evaluation Session Active (User #{profile.user_id})
            </p>
            <p className="text-xs text-[#5A6660]">
              {profile.diet} · {profile.city} · Budget ₹{profile.budget}
              {profile.allergens.length > 0
                ? ` · Excluding: ${profile.allergens.join(", ")}`
                : ""}
            </p>
          </div>
        </div>
        <button
          onClick={handleLogout}
          className="btn-secondary inline-flex items-center gap-1.5 px-3 py-1.5 text-xs"
        >
          <LogOut className="h-3.5 w-3.5" /> Log out
        </button>
      </div>
    );
  }

  return (
    <form onSubmit={(e) => void handleSubmit(e)} className="card space-y-4 p-6">
      <div className="flex items-center gap-2">
        <Sparkles className="h-5 w-5 text-[#24584B]" />
        <div>
          <h2 className="font-serif-editorial text-lg font-semibold">
            Evaluation / Demo Onboarding
          </h2>
          <p className="text-xs text-[#5A6660]">
            Creates a fresh Bearer-authenticated session via <code>POST /api/eval/token</code>.
            Not a production signup/login system.
          </p>
        </div>
      </div>

      {error && (
        <p className="rounded-xl border border-[#f0c7be] bg-[#fff5f2] px-3 py-2 text-xs text-[#8a2d19]">
          {error}
        </p>
      )}

      <div className="grid gap-3 sm:grid-cols-3">
        <div>
          <label className="mb-1 block text-xs font-medium text-[#43504A]">Diet</label>
          <select
            value={diet}
            onChange={(e) =>
              setDiet(e.target.value as "veg" | "jain" | "eggetarian" | "nonveg")
            }
            className="input-field w-full px-3 py-2 text-sm"
          >
            <option value="veg">Vegetarian</option>
            <option value="jain">Jain</option>
            <option value="eggetarian">Eggetarian</option>
            <option value="nonveg">Non-Vegetarian</option>
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-medium text-[#43504A]">City</label>
          <select
            value={city}
            onChange={(e) => setCity(e.target.value)}
            className="input-field w-full px-3 py-2 text-sm"
          >
            {CITIES.map((c) => (
              <option key={c} value={c}>
                {c}
              </option>
            ))}
          </select>
        </div>

        <div>
          <label className="mb-1 block text-xs font-medium text-[#43504A]">
            Default Budget (₹)
          </label>
          <input
            type="number"
            min={0}
            value={budget}
            onChange={(e) => setBudget(e.target.value)}
            className="input-field w-full px-3 py-2 text-sm"
          />
        </div>
      </div>

      <div>
        <label className="mb-1 block text-xs font-medium text-[#43504A]">
          Delivery Address (optional)
        </label>
        <input
          value={address}
          onChange={(e) => setAddress(e.target.value)}
          placeholder="Street address, area"
          className="input-field w-full px-3 py-2 text-sm"
        />
      </div>

      <div>
        <p className="mb-1.5 text-xs font-medium text-[#43504A]">Allergens to exclude</p>
        <div className="flex flex-wrap gap-1.5">
          {KNOWN_ALLERGENS.map((a) => {
            const active = allergens.includes(a);
            return (
              <button
                key={a}
                type="button"
                onClick={() => toggleAllergen(a)}
                className={`rounded-full border px-2.5 py-0.5 text-xs capitalize transition-colors ${
                  active
                    ? "border-[#24584B] bg-[#DCE6D9] text-[#24584B]"
                    : "border-[#D6D2C6] bg-white text-[#43504A]"
                }`}
              >
                {a.replace("_", " ")}
              </button>
            );
          })}
        </div>
      </div>

      <button
        type="submit"
        disabled={submitting}
        className="btn-primary w-full py-2.5 text-sm"
      >
        {submitting ? "Creating session…" : "Start Evaluation Session"}
      </button>
    </form>
  );
}
