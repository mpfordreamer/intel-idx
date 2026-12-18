<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';
  import { page } from '$app/stores';
  import { t } from '../../lib/i18n';
  import { resolveEnterpriseMarketPath } from '../../utils/marketRoutes';

  onMount(() => {
    const marketParam = $page?.url?.searchParams?.get('market');
    void goto(resolveEnterpriseMarketPath(marketParam), { replaceState: true });
  });
</script>

<div class="min-h-screen bg-[#090D16] flex items-center justify-center text-xs font-mono text-slate-400">
  {$t("terminal.redirecting")}
</div>
