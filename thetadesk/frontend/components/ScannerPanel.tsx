"use client";

import TradeCard from "./TradeCard";
import type { Trade, FilterType } from "@/lib/types";

const FILTERS: FilterType[] = ["ALL", "BULL", "BEAR", "NEUTRAL"];

interface Props {
  trades: Trade[];
  selectedId: number | undefined;
  filter: FilterType;
  onFilterChange: (f: FilterType) => void;
  onSelect: (t: Trade) => void;
  loading?: boolean;
  error?: string | null;
}

export default function ScannerPanel({
  trades,
  selectedId,
  filter,
  onFilterChange,
  onSelect,
  loading = false,
  error = null,
}: Props) {
  return (
    <div
      className="flex flex-col overflow-hidden"
      style={{ borderRight: "1px solid var(--border)" }}
    >
      {/* Panel header */}
      <div
        className="flex items-center justify-between shrink-0"
        style={{
          padding: "10px 14px",
          borderBottom: "1px solid var(--border)",
          background: "var(--bg-panel)",
          position: "sticky",
          top: 0,
          zIndex: 10,
        }}
      >
        <div
          style={{
            fontFamily: "var(--sans)",
            fontSize: 10,
            fontWeight: 700,
            textTransform: "uppercase",
            letterSpacing: "1.5px",
            color: "var(--text-secondary)",
          }}
        >
          Setup Scanner
        </div>
        <div
          style={{
            fontSize: 9,
            background: "var(--bg-active)",
            color: "var(--green)",
            border: "1px solid var(--border-bright)",
            padding: "2px 8px",
            borderRadius: 20,
          }}
        >
          {trades.length} setups
        </div>
      </div>

      {/* Filter buttons */}
      <div
        className="flex gap-[5px] shrink-0"
        style={{ padding: "9px 10px", borderBottom: "1px solid var(--border)" }}
      >
        {FILTERS.map((f) => (
          <button
            key={f}
            onClick={() => onFilterChange(f)}
            className="transition-all duration-150"
            style={{
              fontFamily: "var(--mono)",
              fontSize: 9,
              padding: "4px 10px",
              borderRadius: 3,
              border: `1px solid ${filter === f ? "var(--green-dim)" : "var(--border)"}`,
              background: filter === f ? "var(--green-glow)" : "transparent",
              color: filter === f ? "var(--green)" : "var(--text-secondary)",
              cursor: "pointer",
              textTransform: "uppercase",
              letterSpacing: "0.5px",
            }}
          >
            {f}
          </button>
        ))}
      </div>

      {/* Trade card list */}
      <div className="overflow-y-auto flex-1">
        {loading ? (
          <div
            className="flex flex-col items-center justify-center gap-2"
            style={{ height: 120, color: "var(--text-dim)", fontSize: 11 }}
          >
            <div
              className="w-4 h-4 rounded-full border-2"
              style={{
                borderColor: "var(--green)",
                borderTopColor: "transparent",
                animation: "spin 0.8s linear infinite",
              }}
            />
            Scanning…
          </div>
        ) : error ? (
          <div
            className="flex flex-col items-center justify-center gap-1"
            style={{
              height: 100,
              padding: "0 14px",
              color: "var(--red)",
              fontSize: 10,
              textAlign: "center",
              lineHeight: 1.6,
            }}
          >
            <span>⚠ {error}</span>
          </div>
        ) : trades.length === 0 ? (
          <div
            className="flex items-center justify-center"
            style={{ height: 100, color: "var(--text-dim)", fontSize: 11 }}
          >
            No setups found
          </div>
        ) : (
          trades.map((t, i) => (
            <TradeCard
              key={t.id}
              trade={t}
              selected={selectedId === t.id}
              animationDelay={i * 0.05}
              onClick={() => onSelect(t)}
            />
          ))
        )}
      </div>
    </div>
  );
}
