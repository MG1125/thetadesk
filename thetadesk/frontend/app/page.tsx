"use client";

import { useState, useEffect } from "react";
import Header from "@/components/Header";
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

  const filteredTrades =
    filter === "ALL"
      ? trades
      : trades.filter((t) =>
          filter === "BULL"
            ? t.bias === "bull"
            : filter === "BEAR"
            ? t.bias === "bear"
            : t.bias === "neutral",
        );

  const activeTick = tickers.find((t) => t.sym === activeTicker) ?? tickers[0];

  return (
    <div
      className="grid h-screen overflow-hidden"
      style={{ gridTemplateRows: "48px 44px 1fr" }}
    >
      <Header />
      <TickerTape
        tickers={tickers}
        activeTicker={activeTicker}
        onSelect={(sym) => {
          setActiveTicker(sym);
          setFilter("ALL");
        }}
      />
      <div
        className="grid overflow-hidden"
        style={{ gridTemplateColumns: "308px 1fr 290px" }}
      >
        <ScannerPanel
          trades={filteredTrades}
          selectedId={selectedTrade?.id}
          filter={filter}
          onFilterChange={setFilter}
          onSelect={setSelectedTrade}
          loading={scanLoading}
          error={scanError}
        />
        <DetailPanel
          trade={selectedTrade}
          tickerPct={activeTick.pct}
          aiThesis={aiThesis}
          thesisLoading={thesisLoading}
          regime={regime}
          onSave={handleSave}
        />
        <div className="flex flex-col overflow-hidden">
          <RulesPanel regime={regime} skew={activeScanSkew} />
          <JournalPanel entries={journalEntries} />
        </div>
      </div>
    </div>
  );
}
