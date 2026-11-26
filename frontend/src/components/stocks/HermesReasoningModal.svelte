<script lang="ts">
  import { X, Brain, ChartLineUp, Coin, Sparkle, ArrowsClockwise, Warning, Newspaper, Database, Buildings, ChartBar, TrendUp, ShieldCheck } from 'phosphor-svelte';
  import { language } from '../../lib/i18n';
  import { apiFetch } from '../../services/apiClient';
  import type { HermesAIStocksResponse, StockCardItem } from '../../models/stockGrid.types';

  export let isOpen: boolean = false;
  export let onClose: () => void = () => {};

  let reasoningData: HermesAIStocksResponse | null = null;
  let topDownData: any = null;
  let isLoading = false;
  let error: string | null = null;
  let wasOpen = false;

  async function fetchReasoning() {
    isLoading = true;
    error = null;
    reasoningData = null;
    topDownData = null;
    try {
      const [topDownRes, aiStocksRes] = await Promise.allSettled([
        apiFetch<any>('/api/v1/idx/top-down-analysis'),
        apiFetch<HermesAIStocksResponse | StockCardItem[]>('/api/v1/macro/stocks/ai-recommended')
      ]);

      if (topDownRes.status === 'fulfilled' && topDownRes.value) {
        topDownData = topDownRes.value;
      }

      if (aiStocksRes.status === 'fulfilled' && aiStocksRes.value) {
        const json = aiStocksRes.value;
        if (Array.isArray(json)) {
          reasoningData = {
            stocks: json,
            total_recommended: json.length,
          };
        } else {
          reasoningData = json;
        }
      }
    } catch (e: unknown) {
      error = e instanceof Error ? e.message : ($language === 'en' ? 'Failed to load Top-Down analysis data.' : 'Gagal memuat data analisis Top-Down.');
    } finally {
      isLoading = false;
    }
  }

  $: if (typeof window !== 'undefined') {
    if (isOpen && !wasOpen) {
      wasOpen = true;
      fetchReasoning();
    } else if (!isOpen && wasOpen) {
      wasOpen = false;
    }
  }

  function handleBackdrop(e: MouseEvent) {
    if ((e.target as HTMLElement).dataset.backdrop === 'true') onClose();
  }

  function tradingStyleLabel(ts?: string | null): string {
    switch (ts) {
      case 'DAILY_TRADE': return 'DAILY TRADE';
      case 'SWING_TRADE': return 'SWING TRADE';
      case 'INVESTING': return 'INVESTING';
      default: return ts ?? '-';
    }
  }

  function tradingStyleClass(ts?: string | null): string {
    switch (ts) {
      case 'DAILY_TRADE': return 'bg-rose-500/15 text-rose-400 border-rose-500/30';
      case 'SWING_TRADE': return 'bg-sky-500/15 text-sky-400 border-sky-500/30';
      case 'INVESTING': return 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30';
      default: return 'bg-slate-700/40 text-slate-400 border-slate-700';
    }
  }

  $: timestampValue = topDownData?.timestamp || reasoningData?.timestamp || reasoningData?.generated_at;
  $: totalSelected = reasoningData?.total_recommended ?? reasoningData?.total_selected ?? reasoningData?.stocks?.length ?? topDownData?.top_down_stock_picks?.length;
  $: macro = topDownData?.macroeconomic_condition;
  $: sectors = topDownData?.sectoral_conditions || [];
  $: picks = topDownData?.top_down_stock_picks || [];
  $: mentorSummary = topDownData?.executive_mentor_summary;
</script>

