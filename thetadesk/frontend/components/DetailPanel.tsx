"use client";

import { useState, useCallback } from "react";
import type { Trade, Regime, ReportData } from "@/lib/types";
import type { ThesisResult } from "@/lib/api";
import { fetchReport } from "@/lib/api";
import { ivrColor, biasColor, biasBg, biasBorder } from "@/lib/utils";
import ReportModal from "./ReportModal";

interface Props {
  trade: Trade | null;
  tickerPct: number;
  aiThesis?: ThesisResult | null;
  thesisLoading?: boolean;
  regime?: Regime | null;
  onSave?: (trade: Trade) => void;
}

const REGIME_COLOR: Record<string, string> = {
  green: "var(--green)",
  red:   "var(--red)",
  amber: "var(--amber)",
  blue:  "var(--blue)",
};

export default function DetailPanel({ trade, tickerPct, aiThesis, thesisLoading, regime, onSave }: Props) {
  const [reportOpen, setReportOpen]       = useState(false);
  const [report, setReport]               = useState<ReportData | null>(null);
  const [reportLoading, setReportLoading] = useState(false);
  const [saved, setSaved]                 = useState(false);

  const displayThesis       = aiThesis?.thesis ?? trade?.thesis ?? "";
  const displayInvalidation = aiThesis?.invalidation ?? trade?.invalidation ?? [];
  const displayCautions     = aiThesis?.cautions ?? trade?.cautions ?? [];
  const showAiBadge         = !!aiThesis;

  const handleSave = useCallback(() => {
    if (!trade || !onSave) return;
    onSave(trade);
    setSaved(true);
    setTimeout(() => setSaved(false), 2500);
  }, [trade, onSave]);

  const handleGenerateReport = async () => {
    if (!trade) return;
    setReportOpen(true);
    setReport(null);
    setReportLoading(true);
    try {
      const result = await fetchReport(trade as unknown as Record<string, unknown>, regime);
      setReport(result);
    } catch {
      // silently fall back — modal stays open showing error state
    } finally {
      setReportLoading(false);
    }
  };
  return (
    <>
    {reportOpen && (
      <ReportModal
        report={report}
        loading={reportLoading}
        onClose={() => setReportOpen(false)}
      />
    )}
    <div
      className="overflow-y-auto"
      style={{ borderRight: "1px solid var(--border)" }}
    >
      {!trade ? (
        <div
          className="flex flex-col items-center justify-center h-full gap-2.5"
          style={{ color: "var(--text-dim)" }}
        >
          <div style={{ fontSize: 36, opacity: 0.2 }}>◎</div>
          <p style={{ fontSize: 12 }}>Select a setup</p>
        </div>
      ) : (
        <div key={trade.id}>
          {/* Hero */}
          <div style={{ padding: "16px 18px", borderBottom: "1px solid var(--border)" }}>
            <div className="flex items-start justify-between" style={{ marginBottom: 10 }}>
              <div>
                <div style={{ fontFamily: "var(--sans)", fontSize: 26, fontWeight: 800, lineHeight: 1 }}>
                  {trade.sym}
                </div>
                <div style={{ fontSize: 10, color: "var(--text-secondary)", marginTop: 4 }}>
                  {trade.strategy} · Exp {trade.expiry} · {trade.dte} DTE
                </div>
              </div>
              <div>
                <div style={{ fontSize: 20, fontWeight: 600 }}>${trade.price}</div>
                <div
                  style={{
                    fontSize: 12,
                    textAlign: "right",
                    marginTop: 2,
                    color: tickerPct >= 0 ? "var(--green)" : "var(--red)",
                  }}
                >
                  {tickerPct >= 0 ? "+" : ""}
                  {tickerPct.toFixed(2)}% today
                </div>
              </div>
            </div>

            {/* Earnings warning */}
            {trade.earningsFlag && (
              <div
                style={{
                  fontSize: 9,
                  fontWeight: 700,
                  letterSpacing: "0.8px",
                  padding: "4px 10px",
                  borderRadius: 3,
                  background: "rgba(255,176,32,0.10)",
                  border: "1px solid rgba(255,176,32,0.40)",
                  color: "var(--amber)",
                  marginBottom: 8,
                  textTransform: "uppercase",
                }}
              >
                ⚠ Earnings within expiry window — size down or avoid
              </div>
            )}

            {/* Strategy tag + Regime badge */}
            <div className="flex items-center gap-2 flex-wrap" style={{ marginBottom: 12 }}>
              <div
                className="inline-flex items-center gap-[6px]"
                style={{
                  padding: "5px 12px",
                  borderRadius: 4,
                  fontSize: 10,
                  fontWeight: 700,
                  textTransform: "uppercase",
                  letterSpacing: 1,
                  background: biasBg(trade.bias),
                  border: `1px solid ${biasBorder(trade.bias)}`,
                  color: biasColor(trade.bias),
                }}
              >
                <span>{trade.bias === "bull" ? "▲" : trade.bias === "bear" ? "▼" : "◆"}</span>
                {trade.strategy}
              </div>
              {regime && (
                <div
                  style={{
                    fontSize: 9,
                    fontWeight: 700,
                    letterSpacing: "0.8px",
                    padding: "4px 9px",
                    borderRadius: 3,
                    textTransform: "uppercase",
                    color: REGIME_COLOR[regime.color] || "var(--text-secondary)",
                    background: `${REGIME_COLOR[regime.color] || "#888"}18`,
                    border: `1px solid ${REGIME_COLOR[regime.color] || "#888"}44`,
                  }}
                  title={regime.description}
                >
                  {regime.label}
                </div>
              )}
            </div>

            {/* Progress bars */}
            {[
              { label: "IV Rank",        val: trade.ivr,   color: ivrColor(trade.ivr) },
              { label: "Win Probability", val: trade.prob,  color: "var(--blue)" },
              { label: "Setup Score",     val: trade.score, color: "var(--green)" },
            ].map((b) => (
              <div key={b.label} className="flex items-center gap-2" style={{ marginBottom: 5 }}>
                <div
                  style={{
                    fontSize: 9,
                    textTransform: "uppercase",
                    letterSpacing: "0.8px",
                    color: "var(--text-dim)",
                    width: 66,
                    flexShrink: 0,
                  }}
                >
                  {b.label}
                </div>
                <div
                  className="flex-1 overflow-hidden"
                  style={{ height: 4, background: "var(--border)", borderRadius: 2 }}
                >
                  <div
                    style={{
                      width: `${b.val}%`,
                      height: "100%",
                      background: b.color,
                      borderRadius: 2,
                      transition: "width 0.4s ease",
                    }}
                  />
                </div>
                <div style={{ fontSize: 10, fontWeight: 600, width: 28, textAlign: "right", color: b.color }}>
                  {b.val}
                </div>
              </div>
            ))}
          </div>

          {/* Risk / Reward */}
          <Section title="▸ Risk / Reward">
            <div className="grid gap-[7px]" style={{ gridTemplateColumns: "1fr 1fr 1fr", marginBottom: 12 }}>
              {[
                { label: "Max Gain", value: `+$${trade.maxGain}`, color: "var(--green)" },
                { label: "Max Loss", value: `-$${trade.maxLoss}`, color: "var(--red)" },
                { label: "R:R Ratio", value: `1 : ${(trade.maxLoss / trade.maxGain).toFixed(1)}`, color: "var(--amber)" },
              ].map((box) => (
                <div
                  key={box.label}
                  style={{
                    background: "var(--bg-card)",
                    border: "1px solid var(--border)",
                    borderRadius: 4,
                    padding: "8px 10px",
                  }}
                >
                  <div style={{ fontSize: 8, textTransform: "uppercase", letterSpacing: "0.8px", color: "var(--text-dim)", marginBottom: 3 }}>
                    {box.label}
                  </div>
                  <div style={{ fontSize: 15, fontWeight: 600, color: box.color }}>
                    {box.value}
                  </div>
                </div>
              ))}
            </div>
            <div
              className="flex overflow-hidden"
              style={{ height: 8, background: "var(--border)", borderRadius: 4 }}
            >
              <div
                style={{
                  background: "var(--red)",
                  width: `${(trade.maxLoss / (trade.maxLoss + trade.maxGain)) * 100}%`,
                }}
              />
              <div
                style={{
                  background: "var(--green)",
                  width: `${(trade.maxGain / (trade.maxLoss + trade.maxGain)) * 100}%`,
                  marginLeft: "auto",
                }}
              />
            </div>
            <div style={{ textAlign: "center", fontSize: 10, color: "var(--text-secondary)", marginTop: 7 }}>
              Breakeven: {trade.be}
            </div>
          </Section>

          {/* Greeks */}
          <Section title="▸ Position Greeks">
            <div className="grid gap-[6px]" style={{ gridTemplateColumns: "1fr 1fr" }}>
              {[
                {
                  sym: "Δ Delta",
                  val: trade.delta.toFixed(3),
                  sub: "Directional exposure",
                  color: Math.abs(trade.delta) > 0.3 ? "var(--amber)" : "var(--text-secondary)",
                },
                {
                  sym: "Θ Theta",
                  val: `+$${(trade.theta * 100).toFixed(0)}/day`,
                  sub: "Daily time decay",
                  color: "var(--green)",
                },
                {
                  sym: "ν Vega",
                  val: trade.vega.toFixed(3),
                  sub: "IV sensitivity",
                  color: "var(--text-secondary)",
                },
                {
                  sym: "Γ Gamma",
                  val: trade.gamma.toFixed(4),
                  sub: "Delta rate of change",
                  color: trade.dte < 21 ? "var(--red)" : "var(--text-secondary)",
                },
              ].map((g) => (
                <div
                  key={g.sym}
                  className="flex justify-between items-center"
                  style={{
                    background: "var(--bg-card)",
                    border: "1px solid var(--border)",
                    borderRadius: 4,
                    padding: "8px 10px",
                  }}
                >
                  <div>
                    <div style={{ fontSize: 12, fontStyle: "italic", color: "var(--text-secondary)" }}>
                      {g.sym}
                    </div>
                    <div style={{ fontSize: 9, color: "var(--text-dim)", marginTop: 2 }}>
                      {g.sub}
                    </div>
                  </div>
                  <div style={{ fontSize: 13, fontWeight: 600, textAlign: "right", color: g.color }}>
                    {g.val}
                  </div>
                </div>
              ))}
            </div>
            {trade.skew != null && (
              <div
                className="flex justify-between items-center"
                style={{
                  marginTop: 6,
                  background: "var(--bg-card)",
                  border: "1px solid var(--border)",
                  borderRadius: 4,
                  padding: "8px 10px",
                }}
              >
                <div>
                  <div style={{ fontSize: 12, fontStyle: "italic", color: "var(--text-secondary)" }}>
                    P/C Skew
                  </div>
                  <div style={{ fontSize: 9, color: "var(--text-dim)", marginTop: 2 }}>
                    OTM put IV ÷ OTM call IV
                  </div>
                </div>
                <div
                  style={{
                    fontSize: 13,
                    fontWeight: 600,
                    color: trade.skew < 1.25 ? "var(--green)" : trade.skew < 1.50 ? "var(--amber)" : "var(--red)",
                  }}
                >
                  {trade.skew.toFixed(2)}
                </div>
              </div>
            )}
          </Section>

          {/* AI Trade Thesis */}
          <Section
            title={
              <span className="flex items-center gap-[6px]">
                ▸ AI Trade Thesis
                {showAiBadge && (
                  <span
                    style={{
                      fontSize: 7,
                      fontWeight: 700,
                      letterSpacing: "0.8px",
                      padding: "1px 5px",
                      borderRadius: 2,
                      background: "rgba(0,184,255,0.12)",
                      border: "1px solid rgba(0,184,255,0.3)",
                      color: "var(--blue)",
                    }}
                  >
                    CLAUDE
                  </span>
                )}
              </span>
            }
          >
            {thesisLoading ? (
              <ThesisLoader />
            ) : (
              <div
                style={{
                  fontSize: 11,
                  lineHeight: 1.75,
                  color: "var(--text-secondary)",
                  background: "var(--bg-card)",
                  border: "1px solid var(--border)",
                  borderLeft: `3px solid ${showAiBadge ? "var(--blue)" : "var(--border-bright)"}`,
                  borderRadius: 4,
                  padding: "12px 14px",
                }}
                dangerouslySetInnerHTML={{ __html: displayThesis }}
              />
            )}
          </Section>

          {/* Exit / Invalidation */}
          <Section title="▸ Exit / Invalidation">
            {thesisLoading ? (
              <InvalidationLoader />
            ) : (
              <>
                {displayInvalidation.map((s, i) => (
                  <div key={i} className="flex items-start gap-2" style={{ marginBottom: 6, fontSize: 11, color: "var(--text-secondary)", lineHeight: 1.5 }}>
                    <span style={{ color: "var(--red)", flexShrink: 0, marginTop: 1 }}>✕</span>
                    <span>{s}</span>
                  </div>
                ))}
                <div
                  style={{
                    fontSize: 9,
                    textTransform: "uppercase",
                    letterSpacing: "1.2px",
                    color: "var(--text-dim)",
                    margin: "10px 0 6px",
                  }}
                >
                  Cautions
                </div>
                {displayCautions.map((s, i) => (
                  <div key={i} className="flex items-start gap-2" style={{ marginBottom: 6, fontSize: 11, color: "var(--text-secondary)", lineHeight: 1.5 }}>
                    <span style={{ color: "var(--amber)", flexShrink: 0, marginTop: 1 }}>⚠</span>
                    <span>{s}</span>
                  </div>
                ))}
              </>
            )}
          </Section>

          {/* Actions */}
          <div className="flex gap-2 flex-wrap" style={{ padding: "14px 18px" }}>
            <ActionBtn variant="primary" onClick={handleSave}>
              {saved ? "✓ Saved!" : "+ Save to Journal"}
            </ActionBtn>
            <ActionBtn variant="secondary" onClick={handleGenerateReport}>
              ◎ Brief
            </ActionBtn>
            <ActionBtn variant="danger">✕ Skip</ActionBtn>
          </div>
        </div>
      )}
    </div>
    </>
  );
}

