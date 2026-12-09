<script lang="ts">
  import { onMount } from 'svelte';
  import { language } from '../../lib/i18n';
  import { apiFetchSWR, getSyncCache } from '../../services/apiClient';
  import DashboardNavbar from '../../components/layout/DashboardNavbar.svelte';
  import Footer from '../../components/layout/Footer.svelte';
  import GlobalLayoutDrawer from '../../components/layout/GlobalLayoutDrawer.svelte';
  import FloatingTanyaAI from '../../components/common/FloatingTanyaAI.svelte';
  import CategorizedNewsSummarySection from '../../components/stocks/CategorizedNewsSummarySection.svelte';
  import { ArrowLeft, ArrowsClockwise } from 'phosphor-svelte';
  import { layoutPrefs } from '../../lib/stores/layoutPreferences';

  let digests: any[] = [];
  let isLoading: boolean = true;
  let isRefreshing: boolean = false;

  async function loadNewsDigests(force: boolean = false) {
    if (!force) {
      const cached = getSyncCache<any>('/api/v1/macro/advisor');
      if (cached && Array.isArray(cached.categorized_news_digests)) {
        digests = cached.categorized_news_digests;
        isLoading = false;
      }
    }

    if (force) isRefreshing = true;
    else if (digests.length === 0) isLoading = true;

    try {
      const url = force ? '/api/v1/macro/advisor?force_refresh=true' : '/api/v1/macro/advisor';
      const res = await apiFetchSWR<any>(url, { forceRefresh: force });
      if (res && Array.isArray(res.categorized_news_digests)) {
        digests = res.categorized_news_digests;
      }
    } catch {
      // Shared feeds inside CategorizedNewsSummarySection remain functional even if advisor cache is cold
    } finally {
      isLoading = false;
      isRefreshing = false;
    }
  }

  onMount(() => {
    loadNewsDigests(false);
  });
</script>

<svelte:head>
  <title>{$language === 'en' ? 'Market News & Analysis' : 'Berita & Analisis Pasar'} - IDX & US Intel AI</title>
</svelte:head>

<div class="min-h-screen bg-[#06090F] text-white flex flex-col tv-terminal">
  <DashboardNavbar currentMarket="home" />

  <main class="flex-1 max-w-[1400px] w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8 space-y-5">
    <div class="flex items-center justify-between gap-3">
      <a
        href="/market-system?market=home"
        aria-label={$language === 'en' ? 'Back to Home' : 'Kembali ke Home'}
        title={$language === 'en' ? 'Back to Home' : 'Kembali ke Home'}
        class="w-9 h-9 rounded flex items-center justify-center bg-[#0A0E17] hover:bg-slate-800 border border-white/10 text-slate-200 hover:text-white transition-colors cursor-pointer"
      >
        <ArrowLeft size={16} />
      </a>

      <div class="flex items-center gap-2">
        <GlobalLayoutDrawer showAssetColumns={false} showNewsColumns={true} buttonClass="w-9 h-9" />

        <button
          type="button"
          on:click={() => loadNewsDigests(true)}
          disabled={isRefreshing}
          aria-label={$language === 'en' ? 'Refresh Data' : 'Segarkan Data'}
          title={$language === 'en' ? 'Refresh Data' : 'Segarkan Data'}
          class="w-8 h-8 rounded flex items-center justify-center bg-slate-900/90 text-slate-300 hover:text-white hover:bg-slate-800 border border-white/10 transition-all cursor-pointer disabled:opacity-50"
        >
          <ArrowsClockwise size={15} class={isRefreshing ? 'animate-spin text-emerald-400' : ''} />
        </button>
      </div>
    </div>

    <CategorizedNewsSummarySection
      digests={digests}
      isLoading={isLoading}
      gridColumns={$layoutPrefs.newsColumns}
      compact={$layoutPrefs.compact}
      embeddedMode={false}
    />
  </main>

  <FloatingTanyaAI />
  <Footer />
</div>
