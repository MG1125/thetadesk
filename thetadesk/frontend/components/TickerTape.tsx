"use client";

import type { Ticker } from "@/lib/types";
import { biasColor } from "@/lib/utils";

interface Props {
  tickers: Ticker[];
  activeTicker: string;
  onSelect: (sym: string) => void;
  /** "chips": horizontal strip (iPhone/iPad). "list": vertical watchlist (Mac sidebar). */
  layout?: "chips" | "list";
}

export default function TickerTape({ tickers, activeTicker, onSelect, layout = "chips" }: Props) {
  if (layout === "list") {
    return (
      <div className="flex flex-col gap-1">
        {tickers.map((t) => {
          const active = t.sym === activeTicker;
          return (
            <button
              key={t.sym}
              onClick={() => onSelect(t.sym)}
              aria-pressed={active}
              className="press hoverable flex items-center gap-3 text-left w-full"
              style={{
                padding: "8px 10px",
                borderRadius: 12,
                background: active ? "var(--glass-tint-active)" : "transparent",
                boxShadow: active ? "inset 0 1px 0 var(--glass-highlight)" : "none",
              }}
            >
              <span className="rounded-full shrink-0" style={{ width: 6, height: 6, background: biasColor(t.trend) }} />
              <span style={{ fontWeight: 650, fontSize: 14, width: 40 }}>{t.sym}</span>
              <span className="flex-1 text-right num" style={{ fontSize: 13 }}>
                {t.price.toFixed(2)}
              </span>
              <span
                className="num text-right"
                style={{
                  fontSize: 11,
                  fontWeight: 600,
                  minWidth: 56,
                  padding: "2px 6px",
                  borderRadius: 7,
                  color: "#fff",
                  background: t.pct >= 0 ? "var(--green)" : "var(--red)",
                }}
              >
                {t.pct >= 0 ? "+" : ""}
                {t.pct.toFixed(2)}%
              </span>
            </button>
          );
        })}
      </div>
    );
  }

  return (
    <div className="flex gap-2 overflow-x-auto no-scrollbar" style={{ scrollSnapType: "x proximity", padding: "2px 0 4px" }}>
      {tickers.map((t) => {
        const active = t.sym === activeTicker;
        return (
          <button
            key={t.sym}
            onClick={() => onSelect(t.sym)}
            aria-pressed={active}
            className="press shrink-0 flex flex-col items-start"
            style={{
              scrollSnapAlign: "start",
              minWidth: 92,
              minHeight: 52,
              padding: "7px 12px",
              borderRadius: 16,
              background: active ? "var(--glass-tint-active)" : "var(--glass-tint)",
              border: `1px solid ${active ? "var(--glass-border)" : "var(--glass-hairline)"}`,
              boxShadow: active
                ? `inset 0 1px 0 var(--glass-highlight), 0 0 0 1.5px color-mix(in srgb, ${biasColor(t.trend)} 55%, transparent)`
                : "none",
            }}
          >
            <span className="flex items-center gap-1.5" style={{ fontWeight: 700, fontSize: 13 }}>
              <span className="rounded-full" style={{ width: 6, height: 6, background: biasColor(t.trend) }} />
              {t.sym}
            </span>
            <span className="num" style={{ fontSize: 12, marginTop: 1 }}>
              {t.price.toFixed(2)}{" "}
              <span style={{ color: t.pct >= 0 ? "var(--green)" : "var(--red)", fontWeight: 600 }}>
                {t.pct >= 0 ? "+" : ""}
                {t.pct.toFixed(2)}%
              </span>
            </span>
          </button>
        );
      })}
    </div>
  );
}
