"use client";

import type { Trade } from "@/lib/types";
import { ivrColor, biasColor } from "@/lib/utils";
import Sparkline from "./Sparkline";
import ScoreRing from "./ScoreRing";

interface Props {
  trade: Trade;
  selected: boolean;
  animationDelay?: number;
  onClick: () => void;
}

export default function TradeCard({ trade, selected, animationDelay = 0, onClick }: Props) {
  const color = biasColor(trade.bias);
  const stats = [
    { label: "PoP", value: `${trade.prob}%`, color: "var(--text-primary)" },
    { label: "IVR", value: String(trade.ivr), color: ivrColor(trade.ivr) },
    { label: "DTE", value: String(trade.dte), color: "var(--text-primary)" },
    { label: "Θ/day", value: `+$${(trade.theta * 100).toFixed(0)}`, color: "var(--green)" },
  ];

  return (
    <button
      onClick={onClick}
      aria-pressed={selected}
      className="press hoverable anim-in w-full shrink-0 text-left relative overflow-hidden"
      style={{
        animationDelay: `${animationDelay}s`,
        borderRadius: 20,
        padding: "14px 14px 12px",
        background: selected ? "var(--glass-tint-active)" : "var(--glass-tint)",
        border: `1px solid ${selected ? "var(--glass-border)" : "var(--glass-hairline)"}`,
        boxShadow: selected
          ? `inset 0 1px 0 var(--glass-highlight), 0 0 0 2px color-mix(in srgb, ${color} 60%, transparent), 0 10px 30px -12px ${color}`
          : "inset 0 1px 0 color-mix(in srgb, var(--glass-highlight) 40%, transparent)",
      }}
    >
      {/* Top row */}
      <div className="flex items-start gap-3">
        <div className="flex-1 min-w-0">
          <div className="flex items-center gap-2">
            <span style={{ fontFamily: "var(--display)", fontSize: 19, fontWeight: 700, letterSpacing: "-0.01em" }}>
              {trade.sym}
            </span>
            <span
              className="pill"
              style={{
                padding: "2px 8px",
                fontSize: 10.5,
                color,
                background: `color-mix(in srgb, ${color} 15%, transparent)`,
              }}
            >
              {trade.strategy.replace("Cash-Secured ", "CS ")}
            </span>
          </div>
          <div className="mono truncate" style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 3 }}>
            {trade.strikes} · {trade.expiry}
          </div>
        </div>
        <ScoreRing value={trade.score} size={40} />
      </div>

      {/* Credit + sparkline */}
      <div className="flex items-end justify-between" style={{ marginTop: 10 }}>
        <div>
          <div className="caption" style={{ fontSize: 10 }}>Credit</div>
          <div className="num" style={{ fontSize: 22, fontWeight: 700, color: "var(--green)", letterSpacing: "-0.01em" }}>
            ${(trade.credit * 100).toFixed(0)}
            <span style={{ fontSize: 12, color: "var(--text-dim)", fontWeight: 500 }}> / −${trade.maxLoss}</span>
          </div>
        </div>
        <Sparkline data={trade.chart} color={color} />
      </div>

      {/* Stats */}
      <div className="grid grid-cols-4 gap-1 hairline-t" style={{ marginTop: 10, paddingTop: 9 }}>
        {stats.map((s) => (
          <div key={s.label}>
            <div className="caption" style={{ fontSize: 9.5 }}>{s.label}</div>
            <div className="num" style={{ fontSize: 13, fontWeight: 600, color: s.color, marginTop: 1 }}>
              {s.value}
            </div>
          </div>
        ))}
      </div>
    </button>
  );
}
