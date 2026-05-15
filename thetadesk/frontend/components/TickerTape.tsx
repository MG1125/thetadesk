"use client";

import type { Ticker } from "@/lib/types";

interface Props {
  tickers: Ticker[];
  activeTicker: string;
  onSelect: (sym: string) => void;
}

export default function TickerTape({ tickers, activeTicker, onSelect }: Props) {
  return (
    <div
      className="flex items-center overflow-x-auto shrink-0"
      style={{
        background: "var(--bg-panel)",
        borderBottom: "1px solid var(--border)",
        scrollbarWidth: "none",
      }}
    >
      {tickers.map((t) => {
        const isActive = activeTicker === t.sym;
        const symColor =
          t.trend === "bull"
            ? "var(--green)"
            : t.trend === "bear"
            ? "var(--red)"
            : "var(--amber)";
        const ivEst = (t.ivr / 100 * 0.25 + 0.1).toFixed(2);

        return (
          <div
            key={t.sym}
            onClick={() => onSelect(t.sym)}
            className="flex items-center gap-2.5 h-full cursor-pointer shrink-0 transition-colors duration-150"
            style={{
              padding: "0 18px",
              minWidth: 140,
              borderRight: "1px solid var(--border)",
              background: isActive ? "var(--bg-active)" : "transparent",
              boxShadow: isActive ? "inset 0 -2px 0 var(--green)" : "none",
            }}
            onMouseEnter={(e) => {
              if (!isActive)
                (e.currentTarget as HTMLDivElement).style.background =
                  "var(--bg-hover)";
            }}
            onMouseLeave={(e) => {
              if (!isActive)
                (e.currentTarget as HTMLDivElement).style.background =
                  "transparent";
            }}
          >
            <div
              style={{
                fontFamily: "var(--sans)",
                fontSize: 13,
                fontWeight: 700,
                color: symColor,
              }}
            >
              {t.sym}
            </div>
            <div className="flex flex-col">
              <div style={{ fontSize: 12 }}>${t.price.toFixed(2)}</div>
              <div
                style={{
                  fontSize: 10,
                  color: t.pct >= 0 ? "var(--green)" : "var(--red)",
                }}
              >
                {t.pct >= 0 ? "+" : ""}
                {t.pct.toFixed(2)}%
              </div>
              <div style={{ fontSize: 9, color: "var(--text-dim)" }}>
                IVR {t.ivr} · IV {ivEst}
              </div>
            </div>
          </div>
        );
      })}
    </div>
  );
}
