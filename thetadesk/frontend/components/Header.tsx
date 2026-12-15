import Brand from "./Brand";
import MarketStatus from "./MarketStatus";

// Placeholder account figures until brokerage sync lands.
export const ACCOUNT = [
  { label: "Portfolio", value: "$24,814", color: "var(--text-primary)" },
  { label: "Day P&L", value: "+$143.20", color: "var(--green)" },
  { label: "Open Risk", value: "$1,240", color: "var(--amber)" },
  { label: "Positions", value: "2 / 5", color: "var(--text-primary)" },
];

export function AccountStats({ columns = 2 }: { columns?: number }) {
  return (
    <div className="grid gap-2" style={{ gridTemplateColumns: `repeat(${columns}, minmax(0, 1fr))` }}>
      {ACCOUNT.map((a) => (
        <div key={a.label} className="tint" style={{ padding: "10px 12px", borderRadius: 14 }}>
          <div className="caption" style={{ fontSize: 10 }}>{a.label}</div>
          <div className="num" style={{ fontSize: 16, fontWeight: 650, marginTop: 2, color: a.color }}>
            {a.value}
          </div>
        </div>
      ))}
    </div>
  );
}

/** Compact top bar for iPhone / iPad (the Mac layout uses the sidebar instead). */
export default function Header() {
  const pnl = ACCOUNT[1];
  return (
    <div className="flex items-center justify-between gap-3" style={{ height: 52 }}>
      <Brand size={28} />
      <div className="flex items-center gap-2">
        <span
          className="pill num hidden min-[400px]:inline-flex"
          style={{ background: "var(--green-glow)", color: pnl.color }}
        >
          {pnl.value}
        </span>
        <MarketStatus compact />
      </div>
    </div>
  );
}
