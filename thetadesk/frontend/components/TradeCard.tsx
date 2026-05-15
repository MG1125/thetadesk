"use client";

import type { Trade, Bias } from "@/lib/types";
import { ivrColor, biasColor, biasBg, biasBorder } from "@/lib/utils";

function MiniChart({ data, bias }: { data: number[]; bias: Bias }) {
  if (data.length === 0)
    return <div className="mt-[3px]" style={{ height: 24 }} />;
  const min = Math.min(...data);
  const max = Math.max(...data);
  const range = max - min || 1;
  const color = biasColor(bias);

  return (
    <div className="flex items-end gap-[2px] mt-[3px]" style={{ height: 24 }}>
      {data.map((v, i) => (
        <div
          key={i}
          className="w-1 rounded-t-sm"
          style={{
            height: `${((v - min) / range) * 20 + 4}px`,
            background: i === data.length - 1 ? color : `${color}55`,
          }}
        />
      ))}
    </div>
  );
}

interface Props {
  trade: Trade;
  selected: boolean;
  animationDelay?: number;
  onClick: () => void;
}

export default function TradeCard({
  trade,
  selected,
  animationDelay = 0,
  onClick,
}: Props) {
  const stratLabel = trade.strategy
    .replace("Credit ", "")
    .replace("Cash-Secured ", "CS-");

  return (
    <div
      onClick={onClick}
      className="relative overflow-hidden cursor-pointer transition-all duration-150"
      style={{
        margin: "8px 10px",
        borderRadius: 6,
        border: `1px solid ${selected ? "var(--green-dim)" : "var(--border)"}`,
        background: selected ? "var(--bg-active)" : "var(--bg-card)",
        boxShadow: selected
          ? "0 0 0 1px var(--green-dim), 0 4px 20px rgba(0,232,122,0.06)"
          : "none",
        animation: `fadeIn 0.2s ease forwards`,
        animationDelay: `${animationDelay}s`,
        opacity: 0,
        transform: "translateX(0)",
      }}
      onMouseEnter={(e) => {
        if (!selected) {
          const el = e.currentTarget as HTMLDivElement;
          el.style.borderColor = "var(--border-bright)";
          el.style.background = "var(--bg-hover)";
          el.style.transform = "translateX(2px)";
        }
      }}
      onMouseLeave={(e) => {
        if (!selected) {
          const el = e.currentTarget as HTMLDivElement;
          el.style.borderColor = "var(--border)";
          el.style.background = "var(--bg-card)";
          el.style.transform = "translateX(0)";
        }
      }}
    >
      {/* Bias stripe */}
      <div
        className="absolute left-0 top-0 bottom-0 w-[3px]"
        style={{ background: biasColor(trade.bias) }}
      />

      {/* Top row: symbol + mini chart + strategy badge */}
      <div
        className="flex items-start justify-between"
        style={{ padding: "10px 12px 6px 15px" }}
      >
        <div>
          <div
            style={{
              fontFamily: "var(--sans)",
              fontSize: 15,
              fontWeight: 700,
            }}
          >
            {trade.sym}
          </div>
          <MiniChart data={trade.chart} bias={trade.bias} />
        </div>
        <div
          style={{
            fontSize: 9,
            textTransform: "uppercase",
            letterSpacing: "0.8px",
            padding: "2px 7px",
            borderRadius: 2,
            background: biasBg(trade.bias),
            color: biasColor(trade.bias),
            border: `1px solid ${biasBorder(trade.bias)}`,
          }}
        >
          {stratLabel}
        </div>
      </div>

      {/* Stats grid */}
      <div
        className="grid gap-[3px]"
        style={{ gridTemplateColumns: "1fr 1fr 1fr", padding: "2px 15px 8px" }}
      >
        {[
          { label: "IVR",      value: String(trade.ivr),                          color: ivrColor(trade.ivr) },
          { label: "Max Loss", value: `-$${trade.maxLoss}`,                        color: "var(--red)" },
          { label: "Credit",   value: `$${(trade.credit * 100).toFixed(0)}`,       color: "var(--green)" },
          { label: "DTE",      value: String(trade.dte),                           color: "var(--text-primary)" },
          { label: "Prob",     value: `${trade.prob}%`,                            color: "var(--green)" },
          { label: "Θ/day",    value: `+$${(trade.theta * 100).toFixed(0)}`,       color: "var(--green)" },
        ].map((s) => (
          <div key={s.label} className="flex flex-col">
            <div
              style={{
                fontSize: 8,
                textTransform: "uppercase",
                letterSpacing: "0.8px",
                color: "var(--text-dim)",
              }}
            >
              {s.label}
            </div>
            <div style={{ fontSize: 11, marginTop: 1, color: s.color }}>
              {s.value}
            </div>
          </div>
        ))}
      </div>

      {/* Bottom: expiry + score bar */}
      <div
        className="flex items-center justify-between"
        style={{
          padding: "5px 15px 7px",
          borderTop: "1px solid var(--border)",
        }}
      >
        <div style={{ fontSize: 9, color: "var(--text-dim)" }}>
          {trade.expiry} · {trade.strikes}
        </div>
        <div className="flex items-center gap-[5px]">
          <div
            className="overflow-hidden"
            style={{
              width: 44,
              height: 3,
              background: "var(--border)",
              borderRadius: 2,
            }}
          >
            <div
              style={{
                width: `${trade.score}%`,
                height: "100%",
                background: "var(--green)",
                borderRadius: 2,
              }}
            />
          </div>
          <div style={{ fontSize: 9, color: "var(--text-secondary)" }}>
            {trade.score}
          </div>
        </div>
      </div>
    </div>
  );
}
