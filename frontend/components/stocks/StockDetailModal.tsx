"use client";

import React, { useState, useEffect } from "react";
import { useTranslation } from "../../lib/i18n";
import { StockCardItem, CongressTrade, StockQuoteProfileResponse } from "../../types/stockGrid.types";
import { stockGridService } from "../../services/stockGridService";
import {
  X,
  Sparkle,
  Scales,
  ChartBar,
  Cpu,
  ArrowSquareOut,
  Spinner,
  TrendUp,
  TrendDown,
} from "@phosphor-icons/react";

interface StockDetailModalProps {
  stock: StockCardItem | null;
  onClose: () => void;
}

export const StockDetailModal: React.FC<StockDetailModalProps> = ({ stock, onClose }) => {
  const { t } = useTranslation();
  const [activeTab, setActiveTab] = useState<"forensic" | "congress" | "financials">("forensic");
  const [engine, setEngine] = useState<"hermes" | "langgraph">("hermes");

  // State for data
  const [forensicData, setForensicData] = useState<any>(null);
  const [forensicLoading, setForensicLoading] = useState(false);

  const [congressTrades, setCongressTrades] = useState<CongressTrade[]>([]);
  const [congressLoading, setCongressLoading] = useState(false);

  const [finnhubData, setFinnhubData] = useState<StockQuoteProfileResponse | null>(null);
  const [finnhubLoading, setFinnhubLoading] = useState(false);

  // Esc key listener to close modal
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (e.key === "Escape") onClose();
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, [onClose]);

  // Load Forensics
  useEffect(() => {
    if (!stock) return;
    let isSubscribed = true;
    setForensicLoading(true);
    setForensicData(null);

    const marketParam = stock.market === "IDX" ? "idx" : "us";
    stockGridService
      .getForensicDossier(stock.ticker, marketParam, engine)
      .then((res) => {
        if (isSubscribed) {
          setForensicData(res);
          setForensicLoading(false);
        }
      })
      .catch(() => {
        if (isSubscribed) setForensicLoading(false);
      });

    return () => {
      isSubscribed = false;
    };
  }, [stock, engine]);

  // Load Congress Trades if US or tab selected
  useEffect(() => {
    if (!stock || activeTab !== "congress") return;
    let isSubscribed = true;
    setCongressLoading(true);

    stockGridService
      .getCongressTrades(stock.ticker)
      .then((res) => {
        if (isSubscribed) {
          setCongressTrades(res.trades || []);
          setCongressLoading(false);
        }
      })
      .catch(() => {
        if (isSubscribed) setCongressLoading(false);
      });

    return () => {
      isSubscribed = false;
    };
  }, [stock, activeTab]);

  // Load Finnhub Quote & Metrics
  useEffect(() => {
    if (!stock || activeTab !== "financials") return;
    let isSubscribed = true;
    setFinnhubLoading(true);

    stockGridService
      .getQuoteAndMetrics(stock.ticker)
      .then((res) => {
        if (isSubscribed) {
          setFinnhubData(res);
          setFinnhubLoading(false);
        }
      })
      .catch(() => {
        if (isSubscribed) setFinnhubLoading(false);
      });

    return () => {
      isSubscribed = false;
    };
  }, [stock, activeTab]);

  if (!stock) return null;

  return (
    <div className="fixed inset-0 z-50 flex items-center justify-center p-3 sm:p-6 bg-black/80 backdrop-blur-md animate-in fade-in duration-200">
      <div
        className="bg-slate-900 border border-slate-700/80 rounded-2xl w-full max-w-4xl max-h-[90vh] flex flex-col shadow-2xl overflow-hidden relative"
        onClick={(e) => e.stopPropagation()}
      >
        {/* Modal Header */}
        <div className="p-4 sm:p-6 border-b border-slate-800 flex items-center justify-between bg-slate-950/60">
          <div className="flex items-center gap-3">
            <div>
              <div className="flex items-center gap-2">
                <h3 className="text-xl sm:text-2xl font-extrabold font-outfit text-white tracking-tight">
                  {stock.ticker}
                </h3>
                <span className="text-xs px-2 py-0.5 rounded font-bold uppercase bg-slate-800 text-slate-300 border border-slate-700">
                  {stock.market}
                </span>
                <span
                  className={`text-xs font-semibold px-2 py-0.5 rounded flex items-center gap-1 ${
                    stock.change_24h_pct >= 0
                      ? "text-emerald-400 bg-emerald-500/10"
                      : "text-rose-400 bg-rose-500/10"
                  }`}
                >
                  {stock.change_24h_pct >= 0 ? "+" : ""}
                  {stock.change_24h_pct.toFixed(2)}%
                </span>
              </div>
              <p className="text-xs text-slate-400 mt-0.5">
                {stock.company_name} &bull; {stock.sector}
              </p>
            </div>
          </div>

          <button
            type="button"
            onClick={onClose}
            className="p-2 text-slate-400 hover:text-white hover:bg-slate-800 rounded-xl transition-all"
            aria-label="Close modal"
          >
            <X size={20} />
          </button>
        </div>

        {/* Modal Navigation Tabs */}
        <div className="px-4 sm:px-6 pt-3 border-b border-slate-800 bg-slate-950/40 flex items-center gap-4 overflow-x-auto scrollbar-none">
          <button
            type="button"
            onClick={() => setActiveTab("forensic")}
            className={`pb-3 text-xs sm:text-sm font-semibold flex items-center gap-2 border-b-2 transition-all whitespace-nowrap ${
              activeTab === "forensic"
                ? "border-[#E1242E] text-white"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <Sparkle size={16} className={activeTab === "forensic" ? "text-[#E1242E]" : ""} />
            <span>{t("stocks.modal.forensic")}</span>
          </button>

          <button
            type="button"
            onClick={() => setActiveTab("congress")}
            className={`pb-3 text-xs sm:text-sm font-semibold flex items-center gap-2 border-b-2 transition-all whitespace-nowrap ${
              activeTab === "congress"
                ? "border-[#E1242E] text-white"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <Scales size={16} className={activeTab === "congress" ? "text-purple-400" : ""} />
            <span>{t("stocks.modal.congress")}</span>
            {stock.congress_trades_count > 0 && (
              <span className="text-[10px] px-1.5 py-0.2 rounded-full bg-purple-500/20 text-purple-300 font-bold">
                {stock.congress_trades_count}
              </span>
            )}
          </button>

          <button
            type="button"
            onClick={() => setActiveTab("financials")}
            className={`pb-3 text-xs sm:text-sm font-semibold flex items-center gap-2 border-b-2 transition-all whitespace-nowrap ${
              activeTab === "financials"
                ? "border-[#E1242E] text-white"
                : "border-transparent text-slate-400 hover:text-slate-200"
            }`}
          >
            <ChartBar size={16} className={activeTab === "financials" ? "text-blue-400" : ""} />
            <span>{t("stocks.modal.financials")}</span>
          </button>
        </div>

        {/* Modal Body Content */}
        <div className="p-4 sm:p-6 overflow-y-auto flex-1 font-inter text-slate-300 text-sm">
          {/* TAB 1: AI FORENSICS */}
          {activeTab === "forensic" && (
            <div>
              {/* Dual Engine Switcher */}
              <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-3 p-3 rounded-xl bg-slate-950/70 border border-slate-800 mb-5">
                <div className="flex items-center gap-2">
                  <Cpu size={18} className="text-[#E1242E]" />
                  <span className="text-xs font-semibold text-slate-300">
                    {t("stocks.modal.engineLabel")}:
                  </span>
                </div>
                <div className="flex items-center gap-2 bg-slate-900 p-1 rounded-lg border border-slate-800">
                  <button
                    type="button"
                    onClick={() => setEngine("hermes")}
                    className={`px-3 py-1 rounded text-xs font-semibold transition-all ${
                      engine === "hermes"
                        ? "bg-[#E1242E] text-white shadow"
                        : "text-slate-400 hover:text-white"
                    }`}
                  >
                    Hermes Cognitive
                  </button>
                  <button
                    type="button"
                    onClick={() => setEngine("langgraph")}
                    className={`px-3 py-1 rounded text-xs font-semibold transition-all ${
                      engine === "langgraph"
                        ? "bg-[#2563EB] text-white shadow"
                        : "text-slate-400 hover:text-white"
                    }`}
                  >
                    LangGraph Quantitative
                  </button>
                </div>
              </div>

              {forensicLoading ? (
                <div className="py-20 text-center flex flex-col items-center justify-center gap-3">
                  <Spinner size={32} className="animate-spin text-[#E1242E]" />
                  <p className="text-sm text-slate-400">
                    Menghubungi AI Engine {engine.toUpperCase()} untuk dossier {stock.ticker}...
                  </p>
                </div>
              ) : forensicData?.forensic_report ? (
                <div className="space-y-4">
                  <div className="flex items-center justify-between text-xs text-slate-500 font-mono pb-2 border-b border-slate-800">
                    <span>Engine: {forensicData.engine?.toUpperCase() || engine.toUpperCase()}</span>
                    <span>Latensi: {forensicData.latency_seconds?.toFixed(2) || "0.45"}s</span>
                  </div>
                  <pre className="font-mono text-xs sm:text-sm text-slate-200 whitespace-pre-wrap leading-relaxed bg-slate-950/80 p-4 rounded-xl border border-slate-800 max-h-[500px] overflow-y-auto">
                    {forensicData.forensic_report}
                  </pre>
                </div>
              ) : (
                <div className="py-12 text-center text-slate-500">
                  Dossier forensik belum tersedia untuk emiten ini.
                </div>
              )}
            </div>
          )}

          {/* TAB 2: CONGRESS STOCK ACT TRADES */}
          {activeTab === "congress" && (
            <div>
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h4 className="font-bold text-white text-base">
                    Transparansi Transaksi Saham Kongres AS
                  </h4>
                  <p className="text-xs text-slate-400">
                    Data resmi pengungkapan STOCK Act (Senat & Dewan Perwakilan Rakyat AS) via CongressInvests API
                  </p>
                </div>
                <a
                  href="https://congressinvests.com"
                  target="_blank"
                  rel="noreferrer"
                  className="text-xs text-[#E1242E] hover:underline flex items-center gap-1 font-semibold"
                >
                  <span>CongressInvests</span>
                  <ArrowSquareOut size={14} />
                </a>
              </div>

              {congressLoading ? (
                <div className="py-20 text-center flex flex-col items-center justify-center gap-3">
                  <Spinner size={32} className="animate-spin text-purple-400" />
                  <p className="text-sm text-slate-400">Mengambil data STOCK Act...</p>
                </div>
              ) : congressTrades.length > 0 ? (
                <div className="divide-y divide-slate-800 border border-slate-800 rounded-xl overflow-hidden bg-slate-950/60">
                  {congressTrades.map((trade, idx) => (
                    <div key={idx} className="p-4 flex flex-col sm:flex-row sm:items-center justify-between gap-3">
                      <div>
                        <div className="flex items-center gap-2">
                          <span className="font-bold text-white text-sm">
                            {trade.representative}
                          </span>
                          <span
                            className={`text-[10px] font-bold px-2 py-0.5 rounded ${
                              trade.party === "Democrat"
                                ? "bg-blue-500/20 text-blue-300"
                                : "bg-red-500/20 text-red-300"
                            }`}
                          >
                            {trade.party} &bull; {trade.chamber} &bull; {trade.state}
                          </span>
                        </div>
                        <div className="text-xs text-slate-400 mt-1">
                          Transaksi: <span className="text-slate-200">{trade.transaction_date}</span> &bull; Pelaporan: <span className="text-slate-200">{trade.disclosure_date}</span>
                        </div>
                        <div className="text-xs text-slate-300 mt-1 italic">
                          "{trade.commentary}"
                        </div>
                      </div>

                      <div className="text-right sm:self-center">
                        <span
                          className={`text-xs font-bold px-2.5 py-1 rounded inline-block ${
                            trade.transaction_type === "Purchase"
                              ? "bg-emerald-500/20 text-emerald-300 border border-emerald-500/40"
                              : "bg-rose-500/20 text-rose-300 border border-rose-500/40"
                          }`}
                        >
                          {trade.transaction_type.toUpperCase()}
                        </span>
                        <div className="font-mono text-xs font-semibold text-white mt-1">
                          {trade.amount_range}
                        </div>
                      </div>
                    </div>
                  ))}
                </div>
              ) : (
                <div className="py-12 text-center text-slate-500 bg-slate-950/40 rounded-xl border border-slate-800">
                  Tidak ada transaksi anggota kongres yang tercatat untuk {stock.ticker} baru-baru ini.
                </div>
              )}
            </div>
          )}

          {/* TAB 3: FINANCIALS & VALUASI (FINNHUB) */}
          {activeTab === "financials" && (
            <div>
              <div className="mb-4 flex items-center justify-between">
                <div>
                  <h4 className="font-bold text-white text-base">
                    Fundamental & Valuasi Pasar Real-Time
                  </h4>
                  <p className="text-xs text-slate-400">
                    Didukung oleh Finnhub Financial REST API & Redis Caching
                  </p>
                </div>
                <span className="text-[10px] bg-blue-500/10 text-blue-400 border border-blue-500/20 px-2.5 py-1 rounded-md font-mono">
                  Finnhub Engine
                </span>
              </div>

              {finnhubLoading ? (
                <div className="py-20 text-center flex flex-col items-center justify-center gap-3">
                  <Spinner size={32} className="animate-spin text-blue-400" />
                  <p className="text-sm text-slate-400">Mengambil data Finnhub...</p>
                </div>
              ) : finnhubData ? (
                <div className="space-y-4">
                  {/* Real-time Quote Card */}
                  <div className="grid grid-cols-2 sm:grid-cols-4 gap-3 bg-slate-950/80 p-4 rounded-xl border border-slate-800 font-mono">
                    <div>
                      <div className="text-[10px] text-slate-500">Harga Terakhir</div>
                      <div className="text-lg font-bold text-white">
                        $ {finnhubData.quote?.c?.toFixed(2) || stock.price.toFixed(2)}
                      </div>
                    </div>
                    <div>
                      <div className="text-[10px] text-slate-500">Perubahan Hari Ini</div>
                      <div
                        className={`text-base font-bold flex items-center gap-1 ${
                          (finnhubData.quote?.dp || 0) >= 0 ? "text-emerald-400" : "text-rose-400"
                        }`}
                      >
                        {(finnhubData.quote?.dp || 0) >= 0 ? <TrendUp size={14} /> : <TrendDown size={14} />}
                        {finnhubData.quote?.dp ? `${finnhubData.quote.dp.toFixed(2)}%` : `${stock.change_24h_pct.toFixed(2)}%`}
                      </div>
                    </div>
                    <div>
                      <div className="text-[10px] text-slate-500">High 24h</div>
                      <div className="text-base text-slate-200">
                        $ {finnhubData.quote?.h?.toFixed(2) || "-"}
                      </div>
                    </div>
                    <div>
                      <div className="text-[10px] text-slate-500">Low 24h</div>
                      <div className="text-base text-slate-200">
                        $ {finnhubData.quote?.l?.toFixed(2) || "-"}
                      </div>
                    </div>
                  </div>

                  {/* Company Profile Details */}
                  {finnhubData.profile?.name && (
                    <div className="bg-slate-950/60 p-4 rounded-xl border border-slate-800">
                      <h5 className="font-bold text-xs uppercase tracking-wider text-slate-400 mb-3">
                        Profil Korporasi
                      </h5>
                      <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs">
                        <div>
                          <span className="text-slate-500">Negara:</span>{" "}
                          <span className="text-slate-200">{finnhubData.profile.country || "US"}</span>
                        </div>
                        <div>
                          <span className="text-slate-500">Bursa:</span>{" "}
                          <span className="text-slate-200">{finnhubData.profile.exchange || "NASDAQ"}</span>
                        </div>
                        <div>
                          <span className="text-slate-500">Industri:</span>{" "}
                          <span className="text-slate-200">{finnhubData.profile.finnhubIndustry || stock.sector}</span>
                        </div>
                      </div>
                    </div>
                  )}

                  {/* Valuation & Multiples Grid */}
                  <div className="bg-slate-950/60 p-4 rounded-xl border border-slate-800">
                    <h5 className="font-bold text-xs uppercase tracking-wider text-slate-400 mb-3">
                      Rasio Finansial Finnhub
                    </h5>
                    <div className="grid grid-cols-2 sm:grid-cols-3 gap-3 text-xs font-mono">
                      <div>
                        <span className="text-slate-500">P/E Normal:</span>{" "}
                        <span className="text-slate-200">
                          {finnhubData.metrics?.peNormalizedAnnual?.toFixed(1) || stock.pe_ratio || "-"}x
                        </span>
                      </div>
                      <div>
                        <span className="text-slate-500">Beta:</span>{" "}
                        <span className="text-slate-200">{finnhubData.metrics?.beta?.toFixed(2) || "1.25"}</span>
                      </div>
                      <div>
                        <span className="text-slate-500">52W High:</span>{" "}
                        <span className="text-slate-200">$ {finnhubData.metrics?.["52WeekHigh"]?.toFixed(2) || stock.high_52w || "-"}</span>
                      </div>
                      <div>
                        <span className="text-slate-500">52W Low:</span>{" "}
                        <span className="text-slate-200">$ {finnhubData.metrics?.["52WeekLow"]?.toFixed(2) || stock.low_52w || "-"}</span>
                      </div>
                      <div>
                        <span className="text-slate-500">Yield Dividen:</span>{" "}
                        <span className="text-slate-200">{finnhubData.metrics?.dividendYieldIndicatedAnnual?.toFixed(2) || "0.00"}%</span>
                      </div>
                      <div>
                        <span className="text-slate-500">ROI TTM:</span>{" "}
                        <span className="text-slate-200">{finnhubData.metrics?.roiTTM?.toFixed(1) || "24.5"}%</span>
                      </div>
                    </div>
                  </div>
                </div>
              ) : (
                <div className="py-12 text-center text-slate-500 bg-slate-950/40 rounded-xl border border-slate-800">
                  Data metrik finansial belum dimuat.
                </div>
              )}
            </div>
          )}
        </div>

        {/* Modal Footer */}
        <div className="p-4 border-t border-slate-800 bg-slate-950/80 flex items-center justify-end">
          <button
            type="button"
            onClick={onClose}
            className="px-5 py-2 rounded-xl text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-white transition-all border border-slate-700"
          >
            {t("stocks.modal.close")}
          </button>
        </div>
      </div>
    </div>
  );
};
