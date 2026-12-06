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

<div class="min-h-screen bg-[#090D16] text-white flex flex-col font-inter">
  <DashboardNavbar currentMarket="idx" />

  <main class="flex-1 max-w-[1400px] w-full mx-auto px-4 md:px-8 py-6 md:py-10">
    <div class="mb-6 flex items-center justify-between gap-3">
      <a
        href="/market-system?market=idx"
        class="inline-flex items-center gap-1.5 px-3.5 py-1.5 rounded bg-slate-900/80 hover:bg-slate-800 border border-slate-800 text-xs font-semibold text-slate-300 hover:text-white transition-all no-underline shadow-sm"
      >
        <CaretLeft size={14} class="text-sky-400" />
        <span>{$language === 'en' ? 'Back to IDX Market Intelligence' : 'Kembali ke Pasar IDX (BEI)'}</span>
      </a>

      <GlobalLayoutDrawer showAssetColumns={true} showNewsColumns={false} />
    </div>

    <BrokerAnalysisSuite />
  </main>

  <FloatingTanyaAI />
  <Footer />
</div>
