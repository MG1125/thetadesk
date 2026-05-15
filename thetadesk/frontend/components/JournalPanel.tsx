"use client";

import type { JournalEntry } from "@/lib/types";

interface Props {
  entries: JournalEntry[];
}

export default function JournalPanel({ entries }: Props) {
  return (
    <div className="flex flex-col overflow-hidden flex-1">
      {/* Panel header */}
      <div
        className="flex items-center justify-between shrink-0"
        style={{
          padding: "10px 14px",
          marginTop: 4,
          borderBottom: "1px solid var(--border)",
          background: "var(--bg-panel)",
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
          Trade Journal
        </div>
        <div
          style={{
            fontSize: 9,
            background: "var(--bg-active)",
            color: "var(--text-secondary)",
            border: "1px solid var(--border-bright)",
            padding: "2px 8px",
            borderRadius: 20,
          }}
        >
          {entries.length} entries
        </div>
      </div>

      {/* Journal entries */}
      <div className="overflow-y-auto flex-1" style={{ padding: "8px 12px" }}>
        {entries.length === 0 ? (
          <div
            style={{
              display: "flex",
              flexDirection: "column",
              alignItems: "center",
              justifyContent: "center",
              height: "100%",
              gap: 6,
              color: "var(--text-dim)",
            }}
          >
            <div style={{ fontSize: 24, opacity: 0.15 }}>◎</div>
            <p style={{ fontSize: 10 }}>No saved trades yet</p>
          </div>
        ) : (
          entries.map((j, i) => (
            <div
              key={i}
              style={{
                background: "var(--bg-card)",
                border: "1px solid var(--border)",
                borderRadius: 4,
                padding: "9px 10px",
                marginBottom: 7,
              }}
            >
              <div className="flex justify-between items-start">
                <div>
                  <div style={{ fontFamily: "var(--sans)", fontSize: 13, fontWeight: 700 }}>
                    {j.sym}
                  </div>
                  <div style={{ fontSize: 9, color: "var(--text-secondary)" }}>{j.strat}</div>
                  <div style={{ fontSize: 9, color: "var(--text-dim)" }}>{j.date}</div>
                </div>
                <div
                  style={{
                    fontSize: 13,
                    fontWeight: 700,
                    color: j.pnl >= 0 ? "var(--green)" : "var(--red)",
                  }}
                >
                  {j.pnl >= 0 ? "+" : ""}${Math.abs(j.pnl)}
                </div>
              </div>
              <div
                style={{
                  fontSize: 9,
                  color: "var(--text-secondary)",
                  fontStyle: "italic",
                  marginTop: 7,
                  borderTop: "1px solid var(--border)",
                  paddingTop: 6,
                  lineHeight: 1.5,
                }}
              >
                &ldquo;{j.note}&rdquo;
              </div>
            </div>
          ))
        )}
      </div>
    </div>
  );
}
