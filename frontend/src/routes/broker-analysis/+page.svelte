<script lang="ts">
  import DashboardNavbar from '../../components/layout/DashboardNavbar.svelte';
  import Footer from '../../components/layout/Footer.svelte';
  import GlobalLayoutDrawer from '../../components/layout/GlobalLayoutDrawer.svelte';
  import BrokerAnalysisSuite from '../../components/stocks/BrokerAnalysisSuite.svelte';
  import FloatingTanyaAI from '../../components/common/FloatingTanyaAI.svelte';
  import { CaretLeft } from 'phosphor-svelte';
  import { language } from '../../lib/i18n';
</script>

<svelte:head>
  <title>IDX Broker Analysis Suite - IDX & US Intel AI</title>
</svelte:head>

<div class="min-h-screen bg-[#090D16] text-white flex flex-col tv-terminal">
  <DashboardNavbar currentMarket="idx" />

  <main class="flex-1 max-w-[1400px] w-full mx-auto px-4 sm:px-6 lg:px-8 py-6 md:py-8">
    <div class="mb-6 flex items-center justify-between gap-3">
      <a
        href="/market-system?market=idx"
        class="inline-flex items-center gap-2 px-3.5 py-2 rounded-lg bg-slate-900/80 hover:bg-slate-800 border border-slate-800 text-sm font-semibold text-slate-300 hover:text-white transition-all no-underline shadow-sm"
      >
        <CaretLeft size={15} class="text-sky-400" />
        <span>{$language === 'en' ? 'Back to IDX Market' : 'Kembali ke Pasar IDX'}</span>
      </a>

      <GlobalLayoutDrawer showAssetColumns={true} showNewsColumns={false} />
    </div>

    <BrokerAnalysisSuite />
  </main>

  <FloatingTanyaAI />
  <Footer />
</div>
