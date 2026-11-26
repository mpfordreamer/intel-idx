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

  $: normalizedBias = (bias || "").toUpperCase();
  $: normalizedVerdict = (verdictLabel || "").toUpperCase();

  type ZoneKey = "strong_sell" | "sell" | "neutral" | "buy" | "strong_buy";

  // Map AI decision (bias + convictionScore + verdictLabel) to TradingView 5-zone class and needle angle
  $: activeZone = ((): ZoneKey => {
    const isBuy = normalizedBias.includes("BUY") || normalizedBias.includes("BULLISH");
    const isSell = normalizedBias.includes("SELL") || normalizedBias.includes("BEARISH");
    const isStrong = normalizedVerdict.includes("STRONG") || convictionScore >= 75;

    if (isSell) return isStrong ? "strong_sell" : "sell";
    if (isBuy) return isStrong ? "strong_buy" : "buy";
    return "neutral";
  })();

  $: needleAngleDeg = ((): number => {
    switch (activeZone) {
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
  })();

  $: zoneTextColor = ((): string => {
    switch (activeZone) {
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
</script>

<div class="w-full max-w-[440px] mx-auto select-none font-inter">
  <div class="rounded-2xl bg-[#0A0E17] border border-white/5 p-5 sm:p-6 shadow-xl flex flex-col items-center">
    <!-- Semi-Circular 5-Zone TradingView Gauge -->
    <div class="w-full max-w-[300px]">
      <svg viewBox="0 0 320 165" class="w-full h-auto overflow-visible">
        {#each segments as seg}
          <path
            d={describeSegment(seg.start, seg.end)}
            fill="none"
            stroke={seg.color}
            stroke-width="11"
            stroke-linecap="round"
            opacity={activeZone === seg.key ? "1" : "0.78"}
          />
        {/each}

        <!-- Tapered Pivot Needle -->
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

    <!-- Summary Label & AI Verdict -->
    <div class="text-center -mt-1 mb-4">
      <div class="text-xs font-medium text-slate-400">
        {$language === 'en' ? 'Summary' : 'Rangkuman'}
      </div>
      <div
        class="text-2xl sm:text-3xl font-extrabold font-outfit tracking-tight mt-0.5"
        style={`color: ${zoneTextColor}`}
      >
        {zoneDisplayLabel}
      </div>
      <div class="text-[11px] font-mono text-slate-400 mt-1">
        {$language === 'en' ? 'AI Conviction' : 'Keyakinan AI'}: <span class="text-white font-semibold">{convictionScore}%</span>
      </div>
    </div>

    <!-- 3-Column Count Pill -->
    <div class="w-full rounded-xl bg-white/[0.04] border border-white/5 px-4 py-3 grid grid-cols-3 gap-2 text-center">
      <div>
        <div class="text-xs text-slate-400 font-medium">
          {$language === 'en' ? 'Sell' : 'Penjualan'}
        </div>
        <div class="text-lg font-bold text-white font-mono mt-0.5">{sellCount}</div>
      </div>
      <div class="border-x border-white/5">
        <div class="text-xs text-slate-400 font-medium">
          {$language === 'en' ? 'Neutral' : 'Netral'}
        </div>
        <div class="text-lg font-bold text-white font-mono mt-0.5">{neutralCount}</div>
      </div>
      <div>
        <div class="text-xs text-slate-400 font-medium">
          {$language === 'en' ? 'Buy' : 'Pembelian'}
        </div>
        <div class="text-lg font-bold text-white font-mono mt-0.5">{buyCount}</div>
      </div>
    </div>

    <!-- Non-Overlapping Catalyst & Target Metadata -->
    <div class="w-full mt-3 pt-3 border-t border-white/5 flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
      <span class="font-mono text-slate-300">
        {catalystName} · {activeDesks}/{totalDesks} {$language === 'en' ? 'Desks' : 'Meja'}
      </span>
      <span class="font-mono text-cyan-300 text-right">
        {targetPips}
      </span>
    </div>
  </div>
</div>
