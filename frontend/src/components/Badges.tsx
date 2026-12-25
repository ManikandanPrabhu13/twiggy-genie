"use client";

import { AlertTriangle, Info, Sparkles } from "lucide-react";
import type { VegType } from "@/lib/types";

export function DietBadge({ vegType }: { vegType: VegType }) {
  const styles: Record<VegType, { bg: string; color: string; dot: string; label: string }> = {
    veg: { bg: "var(--veg-soft)", color: "var(--veg)", dot: "var(--veg)", label: "Veg" },
    egg: { bg: "var(--egg-soft)", color: "var(--egg)", dot: "var(--egg)", label: "Egg" },
    nonveg: { bg: "var(--nonveg-soft)", color: "var(--nonveg)", dot: "var(--nonveg)", label: "Non-Veg" },
  };
  const s = styles[vegType] || styles.veg;
  return (
    <span
      className="inline-flex items-center gap-1.5 rounded-full px-2.5 py-0.5 text-xs font-medium"
      style={{ background: s.bg, color: s.color }}
    >
      <span className="h-1.5 w-1.5 rounded-full" style={{ background: s.dot }} />
      {s.label}
    </span>
  );
}

export function PriceBand({ band }: { band: number }) {
  return (
    <span className="text-xs font-medium text-[#6b6159]" title={`Price band ${band} of 3`}>
      {"₹".repeat(Math.max(1, Math.min(3, band)))}
      <span className="opacity-30">{"₹".repeat(Math.max(0, 3 - band))}</span>
    </span>
  );
}

export function SpiceIndicator({ level }: { level: number }) {
  const clamped = Math.max(0, Math.min(5, level));
  return (
    <span className="inline-flex items-center gap-1 text-xs text-[#6b6159]" title={`Spice level ${clamped} of 5`}>
      <span className="flex gap-0.5">
        {[1, 2, 3, 4, 5].map((i) => (
          <span
            key={i}
            className="h-1.5 w-1.5 rounded-full"
            style={{ background: i <= clamped ? "var(--accent)" : "var(--border)" }}
          />
        ))}
      </span>
      <span className="ml-0.5">{clamped}/5</span>
    </span>
  );
}

export function AllergenNotice({ allergens }: { allergens: string[] }) {
  const hasKnown = allergens && allergens.length > 0;
  return (
    <div className="flex flex-wrap items-center gap-1.5 text-xs">
      {hasKnown ? (
        <>
          <span className="font-medium text-[#8a4b1f]">Listed allergens:</span>
          {allergens.map((a) => (
            <span
              key={a}
              className="rounded-full border border-[#f2d3be] bg-[#fff5ed] px-2 py-0.5 capitalize text-[#8a4b1f]"
            >
              {a.replace("_", " ")}
            </span>
          ))}
          <span className="text-[#6b6159]">(incomplete — not certified safe)</span>
        </>
      ) : (
        <span className="inline-flex items-center gap-1 text-[#6b6159]">
          <AlertTriangle className="h-3.5 w-3.5 shrink-0 text-[#b7791f]" />
          Allergens: <strong className="font-medium text-[#544a42]">Unknown / incomplete</strong> (not certified safe)
        </span>
      )}
    </div>
  );
}

export function MetricHonestyBanner({ unavailable }: { unavailable?: string[] }) {
  const list = unavailable?.length ? unavailable.join(", ") : "popularity, revenue, trending";
  return (
    <div className="card-subtle flex items-start gap-2.5 p-3.5 text-xs text-[#544a42]">
      <Info className="mt-0.5 h-4 w-4 shrink-0 text-[#d94f2a]" />
      <p className="leading-relaxed">
        <strong>Metric transparency:</strong> Satisfaction (rating), Value (rating / price),
        Popularity (order volume), Revenue, and Trending (recent growth) are distinct concepts.
        Unavailable in the synthetic catalogue: <span className="font-medium">{list}</span>.
      </p>
    </div>
  );
}

export function ErrorBanner({
  title = "Something went wrong",
  message,
  hint,
  onRetry,
}: {
  title?: string;
  message: string;
  hint?: string;
  onRetry?: () => void;
}) {
  return (
    <div className="rounded-2xl border border-[#f0c7be] bg-[#fff5f2] p-4 text-sm text-[#8a2d19]">
      <div className="flex items-start justify-between gap-3">
        <div className="flex items-start gap-2.5">
          <AlertTriangle className="mt-0.5 h-4 w-4 shrink-0 text-[#d94f2a]" />
          <div>
            <p className="font-semibold">{title}</p>
            <p className="mt-0.5 text-xs leading-relaxed text-[#7c3526]">{message}</p>
            {hint && <p className="mt-1.5 text-xs text-[#6b6159]">{hint}</p>}
          </div>
        </div>
        {onRetry && (
          <button onClick={onRetry} className="btn-secondary shrink-0 px-3 py-1.5 text-xs">
            Retry
          </button>
        )}
      </div>
    </div>
  );
}

export function EmptyState({
  title,
  description,
  action,
}: {
  title: string;
  description: string;
  action?: React.ReactNode;
}) {
  return (
    <div className="card flex flex-col items-center justify-center px-6 py-12 text-center">
      <div className="mb-3 flex h-10 w-10 items-center justify-center rounded-full bg-[#fdf0eb] text-[#d94f2a]">
        <Sparkles className="h-5 w-5" />
      </div>
      <h3 className="text-base font-semibold text-[#1a1614]">{title}</h3>
      <p className="mt-1 max-w-md text-sm text-[#6b6159]">{description}</p>
      {action && <div className="mt-4">{action}</div>}
    </div>
  );
}

export function formatRupees(value: number): string {
  return `₹${Number(value).toFixed(Number.isInteger(Number(value)) ? 0 : 2)}`;
}
