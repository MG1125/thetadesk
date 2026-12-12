"use client";

import Brand from "./Brand";
import MarketStatus from "./MarketStatus";
import TickerTape from "./TickerTape";
import { AccountStats } from "./Header";
import { TABS, type Tab } from "./TabBar";
import type { Ticker } from "@/lib/types";

interface Props {
  tab: Tab;
  onTab: (t: Tab) => void;
  tickers: Ticker[];
  activeTicker: string;
  onTicker: (sym: string) => void;
  journalCount: number;
}

/** macOS-style floating glass sidebar: navigation, watchlist, account. */
export default function Sidebar({ tab, onTab, tickers, activeTicker, onTicker, journalCount }: Props) {
  return (
    <aside className="glass rim flex flex-col min-h-0 h-full" style={{ borderRadius: "var(--r-xl)" }}>
      <div style={{ padding: "18px 16px 10px" }}>
        <Brand size={30} />
        <div style={{ marginTop: 12 }}>
          <MarketStatus />
        </div>
      </div>

      <nav className="flex flex-col gap-0.5" style={{ padding: "6px 10px" }} aria-label="Sections">
        {TABS.map(({ id, label, Icon }) => {
          const active = id === tab;
          return (
            <button
              key={id}
              onClick={() => onTab(id)}
              aria-current={active ? "page" : undefined}
              className="press hoverable flex items-center gap-2.5 text-left"
              style={{
                height: 36,
                padding: "0 10px",
                borderRadius: 10,
                fontSize: 14,
                fontWeight: active ? 650 : 500,
                color: active ? "var(--text-primary)" : "var(--text-secondary)",
                background: active ? "var(--glass-tint-active)" : "transparent",
                boxShadow: active ? "inset 0 1px 0 var(--glass-highlight)" : "none",
              }}
            >
              <span style={{ color: active ? "var(--blue)" : "inherit", display: "flex" }}>
                <Icon size={18} />
              </span>
              <span className="flex-1">{label}</span>
              {id === "journal" && journalCount > 0 && (
                <span className="num" style={{ fontSize: 12, color: "var(--text-dim)" }}>{journalCount}</span>
              )}
            </button>
          );
        })}
      </nav>

      <div className="caption" style={{ padding: "16px 20px 6px" }}>Watchlist</div>
      <div className="scroll flex-1 min-h-0" style={{ padding: "0 8px 8px" }}>
        <TickerTape layout="list" tickers={tickers} activeTicker={activeTicker} onSelect={onTicker} />
      </div>

      <div className="hairline-t" style={{ padding: 12 }}>
        <AccountStats columns={2} />
      </div>
    </aside>
  );
}
