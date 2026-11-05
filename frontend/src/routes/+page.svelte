<script lang="ts">
  import Navbar from '../components/layout/Navbar.svelte';
  import Footer from '../components/layout/Footer.svelte';
  import HeroSection from '../components/home/HeroSection.svelte';
  import ProblemTimeline from '../components/home/ProblemTimeline.svelte';
  import FilterSection from '../components/home/FilterSection.svelte';
  import DeliverablesSection from '../components/home/DeliverablesSection.svelte';
  import PricingSection from '../components/home/PricingSection.svelte';
  import FaqAccordion from '../components/home/FaqAccordion.svelte';
</script>

<main class="min-h-screen flex flex-col bg-[#090D16]">
  <Navbar />

  <!-- Hero Section -->
  <HeroSection />

  <!-- Problem Timeline Section -->
  <ProblemTimeline />

  <!-- Filter Section -->
  <FilterSection />

  <!-- Deliverables Section -->
  <DeliverablesSection />

  <!-- Pricing Section -->
  <PricingSection />

  <!-- FAQ Section -->
  <FaqAccordion />

  <!-- Footer -->
  <Footer />
</main>

