<script lang="ts">
  import MarketTerminalView from '../../../components/markets/MarketTerminalView.svelte';
  import type { MarketType } from '../../../models/stockGrid.types';

  export let data: { market: MarketType };
</script>

<MarketTerminalView initialMarket={data.market} />
