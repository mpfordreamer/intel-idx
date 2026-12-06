<script lang="ts">
  import { onMount } from 'svelte';
  import { browser } from '$app/environment';
  import {
    ArrowsClockwise,
    BookmarkSimple,
    DownloadSimple,
    UploadSimple,
    MagnifyingGlass,
    Trash,
    X,
    Check,
    TrendUp,
    TrendDown,
    Database,
    ShieldCheck,
  } from 'phosphor-svelte';
  import { language } from '../../lib/i18n';
  import { stockGridService } from '../../services/stockGridService';
  import type {
    BrokerAnalysisResponse,
    BrokerRowItem,
    SavedBrokerBookmarkItem,
  } from '../../models/stockGrid.types';

  let viewMode: 'activity' | 'transaction' | 'stock' = 'transaction';
  let tradeDate: string = new Date().toISOString().slice(0, 10);
  let brokerCode: string = 'XL';
  let brokerInput: string = 'XL';
  let symbol: string = 'BUMI';
  let symbolInput: string = 'BUMI';
  let board: string = 'RG';
  let investorType: string = 'ALL';
  let valueMode: string = 'NET';
  let topLimit: number = 20;

  let loading: boolean = true;
  let syncing: boolean = false;
  let errorMsg: string = '';
  let statusBanner: string = '';
  let data: BrokerAnalysisResponse | null = null;

  let savedItems: SavedBrokerBookmarkItem[] = [];
  let showSavedDrawer: boolean = false;
  let showImportModal: boolean = false;
  let showSaveModal: boolean = false;

  // Save form state
  let saveTitle: string = '';
  let saveNotes: string = '';
  let saving: boolean = false;

  // Import form state
  let importFormat: 'csv' | 'json' = 'csv';
  let importContent: string = '';
  let importing: boolean = false;
  let importError: string = '';

  // Interactive hover point for 4-Quadrant scatter
  let hoveredPoint: BrokerRowItem | null = null;

  const quickBrokers = ['XL', 'YP', 'CC', 'KZ', 'BK', 'AK', 'ZP'];
  const quickTickers = ['BUMI', 'BBCA', 'BBRI', 'BRMS', 'AADI', 'BMRI', 'ANTM', 'TLKM'];

  function formatCompactIdr(val: number | undefined | null): string {
    if (val === undefined || val === null || Number.isNaN(val)) return '-';
    const abs = Math.abs(val);
    const sign = val < 0 ? '-' : '';
    if (abs >= 1e12) return `${sign}${(abs / 1e12).toFixed(2)}T`;
    if (abs >= 1e9) return `${sign}${(abs / 1e9).toFixed(1)}B`;
    if (abs >= 1e6) return `${sign}${(abs / 1e6).toFixed(1)}M`;
    if (abs >= 1e3) return `${sign}${(abs / 1e3).toFixed(1)}K`;
    return `${sign}${Math.round(abs).toLocaleString('en-US')}`;
  }

  function formatCompactLot(val: number | undefined | null): string {
    if (val === undefined || val === null || Number.isNaN(val)) return '-';
    const abs = Math.abs(val);
    if (abs >= 1e6) return `${(abs / 1e6).toFixed(1)}M`;
    if (abs >= 1e3) return `${(abs / 1e3).toFixed(1)}K`;
    return Math.round(abs).toLocaleString('en-US');
  }

  function formatAvgPrice(val: number | undefined | null): string {
    if (!val || val <= 0) return '-';
    return Math.round(val).toLocaleString('en-US');
  }

  function formatDateDisplay(iso: string): string {
    if (!iso) return '';
    try {
      const d = new Date(`${iso}T00:00:00`);
      return d.toLocaleDateString('en-GB', {
        day: '2-digit',
        month: 'short',
        year: '2-digit',
      });
    } catch {
      return iso;
    }
  }

  function shiftDate(deltaDays: number) {
    try {
      const base = new Date(`${tradeDate || new Date().toISOString().slice(0, 10)}T00:00:00`);
      base.setDate(base.getDate() + deltaDays);
      tradeDate = base.toISOString().slice(0, 10);
      loadAnalysis(false);
    } catch {
      // ignore invalid date input
    }
  }

  async function loadAnalysis(forceSync: boolean = false) {
    if (forceSync) syncing = true;
    else loading = true;
    errorMsg = '';
    try {
      const res = await stockGridService.getBrokerAnalysis({
        view_mode: viewMode,
        trade_date: tradeDate || undefined,
        broker_code: viewMode !== 'stock' ? brokerCode : undefined,
        symbol: viewMode === 'stock' ? symbol : undefined,
        board,
        investor_type: investorType,
        value_mode: valueMode,
        top_limit: topLimit,
        force_sync: forceSync,
      });
      data = res;
      if (res.trade_date) tradeDate = res.trade_date;
      if (forceSync) {
        statusBanner =
          res.availability_status === 'LIVE_SCRAPED'
            ? ($language === 'en' ? 'Live IDX data synchronized.' : 'Data live BEI berhasil disinkronkan.')
            : res.message;
      }
    } catch (e: any) {
      const msg = e?.message || 'Gagal memuat analisis broker.';
      errorMsg = msg.includes('404')
        ? `${msg} (Restart container backend agar rute /api/v1/idx/broker-analysis aktif di port 8045)`
        : msg;
    } finally {
      loading = false;
      syncing = false;
    }
  }

  async function refreshSavedList() {
    try {
      const res = await stockGridService.listSavedBrokerAnalyses();
      savedItems = Array.isArray(res?.items) ? res.items : [];
    } catch {
      savedItems = [];
    }
  }

  function openSaveDialog() {
    const scopeLabel = viewMode === 'stock' ? symbol : brokerCode;
    saveTitle = `${viewMode.toUpperCase()} - ${scopeLabel} (${tradeDate})`;
    saveNotes = '';
    showSaveModal = true;
  }

  async function handleSaveSnapshot() {
    if (!saveTitle.trim()) return;
    saving = true;
    try {
      await stockGridService.saveBrokerAnalysis({
        title: saveTitle.trim(),
        trade_date: tradeDate,
        broker_code: viewMode !== 'stock' ? brokerCode : undefined,
        symbol: viewMode === 'stock' ? symbol : undefined,
        view_mode: viewMode,
        filters: { board, investor_type: investorType, value_mode: valueMode, top_limit: topLimit },
        notes: saveNotes.trim(),
        snapshot_payload: data ? (data as unknown as Record<string, any>) : undefined,
      });
      showSaveModal = false;
      statusBanner = $language === 'en' ? 'Snapshot saved to PostgreSQL.' : 'Snapshot tersimpan ke PostgreSQL.';
      await refreshSavedList();
    } catch (e: any) {
      errorMsg = e?.message || 'Gagal menyimpan snapshot.';
    } finally {
      saving = false;
    }
  }

  async function handleLoadSaved(item: SavedBrokerBookmarkItem) {
    loading = true;
    showSavedDrawer = false;
    try {
      const detail = await stockGridService.getSavedBrokerAnalysis(item.id);
      if (detail?.payload) {
        data = detail.payload as BrokerAnalysisResponse;
        viewMode = (data.view_mode as any) || 'transaction';
        tradeDate = data.trade_date || tradeDate;
        if (data.broker_code) {
          brokerCode = data.broker_code;
          brokerInput = data.broker_code;
        }
        if (data.symbol) {
          symbol = data.symbol;
          symbolInput = data.symbol;
        }
        statusBanner = `${$language === 'en' ? 'Loaded archive' : 'Memuat arsip'}: ${item.title}`;
      }
    } catch (e: any) {
      errorMsg = e?.message || 'Gagal memuat arsip tersimpan.';
    } finally {
      loading = false;
    }
  }

  async function handleDeleteSaved(savedId: number) {
    try {
      await stockGridService.deleteSavedBrokerAnalysis(savedId);
      await refreshSavedList();
    } catch (e: any) {
      errorMsg = e?.message || 'Gagal menghapus bookmark.';
    }
  }

  async function handleImportSubmit() {
    if (!importContent.trim()) {
      importError = $language === 'en' ? 'Paste CSV or JSON content first.' : 'Tempel konten CSV atau JSON terlebih dahulu.';
      return;
    }
    importing = true;
    importError = '';
    try {
      const res = await stockGridService.importBrokerSnapshot({
        format: importFormat,
        content: importContent.trim(),
        trade_date: tradeDate,
        broker_code: viewMode !== 'stock' ? brokerCode : undefined,
        symbol: viewMode === 'stock' ? symbol : undefined,
        board,
        investor_type: investorType,
      });
      showImportModal = false;
      importContent = '';
      statusBanner = `${$language === 'en' ? 'Imported rows' : 'Baris diimpor'}: ${res?.inserted ?? 0}`;
      await loadAnalysis(false);
    } catch (e: any) {
      importError = e?.message || 'Import gagal. Periksa format header CSV/JSON.';
    } finally {
      importing = false;
    }
  }

  function handleImportFileUpload(event: Event) {
    const target = event.target as HTMLInputElement;
    const file = target.files?.[0];
    if (!file) return;
    importFormat = file.name.toLowerCase().endsWith('.json') ? 'json' : 'csv';
    const reader = new FileReader();
    reader.onload = () => {
      importContent = String(reader.result || '');
    };
    reader.readAsText(file);
  }

  function switchTab(nextTab: 'activity' | 'transaction' | 'stock') {
    viewMode = nextTab;
    loadAnalysis(false);
  }

  function selectBroker(code: string) {
    const clean = code.trim().toUpperCase();
    if (!clean) return;
    brokerCode = clean;
    brokerInput = clean;
    if (viewMode === 'stock') viewMode = 'transaction';
    loadAnalysis(false);
  }

  function selectStock(sym: string) {
    const clean = sym.trim().toUpperCase().replace('.JK', '');
    if (!clean) return;
    symbol = clean;
    symbolInput = clean;
    viewMode = 'stock';
    loadAnalysis(false);
  }

  // Scatter coordinate helpers: Left = +diff_pct (>=0), Right = -diff_pct (<0)
  function computeScatterCoords(points: BrokerRowItem[]) {
    if (!points.length) return [];
    const maxAbsDiff = Math.max(
      2.5,
      ...points.map((p) => Math.abs(p.price_diff_pct ?? 0)),
    );
    const maxAbsNet = Math.max(
      1e9,
      ...points.map((p) => Math.abs(p.net_val || 0)),
    );
    const xBound = Math.min(maxAbsDiff, 12);

    return points.map((p) => {
      const diff = Math.max(-xBound, Math.min(xBound, p.price_diff_pct ?? 0));
      // Mirror Stockbit X-axis: positive diff sits on LEFT (+%), negative diff sits on RIGHT (-%)
      const xPct = 50 - (diff / xBound) * 44;
      const yPct = 50 - (Math.max(-maxAbsNet, Math.min(maxAbsNet, p.net_val)) / maxAbsNet) * 40;
      return { item: p, xPct, yPct };
    });
  }

  function statusBadgeColor(status: string): string {
    const s = (status || '').toLowerCase();
    if (s.includes('big acc')) return 'bg-emerald-500/20 text-emerald-300 border-emerald-500/30';
    if (s.includes('acc')) return 'bg-emerald-500/10 text-emerald-400 border-emerald-500/20';
    if (s.includes('big dist')) return 'bg-rose-500/20 text-rose-300 border-rose-500/30';
    if (s.includes('dist')) return 'bg-rose-500/10 text-rose-400 border-rose-500/20';
    return 'bg-slate-800 text-slate-300 border-white/10';
  }

  $: scatterDots = computeScatterCoords(data?.quadrant_points ?? []);
  $: mirrorPairs = Math.max(data?.top_buyers?.length ?? 0, data?.top_sellers?.length ?? 0);

  onMount(async () => {
    if (!browser) return;
    // Only fetch active analysis on load; saved bookmark polling stays disabled while archive toolbar is hidden.
    await loadAnalysis(false);
  });
