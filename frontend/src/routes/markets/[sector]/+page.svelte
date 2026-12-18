<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { t } from '../../../lib/i18n';
  import { resolveEnterpriseMarketPath } from '../../../utils/marketRoutes';
  import type { MarketType } from '../../../models/stockGrid.types';

  export let data: { market: MarketType };

  onMount(() => {
    void goto(resolveEnterpriseMarketPath(data.market), { replaceState: true });
  });
</script>

<div class="min-h-screen bg-[#090D16] flex items-center justify-center text-xs font-mono text-slate-400">
  {$t("terminal.redirecting")}
</div>
