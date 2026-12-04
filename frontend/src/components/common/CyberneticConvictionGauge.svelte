<script lang="ts">
  import { language } from '../../lib/i18n';

  export let convictionScore: number = 0;
  export let verdictLabel: string = "-";
  export let bias: string = "NEUTRAL";
  export let targetPips: string = "-";
  export let activeDesks: number = 15;
  export let totalDesks: number = 15;
  export let catalystName: string = "US High-Impact Catalyst";
  export let sellCount: number = 0;
  export let neutralCount: number = 0;
  export let buyCount: number = 0;
  export let gaugeMode: "council" | "assets" | "fiat" | "hold_invest" = "council";
  export let actionOverride: string = "";
  export let unitLabel: string | null = null;
  export let summaryTitle: string | null = null;
  export let maxWidthClass: string = "max-w-[440px]";
  export let metricLabels: [string, string] | null = null;
  export let cardClass: string = "rounded-2xl bg-[#0A0E17] border border-white/5 p-5 sm:p-6 shadow-xl";

  $: normalizedBias = (bias || "").toUpperCase();
  $: normalizedVerdict = (verdictLabel || "").toUpperCase();
  $: normalizedAction = (actionOverride || "").toUpperCase();

  type ZoneKey =
    | "strong_sell"
    | "sell"
    | "neutral"
    | "buy"
    | "strong_buy"
    | "fiat_invest"
    | "fiat_hold"
    | "hold_cash"
    | "accumulate_zone"
    | "invest_now";

  // Enforce consistent 3-class thresholds on hold_invest & assets (<=50 Hold Cash, 51-61 Accumulate, >=62 Buy/Invest)
  $: activeZone = ((): ZoneKey => {
    if (gaugeMode === "hold_invest" || gaugeMode === "assets") {
      if (convictionScore >= 62) return "invest_now";
      if (convictionScore > 50) return "accumulate_zone";
      return "hold_cash";
    }

    if (gaugeMode === "fiat") {
      return convictionScore >= 52 ? "fiat_hold" : "fiat_invest";
    }

    const isBuy = normalizedBias.includes("BUY") || normalizedBias.includes("BULLISH");
    const isSell = normalizedBias.includes("SELL") || normalizedBias.includes("BEARISH");
    const isStrong = normalizedVerdict.includes("STRONG") || convictionScore >= 75;

    if (isSell) return isStrong ? "strong_sell" : "sell";
    if (isBuy) return isStrong ? "strong_buy" : "buy";
    return "neutral";
  })();

  $: needleAngleDeg = ((): number => {
    switch (activeZone) {
      case "hold_cash":
        return -60;
      case "accumulate_zone":
        return 0;
      case "invest_now":
        return 60;
      case "fiat_invest":
        return -46;
      case "fiat_hold":
        return 46;
      case "strong_sell":
        return -72;
      case "sell":
        return -36;
      case "neutral":
        return 0;
      case "buy":
        return 36;
      case "strong_buy":
        return 72;
    }
  })();

  $: zoneDisplayLabel = ((): string => {
    const isEn = $language === "en";
    if (gaugeMode === "hold_invest" || gaugeMode === "assets") {
      if (activeZone === "invest_now") return "Buy / Invest";
      if (activeZone === "accumulate_zone") return "Accumulate";
      return "Hold Cash / Sell";
    }
    if (gaugeMode === "fiat") {
      if (activeZone === "fiat_hold") {
        return isEn ? "Hold Cash" : "Tahan Kas";
      }
      return isEn ? "Invest / Deploy Cash" : "Alihkan ke Aset";
    }
    switch (activeZone) {
      case "strong_sell":
        return isEn ? "Strong Sell" : "Penjualan Kuat";
      case "sell":
        return isEn ? "Sell" : "Penjualan";
      case "neutral":
        return isEn ? "Neutral" : "Netral";
      case "buy":
        return isEn ? "Buy" : "Pembelian";
      case "strong_buy":
        return isEn ? "Strong Buy" : "Pembelian Kuat";
    }
    return "-";
  })();

  $: zoneTextColor = ((): string => {
    switch (activeZone) {
      case "fiat_invest":
        return "#F97316";
      case "fiat_hold":
      case "invest_now":
        return "#10B981";
      case "accumulate_zone":
        return "#F59E0B";
      case "hold_cash":
        return "#EF4444";
      case "strong_sell":
        return "#F23645";
      case "sell":
        return "#EF4444";
      case "neutral":
        return "#94A3B8";
      case "buy":
        return "#3B82F6";
      case "strong_buy":
        return "#2962FF";
    }
  })();

  // Semicircle arc math: 0deg = top (12 o'clock), -90deg = left (9 o'clock), +90deg = right (3 o'clock)
  const cx = 160;
  const cy = 140;
  const radius = 104;

  function polarToCartesian(centerX: number, centerY: number, r: number, angleDeg: number) {
    const rad = ((angleDeg - 90) * Math.PI) / 180;
    return {
      x: centerX + r * Math.cos(rad),
      y: centerY + r * Math.sin(rad),
    };
  }

  function describeSegment(startDeg: number, endDeg: number): string {
    const start = polarToCartesian(cx, cy, radius, endDeg);
    const end = polarToCartesian(cx, cy, radius, startDeg);
    return `M ${start.x.toFixed(2)} ${start.y.toFixed(2)} A ${radius} ${radius} 0 0 0 ${end.x.toFixed(2)} ${end.y.toFixed(2)}`;
  }

  const segments = [
    { key: "strong_sell", start: -88, end: -56, color: "#F23645" },
    { key: "sell", start: -51, end: -20, color: "#991B1B" },
    { key: "neutral", start: -15, end: 15, color: "#787B86" },
    { key: "buy", start: 20, end: 51, color: "#1E53E5" },
    { key: "strong_buy", start: 56, end: 88, color: "#2962FF" },
  ] as const;

  const fiatSegments = [
    { key: "fiat_invest", start: -88, end: -5, color: "#EA580C" },
    { key: "fiat_hold", start: 5, end: 88, color: "#10B981" },
  ] as const;

  const holdInvestSegments = [
    { key: "hold_cash", start: -88, end: -33, color: "#EF4444" },
    { key: "accumulate_zone", start: -27, end: 27, color: "#F59E0B" },
    { key: "invest_now", start: 33, end: 88, color: "#10B981" },
  ] as const;

  $: activeSegments =
    gaugeMode === "fiat"
      ? fiatSegments
      : gaugeMode === "hold_invest" || gaugeMode === "assets"
      ? holdInvestSegments
      : segments;
  $: isThreeClassMode = gaugeMode === "hold_invest" || gaugeMode === "assets";
  $: void actionOverride;
  $: resolvedUnitLabel =
    unitLabel ??
    (gaugeMode === "fiat"
      ? "Fiat"
      : gaugeMode === "assets"
      ? ($language === "en" ? "Assets" : "Aset")
      : ($language === "en" ? "Desks" : "Meja"));