function Shimmer({ width, height = 10 }: { width: string; height?: number }) {
  return (
    <div
      style={{
        width,
        height,
        borderRadius: 3,
        background: "var(--border)",
        animation: "shimmer 1.4s ease-in-out infinite",
      }}
    />
  );
}

function ThesisLoader() {
  return (
    <div
      style={{
        background: "var(--bg-card)",
        border: "1px solid var(--border)",
        borderLeft: "3px solid var(--blue)",
        borderRadius: 4,
        padding: "12px 14px",
        display: "flex",
        flexDirection: "column",
        gap: 7,
      }}
    >
      <Shimmer width="95%" />
      <Shimmer width="88%" />
      <Shimmer width="72%" />
      <div style={{ marginTop: 4, fontSize: 9, color: "var(--blue)", opacity: 0.6, letterSpacing: "0.8px" }}>
        ANALYZING...
      </div>
    </div>
  );
}

function InvalidationLoader() {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
      {[0, 1, 2].map((i) => (
        <div key={i} className="flex items-center gap-2">
          <span style={{ color: "var(--red)", fontSize: 10, flexShrink: 0 }}>✕</span>
          <Shimmer width={`${75 + i * 5}%`} />
        </div>
      ))}
      <div style={{ marginTop: 4, marginBottom: 4 }}>
        <Shimmer width="40%" height={8} />
      </div>
      {[0, 1].map((i) => (
        <div key={i} className="flex items-center gap-2">
          <span style={{ color: "var(--amber)", fontSize: 10, flexShrink: 0 }}>⚠</span>
          <Shimmer width={`${70 + i * 8}%`} />
        </div>
      ))}
    </div>
  );
}

