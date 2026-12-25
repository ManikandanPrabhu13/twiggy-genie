"use client";

import { AlertTriangle, ShieldAlert } from "lucide-react";
import { useState } from "react";
import { useApp } from "@/components/AppContext";
import { DEMO_USER_ID, DEMO_USER_LABEL } from "@/lib/api";
import { CITIES, KNOWN_ALLERGENS, type VegType } from "@/lib/types";

export default function PreferencesPage() {
  const { preferences, updatePreferences, toast } = useApp();
  const [cuisineInput, setCuisineInput] = useState(
    preferences.cuisines.join(", ")
  );

  const toggleAllergen = (allergen: string) => {
    const next = preferences.allergens.includes(allergen)
      ? preferences.allergens.filter((a) => a !== allergen)
      : [...preferences.allergens, allergen];
    updatePreferences({ ...preferences, allergens: next });
  };

  const handleSaveCuisines = () => {
    const parsed = cuisineInput
      .split(",")
      .map((s) => s.trim())
      .filter(Boolean);
    updatePreferences({ ...preferences, cuisines: parsed });
    toast("Preferences saved for this demo session", "success");
  };

  return (
    <div className="mx-auto max-w-3xl px-5 py-6 lg:px-8 lg:py-8">
      <h1 className="font-serif-editorial text-2xl font-semibold lg:text-3xl">
        Personalization &amp; Dietary Profile
      </h1>
      <p className="mt-1 text-sm text-[#6b6159]">
        Hard dietary restrictions are kept strictly separate from soft taste preferences.
      </p>

      {/* Hard Dietary Restrictions */}
      <section className="card mt-6 p-6">
        <div className="flex items-center gap-2 text-sm font-semibold text-[#1a1614]">
          <ShieldAlert className="h-4 w-4 text-[#d94f2a]" />
          Hard Dietary Restrictions
        </div>
        <p className="mt-1 text-xs text-[#6b6159]">
          Applied as strict exclusion filters on recommendations. Never treated as optional hints.
        </p>

        <div className="mt-5 grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#544a42]">
              Diet classification
            </label>
            <select
              value={preferences.veg_type}
              onChange={(e) =>
                updatePreferences({
                  ...preferences,
                  veg_type: e.target.value as VegType | "",
                })
              }
              className="input-field w-full px-3 py-2.5 text-sm"
            >
              <option value="">No restriction</option>
              <option value="veg">Vegetarian only</option>
              <option value="egg">Eggitarian</option>
              <option value="nonveg">Non-vegetarian</option>
            </select>
          </div>

          <label className="flex items-center gap-2.5 pt-5 text-sm">
            <input
              type="checkbox"
              checked={preferences.jain_friendly}
              onChange={(e) =>
                updatePreferences({
                  ...preferences,
                  jain_friendly: e.target.checked,
                })
              }
              className="h-4 w-4 accent-[#2e6f40]"
            />
            <span>Jain-friendly dishes only</span>
          </label>
        </div>

        <div className="mt-5">
          <p className="mb-2 text-xs font-medium text-[#544a42]">
            Allergies (dishes with listed matching allergens are excluded)
          </p>
          <div className="flex flex-wrap gap-2">
            {KNOWN_ALLERGENS.map((allergen) => {
              const selected = preferences.allergens.includes(allergen);
              return (
                <button
                  key={allergen}
                  type="button"
                  onClick={() => toggleAllergen(allergen)}
                  className={`rounded-full border px-3 py-1 text-xs font-medium capitalize transition-colors ${
                    selected
                      ? "border-[#d94f2a] bg-[#fdf0eb] text-[#d94f2a]"
                      : "border-[#e7dfd4] bg-white text-[#544a42] hover:bg-[#f4efe8]"
                  }`}
                >
                  {allergen.replace("_", " ")}
                </button>
              );
            })}
          </div>
          <p className="mt-3 flex items-start gap-1.5 text-xs text-[#6b6159]">
            <AlertTriangle className="mt-0.5 h-3.5 w-3.5 shrink-0 text-[#b7791f]" />
            <span>
              Allergen records in the synthetic catalogue are incomplete. Missing allergen
              entries mean <strong>unknown</strong>, never certified safe.
            </span>
          </p>
        </div>
      </section>

      {/* Soft Preferences */}
      <section className="card mt-5 p-6">
        <h2 className="text-sm font-semibold text-[#1a1614]">Soft Preferences</h2>
        <p className="mt-1 text-xs text-[#6b6159]">
          Used to personalize discovery defaults and ranking boosts.
        </p>

        <div className="mt-4 grid gap-4 sm:grid-cols-2">
          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#544a42]">
              Preferred City
            </label>
            <select
              value={preferences.city}
              onChange={(e) =>
                updatePreferences({ ...preferences, city: e.target.value })
              }
              className="input-field w-full px-3 py-2.5 text-sm"
            >
              <option value="">Any city</option>
              {CITIES.map((c) => (
                <option key={c} value={c}>
                  {c}
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#544a42]">
              Max Budget (₹)
            </label>
            <input
              type="number"
              min={0}
              value={preferences.max_budget}
              onChange={(e) =>
                updatePreferences({
                  ...preferences,
                  max_budget: e.target.value === "" ? "" : Number(e.target.value),
                })
              }
              placeholder="e.g. 250"
              className="input-field w-full px-3 py-2.5 text-sm"
            />
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#544a42]">
              Max Spice Level (0–5)
            </label>
            <select
              value={preferences.max_spice}
              onChange={(e) =>
                updatePreferences({
                  ...preferences,
                  max_spice: e.target.value === "" ? "" : Number(e.target.value),
                })
              }
              className="input-field w-full px-3 py-2.5 text-sm"
            >
              <option value="">Any spice level</option>
              {[0, 1, 2, 3, 4, 5].map((lvl) => (
                <option key={lvl} value={lvl}>
                  Up to {lvl}/5
                </option>
              ))}
            </select>
          </div>

          <div>
            <label className="mb-1.5 block text-xs font-medium text-[#544a42]">
              Cuisines (comma-separated)
            </label>
            <div className="flex gap-2">
              <input
                value={cuisineInput}
                onChange={(e) => setCuisineInput(e.target.value)}
                placeholder="South Indian, Mughlai"
                className="input-field min-w-0 flex-1 px-3 py-2.5 text-sm"
              />
              <button
                onClick={handleSaveCuisines}
                className="btn-primary px-3.5 py-2 text-xs"
              >
                Save
              </button>
            </div>
          </div>
        </div>
      </section>

      {/* Demo Auth Disclosure */}
      <section className="card-subtle mt-5 p-4 text-xs text-[#544a42]">
        <p className="font-semibold text-[#1a1614]">
          Development Identity: {DEMO_USER_LABEL}
        </p>
        <p className="mt-1 leading-relaxed">
          This demo sends <code>X-User-ID: {DEMO_USER_ID}</code> from the centralized API
          client to match the current backend placeholder header. This is{" "}
          <strong>not production authentication</strong> and must not be deployed publicly
          until real auth/token verification is implemented.
        </p>
      </section>
    </div>
  );
}
