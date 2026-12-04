<script lang="ts">
  import { onMount } from 'svelte';
  import Footer from '../../components/layout/Footer.svelte';
  import { apiFetch, resolveApiUrl } from '../../services/apiClient';
  import {
    BookOpen,
    ShieldCheck,
    FileText,
    Lightning,
    CaretLeft,
    Globe,
    Sparkle,
    Copy,
    Check,
    Key,
    Trash,
    CheckCircle,
    WhatsappLogo
  } from 'phosphor-svelte';
  import { language, toggleLanguage } from '../../lib/i18n';

  interface ApiKeyRecord {
    id: number;
    name: string;
    key_prefix: string;
    scopes: string[];
    rate_limit_rpm: number;
    request_count: number;
    is_active: boolean;
    created_at: string | null;
    last_used_at: string | null;
    api_key?: string;
  }

  let activeSection = 'overview';
  let selectedEnv: 'public' | 'local' = 'public';
  let copiedSnippet: string | null = null;

  const PUBLIC_SERVER_ORIGIN = 'http://43.156.248.9:8045';
  const LOCAL_SERVER_ORIGIN = 'http://localhost:8045';

  $: activeOrigin = selectedEnv === 'public' ? PUBLIC_SERVER_ORIGIN : LOCAL_SERVER_ORIGIN;
  $: activeBaseUrl = `${activeOrigin}/api/v1`;
  $: wsBaseUrl = activeOrigin.replace(/^http/, 'ws');

  // Self-service API Key portal state
  let keyNameInput = '';
  let isCreatingKey = false;
  let keyErrorMsg: string | null = null;
  let newlyCreatedKey: ApiKeyRecord | null = null;
  let activeKeyForSnippets = 'idx_live_your_generated_key';
  let keyList: ApiKeyRecord[] = [];
  let isLoadingKeys = false;
  let verifyResult: string | null = null;
  let isVerifyingKey = false;

  // Per-endpoint code console tab state
  let advisorTab: 'curl' | 'python' | 'node' | 'json' = 'curl';
  let chartsTab: 'curl' | 'python' | 'node' | 'json' = 'curl';
  let macroTab: 'curl' | 'python' | 'node' | 'json' = 'curl';
  let assetsTab: 'curl' | 'python' | 'node' | 'json' = 'curl';
  let newsTab: 'curl' | 'python' | 'node' | 'json' = 'curl';
  let chatTab: 'curl' | 'python' | 'node' | 'json' = 'curl';

  function scrollTo(id: string) {
    activeSection = id;
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  async function copyText(text: string, id: string) {
    if (typeof navigator !== 'undefined' && navigator.clipboard) {
      try {
        await navigator.clipboard.writeText(text);
        copiedSnippet = id;
        setTimeout(() => {
          if (copiedSnippet === id) copiedSnippet = null;
        }, 2000);
      } catch (err) {
        console.error('Copy failed:', err);
      }
    }
  }

  async function fetchApiKeys() {
    isLoadingKeys = true;
    try {
      const res = await apiFetch<{ status: string; keys: ApiKeyRecord[] }>('/api/v1/developer/keys');
      keyList = Array.isArray(res?.keys) ? res.keys : [];
    } catch {
      keyList = [];
    } finally {
      isLoadingKeys = false;
    }
  }

  async function handleCreateApiKey() {
    if (isCreatingKey) return;
    isCreatingKey = true;
    keyErrorMsg = null;
    verifyResult = null;
    try {
      const label = keyNameInput.trim() || 'Public API Client';
      const res = await apiFetch<{ status: string; key: ApiKeyRecord }>('/api/v1/developer/keys', {
        method: 'POST',
        body: JSON.stringify({ name: label }),
      });
      if (res?.key?.api_key) {
        newlyCreatedKey = res.key;
        activeKeyForSnippets = res.key.api_key;
        keyNameInput = '';
        await fetchApiKeys();
      } else {
        throw new Error('Unexpected response creating API key');
      }
    } catch (err: unknown) {
      keyErrorMsg = err instanceof Error ? err.message : 'Unable to create API key';
    } finally {
      isCreatingKey = false;
    }
  }

  async function handleRevokeKey(id: number) {
    try {
      await apiFetch(`/api/v1/developer/keys/${id}`, { method: 'DELETE' });
      await fetchApiKeys();
    } catch (err: unknown) {
      keyErrorMsg = err instanceof Error ? err.message : 'Failed to revoke key';
    }
  }

  async function handleVerifyCurrentKey() {
    if (!newlyCreatedKey?.api_key || isVerifyingKey) return;
    isVerifyingKey = true;
    verifyResult = null;
    try {
      const res = await fetch(resolveApiUrl('/api/v1/developer/verify'), {
        headers: { Authorization: `Bearer ${newlyCreatedKey.api_key}` },
      });
      const data = await res.json();
      if (!res.ok) {
        verifyResult = data?.detail || `HTTP ${res.status}`;
      } else {
        verifyResult = `OK · Remaining quota: ${data.remaining}/${data.limit} req/min`;
        await fetchApiKeys();
      }
    } catch {
      verifyResult = 'Verification request failed';
    } finally {
      isVerifyingKey = false;
    }
  }

  onMount(() => {
    fetchApiKeys();
  });

  $: snippets = {
    advisor: {
      curl: `curl -X GET "${activeBaseUrl}/macro/advisor" \\\n  -H "Authorization: Bearer ${activeKeyForSnippets}"`,
      python: `import requests\n\nres = requests.get(\n    "${activeBaseUrl}/macro/advisor",\n    headers={"Authorization": "Bearer ${activeKeyForSnippets}"}\n)\nprint(res.json()["primary_focus_decision"])`,
      node: `const res = await fetch("${activeBaseUrl}/macro/advisor", {\n  headers: { Authorization: "Bearer ${activeKeyForSnippets}" }\n});\nconst data = await res.json();\nconsole.log(data.primary_focus_decision, data.sub_agent_reports);`,
      json: `{\n  "schema_version": 6,\n  "status": "ok",\n  "primary_focus_decision": {\n    "priority_1_group_decision": { "chosen_group": "ASSETS" },\n    "priority_2_subclass_selection": {\n      "chosen_asset_class": "GOLD_SILVER",\n      "chosen_action": "ACCUMULATION",\n      "chosen_score": 68,\n      "chosen_horizon": "LONG_TERM"\n    }\n  },\n  "sub_agent_reports": [ ... ],\n  "categorized_news_digests": [ ... ]\n}`,
    },
    charts: {
      curl: `curl -X GET "${activeBaseUrl}/macro/charts/IHSG?timeframe=1D&interval=5m" \\\n  -H "Authorization: Bearer ${activeKeyForSnippets}"`,
      python: `import requests\n\nbarometer = requests.get("${activeBaseUrl}/macro/barometer", headers={"Authorization": "Bearer ${activeKeyForSnippets}"}).json()\nohlcv = requests.get("${activeBaseUrl}/macro/charts/XAU?timeframe=1W&interval=1h", headers={"Authorization": "Bearer ${activeKeyForSnippets}"}).json()\nprint(barometer["barometer"], len(ohlcv["candles"]))`,
      node: `const res = await fetch("${activeBaseUrl}/macro/charts/SPX?timeframe=1M&interval=1D", {\n  headers: { Authorization: "Bearer ${activeKeyForSnippets}" }\n});\nconsole.log(await res.json());`,
      json: `{\n  "ticker": "IHSG",\n  "timeframe": "1D",\n  "interval": "5m",\n  "currency": "IDR",\n  "points": [7120.4, 7124.1, 7131.8],\n  "candles": [\n    { "time": 1796184000, "open": 7120.4, "high": 7135.0, "low": 7118.2, "close": 7131.8, "volume": 0 }\n  ]\n}`,
    },
    macro: {
      curl: `curl -X GET "${activeBaseUrl}/idx/macro-subagent" \\\n  -H "Authorization: Bearer ${activeKeyForSnippets}"`,
      python: `import requests\n\nidx_macro = requests.get("${activeBaseUrl}/idx/macro-subagent", headers={"Authorization": "Bearer ${activeKeyForSnippets}"}).json()\nus_macro = requests.get("${activeBaseUrl}/us/macro-subagent", headers={"Authorization": "Bearer ${activeKeyForSnippets}"}).json()\nprint(idx_macro["stance_badge"], us_macro["stance_badge"])`,
      node: `const [idxRes, usRes] = await Promise.all([\n  fetch("${activeBaseUrl}/idx/macro-subagent", { headers: { Authorization: "Bearer ${activeKeyForSnippets}" } }),\n  fetch("${activeBaseUrl}/us/macro-subagent", { headers: { Authorization: "Bearer ${activeKeyForSnippets}" } })\n]);\nconsole.log(await idxRes.json(), await usRes.json());`,
      json: `{\n  "composite_macro_score": 52,\n  "stance_badge": "NEUTRAL",\n  "variables": [\n    { "variable_name_en": "GDP Annual Growth", "raw_display": "5.47% YoY" },\n    { "variable_name_en": "Policy Rate BI-Rate", "raw_display": "6.00%" }\n  ]\n}`,
    },
    assets: {
      curl: `curl -X GET "${activeBaseUrl}/xau" \\\n  -H "Authorization: Bearer ${activeKeyForSnippets}"`,
      python: `import requests\n\ngold = requests.get("${activeBaseUrl}/xau", headers={"Authorization": "Bearer ${activeKeyForSnippets}"}).json()\nbtc = requests.get("${activeBaseUrl}/btc", headers={"Authorization": "Bearer ${activeKeyForSnippets}"}).json()\nidx = requests.get("${activeBaseUrl}/idx/stocks/BBCA", headers={"Authorization": "Bearer ${activeKeyForSnippets}"}).json()\nprint(gold, btc, idx["recommendation"])`,
      node: `const res = await fetch("${activeBaseUrl}/macro/stocks/browse?market=idx&limit=24", {\n  headers: { Authorization: "Bearer ${activeKeyForSnippets}" }\n});\nconsole.log(await res.json());`,
      json: `{\n  "spot_price_usd": 2742.5,\n  "change_24h_pct": 0.42,\n  "us_10y_tips_real_yield_pct": 1.85,\n  "dxy_dollar_index": 103.4,\n  "safe_haven_regime": "BULLISH_SAFE_HAVEN",\n  "recommendation": "ACCUMULATION"\n}`,
    },
    news: {
      curl: `curl -X GET "${activeBaseUrl}/news/feed?market=macro&limit=20" \\\n  -H "Authorization: Bearer ${activeKeyForSnippets}"`,
      python: `import requests\n\nnews = requests.get("${activeBaseUrl}/news/feed?market=idx&limit=20", headers={"Authorization": "Bearer ${activeKeyForSnippets}"}).json()\nevents = requests.get("${activeBaseUrl}/events", headers={"Authorization": "Bearer ${activeKeyForSnippets}"}).json()\nprint(len(news.get("data", [])), len(events.get("data", [])))`,
      node: `const res = await fetch("${activeBaseUrl}/news/calendar?impact=3&country=USD", {\n  headers: { Authorization: "Bearer ${activeKeyForSnippets}" }\n});\nconsole.log(await res.json());`,
      json: `{\n  "status": "success",\n  "market": "macro",\n  "data": [\n    {\n      "title": "FOMC Holds Policy Rate Steady Ahead of CPI Release",\n      "source": "Market Wire",\n      "impact": "High"\n    }\n  ]\n}`,
    },
    chat: {
      curl: `curl -X POST "${activeBaseUrl}/ai/chat" \\\n  -H "Authorization: Bearer ${activeKeyForSnippets}" \\\n  -H "Content-Type: application/json" \\\n  -d '{"message": "Ringkas prospek IHSG dan Emas hari ini", "persona": "AUTO_HERMES", "engine": "auto", "scope": "market"}'`,
      python: `import requests\n\nres = requests.post(\n    "${activeBaseUrl}/ai/chat",\n    headers={"Authorization": "Bearer ${activeKeyForSnippets}", "Content-Type": "application/json"},\n    json={"message": "Ringkas prospek IHSG dan Emas hari ini", "persona": "AUTO_HERMES", "engine": "auto", "scope": "market"}\n)\nprint(res.json()["reply"])`,
      node: `const res = await fetch("${activeBaseUrl}/ai/chat", {\n  method: "POST",\n  headers: { Authorization: "Bearer ${activeKeyForSnippets}", "Content-Type": "application/json" },\n  body: JSON.stringify({ message: "Ringkas prospek IHSG dan Emas hari ini", persona: "AUTO_HERMES", engine: "auto", scope: "market" })\n});\nconsole.log(await res.json());`,
      json: `{\n  "success": true,\n  "status": "success",\n  "persona": "AUTO_HERMES",\n  "routed_persona": "VETERAN_TRADER",\n  "engine": "hermes-agent",\n  "reply": "..."\n}`,
    },
  };
</script>

<svelte:head>
  <title>Public API Documentation & Developer Keys - Market Intel Terminal</title>
  <meta
    name="description"
    content="Official Public REST & WebSocket API Documentation for Market Intel Terminal: Multi-Asset AI Advisor, OHLCV charts, IDX & US macro, Gold/BTC, News, and self-service API Key management."
  />
</svelte:head>

<div class="min-h-screen bg-[#090D16] text-white flex flex-col font-inter">
  <header class="sticky top-0 z-50 backdrop-blur-md bg-[#090D16]/95 border-b border-white/5 px-4 md:px-8 py-3.5">
    <div class="max-w-7xl w-full mx-auto flex items-center justify-between gap-4">
      <div class="flex items-center gap-3">
        <button
          on:click={() => {
            if (typeof window !== 'undefined' && window.history.length > 1) {
              window.history.back();
            } else {
              window.location.href = '/';
            }
          }}
          type="button"
          class="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 border border-white/10 text-xs font-semibold text-slate-200 hover:text-white transition-all cursor-pointer min-h-[40px] sm:min-h-0"
          aria-label={$language === 'en' ? 'Back to previous page' : 'Kembali ke halaman sebelumnya'}
        >
          <CaretLeft size={16} class="text-[#E1242E]" />
          <span>{$language === 'en' ? 'Back' : 'Kembali'}</span>
        </button>

        <div class="h-4 w-px bg-white/10 hidden sm:block"></div>

        <div class="flex items-center gap-2">
          <span class="font-outfit font-extrabold text-base md:text-lg text-white tracking-tight">
            Market Intel Public API
          </span>
          <span class="px-2 py-0.5 rounded-full text-[10px] font-mono font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
            v2.0
          </span>
        </div>
      </div>

      <div class="flex items-center gap-2 sm:gap-3">
        <a
          href="https://wa.me/6285128071646"
          target="_blank"
          rel="noopener noreferrer"
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold transition-all no-underline"
          title={$language === 'en' ? 'Contact us via WhatsApp' : 'Hubungi kami melalui WhatsApp'}
        >
          <WhatsappLogo size={15} weight="fill" aria-hidden="true" />
          <span>{$language === 'en' ? 'Contact Us' : 'Hubungi Kami'}</span>
        </a>

        <button
          on:click={toggleLanguage}
          type="button"
          class="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white transition-all cursor-pointer border border-white/10"
          title={$language === 'en' ? 'Switch language' : 'Ganti bahasa'}
        >
          <span>{$language === 'id' ? 'ID' : 'EN'}</span>
        </button>
      </div>
    </div>
  </header>

  <div class="max-w-7xl w-full mx-auto px-4 sm:px-6 md:px-8 flex-1 flex flex-col md:flex-row gap-8">
    <aside class="w-full md:w-64 lg:w-72 flex-shrink-0 md:sticky md:top-16 md:h-[calc(100vh-4rem)] md:overflow-y-auto py-6 pr-2 border-b md:border-b-0 md:border-r border-white/5 scrollbar-none">
      <nav class="space-y-6 text-xs">
        <div>
          <p class="px-3 text-[11px] font-mono font-bold uppercase tracking-wider text-slate-500 mb-2">
            {$language === 'en' ? 'GETTING STARTED' : 'PANDUAN MULAI'}
          </p>
          <div class="space-y-1">
            <button
              type="button"
              on:click={() => scrollTo('overview')}
              class={`w-full flex items-center gap-2.5 px-3 py-1.5 rounded-lg font-medium transition-all text-left cursor-pointer ${
                activeSection === 'overview' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <BookOpen size={14} class="text-slate-400" />
              <span>{$language === 'en' ? 'Public API Overview' : 'Gambaran API Publik'}</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('authentication')}
              class={`w-full flex items-center gap-2.5 px-3 py-1.5 rounded-lg font-medium transition-all text-left cursor-pointer ${
                activeSection === 'authentication' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <ShieldCheck size={14} class="text-emerald-400" />
              <span>{$language === 'en' ? 'API Keys & Auth' : 'Buat Kunci API'}</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('base-url')}
              class={`w-full flex items-center gap-2.5 px-3 py-1.5 rounded-lg font-medium transition-all text-left cursor-pointer ${
                activeSection === 'base-url' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <Globe size={14} class="text-slate-400" />
              <span>{$language === 'en' ? 'Server Base URLs' : 'Base URL Server'}</span>
            </button>
          </div>
        </div>

        <div>
          <p class="px-3 text-[11px] font-mono font-bold uppercase tracking-wider text-slate-500 mb-2">
            {$language === 'en' ? 'PUBLIC MARKET APIS' : 'API DATA PASAR'}
          </p>
          <div class="space-y-1 font-mono text-[11px]">
            <button
              type="button"
              on:click={() => scrollTo('endpoint-advisor')}
              class={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg transition-all text-left cursor-pointer ${
                activeSection === 'endpoint-advisor' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span class="truncate">/macro/advisor</span>
              <span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400">GET</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('endpoint-charts')}
              class={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg transition-all text-left cursor-pointer ${
                activeSection === 'endpoint-charts' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span class="truncate">/macro/charts/&#123;ticker&#125;</span>
              <span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400">GET</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('endpoint-macro')}
              class={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg transition-all text-left cursor-pointer ${
                activeSection === 'endpoint-macro' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span class="truncate">/idx & /us macro</span>
              <span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400">GET</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('endpoint-assets')}
              class={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg transition-all text-left cursor-pointer ${
                activeSection === 'endpoint-assets' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span class="truncate">/xau, /btc & stocks</span>
              <span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400">GET</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('endpoint-news')}
              class={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg transition-all text-left cursor-pointer ${
                activeSection === 'endpoint-news' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span class="truncate">/news & /events</span>
              <span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400">GET</span>
            </button>
          </div>
        </div>

        <div>
          <p class="px-3 text-[11px] font-mono font-bold uppercase tracking-wider text-slate-500 mb-2">
            AI & STREAMING
          </p>
          <div class="space-y-1 font-mono text-[11px]">
            <button
              type="button"
              on:click={() => scrollTo('endpoint-chat')}
              class={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg transition-all text-left cursor-pointer ${
                activeSection === 'endpoint-chat' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span class="truncate">/ai/chat</span>
              <span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-sky-500/20 text-sky-400">POST</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('websocket-stream')}
              class={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg transition-all text-left cursor-pointer ${
                activeSection === 'websocket-stream' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span class="truncate">/ws/market-stream</span>
              <span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-purple-500/20 text-purple-300">WS</span>
            </button>
          </div>
        </div>

        <div>
          <p class="px-3 text-[11px] font-mono font-bold uppercase tracking-wider text-slate-500 mb-2">
            {$language === 'en' ? 'REFERENCE' : 'REFERENSI'}
          </p>
          <div class="space-y-1">
            <button
              type="button"
              on:click={() => scrollTo('endpoint-catalog')}
              class={`w-full flex items-center gap-2.5 px-3 py-1.5 rounded-lg font-medium transition-all text-left cursor-pointer ${
                activeSection === 'endpoint-catalog' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <FileText size={14} class="text-sky-400" />
              <span>{$language === 'en' ? 'All API Endpoints' : 'Daftar Semua Endpoint'}</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('status-codes')}
              class={`w-full flex items-center gap-2.5 px-3 py-1.5 rounded-lg font-medium transition-all text-left cursor-pointer ${
                activeSection === 'status-codes' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <FileText size={14} class="text-slate-400" />
              <span>{$language === 'en' ? 'HTTP Status & Quotas' : 'Status HTTP & Kuota'}</span>
            </button>
          </div>
        </div>
      </nav>
    </aside>

    <main class="flex-1 min-w-0 py-6 md:py-8 space-y-14">
      <section id="overview" class="scroll-mt-24 space-y-4">
        <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-slate-900 text-[11px] font-mono text-slate-300 border border-white/10">
          <Sparkle size={13} class="text-[#E1242E]" />
          <span>MARKET INTEL PUBLIC DATA & AI PLATFORM</span>
        </div>

        <h1 class="text-2xl sm:text-3xl md:text-4xl font-extrabold text-white font-outfit tracking-tight">
          {$language === 'en' ? 'What APIs We Offer to Developers' : 'Katalog API Publik Market Intel'}
        </h1>

        <p class="text-sm text-slate-300 leading-relaxed max-w-3xl">
          {$language === 'en'
            ? 'REST & WebSocket API for IDX, US S&P 500, Gold, Crypto/WhaleAlpha, Macro scoring, Corporate Actions, News, and AI Chat.'
            : 'API REST & WebSocket untuk data IDX, S&P 500, Emas, Crypto/WhaleAlpha, skor Makro, Aksi Korporasi, Berita, dan Chat AI.'}
        </p>

        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2">
          <div class="p-4 rounded-xl bg-[#0A0E17] border border-white/5">
            <span class="text-[11px] font-mono text-slate-400">ACTIVE SERVER</span>
            <p class="text-xs sm:text-sm font-bold text-white font-mono mt-1 truncate">{activeOrigin}</p>
          </div>
          <div class="p-4 rounded-xl bg-[#0A0E17] border border-white/5">
            <span class="text-[11px] font-mono text-slate-400">FREE QUOTA</span>
            <p class="text-sm font-bold text-emerald-400 font-mono mt-1">60 req / min per key</p>
          </div>
          <div class="p-4 rounded-xl bg-[#0A0E17] border border-white/5">
            <span class="text-[11px] font-mono text-slate-400">AUTH HEADER</span>
            <p class="text-xs sm:text-sm font-bold text-white font-mono mt-1 truncate">Bearer / X-Api-Key</p>
          </div>
        </div>
      </section>

      <section id="authentication" class="scroll-mt-24 space-y-5 pt-4 border-t border-white/5">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <h2 class="text-xl sm:text-2xl font-bold text-white font-outfit flex items-center gap-2">
            <ShieldCheck size={20} class="text-emerald-400" />
            <span>{$language === 'en' ? 'Create & Manage API Keys' : 'Buat & Kelola Kunci API'}</span>
          </h2>
        </div>

        <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
          {$language === 'en'
            ? 'Generate an idx_live_... token below. Pass it via Authorization: Bearer <KEY> or X-Api-Key.'
            : 'Buat token idx_live_... di bawah ini. Kirim via header Authorization: Bearer <KEY> atau X-Api-Key.'}
        </p>

        <div class="p-4 sm:p-5 rounded-2xl bg-[#0A0E17] border border-white/10 space-y-4">
          <div class="flex flex-col sm:flex-row gap-3">
            <input
              type="text"
              bind:value={keyNameInput}
              maxlength="80"
              placeholder={$language === 'en' ? 'Key label (e.g. Research Notebook)' : 'Nama integrasi (misal: Bot Analisis)'}
              class="flex-1 bg-[#060911] border border-white/15 rounded-xl px-3.5 py-2.5 text-xs text-white placeholder-slate-500 focus:outline-none focus:border-sky-500/60"
            />
            <button
              type="button"
              on:click={handleCreateApiKey}
              disabled={isCreatingKey}
              class="inline-flex items-center justify-center gap-2 px-4 py-2.5 rounded-xl bg-[#E1242E] hover:bg-[#c81f28] disabled:opacity-60 text-white text-xs font-bold transition-all cursor-pointer shrink-0"
            >
              <Key size={15} weight="bold" />
              <span>
                {isCreatingKey
                  ? ($language === 'en' ? 'Generating...' : 'Membuat...')
                  : ($language === 'en' ? 'Create API Key' : 'Buat API Key Baru')}
              </span>
            </button>
          </div>

          {#if keyErrorMsg}
            <div class="p-3 rounded-xl bg-rose-500/10 border border-rose-500/30 text-xs text-rose-300">
              {keyErrorMsg}
            </div>
          {/if}

          {#if newlyCreatedKey?.api_key}
            <div class="p-4 rounded-xl bg-[#060911] border border-emerald-500/35 space-y-2.5">
              <div class="flex flex-wrap items-center justify-between gap-2">
                <span class="text-xs font-semibold text-emerald-400">
                  {$language === 'en'
                    ? 'New API Key Generated (copy now, shown only once):'
                    : 'API Key Baru Berhasil Dibuat (salin sekarang, hanya tampil satu kali):'}
                </span>
                <div class="flex items-center gap-2">
                  <button
                    type="button"
                    on:click={() => copyText(newlyCreatedKey?.api_key || '', 'new-key')}
                    class="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-slate-800 hover:bg-slate-700 text-xs font-mono text-white cursor-pointer"
                  >
                    {#if copiedSnippet === 'new-key'}
                      <Check size={12} class="text-emerald-400" />
                      <span class="text-emerald-400">Copied</span>
                    {:else}
                      <Copy size={12} />
                      <span>Copy Key</span>
                    {/if}
                  </button>
                  <button
                    type="button"
                    on:click={handleVerifyCurrentKey}
                    disabled={isVerifyingKey}
                    class="inline-flex items-center gap-1 px-2.5 py-1 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-xs font-bold text-white cursor-pointer"
                  >
                    <CheckCircle size={12} weight="bold" />
                    <span>{isVerifyingKey ? 'Testing...' : 'Test Key'}</span>
                  </button>
                </div>
              </div>
              <code class="block text-xs font-mono text-white break-all select-all">
                {newlyCreatedKey.api_key}
              </code>
              {#if verifyResult}
                <div class="text-[11px] font-mono text-sky-300">{verifyResult}</div>
              {/if}
            </div>
          {/if}

          <div class="space-y-2">
            <div class="flex items-center justify-between text-[11px] font-mono text-slate-400">
              <span>{$language === 'en' ? 'ISSUED KEYS (MASKED)' : 'DAFTAR KUNCI TERDAFTAR'}</span>
              <button
                type="button"
                on:click={fetchApiKeys}
                class="text-sky-400 hover:text-sky-300 cursor-pointer"
              >
                {isLoadingKeys ? 'Refreshing...' : 'Refresh'}
              </button>
            </div>
            {#if keyList.length === 0}
              <div class="text-xs text-slate-500 py-2">
                {$language === 'en' ? 'No developer API keys issued yet.' : 'Belum ada API Key yang dibuat.'}
              </div>
            {:else}
              <div class="overflow-x-auto">
                <table class="w-full text-left text-[11px] border border-white/5 rounded-xl overflow-hidden bg-[#060911]">
                  <thead class="bg-white/5 text-slate-400 font-mono">
                    <tr>
                      <th class="py-2 px-3">Label</th>
                      <th class="py-2 px-3">Prefix</th>
                      <th class="py-2 px-3">Calls</th>
                      <th class="py-2 px-3">Status</th>
                      <th class="py-2 px-3 text-right">Action</th>
                    </tr>
                  </thead>
                  <tbody class="divide-y divide-white/5 font-mono">
                    {#each keyList as item}
                      <tr>
                        <td class="py-2 px-3 text-white font-sans">{item.name}</td>
                        <td class="py-2 px-3 text-slate-300">{item.key_prefix}...</td>
                        <td class="py-2 px-3 text-sky-300">{item.request_count}</td>
                        <td class="py-2 px-3">
                          <span class={item.is_active ? 'text-emerald-400' : 'text-rose-400'}>
                            {item.is_active ? 'ACTIVE' : 'REVOKED'}
                          </span>
                        </td>
                        <td class="py-2 px-3 text-right">
                          {#if item.is_active}
                            <button
                              type="button"
                              on:click={() => handleRevokeKey(item.id)}
                              class="inline-flex items-center gap-1 text-rose-400 hover:text-rose-300 cursor-pointer"
                              title="Revoke key"
                            >
                              <Trash size={12} />
                              <span>Revoke</span>
                            </button>
                          {:else}
                            <span class="text-slate-600">-</span>
                          {/if}
                        </td>
                      </tr>
                    {/each}
                  </tbody>
                </table>
              </div>
            {/if}
          </div>
        </div>
      </section>

      <section id="base-url" class="scroll-mt-24 space-y-4 pt-4 border-t border-white/5">
        <div class="flex flex-wrap items-center justify-between gap-3">
          <h2 class="text-xl sm:text-2xl font-bold text-white font-outfit flex items-center gap-2">
            <Globe size={20} class="text-sky-400" />
            <span>{$language === 'en' ? 'Server Base URLs' : 'Base URL Server'}</span>
          </h2>
          <div class="inline-flex items-center gap-1 rounded-xl bg-[#0A0E17] border border-white/10 p-1 text-[11px] font-mono">
            <button
              type="button"
              on:click={() => (selectedEnv = 'public')}
              class={`px-2.5 py-1 rounded-lg cursor-pointer ${
                selectedEnv === 'public' ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
              }`}
            >
              Public Server
            </button>
            <button
              type="button"
              on:click={() => (selectedEnv = 'local')}
              class={`px-2.5 py-1 rounded-lg cursor-pointer ${
                selectedEnv === 'local' ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
              }`}
            >
              Local Docker
            </button>
          </div>
        </div>
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs border border-white/5 rounded-xl overflow-hidden bg-[#0A0E17]">
            <thead class="bg-white/5 text-slate-400 font-mono text-[11px]">
              <tr>
                <th class="py-2.5 px-4 font-semibold">Environment</th>
                <th class="py-2.5 px-4 font-semibold">Base URL</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-white/5 font-mono text-[11px]">
              <tr>
                <td class="py-2.5 px-4 text-white font-bold">Public Production</td>
                <td class="py-2.5 px-4 text-emerald-300">http://43.156.248.9:8045/api/v1</td>
              </tr>
              <tr>
                <td class="py-2.5 px-4 text-white font-bold">Local Development</td>
                <td class="py-2.5 px-4 text-slate-300">http://localhost:8045/api/v1</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <section id="endpoint-advisor" class="scroll-mt-24 space-y-5 pt-4 border-t border-white/5">
        <div class="flex flex-wrap items-center gap-3">
          <span class="px-2 py-0.5 rounded font-mono font-bold text-xs bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
            GET
          </span>
          <code class="text-sm sm:text-base font-mono font-bold text-white">/api/v1/macro/advisor</code>
        </div>
        <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
          {$language === 'en'
            ? 'Multi-asset AI recommendation engine comparing Equities (IDX & US), Gold/Silver, Bonds, and Cash (USD/IDR) across Short-Term & Long-Term horizons with current-vs-forecast macro metrics.'
            : 'Mesin rekomendasi multi-aset berbasis AI yang membandingkan Saham (IDX & AS), Emas/Perak, Obligasi, dan Kas (USD/IDR) lengkap dengan horizon Short/Long-Term dan berita 6 kategori.'}
        </p>
        <div class="rounded-2xl bg-[#0A0E17] border border-white/10 overflow-hidden shadow-xl">
          <div class="flex items-center justify-between px-3 py-2 bg-slate-900/90 border-b border-white/5">
            <div class="flex items-center gap-1 font-mono text-[11px]">
              {#each (['curl', 'python', 'node', 'json'] as const) as tabKey}
                <button
                  type="button"
                  on:click={() => (advisorTab = tabKey)}
                  class={`px-2.5 py-1 rounded-md cursor-pointer ${
                    advisorTab === tabKey ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  {tabKey === 'json' ? '200 OK' : tabKey.toUpperCase()}
                </button>
              {/each}
            </div>
            <button
              type="button"
              on:click={() => copyText(snippets.advisor[advisorTab], 'adv-' + advisorTab)}
              class="inline-flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-white/5 hover:bg-white/10 text-slate-300 cursor-pointer"
            >
              <Copy size={12} />
              <span>{copiedSnippet === 'adv-' + advisorTab ? 'Copied' : 'Copy'}</span>
            </button>
          </div>
          <pre class="p-4 text-xs font-mono text-slate-200 overflow-x-auto leading-relaxed max-h-80 scrollbar-none"><code>{snippets.advisor[advisorTab]}</code></pre>
        </div>
      </section>

      <section id="endpoint-charts" class="scroll-mt-24 space-y-5 pt-4 border-t border-white/5">
        <div class="flex flex-wrap items-center gap-3">
          <span class="px-2 py-0.5 rounded font-mono font-bold text-xs bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
            GET
          </span>
          <code class="text-sm sm:text-base font-mono font-bold text-white">/api/v1/macro/barometer & /api/v1/macro/charts/&#123;ticker&#125;</code>
        </div>
        <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
          {$language === 'en'
            ? 'Live PostgreSQL barometer quotes (IHSG, SPX, BTC, XAU), 12 commodities series (/api/v1/macro/commodities/charts), and multi-timeframe OHLCV candles (1D-5Y, 1m-1M intervals) for IHSG, SPX, XAU, BTC, US10Y, and USD/IDR.'
            : 'Kuotasi barometer live (IHSG, SPX, BTC, XAU), 12 komoditas global, serta candle OHLCV multi-timeframe (1D-5Y) untuk IHSG, SPX, XAU, BTC, US10Y, dan USD/IDR.'}
        </p>
        <div class="rounded-2xl bg-[#0A0E17] border border-white/10 overflow-hidden shadow-xl">
          <div class="flex items-center justify-between px-3 py-2 bg-slate-900/90 border-b border-white/5">
            <div class="flex items-center gap-1 font-mono text-[11px]">
              {#each (['curl', 'python', 'node', 'json'] as const) as tabKey}
                <button
                  type="button"
                  on:click={() => (chartsTab = tabKey)}
                  class={`px-2.5 py-1 rounded-md cursor-pointer ${
                    chartsTab === tabKey ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  {tabKey === 'json' ? '200 OK' : tabKey.toUpperCase()}
                </button>
              {/each}
            </div>
            <button
              type="button"
              on:click={() => copyText(snippets.charts[chartsTab], 'chg-' + chartsTab)}
              class="inline-flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-white/5 hover:bg-white/10 text-slate-300 cursor-pointer"
            >
              <Copy size={12} />
              <span>{copiedSnippet === 'chg-' + chartsTab ? 'Copied' : 'Copy'}</span>
            </button>
          </div>
          <pre class="p-4 text-xs font-mono text-slate-200 overflow-x-auto leading-relaxed max-h-80 scrollbar-none"><code>{snippets.charts[chartsTab]}</code></pre>
        </div>
      </section>

      <section id="endpoint-macro" class="scroll-mt-24 space-y-5 pt-4 border-t border-white/5">
        <div class="flex flex-wrap items-center gap-3">
          <span class="px-2 py-0.5 rounded font-mono font-bold text-xs bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
            GET
          </span>
          <code class="text-sm sm:text-base font-mono font-bold text-white">/api/v1/idx/macro-subagent & /api/v1/us/macro-subagent</code>
        </div>
        <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
          {$language === 'en'
            ? 'Country-level Top-Down Macro dossiers: 7 Indonesian macroeconomic variables, 3-tier IHSG analysis (/api/v1/idx/top-down-analysis), commodity proxy stocks (/api/v1/idx/commodity-proxies), and US S&P 500 macro posture.'
            : 'Analisis Top-Down Indonesia (7 variabel makro RI, kredit OJK, saham pilihan di /api/v1/idx/top-down-analysis), proksi komoditas BEI, dan postur makro Wall Street.'}
        </p>
        <div class="rounded-2xl bg-[#0A0E17] border border-white/10 overflow-hidden shadow-xl">
          <div class="flex items-center justify-between px-3 py-2 bg-slate-900/90 border-b border-white/5">
            <div class="flex items-center gap-1 font-mono text-[11px]">
              {#each (['curl', 'python', 'node', 'json'] as const) as tabKey}
                <button
                  type="button"
                  on:click={() => (macroTab = tabKey)}
                  class={`px-2.5 py-1 rounded-md cursor-pointer ${
                    macroTab === tabKey ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  {tabKey === 'json' ? '200 OK' : tabKey.toUpperCase()}
                </button>
              {/each}
            </div>
            <button
              type="button"
              on:click={() => copyText(snippets.macro[macroTab], 'mac-' + macroTab)}
              class="inline-flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-white/5 hover:bg-white/10 text-slate-300 cursor-pointer"
            >
              <Copy size={12} />
              <span>{copiedSnippet === 'mac-' + macroTab ? 'Copied' : 'Copy'}</span>
            </button>
          </div>
          <pre class="p-4 text-xs font-mono text-slate-200 overflow-x-auto leading-relaxed max-h-80 scrollbar-none"><code>{snippets.macro[macroTab]}</code></pre>
        </div>
      </section>

      <section id="endpoint-assets" class="scroll-mt-24 space-y-5 pt-4 border-t border-white/5">
        <div class="flex flex-wrap items-center gap-3">
          <span class="px-2 py-0.5 rounded font-mono font-bold text-xs bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
            GET
          </span>
          <code class="text-sm sm:text-base font-mono font-bold text-white">/api/v1/xau, /api/v1/btc & /api/v1/macro/stocks/browse</code>
        </div>
        <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
          {$language === 'en'
            ? 'All-in-one Spot Gold intelligence (/api/v1/xau), Bitcoin halving and spot ETF cycle analytics (/api/v1/btc), and multi-asset equity screener (/api/v1/macro/stocks/browse?market=idx|us|btc|xau|congress).'
            : 'Intelijen Emas Spot dunia (/api/v1/xau), siklus halving & aliran ETF Bitcoin (/api/v1/btc), serta penyaringan saham multi-aset IDX, US S&P 500, dan US Congress Trades.'}
        </p>
        <div class="rounded-2xl bg-[#0A0E17] border border-white/10 overflow-hidden shadow-xl">
          <div class="flex items-center justify-between px-3 py-2 bg-slate-900/90 border-b border-white/5">
            <div class="flex items-center gap-1 font-mono text-[11px]">
              {#each (['curl', 'python', 'node', 'json'] as const) as tabKey}
                <button
                  type="button"
                  on:click={() => (assetsTab = tabKey)}
                  class={`px-2.5 py-1 rounded-md cursor-pointer ${
                    assetsTab === tabKey ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  {tabKey === 'json' ? '200 OK' : tabKey.toUpperCase()}
                </button>
              {/each}
            </div>
            <button
              type="button"
              on:click={() => copyText(snippets.assets[assetsTab], 'ast-' + assetsTab)}
              class="inline-flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-white/5 hover:bg-white/10 text-slate-300 cursor-pointer"
            >
              <Copy size={12} />
              <span>{copiedSnippet === 'ast-' + assetsTab ? 'Copied' : 'Copy'}</span>
            </button>
          </div>
          <pre class="p-4 text-xs font-mono text-slate-200 overflow-x-auto leading-relaxed max-h-80 scrollbar-none"><code>{snippets.assets[assetsTab]}</code></pre>
        </div>
      </section>

      <section id="endpoint-news" class="scroll-mt-24 space-y-5 pt-4 border-t border-white/5">
        <div class="flex flex-wrap items-center gap-3">
          <span class="px-2 py-0.5 rounded font-mono font-bold text-xs bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
            GET
          </span>
          <code class="text-sm sm:text-base font-mono font-bold text-white">/api/v1/news/feed, /api/v1/news/calendar & /api/v1/events</code>
        </div>
        <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
          {$language === 'en'
            ? 'Real-time market news feeds by asset class, multi-year TradingView economic calendar events (/api/v1/news/calendar), and IDX corporate action classifications (BACKDOOR_LISTING, KONGLO_MOVE) from /api/v1/events.'
            : 'Feed berita real-time multi-pasar, kalender ekonomi TradingView (/api/v1/news/calendar), serta hasil deteksi aksi korporasi BEI (Backdoor Listing & Konglo Move) di /api/v1/events.'}
        </p>
        <div class="rounded-2xl bg-[#0A0E17] border border-white/10 overflow-hidden shadow-xl">
          <div class="flex items-center justify-between px-3 py-2 bg-slate-900/90 border-b border-white/5">
            <div class="flex items-center gap-1 font-mono text-[11px]">
              {#each (['curl', 'python', 'node', 'json'] as const) as tabKey}
                <button
                  type="button"
                  on:click={() => (newsTab = tabKey)}
                  class={`px-2.5 py-1 rounded-md cursor-pointer ${
                    newsTab === tabKey ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  {tabKey === 'json' ? '200 OK' : tabKey.toUpperCase()}
                </button>
              {/each}
            </div>
            <button
              type="button"
              on:click={() => copyText(snippets.news[newsTab], 'nws-' + newsTab)}
              class="inline-flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-white/5 hover:bg-white/10 text-slate-300 cursor-pointer"
            >
              <Copy size={12} />
              <span>{copiedSnippet === 'nws-' + newsTab ? 'Copied' : 'Copy'}</span>
            </button>
          </div>
          <pre class="p-4 text-xs font-mono text-slate-200 overflow-x-auto leading-relaxed max-h-80 scrollbar-none"><code>{snippets.news[newsTab]}</code></pre>
        </div>
      </section>

      <section id="endpoint-chat" class="scroll-mt-24 space-y-5 pt-4 border-t border-white/5">
        <div class="flex flex-wrap items-center gap-3">
          <span class="px-2 py-0.5 rounded font-mono font-bold text-xs bg-sky-500/20 text-sky-400 border border-sky-500/30">
            POST
          </span>
          <code class="text-sm sm:text-base font-mono font-bold text-white">/api/v1/ai/chat</code>
        </div>
        <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
          {$language === 'en'
            ? 'Interactive multi-persona AI financial advisor grounded in live market telemetry and RAG documents. Also discover available personas at GET /api/v1/ai/personas.'
            : 'Asisten AI mentor investasi dengan konteks data pasar live dan RAG. Daftar persona tersedia di GET /api/v1/ai/personas.'}
        </p>
        <div class="rounded-2xl bg-[#0A0E17] border border-white/10 overflow-hidden shadow-xl">
          <div class="flex items-center justify-between px-3 py-2 bg-slate-900/90 border-b border-white/5">
            <div class="flex items-center gap-1 font-mono text-[11px]">
              {#each (['curl', 'python', 'node', 'json'] as const) as tabKey}
                <button
                  type="button"
                  on:click={() => (chatTab = tabKey)}
                  class={`px-2.5 py-1 rounded-md cursor-pointer ${
                    chatTab === tabKey ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  {tabKey === 'json' ? '200 OK' : tabKey.toUpperCase()}
                </button>
              {/each}
            </div>
            <button
              type="button"
              on:click={() => copyText(snippets.chat[chatTab], 'cht-' + chatTab)}
              class="inline-flex items-center gap-1 text-[10px] font-mono px-2 py-0.5 rounded bg-white/5 hover:bg-white/10 text-slate-300 cursor-pointer"
            >
              <Copy size={12} />
              <span>{copiedSnippet === 'cht-' + chatTab ? 'Copied' : 'Copy'}</span>
            </button>
          </div>
          <pre class="p-4 text-xs font-mono text-slate-200 overflow-x-auto leading-relaxed max-h-80 scrollbar-none"><code>{snippets.chat[chatTab]}</code></pre>
        </div>
      </section>

      <section id="websocket-stream" class="scroll-mt-24 space-y-4 pt-4 border-t border-white/5">
        <div class="flex flex-wrap items-center gap-3">
          <span class="px-2 py-0.5 rounded font-mono font-bold text-xs bg-purple-500/20 text-purple-300 border border-purple-500/30">
            WS
          </span>
          <code class="text-sm sm:text-base font-mono font-bold text-white">{wsBaseUrl}/ws/market-stream</code>
        </div>
        <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
          {$language === 'en'
            ? '1-second WebSocket stream for IHSG, SPX, BTC, XAU, CPO, and major IDX/US stocks.'
            : 'WebSocket 1 detik untuk harga live IHSG, SPX, BTC, XAU, CPO, serta saham IDX/US.'}
        </p>
      </section>

      <section id="endpoint-catalog" class="scroll-mt-24 space-y-4 pt-4 border-t border-white/5">
        <h2 class="text-xl sm:text-2xl font-bold text-white font-outfit flex items-center gap-2">
          <FileText size={20} class="text-sky-400" />
          <span>{$language === 'en' ? 'Complete Backend Endpoint Reference' : 'Referensi Lengkap Endpoint Backend'}</span>
        </h2>
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs border border-white/5 rounded-xl overflow-hidden bg-[#0A0E17]">
            <thead class="bg-white/5 text-slate-400 font-mono text-[11px]">
              <tr>
                <th class="py-2.5 px-3 font-semibold">Domain</th>
                <th class="py-2.5 px-3 font-semibold">Method</th>
                <th class="py-2.5 px-3 font-semibold">Path</th>
                <th class="py-2.5 px-3 font-semibold">{$language === 'en' ? 'Summary / Params' : 'Fungsi / Parameter'}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-white/5 text-[11px] font-mono">
              <tr><td class="py-2 px-3 text-slate-400 font-sans">Auth</td><td class="py-2 px-3 text-sky-400">POST / GET / DEL</td><td class="py-2 px-3 text-white">/api/v1/developer/keys, /keys/&#123;id&#125;, /verify</td><td class="py-2 px-3 text-slate-300 font-sans">Create, list, revoke, and verify API keys</td></tr>
              <tr><td class="py-2 px-3 text-slate-400 font-sans">Macro</td><td class="py-2 px-3 text-emerald-400">GET</td><td class="py-2 px-3 text-white">/api/v1/macro/advisor, /overview, /regime, /calendar</td><td class="py-2 px-3 text-slate-300 font-sans">Multi-asset advisor, dashboard overview, regime, macro calendar</td></tr>
              <tr><td class="py-2 px-3 text-slate-400 font-sans">Charts</td><td class="py-2 px-3 text-emerald-400">GET</td><td class="py-2 px-3 text-white">/api/v1/macro/barometer, /charts/&#123;ticker&#125;, /commodities, /commodities/charts</td><td class="py-2 px-3 text-slate-300 font-sans">?timeframe=1D..5Y&amp;interval=1m..1M, 12 commodities &amp; barometer</td></tr>
              <tr><td class="py-2 px-3 text-slate-400 font-sans">Ticker Strip</td><td class="py-2 px-3 text-emerald-400">GET</td><td class="py-2 px-3 text-white">/api/v1/macro/ticker/strip, /sessions, /currencies</td><td class="py-2 px-3 text-slate-300 font-sans">Bourse sessions &amp; FX strip</td></tr>
              <tr><td class="py-2 px-3 text-slate-400 font-sans">Stocks Grid</td><td class="py-2 px-3 text-emerald-400">GET</td><td class="py-2 px-3 text-white">/api/v1/macro/stocks/browse, /stocks/ai-recommended</td><td class="py-2 px-3 text-slate-300 font-sans">?market=all|idx|us|btc|xau|congress&amp;q=&amp;page=1&amp;limit=24</td></tr>
              <tr><td class="py-2 px-3 text-slate-400 font-sans">IDX</td><td class="py-2 px-3 text-emerald-400">GET</td><td class="py-2 px-3 text-white">/api/v1/idx/macro-subagent, /top-down-analysis, /commodity-proxies, /sectors</td><td class="py-2 px-3 text-slate-300 font-sans">7 RI macro variables, 3-tier IHSG analysis, 11 IDX sectors</td></tr>
              <tr><td class="py-2 px-3 text-slate-400 font-sans">IDX Stocks</td><td class="py-2 px-3 text-emerald-400">GET</td><td class="py-2 px-3 text-white">/api/v1/idx/stocks, /stocks/suggest, /stocks/&#123;ticker&#125;, /forensics, /fundamental, /insider, /conglomerates, /quote/&#123;ticker&#125;, /news</td><td class="py-2 px-3 text-slate-300 font-sans">Search, detail, forensic/fundamental, conglomerate map &amp; IDX news</td></tr>
              <tr><td class="py-2 px-3 text-slate-400 font-sans">US</td><td class="py-2 px-3 text-emerald-400">GET</td><td class="py-2 px-3 text-white">/api/v1/us/macro-subagent, /sectors, /stocks, /stocks/suggest, /stocks/&#123;ticker&#125;, /forensics, /fundamental, /stocks/&#123;ticker&#125;/congress, /congress/recent, /quote/&#123;ticker&#125;, /news</td><td class="py-2 px-3 text-slate-300 font-sans">S&amp;P 500 screener, valuation, STOCK Act Congress trades &amp; US news</td></tr>
              <tr><td class="py-2 px-3 text-slate-400 font-sans">Gold</td><td class="py-2 px-3 text-emerald-400">GET</td><td class="py-2 px-3 text-white">/api/v1/xau, /news, /forensics, /analysis, /calendar, /arbitrage-4-news/catalysts</td><td class="py-2 px-3 text-slate-300 font-sans">Spot Gold drivers, XAU news, calendar &amp; data arbitrage</td></tr>
              <tr><td class="py-2 px-3 text-slate-400 font-sans">Crypto</td><td class="py-2 px-3 text-emerald-400">GET</td><td class="py-2 px-3 text-white">/api/v1/btc, /btc/news, /btc/forensics, /crypto/screener, /screener/&#123;whale_id&#125;, /signals, /crypto/btc</td><td class="py-2 px-3 text-slate-300 font-sans">BTC halving/ETF intelligence &amp; WhaleAlpha screener/signals</td></tr>
              <tr><td class="py-2 px-3 text-slate-400 font-sans">News</td><td class="py-2 px-3 text-emerald-400">GET</td><td class="py-2 px-3 text-white">/api/v1/news/feed, /calendar, /ai-decision, /specialists, /api/v1/events</td><td class="py-2 px-3 text-slate-300 font-sans">?market=all|idx|us|btc|xau|macro|congress, calendar &amp; corporate events</td></tr>
              <tr><td class="py-2 px-3 text-slate-400 font-sans">AI &amp; Health</td><td class="py-2 px-3 text-sky-400">POST / GET</td><td class="py-2 px-3 text-white">/api/v1/ai/chat, /chat/message, /ai/personas, /ai/rag/status, /health, /metrics</td><td class="py-2 px-3 text-slate-300 font-sans">Multi-persona AI chat, personas list, Qdrant RAG &amp; service health</td></tr>
            </tbody>
          </table>
        </div>
      </section>

      <section id="status-codes" class="scroll-mt-24 space-y-4 pt-4 border-t border-white/5">
        <h2 class="text-xl sm:text-2xl font-bold text-white font-outfit flex items-center gap-2">
          <Lightning size={20} class="text-amber-400" />
          <span>{$language === 'en' ? 'HTTP Status Codes & Rate Limits' : 'Kode Status HTTP & Batas Kuota'}</span>
        </h2>
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs border border-white/5 rounded-xl overflow-hidden bg-[#0A0E17]">
            <thead class="bg-white/5 text-slate-400 font-mono text-[11px]">
              <tr>
                <th class="py-2.5 px-4 font-semibold">Code</th>
                <th class="py-2.5 px-4 font-semibold">Status</th>
                <th class="py-2.5 px-4 font-semibold">{$language === 'en' ? 'Explanation' : 'Penjelasan'}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-white/5 text-[11px]">
              <tr>
                <td class="py-2.5 px-4 font-mono font-bold text-emerald-400">200</td>
                <td class="py-2.5 px-4 font-mono text-white">OK</td>
                <td class="py-2.5 px-4 text-slate-300">Valid response with X-RateLimit-Remaining headers when authenticated.</td>
              </tr>
              <tr>
                <td class="py-2.5 px-4 font-mono font-bold text-emerald-400">201</td>
                <td class="py-2.5 px-4 font-mono text-white">Created</td>
                <td class="py-2.5 px-4 text-slate-300">Returned once when creating a new idx_live_... API key.</td>
              </tr>
              <tr>
                <td class="py-2.5 px-4 font-mono font-bold text-rose-400">401</td>
                <td class="py-2.5 px-4 font-mono text-white">Unauthorized</td>
                <td class="py-2.5 px-4 text-slate-300">Invalid or revoked Bearer / X-Api-Key token.</td>
              </tr>
              <tr>
                <td class="py-2.5 px-4 font-mono font-bold text-amber-400">429</td>
                <td class="py-2.5 px-4 font-mono text-white">Too Many Requests</td>
                <td class="py-2.5 px-4 text-slate-300">Key exceeded 60 req/min limit. Retry after 60 seconds.</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>
    </main>
  </div>

  <Footer />
</div>

<style>
  .scrollbar-none::-webkit-scrollbar {
    display: none;
  }
  .scrollbar-none {
    -ms-overflow-style: none;
    scrollbar-width: none;
  }
</style>
