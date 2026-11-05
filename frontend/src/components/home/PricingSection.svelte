<script lang="ts">
  import { t } from '../../lib/i18n';
  import { CheckCircle } from 'phosphor-svelte';
  import { reveal } from '../../lib/actions/reveal';
</script>

<section class="pricing-section" id="pricing">
  <h2 class="section-title" use:reveal={{ delay: 100 }}>{$t("price.title")}</h2>
  <div class="pricing-card" use:reveal={{ delay: 250 }}>
    <div class="pricing-badge">{$t("price.badge")}</div>
    <div class="pricing-price">
      <span class="strikethrough">{$t("price.normal")}</span>
      <span class="free-price">{$t("price.free")}</span>{" "}
      <span class="free-tag">{$t("price.free.tag")}</span>
    </div>
    <ul class="pricing-features">
      <li>
        <CheckCircle size={22} weight="fill" />
        <span>{$t("price.check.1")}</span>
      </li>
      <li>
        <CheckCircle size={22} weight="fill" />
        <span>{$t("price.check.2")}</span>
      </li>
      <li>
        <CheckCircle size={22} weight="fill" />
        <span>{$t("price.check.3")}</span>
      </li>
      <li>
        <CheckCircle size={22} weight="fill" />
        <span>{$t("price.check.4")}</span>
      </li>
    </ul>
    <a href="/connect" class="btn-patriot btn-block">
      {$t("price.btn")}
    </a>
  </div>
</section>

