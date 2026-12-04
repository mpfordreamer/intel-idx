<script lang="ts">
  import { onMount } from 'svelte';
  import { goto } from '$app/navigation';

  onMount(() => {
    goto('/market-system?market=home', { replaceState: true });
  });
</script>

