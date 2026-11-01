"use client";

import React, { useState, useMemo } from "react";
import { useTranslation } from "../../lib/i18n";
import { MarketBarometerItem } from "../../types/stockGrid.types";
import { TrendUp, TrendDown, ChartLineUp, ShieldCheck } from "@phosphor-icons/react";

interface MarketChartHeroProps {
  barometerItems: MarketBarometerItem[];
  selectedTicker: string;
  onSelectAsset: (ticker: string) => void;
}

export const MarketChartHero: React.FC<MarketChartHeroProps> = ({
  barometerItems,
  selectedTicker,
  onSelectAsset,
}) => {
  const { t } = useTranslation();
  const [timeframe, setTimeframe] = useState<"1D" | "1W" | "1M" | "1Y">("1D");
  const [hoverIndex, setHoverIndex] = useState<number | null>(null);

  // Active asset for the single main chart
  const activeAsset = useMemo(() => {
    return (
      barometerItems.find((item) => item.ticker === selectedTicker) ||
      barometerItems[0] || {
        ticker: "SPX",
        name: "S&P 500",
        price: 5864.67,
        change_pct: 0.78,
        market: "US",
        currency: "USD",
        high_24h: 5882.1,
        low_24h: 5824.5,
        sparkline: [5824, 5840, 5850, 5870, 5860, 5865],
      }
    );
  }, [barometerItems, selectedTicker]);

  // Generate SVG path for the 1 main chart
  const points = activeAsset.sparkline || [100, 102, 101, 104, 103, 105];
  const minVal = Math.min(...points);
  const maxVal = Math.max(...points);
  const range = maxVal - minVal === 0 ? 1 : maxVal - minVal;

  const svgWidth = 800;
  const svgHeight = 240;
  const paddingX = 40;
  const paddingTop = 25;
  const paddingBottom = 35;
  const chartHeight = svgHeight - paddingTop - paddingBottom;
  const chartWidth = svgWidth - paddingX * 2;

  const coords = useMemo(() => {
    return points.map((val, idx) => {
      const x = paddingX + (idx / (points.length - 1)) * chartWidth;
      const y = paddingTop + chartHeight - ((val - minVal) / range) * chartHeight;
      return { x, y, val, idx };
    });
  }, [points, minVal, range, chartHeight, chartWidth]);

  const pathD = useMemo(() => {
    if (coords.length === 0) return "";
    let d = `M ${coords[0].x} ${coords[0].y}`;
    for (let i = 1; i < coords.length; i++) {
      const prev = coords[i - 1];
      const curr = coords[i];
      const midX = (prev.x + curr.x) / 2;
      d += ` C ${midX} ${prev.y}, ${midX} ${curr.y}, ${curr.x} ${curr.y}`;
    }
    return d;
  }, [coords]);

  const fillD = useMemo(() => {
    if (coords.length === 0) return "";
    const bottomY = paddingTop + chartHeight;
    return `${pathD} L ${coords[coords.length - 1].x} ${bottomY} L ${coords[0].x} ${bottomY} Z`;
  }, [pathD, coords, paddingTop, chartHeight]);

  const isPositive = activeAsset.change_pct >= 0;
  const strokeColor = isPositive ? "#10B981" : "#EF4444";
  const gradientId = `chartGrad_${activeAsset.ticker}`;

  const currentHoverPoint = hoverIndex !== null && coords[hoverIndex] ? coords[hoverIndex] : null;

  return (
    <div className="w-full mb-10">
      {/* Barometer Header */}
      <div className="flex flex-col md:flex-row md:items-center justify-between gap-2 mb-4">
        <div>
          <h2 className="text-xl md:text-2xl font-bold font-outfit text-white tracking-tight flex items-center gap-2">
            <ChartLineUp size={24} className="text-[#E1242E]" />
            {t("stocks.barometer.title")}
          </h2>
          <p className="text-xs md:text-sm text-slate-400 font-inter">
            {t("stocks.barometer.subtitle")}
          </p>
        </div>
        <div className="flex items-center gap-2 text-xs text-slate-400 bg-slate-900/80 px-3 py-1.5 rounded-lg border border-slate-800">
          <ShieldCheck size={16} className="text-emerald-400" />
          <span>Real-time Stream &middot; Finnhub &middot; Yahoo Macro</span>
        </div>
      </div>

      {/* 4 Asset Selector Cards */}
      <div className="grid grid-cols-2 md:grid-cols-4 gap-3 md:gap-4 mb-5">
        {barometerItems.map((item) => {
          const isSelected = item.ticker === activeAsset.ticker;
          const pos = item.change_pct >= 0;
          return (
            <button
              key={item.ticker}
              type="button"
              onClick={() => onSelectAsset(item.ticker)}
              className={`p-3.5 md:p-4 rounded-xl text-left transition-all border flex flex-col justify-between ${
                isSelected
                  ? "bg-slate-900/90 border-[#E1242E] shadow-lg shadow-[#E1242E]/10 ring-1 ring-[#E1242E]/50"
                  : "bg-slate-900/40 border-slate-800/80 hover:border-slate-700 hover:bg-slate-900/60"
              }`}
            >
              <div className="flex items-center justify-between w-full mb-2">
                <span className="font-bold text-sm md:text-base text-white tracking-tight">
                  {item.ticker}
                </span>
                <span
                  className={`text-[11px] font-semibold flex items-center gap-0.5 px-1.5 py-0.5 rounded ${
                    pos
                      ? "text-emerald-400 bg-emerald-500/10"
                      : "text-rose-400 bg-rose-500/10"
                  }`}
                >
                  {pos ? <TrendUp size={12} /> : <TrendDown size={12} />}
                  {pos ? `+${item.change_pct.toFixed(2)}%` : `${item.change_pct.toFixed(2)}%`}
                </span>
              </div>

              <div className="text-xs text-slate-400 truncate mb-2">
                {item.name}
              </div>

              <div className="flex items-baseline justify-between w-full">
                <span className="text-base md:text-lg font-bold font-mono text-white">
                  {item.currency === "IDR" ? "Rp " : "$ "}
                  {item.price.toLocaleString("en-US", {
                    minimumFractionDigits: item.price < 100 ? 2 : 1,
                    maximumFractionDigits: 2,
                  })}
                </span>
                <span className="text-[10px] text-slate-500 uppercase tracking-wider">
                  {item.market}
                </span>
              </div>
            </button>
          );
        })}
      </div>

      {/* 1 MAIN LIVE INTERACTIVE CHART (Chosen Asset Only) */}
      <div className="bg-slate-900/70 border border-slate-800 rounded-2xl p-4 md:p-6 backdrop-blur-md relative overflow-hidden">
        {/* Main Chart Header */}
        <div className="flex flex-col sm:flex-row sm:items-center justify-between gap-4 pb-4 border-b border-slate-800/80">
          <div>
            <div className="flex items-center gap-3">
              <h3 className="text-lg md:text-xl font-bold text-white tracking-tight">
                {activeAsset.name}
              </h3>
              <span className="text-xs font-mono px-2 py-0.5 rounded bg-slate-800 text-slate-300 border border-slate-700">
                {activeAsset.ticker}
              </span>
              <span
                className={`text-xs font-semibold px-2 py-0.5 rounded flex items-center gap-1 ${
                  isPositive
                    ? "bg-emerald-500/15 text-emerald-400 border border-emerald-500/30"
                    : "bg-rose-500/15 text-rose-400 border border-rose-500/30"
                }`}
              >
                {isPositive ? <TrendUp size={14} /> : <TrendDown size={14} />}
                {isPositive ? `+${activeAsset.change_pct.toFixed(2)}%` : `${activeAsset.change_pct.toFixed(2)}%`}
              </span>
            </div>
            <div className="mt-1 flex items-center gap-4 text-xs text-slate-400 font-mono">
              <span>
                Low: {activeAsset.currency === "IDR" ? "Rp " : "$ "}
                {activeAsset.low_24h.toLocaleString()}
              </span>
              <span>&bull;</span>
              <span>
                High: {activeAsset.currency === "IDR" ? "Rp " : "$ "}
                {activeAsset.high_24h.toLocaleString()}
              </span>
            </div>
          </div>

          {/* Timeframe Toggles */}
          <div className="flex items-center gap-1 bg-slate-800/80 p-1 rounded-lg border border-slate-700 self-start sm:self-auto">
            {(["1D", "1W", "1M", "1Y"] as const).map((tf) => (
              <button
                key={tf}
                type="button"
                onClick={() => setTimeframe(tf)}
                className={`px-3 py-1 rounded text-xs font-semibold transition-all ${
                  timeframe === tf
                    ? "bg-[#E1242E] text-white shadow-sm"
                    : "text-slate-400 hover:text-white hover:bg-slate-700/50"
                }`}
              >
                {tf}
              </button>
            ))}
          </div>
        </div>

        {/* Live Interactive SVG Area */}
        <div className="relative w-full pt-4">
          <svg
            viewBox={`0 0 ${svgWidth} ${svgHeight}`}
            className="w-full h-48 md:h-64 overflow-visible"
            onMouseLeave={() => setHoverIndex(null)}
          >
            <defs>
              <linearGradient id={gradientId} x1="0" y1="0" x2="0" y2="1">
                <stop offset="0%" stopColor={strokeColor} stopOpacity="0.35" />
                <stop offset="100%" stopColor={strokeColor} stopOpacity="0.0" />
              </linearGradient>
            </defs>

            {/* Horizontal Grid lines */}
            {[0.2, 0.5, 0.8].map((ratio, i) => {
              const y = paddingTop + chartHeight * ratio;
              const val = maxVal - ratio * range;
              return (
                <g key={i}>
                  <line
                    x1={paddingX}
                    y1={y}
                    x2={svgWidth - paddingX}
                    y2={y}
                    stroke="#1E293B"
                    strokeDasharray="4 4"
                    strokeWidth="1"
                  />
                  <text
                    x={paddingX - 8}
                    y={y + 3}
                    textAnchor="end"
                    fill="#64748B"
                    fontSize="10"
                    fontFamily="monospace"
                  >
                    {val.toFixed(val < 100 ? 1 : 0)}
                  </text>
                </g>
              );
            })}

            {/* Gradient Area Fill */}
            <path d={fillD} fill={`url(#${gradientId})`} />

            {/* Smooth Line Stroke */}
            <path
              d={pathD}
              fill="none"
              stroke={strokeColor}
              strokeWidth="2.5"
              strokeLinecap="round"
              strokeLinejoin="round"
            />

            {/* Hover Vertical Line & Active Point */}
            {currentHoverPoint && (
              <g>
                <line
                  x1={currentHoverPoint.x}
                  y1={paddingTop}
                  x2={currentHoverPoint.x}
                  y2={paddingTop + chartHeight}
                  stroke="#94A3B8"
                  strokeWidth="1.5"
                  strokeDasharray="3 3"
                />
                <circle
                  cx={currentHoverPoint.x}
                  cy={currentHoverPoint.y}
                  r="5"
                  fill="#FFFFFF"
                  stroke={strokeColor}
                  strokeWidth="3"
                />
              </g>
            )}

            {/* Interactive Pointer Detection Overlay */}
            {coords.map((c, idx) => (
              <rect
                key={idx}
                x={c.x - chartWidth / coords.length / 2}
                y={paddingTop}
                width={chartWidth / coords.length}
                height={chartHeight}
                fill="transparent"
                onMouseEnter={() => setHoverIndex(idx)}
                className="cursor-crosshair"
              />
            ))}
          </svg>

          {/* Floating Hover Tooltip */}
          {currentHoverPoint && (
            <div
              className="absolute pointer-events-none bg-slate-900/95 border border-slate-700 rounded-lg px-3 py-1.5 shadow-xl text-xs font-mono text-white transition-transform"
              style={{
                left: `${(currentHoverPoint.x / svgWidth) * 100}%`,
                top: "10%",
                transform: "translate(-50%, 0)",
              }}
            >
              <div className="text-[10px] text-slate-400">Harga Terdeteksi</div>
              <div className="font-bold text-sm text-white">
                {activeAsset.currency === "IDR" ? "Rp " : "$ "}
                {currentHoverPoint.val.toLocaleString("en-US", {
                  minimumFractionDigits: currentHoverPoint.val < 100 ? 2 : 1,
                  maximumFractionDigits: 2,
                })}
              </div>
            </div>
          )}
        </div>
      </div>
    </div>
  );
};
