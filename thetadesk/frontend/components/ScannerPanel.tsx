"use client";

import TradeCard from "./TradeCard";
import { IconWarn } from "./Icons";
import type { Trade, FilterType } from "@/lib/types";

const FILTERS: { id: FilterType; label: string }[] = [
  { id: "ALL", label: "All" },
  { id: "BULL", label: "Bull" },
  { id: "BEAR", label: "Bear" },
  { id: "NEUTRAL", label: "Neutral" },
];

interface Props {
  trades: Trade[];
  selectedId: number | undefined;
  filter: FilterType;
  onFilterChange: (f: FilterType) => void;
  onSelect: (t: Trade) => void;
  loading?: boolean;
  error?: string | null;
  /** When true the list scrolls inside the panel (Mac); otherwise it flows with the page (iPhone). */
  contained?: boolean;
  title?: string;
}

export default function ScannerPanel({
  trades,
  selectedId,
  filter,
  onFilterChange,
  onSelect,
  loading = false,
  error = null,
  contained = false,
  title = "Setups",
}: Props) {
  return (
    <div className={contained ? "flex flex-col h-full min-h-0" : "flex flex-col"}>
      {/* Header */}
      <div className={contained ? "shrink-0" : ""} style={{ padding: contained ? "16px 16px 12px" : "4px 0 12px" }}>
        <div className="flex items-baseline justify-between" style={{ marginBottom: 12 }}>
          <h2 style={{ fontFamily: "var(--display)", fontSize: contained ? 20 : 28, fontWeight: 700, letterSpacing: "-0.02em" }}>
            {title}
          </h2>
          <span className="num" style={{ fontSize: 12, color: "var(--text-secondary)", fontWeight: 600 }}>
            {loading ? "Scanning…" : `${trades.length} found`}
          </span>
        </div>
        <div className="seg" role="group" aria-label="Filter by bias">
          {FILTERS.map((f) => (
            <button key={f.id} onClick={() => onFilterChange(f.id)} aria-pressed={filter === f.id}>
              {f.label}
            </button>
          ))}
        </div>
      </div>

      {/* Error banner (scan failed → showing sample data) */}
      {error && (
        <div
          className="flex items-start gap-2"
          style={{
            margin: contained ? "0 16px 10px" : "0 0 10px",
            padding: "10px 12px",
            borderRadius: 14,
            fontSize: 12,
            lineHeight: 1.45,
            color: "var(--amber)",
            background: "var(--amber-glow)",
            border: "1px solid color-mix(in srgb, var(--amber) 30%, transparent)",
          }}
        >
          <IconWarn size={16} className="shrink-0 mt-px" />
          <span>
            Live scan unavailable, showing sample setups.
            <span style={{ display: "block", color: "var(--text-secondary)", marginTop: 2 }}>{error}</span>
          </span>
        </div>
      )}

      {/* List */}
      <div
        className={contained ? "scroll flex-1 min-h-0 flex flex-col gap-2.5" : "flex flex-col gap-2.5"}
        style={{ padding: contained ? "2px 12px 16px" : 0 }}
      >
        {loading ? (
          [0, 1, 2].map((i) => (
            <div key={i} className="tint shrink-0" style={{ height: 150, borderRadius: 20, padding: 14 }}>
              <div className="skeleton" style={{ width: "40%", height: 16 }} />
              <div className="skeleton" style={{ width: "60%", height: 10, marginTop: 10 }} />
              <div className="skeleton" style={{ width: "30%", height: 22, marginTop: 18 }} />
              <div className="skeleton" style={{ width: "100%", height: 10, marginTop: 18 }} />
            </div>
          ))
        ) : trades.length === 0 ? (
          <div className="grid place-items-center" style={{ height: 120, color: "var(--text-dim)", fontSize: 13 }}>
            No setups match this filter
          </div>
        ) : (
          trades.map((t, i) => (
            <TradeCard
              key={t.id}
              trade={t}
              selected={selectedId === t.id}
              animationDelay={Math.min(i, 8) * 0.04}
              onClick={() => onSelect(t)}
            />
          ))
        )}
      </div>
    </div>
  );
}
