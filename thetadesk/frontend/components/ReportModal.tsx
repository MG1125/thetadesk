"use client";

import { useEffect } from "react";
import type { ReportData, Verdict } from "@/lib/types";
import { IconClose, IconSparkle } from "./Icons";

interface Props {
  report: ReportData | null;
  loading: boolean;
  error?: string | null;
  onClose: () => void;
}

const VERDICT: Record<Verdict, { color: string; glyph: string }> = {
  ENTER: { color: "var(--green)", glyph: "▲" },
  PASS: { color: "var(--red)", glyph: "✕" },
  WATCH: { color: "var(--amber)", glyph: "◉" },
};

/** Trade brief. Bottom sheet on iPhone, centred glass window on iPad / Mac. */
export default function ReportModal({ report, loading, error, onClose }: Props) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  const verdict = report?.verdict ?? "WATCH";
  const vs = VERDICT[verdict];

  return (
    <div
      className="fixed inset-0 z-[60] flex items-end md:items-center justify-center scrim-in"
      style={{ background: "var(--scrim)" }}
      onClick={(e) => {
        if (e.target === e.currentTarget) onClose();
      }}
      role="dialog"
      aria-modal="true"
      aria-label="Trade brief"
    >
      <div
        className="glass-thick rim flex flex-col sheet-pop w-full md:w-[min(680px,92vw)]"
        style={{
          maxHeight: "min(88dvh, 900px)",
          borderRadius: "var(--r-xl)",
          borderBottomLeftRadius: "var(--sheet-bottom-r, var(--r-xl))",
          borderBottomRightRadius: "var(--sheet-bottom-r, var(--r-xl))",
        }}
      >
        <div className="flex items-center justify-between shrink-0 hairline-b" style={{ padding: "14px 18px" }}>
          <div className="flex items-center gap-2.5">
            <span style={{ fontFamily: "var(--display)", fontSize: 17, fontWeight: 700 }}>Trade Brief</span>
            <span className="pill" style={{ fontSize: 10.5, padding: "2px 8px", color: "var(--purple)", background: "color-mix(in srgb, var(--purple) 15%, transparent)" }}>
              <IconSparkle size={11} /> Claude
            </span>
          </div>
          <button className="icon-btn" onClick={onClose} aria-label="Close">
            <IconClose size={16} strokeWidth={2.4} />
          </button>
        </div>

        <div className="scroll flex-1 min-h-0" style={{ padding: "20px 22px calc(24px + var(--safe-bottom))" }}>
          {loading ? (
            <div className="flex flex-col gap-5">
              {[95, 80, 88, 70, 75].map((w, i) => (
                <div key={i}>
                  <div className="skeleton" style={{ width: 70, height: 9 }} />
                  <div className="skeleton" style={{ width: `${w}%`, height: 11, marginTop: 8 }} />
                </div>
              ))}
              <div className="flex items-center gap-1.5" style={{ fontSize: 12, color: "var(--purple)" }}>
                <IconSparkle size={13} /> Generating brief…
              </div>
            </div>
          ) : error || !report ? (
            <div className="text-center" style={{ padding: "30px 10px", color: "var(--text-secondary)", fontSize: 14 }}>
              Couldn&apos;t generate the brief.
              {error && <div style={{ fontSize: 12, color: "var(--text-dim)", marginTop: 6 }}>{error}</div>}
            </div>
          ) : (
            <>
              <h2 style={{ fontFamily: "var(--display)", fontSize: 22, fontWeight: 700, lineHeight: 1.25, letterSpacing: "-0.015em" }}>
                {report.headline}
              </h2>
              <span
                className="pill"
                style={{
                  marginTop: 12,
                  fontSize: 13,
                  padding: "6px 14px",
                  color: vs.color,
                  background: `color-mix(in srgb, ${vs.color} 15%, transparent)`,
                  border: `1px solid color-mix(in srgb, ${vs.color} 30%, transparent)`,
                }}
              >
                {vs.glyph} {verdict}
              </span>

              <Section title="The Setup">{report.plain_english}</Section>
              <Section title="Why Now">{report.why_now}</Section>
              <Section title="The Math">{report.the_math}</Section>
              <Section title="Market Regime">{report.regime_context}</Section>
              <Section title="What Kills It">
                <List items={report.what_kills_it} glyph="✕" color="var(--red)" />
              </Section>
              <Section title="Management Rules">
                <List items={report.management_rules} glyph="›" color="var(--green)" />
              </Section>
            </>
          )}
        </div>
      </div>
    </div>
  );
}

function Section({ title, children }: { title: string; children: React.ReactNode }) {
  return (
    <section style={{ marginTop: 22, fontSize: 15, lineHeight: 1.65, color: "var(--text-secondary)" }}>
      <div className="caption" style={{ marginBottom: 6 }}>{title}</div>
      {children}
    </section>
  );
}

function List({ items, glyph, color }: { items: string[]; glyph: string; color: string }) {
  return (
    <div className="tint" style={{ borderRadius: 16, overflow: "hidden" }}>
      {items.map((s, i) => (
        <div key={i} className="flex items-start gap-3 hairline-b last:border-b-0" style={{ padding: "10px 14px", fontSize: 14 }}>
          <span style={{ color, fontWeight: 700, flexShrink: 0 }}>{glyph}</span>
          <span>{s}</span>
        </div>
      ))}
    </div>
  );
}
