<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';

  onMount(() => {
    goto('/market-system?market=all', { replaceState: true });
  });
</script>

<svelte:head>
  <title>Pusat Intelijen Makro dan Komoditas - IDX Intel AI</title>
</svelte:head>

<div class="min-h-screen bg-[#06090F] text-white flex items-center justify-center font-inter">
  <div class="text-center text-xs text-slate-400">
    <span>Mengarahkan ke Pusat Intelijen Makro dan Komoditas...</span>
  </div>
</div>
