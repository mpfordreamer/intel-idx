<script lang="ts">
  import { onMount } from "svelte";
  import { goto } from "$app/navigation";
  import Navbar from "../components/layout/Navbar.svelte";
  import Footer from "../components/layout/Footer.svelte";
  import HeroSection from "../components/home/HeroSection.svelte";
  import AnalyzedMarketsMarquee from "../components/home/AnalyzedMarketsMarquee.svelte";
  import ProblemTimeline from "../components/home/ProblemTimeline.svelte";
  import FilterSection from "../components/home/FilterSection.svelte";
  import DeliverablesSection from "../components/home/DeliverablesSection.svelte";
  import WarrenBuffettQuoteSection from "../components/home/WarrenBuffettQuoteSection.svelte";
  import PricingSection from "../components/home/PricingSection.svelte";
  import ArticleGuidesSection from "../components/home/ArticleGuidesSection.svelte";
  import FaqAccordion from "../components/home/FaqAccordion.svelte";

  let showLanding = false;

  onMount(() => {
    const params = new URLSearchParams(window.location.search);
    if (params.get("landing") === "1" || Boolean(window.location.hash)) {
      showLanding = true;
      return;
    }
    goto("/market-system?market=home", { replaceState: true });
  });
</script>

{#if showLanding}

<main class="min-h-screen flex flex-col bg-[#090D16]">
  <Navbar />

  <!-- Hero Section -->
  <HeroSection />

  <!-- Infinite Marquee: What Market Intel Terminal Analyzes -->
  <AnalyzedMarketsMarquee />

  <!-- Problem Timeline Section -->
  <ProblemTimeline />

  <!-- Filter Section -->
  <FilterSection />

  <!-- Deliverables Section -->
  <DeliverablesSection />

  <!-- Warren Buffett Quote Section (MindRisk Pattern) -->
  <WarrenBuffettQuoteSection />

  <!-- Pricing Section -->
  <PricingSection />

  <!-- Exclusive Articles & Guides Section (MindRisk Pattern) -->
  <ArticleGuidesSection />

  <!-- FAQ Section -->
  <FaqAccordion />

  <!-- Footer -->
  <Footer />
</main>
{/if}
