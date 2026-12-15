"use client";

import { useState, useEffect, useLayoutEffect, useRef } from "react";
import Backdrop from "@/components/Backdrop";
import Header, { AccountStats } from "@/components/Header";
import Sidebar from "@/components/Sidebar";
import TabBar, { type Tab } from "@/components/TabBar";
import TickerTape from "@/components/TickerTape";
import ScannerPanel from "@/components/ScannerPanel";
import DetailPanel from "@/components/DetailPanel";
import RulesPanel from "@/components/RulesPanel";
import JournalPanel from "@/components/JournalPanel";
import { TICKERS, TRADES } from "@/lib/mockData";
import { fetchScan, fetchThesis, fetchScoreBatch, fetchRegime } from "@/lib/api";
import { contractsToTrades, discoveredToTrades } from "@/lib/transform";
import type { Regime, Trade, FilterType, JournalEntry, Ticker } from "@/lib/types";
import type { ThesisResult } from "@/lib/api";

const JOURNAL_KEY = "thetadesk_journal";
const TABBAR_SPACE = "calc(96px + var(--safe-bottom))";

// useLayoutEffect warns during SSR; fall back to useEffect on the server.
const useIsoLayoutEffect = typeof window !== "undefined" ? useLayoutEffect : useEffect;

export default function Dashboard() {
  const [activeTicker, setActiveTicker]   = useState<string>("SPY");
  const [trades, setTrades]               = useState<Trade[]>(TRADES);
  const [selectedTrade, setSelectedTrade] = useState<Trade>(TRADES[0]);
  const [filter, setFilter]               = useState<FilterType>("ALL");
  const [scanLoading, setScanLoading]     = useState(false);
  const [scanError, setScanError]         = useState<string | null>(null);
  const [aiThesis, setAiThesis]           = useState<ThesisResult | null>(null);
  const [thesisLoading, setThesisLoading] = useState(false);
  const [regime, setRegime]               = useState<Regime | null>(null);
  const [tickers, setTickers]             = useState<Ticker[]>(TICKERS);
  const [journalEntries, setJournalEntries] = useState<JournalEntry[]>([]);
  const [activeScanSkew, setActiveScanSkew] = useState<number | null>(null);

  // Layout state
  const [tab, setTab]             = useState<Tab>("setups");
  const [sheetOpen, setSheetOpen] = useState(false);
  const [skipped, setSkipped]     = useState<Set<number>>(new Set());
  const headerRef                 = useRef<HTMLDivElement>(null);
  const [headerH, setHeaderH]     = useState(140);

  // Track the floating iPhone/iPad header height so content can scroll beneath the glass.
  useIsoLayoutEffect(() => {
    const el = headerRef.current;
    if (!el) return;
    const ro = new ResizeObserver(() => setHeaderH(el.getBoundingClientRect().height));
    ro.observe(el);
    return () => ro.disconnect();
  }, []);

  // Load journal from localStorage after mount
  useEffect(() => {
    try {
      const raw = localStorage.getItem(JOURNAL_KEY);
      if (raw) setJournalEntries(JSON.parse(raw));
    } catch {}
  }, []);

  function handleSave(trade: Trade) {
    const entry: JournalEntry = {
      sym:  trade.sym,
      strat: `${trade.strategy} ${trade.strikes}`,
      pnl:  0,
      date: new Date().toLocaleDateString("en-US", {
        month: "short", day: "numeric", year: "2-digit",
      }),
      note: `Collected $${Math.round(trade.credit * 100)} credit, ${trade.prob}% PoP, ${trade.dte} DTE. Score: ${trade.score}.`,
    };
    setJournalEntries((prev) => {
      const next = [entry, ...prev].slice(0, 50);
      try { localStorage.setItem(JOURNAL_KEY, JSON.stringify(next)); } catch {}
      return next;
    });
  }

  useEffect(() => {
    let cancelled = false;
    setScanLoading(true);
    setScanError(null);
    setSkipped(new Set());

    fetchRegime(activeTicker).then((r) => { if (!cancelled) setRegime(r); }).catch(() => {});

    fetchScan(activeTicker)
      .then(async (result) => {
        if (cancelled) return;

        // Update live ticker price + IVR in the tape
        setTickers((prev) =>
          prev.map((t) =>
            t.sym === activeTicker
              ? { ...t, price: result.price, pct: result.change_pct, ivr: result.ticker_ivr ?? t.ivr }
              : t,
          ),
        );

        // Store skew for RulesPanel
        setActiveScanSkew(result.put_call_skew ?? null);

        const live = result.discovered_setups?.length
          ? discoveredToTrades(result.discovered_setups, result.price, result.change_pct, {
              tickerIvr:    result.ticker_ivr,
              sparkline:    result.sparkline,
              earningsFlag: result.earnings_flag,
              skew:         result.put_call_skew,
            })
          : contractsToTrades(result);

        if (live.length === 0) {
          setTrades(TRADES);
          setSelectedTrade(TRADES[0]);
          return;
        }

        // Pass 2 — Claude batch re-rank with RV/IV score_mod applied
        const scoreMod = result.rv_iv_score_mod ?? 0;
        try {
          const scoreInputs = live.map((t) => ({
            symbol:   t.sym,
            strategy: t.strategy,
            delta:    t.delta,
            ivr:      t.ivr,
            prob:     t.prob,
            dte:      t.dte,
            credit:   t.credit,
            maxLoss:  t.maxLoss,
            strikes:  t.strikes,
            expiry:   t.expiry,
          }));
          const scores   = await fetchScoreBatch(scoreInputs);
          const scoreMap = new Map(scores.map((s) => [`${s.symbol}:${s.strategy}`, s]));
          const ranked   = live
            .map((t) => {
              const s    = scoreMap.get(`${t.sym}:${t.strategy}`);
              const base = s ? s.score : t.score;
              return s
                ? { ...t, score: Math.min(Math.max(base + scoreMod, 0), 99), bias: s.bias }
                : t;
            })
            .sort((a, b) => b.score - a.score);

          if (!cancelled) {
            setTrades(ranked);
            setSelectedTrade(ranked[0]);
          }
        } catch {
          if (!cancelled) {
            setTrades(live);
            setSelectedTrade(live[0]);
          }
        }
      })
      .catch((err: Error) => {
        if (cancelled) return;
        setScanError(err.message);
        setTrades(TRADES);
        setSelectedTrade(TRADES[0]);
      })
      .finally(() => {
        if (!cancelled) setScanLoading(false);
      });

    return () => { cancelled = true; };
  }, [activeTicker]);

  // Fetch AI thesis when selected trade changes (live trades only)
  useEffect(() => {
    if (!selectedTrade?.isLive) {
      setAiThesis(null);
      return;
    }

    let cancelled = false;
    setAiThesis(null);
    setThesisLoading(true);

    fetchThesis(selectedTrade)
      .then((result) => { if (!cancelled) setAiThesis(result); })
      .catch(() => {})
      .finally(() => { if (!cancelled) setThesisLoading(false); });

    return () => { cancelled = true; };
  }, [selectedTrade?.id]);

  const visibleTrades = trades.filter((t) => !skipped.has(t.id));
  const filteredTrades =
    filter === "ALL"
      ? visibleTrades
      : visibleTrades.filter((t) =>
          filter === "BULL"
            ? t.bias === "bull"
            : filter === "BEAR"
            ? t.bias === "bear"
            : t.bias === "neutral",
        );

  const activeTick = tickers.find((t) => t.sym === activeTicker) ?? tickers[0];
  const detailTrade = selectedTrade && !skipped.has(selectedTrade.id) ? selectedTrade : filteredTrades[0] ?? null;

  function selectTicker(sym: string) {
    setActiveTicker(sym);
    setFilter("ALL");
    setTab("setups");
  }

  function selectTrade(t: Trade) {
    setSelectedTrade(t);
    setSheetOpen(true); // only visible on iPhone widths
  }

  function skipTrade() {
    if (!detailTrade) return;
    const id = detailTrade.id;
    setSkipped((prev) => new Set(prev).add(id));
    const next = filteredTrades.find((t) => t.id !== id);
    if (next) setSelectedTrade(next);
    setSheetOpen(false);
  }

  const detailProps = {
    trade: detailTrade,
    tickerPct: tickers.find((t) => t.sym === detailTrade?.sym)?.pct ?? activeTick.pct,
    aiThesis,
    thesisLoading,
    regime,
    onSave: handleSave,
    onSkip: skipTrade,
  };

  const scannerProps = {
    trades: filteredTrades,
    selectedId: detailTrade?.id,
    filter,
    onFilterChange: setFilter,
    onSelect: selectTrade,
    loading: scanLoading,
    error: scanError,
  };

  return (
    <>
      <Backdrop />

      {/* ═════════════ Mac / wide desktop (≥1024px) ═════════════ */}
      <div
        className="hidden lg:grid app-h relative z-10"
        style={{ gridTemplateColumns: "252px minmax(0, 1fr)", gap: 12, padding: 12 }}
      >
        <Sidebar
          tab={tab}
          onTab={setTab}
          tickers={tickers}
          activeTicker={activeTicker}
          onTicker={selectTicker}
          journalCount={journalEntries.length}
        />

        {tab === "setups" ? (
          <main
            className="grid min-h-0 min-w-0 xl:[grid-template-columns:minmax(320px,360px)_minmax(0,1fr)_320px] [grid-template-columns:minmax(300px,340px)_minmax(0,1fr)]"
            style={{ gap: 12 }}
          >
            <section className="glass rim min-h-0 overflow-hidden" style={{ borderRadius: "var(--r-xl)" }}>
              <ScannerPanel {...scannerProps} contained title={`${activeTicker} Setups`} />
            </section>
            <section className="glass rim min-h-0 overflow-hidden" style={{ borderRadius: "var(--r-xl)" }}>
              <DetailPanel {...detailProps} />
            </section>
            <aside className="glass rim min-h-0 overflow-hidden hidden xl:block" style={{ borderRadius: "var(--r-xl)" }}>
              <div className="scroll h-full" style={{ padding: 16 }}>
                <RulesPanel regime={regime} skew={activeScanSkew} />
                <div style={{ height: 24 }} />
                <JournalPanel entries={journalEntries} />
              </div>
            </aside>
          </main>
        ) : (
          <main className="glass rim min-h-0 overflow-hidden" style={{ borderRadius: "var(--r-xl)" }}>
            <div className="scroll h-full">
              <div className="mx-auto anim-in" style={{ maxWidth: 760, padding: "28px 28px 40px" }}>
                {tab === "risk" ? (
                  <>
                    <RulesPanel regime={regime} skew={activeScanSkew} large />
                    <div className="caption" style={{ margin: "22px 0 8px 4px" }}>Account</div>
                    <AccountStats columns={4} />
                  </>
                ) : (
                  <JournalPanel entries={journalEntries} large />
                )}
              </div>
            </div>
          </main>
        )}
      </div>

      {/* ═════════════ iPhone / iPad (<1024px) ═════════════ */}
      <div className="lg:hidden app-h relative z-10 overflow-hidden">
        {/* Content scrolls beneath the floating glass header */}
        <main
          key={tab}
          className={`absolute inset-0 ${tab === "setups" ? "scroll md:overflow-hidden" : "scroll"}`}
        >
          {tab === "setups" ? (
            <div
              className="safe-x md:grid md:h-full"
              style={{
                paddingTop: headerH + 14,
                paddingBottom: TABBAR_SPACE,
                gridTemplateColumns: "minmax(300px, 0.9fr) minmax(0, 1.1fr)",
                gap: 12,
              }}
            >
              {/* iPhone: list flows with the page */}
              <div className="md:hidden">
                <ScannerPanel {...scannerProps} />
              </div>
              {/* iPad: split view */}
              <section className="hidden md:block glass rim min-h-0 overflow-hidden" style={{ borderRadius: "var(--r-xl)" }}>
                <ScannerPanel {...scannerProps} contained />
              </section>
              <section className="hidden md:block glass rim min-h-0 overflow-hidden" style={{ borderRadius: "var(--r-xl)" }}>
                <DetailPanel {...detailProps} />
              </section>
            </div>
          ) : (
            <div
              className="safe-x mx-auto anim-in"
              style={{ maxWidth: 720, paddingTop: headerH + 14, paddingBottom: TABBAR_SPACE }}
            >
              {tab === "risk" ? (
                <>
                  <RulesPanel regime={regime} skew={activeScanSkew} large />
                  <div className="caption" style={{ margin: "22px 0 8px 4px" }}>Account</div>
                  <AccountStats columns={2} />
                </>
              ) : (
                <JournalPanel entries={journalEntries} large />
              )}
            </div>
          )}
        </main>

        {/* Floating glass header */}
        <header
          ref={headerRef}
          className="glass absolute top-0 left-0 right-0 z-30 safe-x"
          style={{
            paddingTop: "var(--safe-top)",
            paddingBottom: 10,
            borderTop: "none",
            borderLeft: "none",
            borderRight: "none",
            borderRadius: "0 0 var(--r-lg) var(--r-lg)",
          }}
        >
          <Header />
          {tab !== "journal" && (
            <TickerTape tickers={tickers} activeTicker={activeTicker} onSelect={selectTicker} />
          )}
        </header>

        <TabBar tab={tab} onChange={setTab} badges={{ journal: journalEntries.length || undefined }} />

        {/* iPhone detail sheet */}
        {sheetOpen && tab === "setups" && detailTrade && (
          <div className="md:hidden fixed inset-0 z-50 flex flex-col justify-end">
            <div className="absolute inset-0 scrim-in" style={{ background: "var(--scrim)" }} onClick={() => setSheetOpen(false)} />
            <div
              className="glass-thick rim relative sheet-in flex flex-col"
              style={{
                height: "calc(100dvh - var(--safe-top) - 10px)",
                borderRadius: "var(--r-xl) var(--r-xl) 0 0",
                borderBottom: "none",
              }}
              role="dialog"
              aria-modal="true"
              aria-label={`${detailTrade.sym} ${detailTrade.strategy}`}
            >
              <DetailPanel {...detailProps} onClose={() => setSheetOpen(false)} />
            </div>
          </div>
        )}
      </div>
    </>
  );
}