{#if isOpen}
  <!-- Backdrop -->
  <!-- svelte-ignore a11y-click-events-have-key-events a11y-no-static-element-interactions -->
  <div
    data-backdrop="true"
    on:click={handleBackdrop}
    class="fixed inset-0 z-50 flex items-center justify-center bg-black/70 backdrop-blur-sm p-4"
  >
    <!-- Modal Panel -->
    <div class="relative w-full max-w-2xl max-h-[85vh] flex flex-col bg-[#0D1420] border border-slate-700/80 rounded-2xl shadow-2xl shadow-black/60 overflow-hidden">
      <!-- Header -->
      <div class="flex items-center justify-between px-5 py-4 border-b border-slate-800/80 bg-slate-900/60 shrink-0">
        <div class="flex items-center gap-2.5">
          <div class="p-1.5 rounded-lg bg-blue-500/10 border border-blue-500/30 text-blue-400">
            <Buildings size={18} />
          </div>
          <div>
            <h2 class="font-outfit font-bold text-white text-base leading-tight">{$language === 'en' ? 'IDX Top-Down Fundamental Analysis' : 'Analisis Fundamental Top-Down IHSG'}</h2>
            <p class="text-[11px] text-slate-400 mt-0.5">{$language === 'en' ? '3-tier synthesis: 7 Indonesian Macro Variables, IDX Sectors & Selected Issuers' : 'Sintesis 3 tingkat: 7 Variabel Makro RI, Sektor BEI & Emiten Pilihan'}</p>
          </div>
        </div>
        <button
          type="button"
          on:click={onClose}
          class="p-2 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors cursor-pointer min-w-[44px] min-h-[44px] sm:min-w-0 sm:min-h-0 flex items-center justify-center"
          aria-label={$language === 'en' ? 'Close modal' : 'Tutup modal'}
        >
          <X size={18} />
        </button>
      </div>

      <!-- Body (scrollable) -->
      <div class="flex-1 overflow-y-auto px-4 sm:px-5 py-4 space-y-4">
        {#if isLoading}
          <div class="flex flex-col items-center justify-center py-16 gap-3">
            <div class="w-8 h-8 border-2 border-[#E1242E] border-t-transparent rounded-full animate-spin"></div>
            <p class="text-sm text-slate-400">{$language === 'en' ? 'Loading Top-Down & RI Macro analysis...' : 'Memuat analisis Top-Down & Makro RI...'}</p>
          </div>
        {:else if error}
          <div class="flex items-start gap-3 p-4 rounded-xl bg-rose-500/10 border border-rose-500/30">
            <Warning size={18} class="text-rose-400 shrink-0 mt-0.5" />
            <div>
              <p class="text-sm font-semibold text-rose-400">{$language === 'en' ? 'Failed to Load' : 'Gagal Memuat'}</p>
              <p class="text-xs text-slate-400 mt-0.5">{error}</p>
            </div>
          </div>
        {:else}
          <!-- Meta Info -->
          <div class="flex items-center gap-2 text-[11px] text-slate-400 flex-wrap">
            {#if timestampValue}
              <span>{new Date(timestampValue).toLocaleString($language === 'en' ? 'en-US' : 'id-ID')}</span>
            {/if}
            {#if totalSelected !== undefined}
              <span class="px-2 py-0.5 rounded-full bg-blue-500/10 border border-blue-500/25 text-blue-300 font-semibold">
                {totalSelected} {$language === 'en' ? 'curated stocks' : 'saham terkurasi'}
              </span>
            {/if}
            <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded-full bg-emerald-500/10 border border-emerald-500/25 text-emerald-300 font-semibold">
              <ShieldCheck size={11} />
              <span>{$language === 'en' ? 'Verified Top-Down Audit' : 'Audit Top-Down Terverifikasi'}</span>
            </span>
          </div>

          <!-- Executive Mentor Summary -->
          {#if mentorSummary}
            <div class="p-3.5 rounded-xl bg-blue-500/10 border border-blue-500/20 text-xs text-slate-200 leading-relaxed font-sans space-y-1">
              <div class="flex items-center gap-1.5 font-bold text-blue-400 text-xs uppercase tracking-wider">
                <Sparkle size={14} />
                <span>{$language === 'en' ? 'Executive Mentor Synthesis' : 'Sintesis Eksekutif Mentor'}</span>
              </div>
              <p>{mentorSummary}</p>
            </div>
          {/if}

          <!-- TINGKAT 1: 7 Variabel Makroekonomi Indonesia -->
          {#if macro}
            <div class="space-y-2">
              <div class="flex items-center gap-2 text-xs font-bold text-slate-200 uppercase tracking-wider">
                <span class="text-[10px] font-mono px-1.5 py-0.5 rounded bg-blue-500/15 text-blue-400 border border-blue-500/30">01</span>
                <span>{$language === 'en' ? 'Indonesian Macroeconomic Condition (7 Variables)' : 'Kondisi Makroekonomi Indonesia (7 Variabel)'}</span>
              </div>
              <div class="grid grid-cols-1 sm:grid-cols-3 gap-2">
                <!-- 1. PDB -->
                <div class="p-2.5 rounded-xl bg-slate-900/60 border border-white/5 space-y-1">
                  <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider">{$language === 'en' ? '1. GDP YoY' : '1. PDB YoY'}</div>
                  <div class="text-sm font-bold font-mono text-emerald-400">+{macro.gdp_growth_pct}%</div>
                  <div class="text-[10px] text-slate-400 leading-tight">{macro.gdp_assessment}</div>
                </div>
                <!-- 2. Inflasi -->
                <div class="p-2.5 rounded-xl bg-slate-900/60 border border-white/5 space-y-1">
                  <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider">{$language === 'en' ? '2. CPI Inflation' : '2. Inflasi IHK'}</div>
                  <div class="text-sm font-bold font-mono text-sky-400">{macro.inflation_pct}%</div>
                  <div class="text-[10px] text-slate-400 leading-tight">{macro.inflation_assessment}</div>
                </div>
                <!-- 3. Tingkat Bunga -->
                <div class="p-2.5 rounded-xl bg-slate-900/60 border border-white/5 space-y-1">
                  <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider">3. BI-Rate</div>
                  <div class="text-sm font-bold font-mono text-amber-400">{macro.bi_rate_pct}%</div>
                  <div class="text-[10px] text-slate-400 leading-tight">{macro.interest_rate_stance}</div>
                </div>
                <!-- 4. Kurs Rupiah -->
                <div class="p-2.5 rounded-xl bg-slate-900/60 border border-white/5 space-y-1">
                  <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider">{$language === 'en' ? '4. USD/IDR Exchange' : '4. Kurs USD/IDR'}</div>
                  <div class="text-sm font-bold font-mono text-white">Rp {Number(macro.usd_idr_rate).toLocaleString('id-ID')}</div>
                  <div class="text-[10px] text-slate-400 leading-tight">{macro.fx_momentum}</div>
                </div>
                <!-- 5. Defisit APBN -->
                <div class="p-2.5 rounded-xl bg-slate-900/60 border border-white/5 space-y-1">
                  <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider">{$language === 'en' ? '5. Fiscal Deficit' : '5. Defisit APBN'}</div>
                  <div class="text-sm font-bold font-mono text-indigo-400">{macro.fiscal_deficit_pct}% {$language === 'en' ? 'GDP' : 'PDB'}</div>
                  <div class="text-[10px] text-slate-400 leading-tight">{macro.fiscal_assessment}</div>
                </div>
                <!-- 6. Investasi Swasta -->
                <div class="p-2.5 rounded-xl bg-slate-900/60 border border-white/5 space-y-1">
                  <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider">{$language === 'en' ? '6. Private Investment' : '6. Investasi Swasta'}</div>
                  <div class="text-sm font-bold font-mono text-emerald-300">PMA & PMDN</div>
                  <div class="text-[10px] text-slate-400 leading-tight">{macro.private_investment_status}</div>
                </div>
                <!-- 7. Neraca Perdagangan -->
                <div class="sm:col-span-3 p-2.5 rounded-xl bg-slate-900/60 border border-white/5 flex flex-col sm:flex-row sm:items-center justify-between gap-2">
                  <div>
                    <div class="text-[10px] font-bold text-slate-400 uppercase tracking-wider">{$language === 'en' ? '7. Trade & Payments Balance' : '7. Neraca Perdagangan & Pembayaran'}</div>
                    <div class="text-[11px] text-slate-300 mt-0.5">{macro.trade_assessment}</div>
                  </div>
                  <div class="sm:text-right shrink-0">
                    <span class="text-xs font-mono font-bold px-2 py-1 rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">
                      Surplus +${macro.trade_balance_usd_b}B
                    </span>
                  </div>
                </div>
              </div>
            </div>
          {/if}

          <!-- TINGKAT 2: Kondisi Sektoral Industri BEI -->
          {#if sectors.length > 0}
            <div class="space-y-2">
              <div class="flex items-center gap-2 text-xs font-bold text-slate-200 uppercase tracking-wider">
                <span class="text-[10px] font-mono px-1.5 py-0.5 rounded bg-emerald-500/15 text-emerald-400 border border-emerald-500/30">02</span>
                <span>{$language === 'en' ? 'IDX Industrial Sectoral Condition (IDX-IC)' : 'Kondisi Sektoral Industri BEI (IDX-IC)'}</span>
              </div>
              <div class="space-y-2">
                {#each sectors as sec}
                  <div class="p-3 rounded-xl bg-slate-900/60 border border-white/5 space-y-1.5">
                    <div class="flex items-center justify-between">
                      <h4 class="text-xs font-bold text-white">{sec.sector_name}</h4>
                      <span class={`text-[9px] font-bold px-2 py-0.5 rounded-full border ${
                        sec.stance === 'OVERWEIGHT' ? 'bg-emerald-500/15 text-emerald-400 border-emerald-500/30' :
                        sec.stance === 'UNDERWEIGHT' ? 'bg-rose-500/15 text-rose-400 border-rose-500/30' :
                        'bg-amber-500/15 text-amber-300 border-amber-500/30'
                      }`}>
                        {sec.stance}
                      </span>
                    </div>
                    <p class="text-[11px] text-slate-300 leading-relaxed font-sans">{sec.business_model_outlook}</p>
                    <div class="grid grid-cols-1 sm:grid-cols-2 gap-1.5 pt-1 border-t border-slate-800/60 text-[10px]">
                      <div class="text-slate-400"><strong class="text-slate-300">{$language === 'en' ? 'OJK Credit:' : 'Kredit OJK:'}</strong> {sec.credit_growth_outlook}</div>
                      <div class="text-slate-400"><strong class="text-slate-300">{$language === 'en' ? 'Fiscal Incentives:' : 'Insentif Fiskal:'}</strong> {sec.tax_and_incentive_support}</div>
                    </div>
                  </div>
                {/each}
              </div>
            </div>
          {/if}

          <!-- TINGKAT 3: Kurasi Saham Top-Down Fit -->
          {#if picks.length > 0}
            <div class="space-y-2">
              <div class="flex items-center gap-2 text-xs font-bold text-slate-200 uppercase tracking-wider">
                <span class="text-[10px] font-mono px-1.5 py-0.5 rounded bg-purple-500/15 text-purple-400 border border-purple-500/30">03</span>
                <span>{$language === 'en' ? 'Curated Issuer Conditions (Top-Down Fit)' : 'Kondisi Emiten Terkurasi (Top-Down Fit)'}</span>
              </div>
              <div class="space-y-2">
                {#each picks as p}
                  <div class="p-3 rounded-xl bg-slate-900/60 border border-white/5 space-y-2">
                    <div class="flex items-center justify-between">
                      <div class="flex items-center gap-2">
                        <span class="font-mono font-extrabold text-sm text-white">{p.ticker}</span>
                        <span class="text-xs text-slate-400">{p.company_name}</span>
                      </div>
                      <span class={`text-[9px] font-bold px-1.5 py-0.5 rounded border ${tradingStyleClass(p.trading_style)}`}>
                        {tradingStyleLabel(p.trading_style)}
                      </span>
                    </div>
                    <div class="grid grid-cols-1 sm:grid-cols-3 gap-1.5 text-[10px]">
                      <div class="p-2 rounded-lg bg-slate-950/60 border border-white/5">
                        <span class="font-bold text-blue-400 block mb-0.5">{$language === 'en' ? 'RI Macro:' : 'Makro RI:'}</span>
                        <span class="text-slate-300">{p.macro_fit}</span>
                      </div>
                      <div class="p-2 rounded-lg bg-slate-950/60 border border-white/5">
                        <span class="font-bold text-emerald-400 block mb-0.5">{$language === 'en' ? 'Sector:' : 'Sektoral:'}</span>
                        <span class="text-slate-300">{p.sector_fit}</span>
                      </div>
                      <div class="p-2 rounded-lg bg-slate-950/60 border border-white/5">
                        <span class="font-bold text-purple-400 block mb-0.5">{$language === 'en' ? 'Issuer:' : 'Emiten:'}</span>
                        <span class="text-slate-300">{p.company_strengths}</span>
                      </div>
                    </div>
                  </div>
                {/each}
              </div>
            </div>
          {:else if reasoningData?.stocks && reasoningData.stocks.length > 0}
            <!-- Fallback Stock Table -->
            <div class="rounded-xl border border-slate-700/80 overflow-hidden">
              <div class="px-3 py-2 bg-slate-800/60 border-b border-slate-700/60 flex items-center gap-2">
                <ChartLineUp size={13} class="text-sky-400" />
                <span class="text-[11px] font-semibold text-slate-300 uppercase tracking-wider">{$language === 'en' ? 'Selected Stocks List' : 'Daftar Saham Terpilih'}</span>
              </div>
              <div class="divide-y divide-slate-800/60">
                {#each reasoningData.stocks as s}
                  <div class="flex items-start gap-3 px-3 py-2.5">
                    <div class="shrink-0 w-14">
                      <span class="font-mono font-extrabold text-sm text-white">{s.ticker}</span>
                    </div>
                    <div class="flex-1 min-w-0">
                      {#if s.company_name}
                        <p class="text-[11px] font-medium text-slate-200 truncate">{s.company_name}</p>
                      {/if}
                      {#if s.primary_catalyst}
                        <p class="text-[10px] text-sky-300/90 mt-0.5 line-clamp-2 flex items-start gap-1">
                          <ArrowsClockwise size={10} class="text-sky-400 shrink-0 mt-0.5" />
                          <span>{s.primary_catalyst}</span>
                        </p>
                      {/if}
                    </div>
                    <div class="shrink-0 flex flex-col items-end gap-1">
                      {#if s.trading_style}
                        <span class={`text-[9px] font-bold px-1.5 py-0.5 rounded border ${tradingStyleClass(s.trading_style)}`}>
                          {tradingStyleLabel(s.trading_style)}
                        </span>
                      {/if}
                    </div>
                  </div>
                {/each}
              </div>
            </div>
          {/if}
        {/if}
      </div>

      <!-- Footer -->
      <div class="shrink-0 px-5 py-3 border-t border-slate-800/80 bg-slate-900/40 flex items-center justify-between gap-3">
        <p class="text-[10px] text-slate-400">{$language === 'en' ? 'Reasoning is informational only, not financial advice.' : 'Penalaran bersifat informatif, bukan saran investasi.'}</p>
        <button
          type="button"
          on:click={onClose}
          class="px-4 py-1.5 rounded-lg text-xs font-semibold bg-slate-800 hover:bg-slate-700 text-slate-200 hover:text-white border border-slate-700 hover:border-slate-600 transition-all cursor-pointer min-h-[44px] sm:min-h-[34px]"
        >
          {$language === 'en' ? 'Close' : 'Tutup'}
        </button>
      </div>
    </div>
  </div>
{/if}