</script>

<section class="space-y-5 text-slate-100">
  <div class="bg-[#0A0E17] border border-white/10 rounded-xl p-4 md:p-5 space-y-4">
    <div class="flex flex-wrap items-center justify-between gap-3">
      <div class="flex flex-wrap items-center gap-3 min-w-0 flex-1">
        <div class="flex items-center gap-2.5 shrink-0">
          <img
            src="/assets/logos/idx-logo.webp"
            alt="IDX"
            width="28"
            height="28"
            class="w-7 h-7 rounded-full object-contain bg-white/95 p-0.5 shrink-0"
          />
          <div>
            <h1 class="text-base md:text-lg font-bold tracking-tight text-white m-0">
              IDX Broker Analysis Suite
            </h1>
            <p class="text-[11px] text-slate-400 m-0">
              {#if data?.source}
                Source: <span class="text-sky-400 font-mono">{data.source}</span>
              {:else}
                Stockbit Terminal Architecture • Delayed BEI Public + Saved Archive
              {/if}
            </p>
          </div>
        </div>

        <form
          class="flex items-center gap-2 bg-[#111827] border border-white/10 rounded-lg px-2.5 py-1.5 min-w-0"
          on:submit|preventDefault={() => (viewMode === 'stock' ? selectStock(symbolInput) : selectBroker(brokerInput))}
        >
          {#if viewMode === 'stock'}
            <span class="px-2 py-0.5 rounded bg-sky-500/15 text-sky-300 text-xs font-mono font-bold">
              {symbol}
            </span>
            <input
              type="text"
              bind:value={symbolInput}
              placeholder="Cari Saham (BUMI)..."
              class="bg-transparent text-xs text-white placeholder-slate-500 focus:outline-none w-32 sm:w-40 uppercase font-mono min-h-[32px]"
            />
          {:else}
            <span class="inline-flex items-center gap-1 px-2 py-0.5 rounded bg-sky-500/15 text-sky-300 text-xs font-mono font-bold">
              {brokerCode}
            </span>
            <input
              type="text"
              bind:value={brokerInput}
              placeholder="Search Broker (XL)..."
              class="bg-transparent text-xs text-white placeholder-slate-500 focus:outline-none w-32 sm:w-40 uppercase font-mono min-h-[32px]"
            />
          {/if}
          <button
            type="submit"
            class="p-2 text-slate-400 hover:text-white cursor-pointer"
            aria-label="Search"
          >
            <MagnifyingGlass size={14} />
          </button>
        </form>
      </div>

      <!-- Icon-only refresh control aligned to the right edge -->
      <div class="flex items-center ml-auto shrink-0">
        <button
          type="button"
          on:click={() => loadAnalysis(true)}
          disabled={syncing}
          aria-label={$language === 'en' ? 'Refresh Data' : 'Segarkan Data'}
          title={$language === 'en' ? 'Refresh Data' : 'Segarkan Data'}
          class="w-8 h-8 rounded flex items-center justify-center bg-slate-900/90 text-slate-300 hover:text-white hover:bg-slate-800 border border-white/10 transition-all cursor-pointer disabled:opacity-50"
        >
          <ArrowsClockwise size={15} class={syncing ? 'animate-spin text-sky-400' : ''} />
        </button>
      </div>

      <!-- Archived action toolbar (hidden from display per user request; kept for future restore)
      <div class="flex flex-wrap items-center gap-2">
        <button type="button" on:click={() => loadAnalysis(true)} disabled={syncing}>Sync Live</button>
        <button type="button" on:click={openSaveDialog}>Save</button>
        <button type="button" on:click={() => (showSavedDrawer = !showSavedDrawer)}>Saved ({savedItems.length || data?.saved_count || 0})</button>
        <button type="button" on:click={() => (showImportModal = true)}>Import CSV/JSON</button>
        <a href={stockGridService.getBrokerExportUrl({ format: 'csv', trade_date: tradeDate, broker_code: viewMode !== 'stock' ? brokerCode : undefined, symbol: viewMode === 'stock' ? symbol : undefined })} download>CSV</a>
      </div>
      -->
    </div>

    <div class="flex flex-wrap items-center justify-between gap-3 pt-2 border-t border-white/5">
      <div class="flex items-center gap-2 overflow-x-auto max-w-full">
        <button
          type="button"
          on:click={() => switchTab('activity')}
          class={`min-h-[44px] px-3.5 py-2 text-xs font-semibold rounded-lg transition-colors whitespace-nowrap cursor-pointer ${
            viewMode === 'activity'
              ? 'bg-white/10 text-white border border-white/15'
              : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          Broker Activity
        </button>
        <button
          type="button"
          on:click={() => switchTab('stock')}
          class={`min-h-[44px] px-3.5 py-2 text-xs font-semibold rounded-lg transition-colors whitespace-nowrap cursor-pointer ${
            viewMode === 'stock'
              ? 'bg-white/10 text-white border border-white/15'
              : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          Stock Activity
        </button>
        <button
          type="button"
          on:click={() => switchTab('transaction')}
          class={`min-h-[44px] inline-flex items-center gap-1.5 px-3.5 py-2 text-xs font-semibold rounded-lg transition-colors whitespace-nowrap cursor-pointer ${
            viewMode === 'transaction'
              ? 'bg-white/10 text-white border border-white/15'
              : 'text-slate-400 hover:text-slate-200'
          }`}
        >
          <span>Broker Transaction</span>
        </button>
      </div>

      <div class="flex flex-wrap items-center gap-2 text-xs">
        <div class="inline-flex rounded-lg bg-[#111827] border border-white/10 p-0.5">
          <button
            type="button"
            on:click={() => { topLimit = 20; loadAnalysis(false); }}
            class={`min-h-[36px] px-2.5 py-1 rounded text-xs font-semibold cursor-pointer ${
              topLimit === 20 ? 'bg-emerald-500/20 text-emerald-300' : 'text-slate-400 hover:text-white'
            }`}
          >
            Top 20
          </button>
          <button
            type="button"
            on:click={() => { topLimit = 50; loadAnalysis(false); }}
            class={`min-h-[36px] px-2.5 py-1 rounded text-xs font-semibold cursor-pointer ${
              topLimit === 50 ? 'bg-emerald-500/20 text-emerald-300' : 'text-slate-400 hover:text-white'
            }`}
          >
            Top 50
          </button>
        </div>

        <div class="inline-flex items-center gap-1 bg-[#111827] border border-white/10 rounded-lg px-1.5 py-0.5">
          <button
            type="button"
            on:click={() => shiftDate(-1)}
            class="min-w-[32px] min-h-[36px] text-slate-400 hover:text-white cursor-pointer"
            aria-label="Previous day"
          >
            &lt;
          </button>
          <input
            type="date"
            bind:value={tradeDate}
            on:change={() => loadAnalysis(false)}
            class="bg-transparent text-emerald-400 font-mono text-xs focus:outline-none cursor-pointer min-h-[36px]"
            title={formatDateDisplay(tradeDate)}
          />
          <button
            type="button"
            on:click={() => shiftDate(1)}
            class="min-w-[32px] min-h-[36px] text-slate-400 hover:text-white cursor-pointer"
            aria-label="Next day"
          >
            &gt;
          </button>
        </div>

        <select
          bind:value={investorType}
          on:change={() => loadAnalysis(false)}
          class="min-h-[40px] bg-[#111827] border border-white/10 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none cursor-pointer"
        >
          <option value="ALL">All Investor</option>
          <option value="FOREIGN">Foreign</option>
          <option value="DOMESTIC">Domestic</option>
        </select>

        <select
          bind:value={board}
          on:change={() => loadAnalysis(false)}
          class="min-h-[40px] bg-[#111827] border border-white/10 rounded-lg px-2.5 py-1.5 text-xs text-slate-200 focus:outline-none cursor-pointer"
        >
          <option value="RG">Regular</option>
          <option value="NG">Negosiasi</option>
          <option value="TN">Tunai</option>
          <option value="ALL">All Market</option>
        </select>

        {#if viewMode === 'activity'}
          <button
            type="button"
            on:click={() => { valueMode = valueMode === 'NET' ? 'GROSS' : 'NET'; loadAnalysis(false); }}
            class={`min-h-[40px] inline-flex items-center gap-1.5 px-2.5 py-1.5 rounded-lg border text-xs font-semibold cursor-pointer ${
              valueMode === 'NET'
                ? 'bg-emerald-500/15 border-emerald-500/30 text-emerald-300'
                : 'bg-[#111827] border-white/10 text-slate-300'
            }`}
          >
            <span>Net</span>
            <span class={`w-2 h-2 rounded-full ${valueMode === 'NET' ? 'bg-emerald-400' : 'bg-slate-500'}`}></span>
          </button>
        {/if}
      </div>
    </div>
  </div>

  {#if statusBanner}
    <div class="bg-emerald-950/30 border border-emerald-500/25 rounded-xl px-4 py-2.5 text-xs text-emerald-200 flex items-center justify-between gap-2">
      <span>{statusBanner}</span>
      <button type="button" on:click={() => (statusBanner = '')} class="text-emerald-300 hover:text-white cursor-pointer">
        <X size={14} />
      </button>
    </div>
  {/if}

  {#if errorMsg}
    <div class="bg-rose-950/30 border border-rose-500/30 rounded-xl px-4 py-3 text-xs text-rose-200">
      {errorMsg}
    </div>
  {/if}

  <!-- Saved Bookmarks Drawer -->
  {#if showSavedDrawer}
    <div class="bg-[#0A0E17] border border-white/10 rounded-xl p-4 shadow-xl space-y-3">
      <div class="flex items-center justify-between">
        <h3 class="text-sm font-bold text-white m-0">Saved Broker Snapshots & Bookmarks</h3>
        <button type="button" on:click={() => (showSavedDrawer = false)} class="text-slate-400 hover:text-white cursor-pointer">
          <X size={16} />
        </button>
      </div>
      {#if savedItems.length === 0}
        <p class="text-xs text-slate-400 m-0">Belum ada analisis tersimpan. Klik tombol Save untuk mengarsipkan snapshot saat ini ke PostgreSQL.</p>
      {:else}
        <div class="grid grid-cols-1 md:grid-cols-2 lg:grid-cols-3 gap-3">
          {#each savedItems as item (item.id)}
            <div class="bg-[#111827] border border-white/5 rounded-lg p-3 flex items-start justify-between gap-2">
              <button
                type="button"
                on:click={() => handleLoadSaved(item)}
                class="text-left flex-1 min-w-0 cursor-pointer"
              >
                <p class="text-xs font-semibold text-white truncate m-0">{item.title}</p>
                <p class="text-[11px] text-slate-400 font-mono mt-0.5 m-0">
                  {item.trade_date} • {item.view_mode} • {item.broker_code || item.symbol || 'IDX'}
                </p>
                {#if item.notes}
                  <p class="text-[11px] text-slate-300 mt-1 line-clamp-2 m-0">{item.notes}</p>
                {/if}
              </button>
              <button
                type="button"
                on:click={() => handleDeleteSaved(item.id)}
                class="p-1.5 text-slate-500 hover:text-rose-400 cursor-pointer"
                aria-label="Delete saved snapshot"
              >
                <Trash size={14} />
              </button>
            </div>
          {/each}
        </div>
      {/if}
    </div>
  {/if}

  <!-- Loading Skeleton or Honest Zero-Dummy Empty State -->
  {#if loading}
    <div class="bg-[#0A0E17] border border-white/5 rounded-xl p-8 text-center space-y-3">
      <div class="inline-flex items-center gap-2 text-xs text-sky-400 font-mono">
        <ArrowsClockwise size={16} class="animate-spin" />
        <span>Memuat snapshot Broker Summary...</span>
      </div>
    </div>
  {:else if data?.availability_status === 'AUTH_REQUIRED_OR_UNCONFIGURED' && (data?.top_buyers?.length ?? 0) === 0 && (data?.top_sellers?.length ?? 0) === 0}
    <div class="bg-[#0A0E17] border border-white/10 rounded-xl p-6 md:p-8 space-y-4">
      <div class="flex items-start gap-3">
        <ShieldCheck size={24} class="text-amber-400 shrink-0 mt-0.5" />
        <div class="space-y-1.5 min-w-0">
          <h2 class="text-base font-bold text-white m-0">
            Data Broker Real Belum Tersedia untuk {data.broker_code || data.symbol || 'IDX'} ({data.trade_date})
          </h2>
          <p class="text-xs text-slate-300 leading-relaxed m-0">
            {data.message}
          </p>
        </div>
      </div>

      <div class="grid grid-cols-1 md:grid-cols-3 gap-3 text-xs">
        <div class="bg-[#111827] border border-white/5 rounded-lg p-3.5 space-y-1">
          <div class="font-semibold text-white">1. Sync Live IDX Public</div>
          <p class="text-slate-400 m-0">Tekan tombol refresh di kanan atas untuk mencoba pengambilan ulang dari sumber publik BEI.</p>
        </div>
        <div class="bg-[#111827] border border-white/5 rounded-lg p-3.5 space-y-1">
          <div class="font-semibold text-white">2. Kredensial Penyedia Privat</div>
          <p class="text-slate-400 m-0">Atur token penyedia di file privat server bila memiliki akses resmi untuk detail intraday penuh.</p>
        </div>
        <div class="bg-[#111827] border border-white/5 rounded-lg p-3.5 space-y-1">
          <div class="font-semibold text-white">3. Kebijakan Zero Dummy</div>
          <p class="text-slate-400 m-0">Tidak ada angka broker buatan yang ditampilkan sampai data asli tersedia di PostgreSQL atau scraper.</p>
        </div>
      </div>
    </div>
  {:else if data}
    {#if viewMode === 'transaction'}
      <div class="grid grid-cols-1 lg:grid-cols-12 gap-5">
        <div class="lg:col-span-7 bg-[#0A0E17] border border-white/10 rounded-xl p-4 min-w-0 flex flex-col justify-between gap-3">
          <div class="relative w-full h-[360px] md:h-[420px] rounded-lg overflow-hidden border border-white/5 bg-[#090D16]">
            <!-- Quadrant Shading & Labels matching Screenshot 1 -->
            <div class="absolute inset-0 grid grid-cols-2 grid-rows-2 pointer-events-none">
              <div class="bg-emerald-500/[0.06] border-r border-b border-dashed border-white/10 p-3">
                <div class="text-xs font-bold text-emerald-400">Bought Low</div>
                <div class="text-[11px] font-mono text-slate-300 mt-0.5 flex items-center gap-1">
                  <span class="w-1.5 h-1.5 rounded-full bg-sky-400"></span>
                  <span>{data.broker_code || brokerCode} {data.quadrant_counts.bought_low}</span>
                </div>
              </div>
              <div class="bg-rose-500/[0.06] border-b border-dashed border-white/10 p-3 text-right">
                <div class="text-xs font-bold text-rose-400">Underwater</div>
                <div class="text-[11px] font-mono text-slate-300 mt-0.5 inline-flex items-center gap-1">
                  <span class="w-1.5 h-1.5 rounded-full bg-sky-400"></span>
                  <span>{data.broker_code || brokerCode} {data.quadrant_counts.underwater}</span>
                </div>
              </div>
              <div class="bg-rose-500/[0.06] border-r border-dashed border-white/10 p-3 flex flex-col justify-end">
                <div class="text-xs font-bold text-rose-400">Sold Low</div>
                <div class="text-[11px] font-mono text-slate-300 mt-0.5 flex items-center gap-1">
                  <span class="w-1.5 h-1.5 rounded-full bg-sky-400"></span>
                  <span>{data.broker_code || brokerCode} {data.quadrant_counts.sold_low}</span>
                </div>
              </div>
              <div class="bg-emerald-500/[0.06] p-3 flex flex-col justify-end items-end">
                <div class="text-xs font-bold text-emerald-400">Sold High</div>
                <div class="text-[11px] font-mono text-slate-300 mt-0.5 inline-flex items-center gap-1">
                  <span class="w-1.5 h-1.5 rounded-full bg-sky-400"></span>
                  <span>{data.broker_code || brokerCode} {data.quadrant_counts.sold_high}</span>
                </div>
              </div>
            </div>

            <!-- Interactive SVG Scatter Points -->
            <svg viewBox="0 0 100 100" preserveAspectRatio="none" class="absolute inset-0 w-full h-full">
              {#each scatterDots as pt}
                <g
                  role="button"
                  tabindex="0"
                  on:mouseenter={() => (hoveredPoint = pt.item)}
                  on:mouseleave={() => (hoveredPoint = null)}
                  on:click={() => selectStock(pt.item.symbol)}
                  on:keydown={(e) => e.key === 'Enter' && selectStock(pt.item.symbol)}
                  class="cursor-pointer"
                >
                  <circle
                    cx={pt.xPct}
                    cy={pt.yPct}
                    r="1.1"
                    fill="#38BDF8"
                    stroke="#0A0E17"
                    stroke-width="0.3"
                  />
                </g>
              {/each}
            </svg>

            <!-- Crisp HTML Labels overlaid on dot coordinates -->
            {#each scatterDots as pt}
              <button
                type="button"
                on:mouseenter={() => (hoveredPoint = pt.item)}
                on:mouseleave={() => (hoveredPoint = null)}
                on:focus={() => (hoveredPoint = pt.item)}
                on:click={() => (hoveredPoint?.symbol === pt.item.symbol ? selectStock(pt.item.symbol) : (hoveredPoint = pt.item))}
                style="left: {pt.xPct}%; top: {pt.yPct}%;"
                class="absolute translate-x-1.5 -translate-y-1/2 text-[10px] font-mono font-bold text-sky-300 hover:text-white cursor-pointer whitespace-nowrap px-1 py-0.5"
              >
                {pt.item.symbol}
              </button>
            {/each}

            {#if hoveredPoint}
              <div class="absolute bottom-2 left-1/2 -translate-x-1/2 bg-[#0A0E17]/95 border border-white/15 rounded-lg px-3 py-1.5 text-[11px] font-mono text-slate-200 flex flex-wrap items-center gap-2 sm:gap-3 max-w-[95%]">
                <button
                  type="button"
                  on:click={() => hoveredPoint && selectStock(hoveredPoint.symbol)}
                  class="font-bold text-sky-300 hover:underline cursor-pointer"
                >
                  {hoveredPoint.symbol}
                </button>
                <span>Avg: {formatAvgPrice(hoveredPoint.buy_avg || hoveredPoint.sell_avg)}</span>
                <span>Last: {formatAvgPrice(hoveredPoint.last_price)}</span>
                <span class={(hoveredPoint.price_diff_pct ?? 0) >= 0 ? 'text-emerald-400' : 'text-rose-400'}>
                  {(hoveredPoint.price_diff_pct ?? 0) >= 0 ? '+' : ''}{(hoveredPoint.price_diff_pct ?? 0).toFixed(2)}%
                </span>
                <span>Net: {formatCompactIdr(hoveredPoint.net_val)}</span>
              </div>
            {/if}
          </div>

          <div class="flex flex-wrap items-center justify-between gap-2 text-[11px] text-slate-400">
            <span>0% Garis Tengah = Last Price vs Rata-Rata Harga Broker</span>
            <div class="flex items-center gap-1.5 flex-wrap">
              {#each quickBrokers as qb}
                <button
                  type="button"
                  on:click={() => selectBroker(qb)}
                  class={`px-2 py-1 rounded font-mono text-[11px] font-bold cursor-pointer ${
                    brokerCode === qb
                      ? 'bg-sky-500/20 text-sky-300 border border-sky-500/30'
                      : 'bg-[#111827] text-slate-400 hover:text-white border border-white/5'
                  }`}
                >
                  {qb}
                </button>
              {/each}
            </div>
          </div>
        </div>

        <div class="lg:col-span-5 bg-[#0A0E17] border border-white/10 rounded-xl p-4 min-w-0 flex flex-col">
          <div class="flex items-center justify-center gap-2 pb-3 mb-2 border-b border-white/5">
            <span class="text-xs font-mono font-bold text-sky-400">{data.broker_code || brokerCode}</span>
            <span class="text-xs font-semibold text-white truncate">{data.broker_name || 'Broker Summary'}</span>
          </div>

          <div class="overflow-x-auto min-w-0 flex-1">
            <table class="w-full text-right border-collapse font-mono text-[11px]">
              <thead>
                <tr class="text-slate-400 border-b border-white/5">
                  <th class="py-2 pr-2 text-left font-semibold font-sans">Buy</th>
                  <th class="py-2 px-1.5 font-semibold font-sans">B.Val</th>
                  <th class="py-2 px-1.5 font-semibold font-sans">B.Lot</th>
                  <th class="py-2 pr-2 font-semibold font-sans border-r border-white/5">B.Avg</th>
                  <th class="py-2 pl-2 pr-1.5 text-left font-semibold font-sans">Sell</th>
                  <th class="py-2 px-1.5 font-semibold font-sans">S.Val</th>
                  <th class="py-2 px-1.5 font-semibold font-sans">S.Lot</th>
                  <th class="py-2 pl-1.5 font-semibold font-sans">S.Avg</th>
                </tr>
              </thead>
              <tbody>
                {#each Array.from({ length: mirrorPairs }) as _, idx}
                  {@const buyRow = data.top_buyers[idx]}
                  {@const sellRow = data.top_sellers[idx]}
                  <tr class="border-b border-white/[0.04] hover:bg-white/[0.03]">
                    <td class="py-1.5 pr-2 text-left">
                      {#if buyRow}
                        <button type="button" on:click={() => selectStock(buyRow.symbol)} class="font-bold text-slate-200 hover:text-sky-300 cursor-pointer">
                          {buyRow.symbol}
                        </button>
                      {:else}
                        -
                      {/if}
                    </td>
                    <td class="py-1.5 px-1.5 text-emerald-400">{buyRow ? formatCompactIdr(buyRow.buy_val) : '-'}</td>
                    <td class="py-1.5 px-1.5 text-emerald-400">{buyRow ? formatCompactLot(buyRow.buy_lot) : '-'}</td>
                    <td class="py-1.5 pr-2 text-emerald-400 border-r border-white/5">{buyRow ? formatAvgPrice(buyRow.buy_avg) : '-'}</td>

                    <td class="py-1.5 pl-2 pr-1.5 text-left">
                      {#if sellRow}
                        <button type="button" on:click={() => selectStock(sellRow.symbol)} class="font-bold text-slate-200 hover:text-sky-300 cursor-pointer">
                          {sellRow.symbol}
                        </button>
                      {:else}
                        -
                      {/if}
                    </td>
                    <td class="py-1.5 px-1.5 text-rose-400">{sellRow ? formatCompactIdr(sellRow.sell_val) : '-'}</td>
                    <td class="py-1.5 px-1.5 text-rose-400">{sellRow ? formatCompactLot(sellRow.sell_lot) : '-'}</td>
                    <td class="py-1.5 pl-1.5 text-rose-400">{sellRow ? formatAvgPrice(sellRow.sell_avg) : '-'}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        </div>
      </div>

    {:else if viewMode === 'activity'}
      <div class="grid grid-cols-1 xl:grid-cols-2 gap-5">
        <div class="bg-[#0A0E17] border border-white/10 rounded-xl p-4 min-w-0">
          <div class="flex items-center gap-2 mb-3">
            <TrendUp size={16} class="text-emerald-400" />
            <h2 class="text-sm font-bold text-emerald-400 m-0">Top Buy ({data.broker_code || brokerCode})</h2>
          </div>
          <div class="overflow-x-auto min-w-0">
            <table class="w-full text-right border-collapse font-mono text-xs">
              <thead>
                <tr class="text-[11px] text-slate-400 border-b border-white/5 bg-[#111827]/70">
                  <th class="py-2 px-2.5 text-left font-sans">Symbol</th>
                  <th class="py-2 px-2 text-center font-sans">Last 7D</th>
                  <th class="py-2 px-2 font-sans">B.Val</th>
                  <th class="py-2 px-2 font-sans">B.Lot</th>
                  <th class="py-2 px-2 font-sans">B.Freq</th>
                  <th class="py-2 px-2 font-sans">B.Avg</th>
                </tr>
              </thead>
              <tbody>
                {#each data.top_buyers as row}
                  {@const bars = row.last_7d_nets?.length ? row.last_7d_nets : [row.net_val || row.buy_val]}
                  {@const maxBar = Math.max(1, ...bars.map((v) => Math.abs(v)))}
                  <tr class="border-b border-white/[0.04] hover:bg-white/[0.03]">
                    <td class="py-2.5 px-2.5 text-left">
                      <button type="button" on:click={() => selectStock(row.symbol)} class="font-bold text-white hover:text-sky-300 cursor-pointer">
                        {row.symbol}
                      </button>
                    </td>
                    <td class="py-2.5 px-2">
                      <div class="inline-flex items-end justify-center gap-0.5 h-5">
                        {#each bars as b}
                          {@const h = Math.max(20, Math.round((Math.abs(b) / maxBar) * 100))}
                          <span
                            style="height: {h}%;"
                            class={`w-1.5 rounded-t ${b >= 0 ? 'bg-emerald-400' : 'bg-rose-400'}`}
                          ></span>
                        {/each}
                      </div>
                    </td>
                    <td class="py-2.5 px-2 text-emerald-400">{formatCompactIdr(row.buy_val)}</td>
                    <td class="py-2.5 px-2 text-emerald-400">{formatCompactLot(row.buy_lot)}</td>
                    <td class="py-2.5 px-2 text-emerald-300">{row.buy_freq.toLocaleString('en-US')}</td>
                    <td class="py-2.5 px-2 text-emerald-400">{formatAvgPrice(row.buy_avg)}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        </div>

        <div class="bg-[#0A0E17] border border-white/10 rounded-xl p-4 min-w-0">
          <div class="flex items-center gap-2 mb-3">
            <TrendDown size={16} class="text-rose-400" />
            <h2 class="text-sm font-bold text-rose-400 m-0">Top Sell ({data.broker_code || brokerCode})</h2>
          </div>
          <div class="overflow-x-auto min-w-0">
            <table class="w-full text-right border-collapse font-mono text-xs">
              <thead>
                <tr class="text-[11px] text-slate-400 border-b border-white/5 bg-[#111827]/70">
                  <th class="py-2 px-2.5 text-left font-sans">Symbol</th>
                  <th class="py-2 px-2 text-center font-sans">Last 7D</th>
                  <th class="py-2 px-2 font-sans">S.Val</th>
                  <th class="py-2 px-2 font-sans">S.Lot</th>
                  <th class="py-2 px-2 font-sans">S.Freq</th>
                  <th class="py-2 px-2 font-sans">S.Avg</th>
                </tr>
              </thead>
              <tbody>
                {#each data.top_sellers as row}
                  {@const bars = row.last_7d_nets?.length ? row.last_7d_nets : [-(row.sell_val || 0)]}
                  {@const maxBar = Math.max(1, ...bars.map((v) => Math.abs(v)))}
                  <tr class="border-b border-white/[0.04] hover:bg-white/[0.03]">
                    <td class="py-2.5 px-2.5 text-left">
                      <button type="button" on:click={() => selectStock(row.symbol)} class="font-bold text-white hover:text-sky-300 cursor-pointer">
                        {row.symbol}
                      </button>
                    </td>
                    <td class="py-2.5 px-2">
                      <div class="inline-flex items-end justify-center gap-0.5 h-5">
                        {#each bars as b}
                          {@const h = Math.max(20, Math.round((Math.abs(b) / maxBar) * 100))}
                          <span
                            style="height: {h}%;"
                            class={`w-1.5 rounded-t ${b >= 0 ? 'bg-emerald-400' : 'bg-rose-400'}`}
                          ></span>
                        {/each}
                      </div>
                    </td>
                    <td class="py-2.5 px-2 text-rose-400">{formatCompactIdr(row.sell_val)}</td>
                    <td class="py-2.5 px-2 text-rose-400">{formatCompactLot(row.sell_lot)}</td>
                    <td class="py-2.5 px-2 text-rose-300">{row.sell_freq.toLocaleString('en-US')}</td>
                    <td class="py-2.5 px-2 text-rose-400">{formatAvgPrice(row.sell_avg)}</td>
                  </tr>
                {/each}
              </tbody>
            </table>
          </div>
        </div>
      </div>

    {:else}
      <div class="space-y-5">
        <div class="flex flex-wrap items-center gap-2">
          <span class="text-xs text-slate-400">Quick Ticker:</span>
          {#each quickTickers as qt}
            <button
              type="button"
              on:click={() => selectStock(qt)}
              class={`px-2.5 py-1 rounded text-xs font-mono font-bold cursor-pointer ${
                symbol === qt
                  ? 'bg-sky-500/20 text-sky-300 border border-sky-500/30'
                  : 'bg-[#0A0E17] text-slate-400 hover:text-white border border-white/5'
              }`}
            >
              {qt}
            </button>
          {/each}
        </div>

        {#if data.bandar_detector}
          {@const bd = data.bandar_detector}
          <div class="bg-[#0A0E17] border border-white/10 rounded-xl p-4 md:p-5 space-y-4">
            <div class="flex flex-wrap items-center justify-between gap-3">
              <div>
                <h2 class="text-sm font-bold text-white m-0">Bandar Detector — {symbol}</h2>
                <p class="text-[11px] text-slate-400 m-0">Konsentrasi Top Broker, Rasio BCR, & Aliran Dana Asing/Domestik</p>
              </div>
              <span class={`px-3 py-1 rounded-lg border text-xs font-bold ${statusBadgeColor(bd.overall_status)}`}>
                {bd.overall_status}
              </span>
            </div>

            <div class="grid grid-cols-2 sm:grid-cols-3 lg:grid-cols-6 gap-3 text-xs font-mono">
              <div class="bg-[#111827] border border-white/5 rounded-lg p-3">
                <div class="text-[11px] text-slate-400 font-sans">Top 1</div>
                <div class="font-bold text-white mt-0.5">{formatCompactIdr(bd.top_1_net)}</div>
                <div class="text-[10px] text-slate-400">{bd.top_1_status}</div>
              </div>
              <div class="bg-[#111827] border border-white/5 rounded-lg p-3">
                <div class="text-[11px] text-slate-400 font-sans">Top 3</div>
                <div class="font-bold text-white mt-0.5">{formatCompactIdr(bd.top_3_net)}</div>
                <div class="text-[10px] text-slate-400">{bd.top_3_status}</div>
              </div>
              <div class="bg-[#111827] border border-white/5 rounded-lg p-3">
                <div class="text-[11px] text-slate-400 font-sans">Top 5</div>
                <div class="font-bold text-white mt-0.5">{formatCompactIdr(bd.top_5_net)}</div>
                <div class="text-[10px] text-slate-400">{bd.top_5_status}</div>
              </div>
              <div class="bg-[#111827] border border-white/5 rounded-lg p-3">
                <div class="text-[11px] text-slate-400 font-sans">BCR Ratio</div>
                <div class="font-bold text-sky-300 mt-0.5">{bd.bcr_pct.toFixed(1)}%</div>
                <div class="text-[10px] text-slate-400">Buyer Concentration</div>
              </div>
              <div class="bg-[#111827] border border-white/5 rounded-lg p-3">
                <div class="text-[11px] text-slate-400 font-sans">Foreign Net</div>
                <div class={`font-bold mt-0.5 ${bd.foreign_net_val >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                  {formatCompactIdr(bd.foreign_net_val)}
                </div>
                <div class="text-[10px] text-slate-400">Broker Asing</div>
              </div>
              <div class="bg-[#111827] border border-white/5 rounded-lg p-3">
                <div class="text-[11px] text-slate-400 font-sans">Domestic Net</div>
                <div class={`font-bold mt-0.5 ${bd.domestic_net_val >= 0 ? 'text-emerald-400' : 'text-rose-400'}`}>
                  {formatCompactIdr(bd.domestic_net_val)}
                </div>
                <div class="text-[10px] text-slate-400">Lokal & BUMN</div>
              </div>
            </div>
          </div>
        {/if}

        <div class="grid grid-cols-1 lg:grid-cols-2 gap-5">
          <div class="bg-[#0A0E17] border border-white/10 rounded-xl p-4 min-w-0">
            <h3 class="text-xs font-bold text-emerald-400 mb-3 m-0">Top Broker Buyers ({symbol})</h3>
            <div class="overflow-x-auto min-w-0">
              <table class="w-full text-right border-collapse font-mono text-xs">
                <thead>
                  <tr class="text-[11px] text-slate-400 border-b border-white/5">
                    <th class="py-2 px-2 text-left font-sans">Broker</th>
                    <th class="py-2 px-2 text-left font-sans">Group</th>
                    <th class="py-2 px-2 font-sans">B.Val</th>
                    <th class="py-2 px-2 font-sans">B.Lot</th>
                    <th class="py-2 px-2 font-sans">B.Avg</th>
                  </tr>
                </thead>
                <tbody>
                  {#each data.top_buyers as row}
                    <tr class="border-b border-white/[0.04] hover:bg-white/[0.03]">
                      <td class="py-2 px-2 text-left">
                        <button type="button" on:click={() => selectBroker(row.broker_code)} class="font-bold text-sky-300 hover:text-white cursor-pointer">
                          {row.broker_code}
                        </button>
                      </td>
                      <td class="py-2 px-2 text-left text-slate-400 font-sans text-[11px]">{row.broker_group}</td>
                      <td class="py-2 px-2 text-emerald-400">{formatCompactIdr(row.buy_val)}</td>
                      <td class="py-2 px-2 text-emerald-400">{formatCompactLot(row.buy_lot)}</td>
                      <td class="py-2 px-2 text-emerald-300">{formatAvgPrice(row.buy_avg)}</td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          </div>

          <div class="bg-[#0A0E17] border border-white/10 rounded-xl p-4 min-w-0">
            <h3 class="text-xs font-bold text-rose-400 mb-3 m-0">Top Broker Sellers ({symbol})</h3>
            <div class="overflow-x-auto min-w-0">
              <table class="w-full text-right border-collapse font-mono text-xs">
                <thead>
                  <tr class="text-[11px] text-slate-400 border-b border-white/5">
                    <th class="py-2 px-2 text-left font-sans">Broker</th>
                    <th class="py-2 px-2 text-left font-sans">Group</th>
                    <th class="py-2 px-2 font-sans">S.Val</th>
                    <th class="py-2 px-2 font-sans">S.Lot</th>
                    <th class="py-2 px-2 font-sans">S.Avg</th>
                  </tr>
                </thead>
                <tbody>
                  {#each data.top_sellers as row}
                    <tr class="border-b border-white/[0.04] hover:bg-white/[0.03]">
                      <td class="py-2 px-2 text-left">
                        <button type="button" on:click={() => selectBroker(row.broker_code)} class="font-bold text-sky-300 hover:text-white cursor-pointer">
                          {row.broker_code}
                        </button>
                      </td>
                      <td class="py-2 px-2 text-left text-slate-400 font-sans text-[11px]">{row.broker_group}</td>
                      <td class="py-2 px-2 text-rose-400">{formatCompactIdr(row.sell_val)}</td>
                      <td class="py-2 px-2 text-rose-400">{formatCompactLot(row.sell_lot)}</td>
                      <td class="py-2 px-2 text-rose-300">{formatAvgPrice(row.sell_avg)}</td>
                    </tr>
                  {/each}
                </tbody>
              </table>
            </div>
          </div>
        </div>
      </div>
    {/if}

    <!-- Plain-Text AI Mentor Flow Interpretation -->
    {#if data.ai_narrative}
      <div class="bg-[#0A0E17] border border-white/5 rounded-xl p-4 md:p-5 text-xs text-slate-200 leading-relaxed whitespace-pre-line">
        {data.ai_narrative}
      </div>
    {/if}
  {/if}

  <!-- Save Snapshot Modal -->
  {#if showSaveModal}
    <div class="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
      <div class="bg-[#0A0E17] border border-white/10 rounded-xl w-full max-w-md p-5 space-y-4 shadow-2xl">
        <div class="flex items-center justify-between">
          <h3 class="text-sm font-bold text-white m-0">Simpan Snapshot Analisis Broker</h3>
          <button type="button" on:click={() => (showSaveModal = false)} class="text-slate-400 hover:text-white cursor-pointer">
            <X size={16} />
          </button>
        </div>
        <div class="space-y-3 text-xs">
          <div>
            <label for="save-title" class="block text-slate-300 mb-1">Judul Snapshot</label>
            <input
              id="save-title"
              type="text"
              bind:value={saveTitle}
              class="w-full bg-[#111827] border border-white/10 rounded-lg px-3 py-2 text-white focus:outline-none focus:border-sky-400"
            />
          </div>
          <div>
            <label for="save-notes" class="block text-slate-300 mb-1">Catatan (Opsional)</label>
            <textarea
              id="save-notes"
              rows="3"
              bind:value={saveNotes}
              placeholder="Contoh: XL akumulasi BUMI di bawah harga terakhir..."
              class="w-full bg-[#111827] border border-white/10 rounded-lg px-3 py-2 text-white focus:outline-none focus:border-sky-400"
            ></textarea>
          </div>
        </div>
        <div class="flex justify-end gap-2">
          <button type="button" on:click={() => (showSaveModal = false)} class="px-4 py-2 rounded-lg text-xs text-slate-300 hover:text-white cursor-pointer">
            Batal
          </button>
          <button
            type="button"
            disabled={saving}
            on:click={handleSaveSnapshot}
            class="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-bold bg-emerald-600 hover:bg-emerald-500 text-white cursor-pointer disabled:opacity-50"
          >
            <Check size={14} />
            <span>{saving ? 'Menyimpan...' : 'Simpan'}</span>
          </button>
        </div>
      </div>
    </div>
  {/if}

  <!-- Import CSV / JSON Modal -->
  {#if showImportModal}
    <div class="fixed inset-0 z-50 bg-black/70 backdrop-blur-sm flex items-center justify-center p-4">
      <div class="bg-[#0A0E17] border border-white/10 rounded-xl w-full max-w-lg p-5 space-y-4 shadow-2xl">
        <div class="flex items-center justify-between">
          <h3 class="text-sm font-bold text-white m-0">Import Snapshot Broker Summary (CSV / JSON)</h3>
          <button type="button" on:click={() => (showImportModal = false)} class="text-slate-400 hover:text-white cursor-pointer">
            <X size={16} />
          </button>
        </div>

        <div class="space-y-3 text-xs">
          <div class="flex flex-wrap items-center justify-between gap-2">
            <div class="inline-flex rounded-lg bg-[#111827] border border-white/10 p-0.5">
              <button
                type="button"
                on:click={() => (importFormat = 'csv')}
                class={`px-3 py-1 rounded text-xs font-semibold cursor-pointer ${importFormat === 'csv' ? 'bg-sky-500/20 text-sky-300' : 'text-slate-400'}`}
              >
                CSV
              </button>
              <button
                type="button"
                on:click={() => (importFormat = 'json')}
                class={`px-3 py-1 rounded text-xs font-semibold cursor-pointer ${importFormat === 'json' ? 'bg-sky-500/20 text-sky-300' : 'text-slate-400'}`}
              >
                JSON
              </button>
            </div>
            <label class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-lg bg-[#111827] border border-white/10 text-slate-200 hover:text-white cursor-pointer">
              <UploadSimple size={14} />
              <span>Pilih File (.csv / .json)</span>
              <input type="file" accept=".csv,.json" on:change={handleImportFileUpload} class="hidden" />
            </label>
          </div>

          <textarea
            rows="6"
            bind:value={importContent}
            placeholder="symbol,broker_code,buy_val,buy_lot,buy_freq,buy_avg,sell_val,sell_lot,sell_freq,sell_avg&#10;BUMI,XL,18.4B,1.2M,8232,148,0,0,0,0"
            class="w-full bg-[#111827] border border-white/10 rounded-lg p-3 font-mono text-[11px] text-slate-200 focus:outline-none focus:border-sky-400"
          ></textarea>

          {#if importError}
            <p class="text-rose-400 m-0">{importError}</p>
          {/if}
        </div>

        <div class="flex justify-end gap-2">
          <button type="button" on:click={() => (showImportModal = false)} class="px-4 py-2 rounded-lg text-xs text-slate-300 hover:text-white cursor-pointer">
            Batal
          </button>
          <button
            type="button"
            disabled={importing}
            on:click={handleImportSubmit}
            class="inline-flex items-center gap-1.5 px-4 py-2 rounded-lg text-xs font-bold bg-emerald-600 hover:bg-emerald-500 text-white cursor-pointer disabled:opacity-50"
          >
            <Check size={14} />
            <span>{importing ? 'Mengimpor...' : 'Impor Data'}</span>
          </button>
        </div>
      </div>
    </div>
  {/if}
</section>
