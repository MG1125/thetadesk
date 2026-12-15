"use client";

import type { JournalEntry } from "@/lib/types";
import { IconBook } from "./Icons";

interface Props {
  entries: JournalEntry[];
  /** Larger type for the full-screen tab on iPhone. */
  large?: boolean;
}

export default function JournalPanel({ entries, large = false }: Props) {
  return (
    <div>
      <div className="flex items-baseline justify-between" style={{ marginBottom: 12 }}>
        <h2 style={{ fontFamily: "var(--display)", fontSize: large ? 28 : 17, fontWeight: 700, letterSpacing: "-0.02em" }}>
          Journal
        </h2>
        <span className="num" style={{ fontSize: 12, color: "var(--text-secondary)", fontWeight: 600 }}>
          {entries.length} {entries.length === 1 ? "entry" : "entries"}
        </span>
      </div>

      {entries.length === 0 ? (
        <div className="tint grid place-items-center text-center" style={{ padding: "28px 16px", borderRadius: 18, color: "var(--text-dim)" }}>
          <IconBook size={28} />
          <p style={{ fontSize: 13, marginTop: 8, color: "var(--text-secondary)" }}>No saved trades yet</p>
          <p style={{ fontSize: 12, marginTop: 2 }}>Tap Save to Journal on any setup.</p>
        </div>
      ) : (
        <div className="flex flex-col gap-2">
          {entries.map((j, i) => (
            <div key={i} className="tint anim-in" style={{ padding: "12px 14px", borderRadius: 18, animationDelay: `${Math.min(i, 6) * 0.03}s` }}>
              <div className="flex justify-between items-start gap-3">
                <div className="min-w-0">
                  <div className="flex items-center gap-2">
                    <span style={{ fontFamily: "var(--display)", fontSize: 16, fontWeight: 700 }}>{j.sym}</span>
                    <span style={{ fontSize: 11, color: "var(--text-dim)" }}>{j.date}</span>
                  </div>
                  <div className="mono truncate" style={{ fontSize: 12, color: "var(--text-secondary)", marginTop: 2 }}>
                    {j.strat}
                  </div>
                </div>
                <div className="num" style={{ fontSize: 16, fontWeight: 700, color: j.pnl >= 0 ? "var(--green)" : "var(--red)" }}>
                  {j.pnl >= 0 ? "+" : "−"}${Math.abs(j.pnl)}
                </div>
              </div>
              <p className="hairline-t" style={{ fontSize: 12.5, color: "var(--text-secondary)", marginTop: 9, paddingTop: 8, lineHeight: 1.5 }}>
                {j.note}
              </p>
            </div>
          ))}
        </div>
      )}
    </div>
  );
}
