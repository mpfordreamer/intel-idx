<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { t } from '../../lib/i18n';
  import { MARKET_ROUTE_BY_TYPE } from '../../utils/marketRoutes';

  onMount(() => {
    void goto(MARKET_ROUTE_BY_TYPE.home, { replaceState: true });
  });
</script>

<div class="min-h-screen bg-[#090D16] flex items-center justify-center text-xs font-mono text-slate-400">
  {$t("terminal.redirecting")}
</div>
