"use client";

import { useEffect, useState } from "react";

type State = { open: boolean; label: string } | null;

/** Regular US equity session, Mon–Fri 9:30–16:00 America/New_York (holidays not handled). */
function computeStatus(now: Date): { open: boolean; label: string } {
  const parts = new Intl.DateTimeFormat("en-US", {
    timeZone: "America/New_York",
    weekday: "short",
    hour: "numeric",
    minute: "numeric",
    hour12: false,
  }).formatToParts(now);
  const get = (t: string) => parts.find((p) => p.type === t)?.value ?? "";
  const day = get("weekday");
  const mins = (Number(get("hour")) % 24) * 60 + Number(get("minute"));
  const weekday = !["Sat", "Sun"].includes(day);
  const open = weekday && mins >= 570 && mins < 960;
  if (open) return { open, label: "Market open" };
  if (weekday && mins >= 240 && mins < 570) return { open, label: "Pre-market" };
  if (weekday && mins >= 960 && mins < 1200) return { open, label: "After hours" };
  return { open, label: "Market closed" };
}

export default function MarketStatus({ compact = false }: { compact?: boolean }) {
  const [state, setState] = useState<State>(null);

  useEffect(() => {
    const tick = () => setState(computeStatus(new Date()));
    tick();
    const id = setInterval(tick, 30_000);
    return () => clearInterval(id);
  }, []);

  const color = state?.open ? "var(--green)" : "var(--amber)";
  return (
    <span
      className="pill"
      style={{
        background: "var(--glass-tint)",
        border: "1px solid var(--glass-hairline)",
        color: "var(--text-secondary)",
        fontSize: compact ? 11 : 12,
      }}
    >
      <span
        className="rounded-full shrink-0"
        style={{
          width: 7,
          height: 7,
          background: state ? color : "var(--text-dim)",
          boxShadow: state?.open ? `0 0 8px ${color}` : "none",
          animation: state?.open ? "pulse 2s infinite" : "none",
        }}
      />
      {state?.label ?? "—"}
    </span>
  );
}