function Section({ title, children }: { title: React.ReactNode; children: React.ReactNode }) {
  return (
    <div style={{ padding: "14px 18px", borderBottom: "1px solid var(--border)" }}>
      <div
        style={{
          fontSize: 9,
          textTransform: "uppercase",
          letterSpacing: "1.5px",
          color: "var(--text-dim)",
          marginBottom: 10,
        }}
      >
        {title}
      </div>
      {children}
    </div>
  );
}

function ActionBtn({
  variant,
  children,
  onClick,
}: {
  variant: "primary" | "secondary" | "danger";
  children: React.ReactNode;
  onClick?: () => void;
}) {
  const styles: Record<string, React.CSSProperties> = {
    primary:   { background: "var(--green)",     color: "var(--bg-base)",        border: "none" },
    secondary: { background: "transparent",       color: "var(--text-secondary)", border: "1px solid var(--border-bright)" },
    danger:    { background: "transparent",       color: "var(--red)",            border: "1px solid var(--red-dim)" },
  };

  return (
    <button
      onClick={onClick}
      style={{
        fontFamily: "var(--mono)",
        fontSize: 10,
        padding: "9px 14px",
        borderRadius: 4,
        cursor: "pointer",
        fontWeight: 700,
        textTransform: "uppercase",
        letterSpacing: "0.5px",
        flex: 1,
        transition: "all 0.15s",
        ...styles[variant],
      }}
    >
      {children}
    </button>
  );
}
