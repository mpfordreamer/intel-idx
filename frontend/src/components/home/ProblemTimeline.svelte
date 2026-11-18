<script lang="ts">
  import { t } from '../../lib/i18n';
  import { reveal } from '../../lib/actions/reveal';

  const problems = [
    {
      img: "/assets/terlambat-1.webp",
      titleKey: "prob.1.title",
      desc1Key: "prob.1.desc1",
      desc2Key: "prob.1.desc2",
    },
    {
      img: "/assets/fomo-2.webp",
      titleKey: "prob.2.title",
      desc1Key: "prob.2.desc1",
      desc2Key: "prob.2.desc2",
    },
    {
      img: "/assets/manual-dokumen-3.webp",
      titleKey: "prob.3.title",
      desc1Key: "prob.3.desc1",
      desc2Key: "prob.3.desc2",
    },
    {
      img: "/assets/no-real-time-4.webp",
      titleKey: "prob.4.title",
      desc1Key: "prob.4.desc1",
      desc2Key: "prob.4.desc2",
    },
  ];
</script>

<section class="problem-section" id="problem">
  <div class="text-center max-w-3xl mx-auto mb-12">
    <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full border border-emerald-500/30 bg-emerald-500/10 text-emerald-400 text-xs font-semibold tracking-widest uppercase mb-4" use:reveal={{ delay: 100 }}>
      {$t("prob.badge")}
    </div>
    <h2 class="text-3xl md:text-5xl font-extrabold tracking-tight text-white mb-4 font-outfit" use:reveal={{ delay: 200 }}>
      {$t("prob.title")}
    </h2>
  </div>
  <div class="problem-timeline">
    {#each problems as prob, idx}
      <div class="problem-module-item" use:reveal={{ delay: 150 + idx * 120 }}>
        <div class="problem-media-card">
          <img src={prob.img} alt={$t(prob.titleKey)} loading="lazy" />
          <div class="problem-media-overlay"></div>
        </div>
        <div class="problem-timeline-col">
          <div class="problem-timeline-track">
            <div class="timeline-v-icon">✓</div>
            <div class="timeline-vertical-line"></div>
          </div>
          <div class="problem-text-body">
            <h3 class="problem-item-title">{$t(prob.titleKey)}</h3>
            <p class="problem-desc-p1">{$t(prob.desc1Key)}</p>
            <p class="problem-desc-p2">{$t(prob.desc2Key)}</p>
          </div>
        </div>
      </div>
    {/each}
  </div>
</section>