</script>

<div class={`w-full ${maxWidthClass} mx-auto select-none font-inter h-full`}>
  <div class={`${cardClass} flex flex-col items-center`}>
    <div class={isThreeClassMode ? "w-full max-w-[260px]" : "w-full max-w-[300px]"}>
      <svg viewBox={isThreeClassMode ? "0 0 320 174" : "0 0 320 165"} class="w-full h-auto overflow-visible">
        {#each activeSegments as seg}
          <path
            d={describeSegment(seg.start, seg.end)}
            fill="none"
            stroke={seg.color}
            stroke-width="11"
            stroke-linecap="round"
            opacity={activeZone === seg.key ? "1" : "0.78"}
          />
        {/each}

        {#if isThreeClassMode}
          <text
            x={cx - radius + 12}
            y={cy + 22}
            text-anchor="middle"
            fill="#EF4444"
            font-size="9.5"
            font-weight="700"
          >
            Hold Cash / Sell
          </text>
          <text
            x={cx}
            y="18"
            text-anchor="middle"
            fill="#F59E0B"
            font-size="11"
            font-weight="700"
          >
            Accumulate
          </text>
          <text
            x={cx + radius}
            y={cy + 22}
            text-anchor="middle"
            fill="#10B981"
            font-size="11"
            font-weight="700"
          >
            Buy / Invest
          </text>
        {/if}

        <g
          transform={`translate(${cx}, ${cy}) rotate(${needleAngleDeg})`}
          class="transition-transform duration-500 ease-out"
        >
          <polygon points="-4,0 0,-86 4,0" fill="#D1D4DC" />
          <circle cx="0" cy="0" r="6" fill="#D1D4DC" />
          <circle cx="0" cy="0" r="2.5" fill="#0A0E17" />
        </g>
      </svg>
    </div>

    <div class={`text-center ${isThreeClassMode ? "mt-0 mb-3" : "-mt-1 mb-4"}`}>
      <div class="text-xs font-medium text-slate-400">
        {summaryTitle ?? ($language === 'en' ? 'Summary' : 'Rangkuman')}
      </div>
      <div
        class="text-2xl sm:text-3xl font-extrabold font-outfit tracking-tight mt-0.5"
        style={`color: ${zoneTextColor}`}
      >
        {zoneDisplayLabel}
      </div>
      <div class="text-[11px] font-mono text-slate-400 mt-1">
        {#if gaugeMode === "fiat"}
          {$language === 'en' ? 'AI Score' : 'Skor AI'}: <span class="text-white font-semibold">{convictionScore}/100</span>
        {:else if isThreeClassMode}
          {$language === 'en' ? 'Sub AI Score' : 'Skor Sub AI'}: <span class="text-white font-semibold">{convictionScore}/100</span>
        {:else}
          {$language === 'en' ? 'AI Conviction' : 'Keyakinan AI'}: <span class="text-white font-semibold">{convictionScore}%</span>
        {/if}
      </div>
    </div>

    {#if gaugeMode === "fiat" || gaugeMode === "hold_invest"}
      <div class="w-full rounded-xl bg-white/[0.04] border border-white/5 px-4 py-3 grid grid-cols-2 gap-2 text-center">
        <div>
          <div class="text-xs text-slate-400 font-medium">
            {metricLabels ? metricLabels[0] : ($language === 'en' ? 'Invest / Deploy' : 'Alihkan ke Aset')}
          </div>
          <div class="text-lg font-bold text-white font-mono mt-0.5 tabular-nums">{sellCount}</div>
        </div>
        <div class="border-l border-white/5">
          <div class="text-xs text-slate-400 font-medium">
            {metricLabels ? metricLabels[1] : ($language === 'en' ? 'Hold Cash' : 'Tahan Kas')}
          </div>
          <div class="text-lg font-bold text-white font-mono mt-0.5 tabular-nums">{buyCount}</div>
        </div>
      </div>
    {:else}
      <div class="w-full rounded-xl bg-white/[0.04] border border-white/5 px-4 py-3 grid grid-cols-3 gap-2 text-center">
        <div>
          <div class="text-xs text-slate-400 font-medium">
            {gaugeMode === "assets"
              ? "Hold Cash / Sell"
              : ($language === 'en' ? 'Sell' : 'Penjualan')}
          </div>
          <div class="text-lg font-bold text-white font-mono mt-0.5">{sellCount}</div>
        </div>
        <div class="border-x border-white/5">
          <div class="text-xs text-slate-400 font-medium">
            {gaugeMode === "assets"
              ? "Accumulate"
              : ($language === 'en' ? 'Neutral' : 'Netral')}
          </div>
          <div class="text-lg font-bold text-white font-mono mt-0.5">{neutralCount}</div>
        </div>
        <div>
          <div class="text-xs text-slate-400 font-medium">
            {gaugeMode === "assets"
              ? "Buy / Invest"
              : ($language === 'en' ? 'Buy' : 'Pembelian')}
          </div>
          <div class="text-lg font-bold text-white font-mono mt-0.5">{buyCount}</div>
        </div>
      </div>
    {/if}

    {#if isThreeClassMode}
      <div class="w-full mt-2.5 pt-2.5 border-t border-white/5 flex flex-wrap items-center justify-center gap-x-4 gap-y-1 text-[11px] text-slate-300">
        <div class="flex items-center gap-1.5">
          <span class="w-2.5 h-2.5 bg-rose-500 shrink-0" aria-hidden="true"></span>
          <span><strong class="text-slate-100 font-mono tabular-nums">&le; 50:</strong> Hold Cash / Sell</span>
        </div>
        <div class="flex items-center gap-1.5">
          <span class="w-2.5 h-2.5 bg-amber-400 shrink-0" aria-hidden="true"></span>
          <span><strong class="text-slate-100 font-mono tabular-nums">51-61:</strong> Accumulate</span>
        </div>
        <div class="flex items-center gap-1.5">
          <span class="w-2.5 h-2.5 bg-emerald-500 shrink-0" aria-hidden="true"></span>
          <span><strong class="text-slate-100 font-mono tabular-nums">&ge; 62:</strong> Buy / Invest</span>
        </div>
      </div>
    {:else if gaugeMode === "fiat"}
      <div class="w-full mt-2.5 pt-2.5 border-t border-white/5 flex flex-wrap items-center justify-center gap-x-4 gap-y-1 text-[11px] text-slate-300">
        <div class="flex items-center gap-1.5">
          <span class="w-2.5 h-2.5 bg-orange-500 shrink-0" aria-hidden="true"></span>
          <span><strong class="text-slate-100 font-mono tabular-nums">&lt; 52:</strong> {$language === 'en' ? 'Invest / Deploy' : 'Alihkan ke Aset'}</span>
        </div>
        <div class="flex items-center gap-1.5">
          <span class="w-2.5 h-2.5 bg-emerald-500 shrink-0" aria-hidden="true"></span>
          <span><strong class="text-slate-100 font-mono tabular-nums">&ge; 52:</strong> {$language === 'en' ? 'Hold Cash' : 'Tahan Kas'}</span>
        </div>
      </div>
    {/if}

    <div class="w-full mt-3 pt-3 border-t border-white/5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
      <span class="font-mono text-slate-300">
        {catalystName} · {activeDesks}/{totalDesks} {resolvedUnitLabel}
      </span>
      <span
        class={`font-mono text-right font-semibold ${isThreeClassMode ? "" : "text-cyan-300"}`}
        style={isThreeClassMode ? `color: ${zoneTextColor}` : ""}
      >
        {isThreeClassMode ? zoneDisplayLabel : targetPips}
      </span>
    </div>
  </div>
</div>
