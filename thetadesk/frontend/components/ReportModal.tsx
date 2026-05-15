"use client";

import { useEffect } from "react";
import type { ReportData, Verdict } from "@/lib/types";

interface Props {
  report: ReportData | null;
  loading: boolean;
  onClose: () => void;
}

const VERDICT_STYLE: Record<Verdict, { color: string; bg: string; border: string }> = {
  ENTER: { color: "var(--green)", bg: "rgba(0,232,122,0.08)", border: "rgba(0,232,122,0.3)" },
  PASS:  { color: "var(--red)",   bg: "rgba(255,69,96,0.08)",  border: "rgba(255,69,96,0.3)"  },
  WATCH: { color: "var(--amber)", bg: "rgba(255,176,32,0.08)", border: "rgba(255,176,32,0.3)" },
};

export default function ReportModal({ report, loading, onClose }: Props) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    document.addEventListener("keydown", onKey);
    return () => document.removeEventListener("keydown", onKey);
  }, [onClose]);

  const verdict = report?.verdict ?? "WATCH";
  const vs = VERDICT_STYLE[verdict];

  return (
    <div
      className="fixed inset-0 z-50 flex items-center justify-center"
      style={{ background: "rgba(0,0,0,0.75)", backdropFilter: "blur(4px)" }}
      onClick={(e) => { if (e.target === e.currentTarget) onClose(); }}
    >
      <div
        className="relative overflow-y-auto"
        style={{
          width: "min(680px, 95vw)",
          maxHeight: "88vh",
          background: "var(--bg-panel)",
          border: "1px solid var(--border-bright)",
          borderRadius: 8,
          boxShadow: "0 0 40px rgba(0,0,0,0.6)",
        }}
      >
        {/* Header */}
        <div
          className="flex items-center justify-between sticky top-0"
          style={{
            padding: "14px 20px",
            borderBottom: "1px solid var(--border)",
            background: "var(--bg-panel)",
            zIndex: 1,
          }}
        >
          <div style={{ display: "flex", alignItems: "center", gap: 10 }}>
            <span
              style={{
                fontSize: 9,
                fontWeight: 700,
                letterSpacing: "1.5px",
                textTransform: "uppercase",
                color: "var(--blue)",
              }}
            >
              Trade Brief
            </span>
            <span
              style={{
                fontSize: 7,
                fontWeight: 700,
                letterSpacing: "0.8px",
                padding: "1px 6px",
                borderRadius: 2,
                background: "rgba(0,184,255,0.12)",
                border: "1px solid rgba(0,184,255,0.3)",
                color: "var(--blue)",
              }}
            >
              CLAUDE
            </span>
          </div>
          <button
            onClick={onClose}
            style={{
              background: "transparent",
              border: "none",
              color: "var(--text-dim)",
              fontSize: 18,
              cursor: "pointer",
              lineHeight: 1,
            }}
          >
            ×
          </button>
        </div>

        {loading ? (
          <ReportLoader />
        ) : !report ? null : (
          <div style={{ padding: "20px 24px" }}>
            {/* Headline + Verdict */}
            <div style={{ marginBottom: 20 }}>
              <div
                style={{
                  fontSize: 17,
                  fontWeight: 700,
                  fontFamily: "var(--sans)",
                  color: "var(--text-primary)",
                  marginBottom: 10,
                  lineHeight: 1.3,
                }}
              >
                {report.headline}
              </div>
              <div
                style={{
                  display: "inline-flex",
                  alignItems: "center",
                  gap: 6,
                  padding: "6px 14px",
                  borderRadius: 4,
                  background: vs.bg,
                  border: `1px solid ${vs.border}`,
                }}
              >
                <span style={{ fontSize: 14, color: vs.color }}>
                  {verdict === "ENTER" ? "▲" : verdict === "PASS" ? "✕" : "◉"}
                </span>
                <span style={{ fontSize: 12, fontWeight: 700, color: vs.color, letterSpacing: "0.5px" }}>
                  {verdict}
                </span>
              </div>
            </div>

            <ReportSection title="The Setup">
              <p>{report.plain_english}</p>
            </ReportSection>

            <ReportSection title="Why Now">
              <p>{report.why_now}</p>
            </ReportSection>

            <ReportSection title="The Math">
              <p>{report.the_math}</p>
            </ReportSection>

            <ReportSection title="Market Regime">
              <p>{report.regime_context}</p>
            </ReportSection>

            <ReportSection title="What Kills It">
              {report.what_kills_it.map((s, i) => (
                <div key={i} className="flex items-start gap-2" style={{ marginBottom: 8 }}>
                  <span style={{ color: "var(--red)", flexShrink: 0, marginTop: 2 }}>✕</span>
                  <span>{s}</span>
                </div>
              ))}
            </ReportSection>

            <ReportSection title="Management Rules" last>
              {report.management_rules.map((s, i) => (
                <div key={i} className="flex items-start gap-2" style={{ marginBottom: 8 }}>
                  <span style={{ color: "var(--green)", flexShrink: 0, marginTop: 2 }}>›</span>
                  <span>{s}</span>
                </div>
              ))}
            </ReportSection>
          </div>
        )}
      </div>
    </div>
  );
}

function ReportSection({
  title,
  children,
  last,
}: {
  title: string;
  children: React.ReactNode;
  last?: boolean;
}) {
  return (
    <div
      style={{
        marginBottom: last ? 0 : 20,
        paddingBottom: last ? 0 : 20,
        borderBottom: last ? "none" : "1px solid var(--border)",
        fontSize: 13,
        lineHeight: 1.7,
        color: "var(--text-secondary)",
      }}
    >
      <div
        style={{
          fontSize: 9,
          fontWeight: 700,
          textTransform: "uppercase",
          letterSpacing: "1.5px",
          color: "var(--text-dim)",
          marginBottom: 8,
        }}
      >
        {title}
      </div>
      {children}
    </div>
  );
}

function ReportLoader() {
  return (
    <div style={{ padding: "40px 24px", display: "flex", flexDirection: "column", gap: 20 }}>
      {[95, 80, 88, 70, 75].map((w, i) => (
        <div key={i} style={{ display: "flex", flexDirection: "column", gap: 6 }}>
          <div
            style={{
              width: 60,
              height: 8,
              borderRadius: 2,
              background: "var(--border)",
              animation: "shimmer 1.4s ease-in-out infinite",
            }}
          />
          <div
            style={{
              width: `${w}%`,
              height: 10,
              borderRadius: 2,
              background: "var(--border)",
              animation: "shimmer 1.4s ease-in-out infinite",
            }}
          />
        </div>
      ))}
      <div
        style={{
          marginTop: 8,
          fontSize: 10,
          color: "var(--blue)",
          opacity: 0.7,
          letterSpacing: "0.8px",
          textTransform: "uppercase",
        }}
      >
        Generating brief...
      </div>
    </div>
  );
}
