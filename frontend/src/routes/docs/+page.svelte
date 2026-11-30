<script lang="ts">
  import Footer from '../../components/layout/Footer.svelte';
  import {
    BookOpen,
    Cpu,
    Database,
    ShieldCheck,
    TerminalWindow,
    FileText,
    Lightning,
    CheckCircle,
    CaretLeft,
    Globe,
    WhatsappLogo,
    HardDrives,
    ChartLineUp,
    Sparkle,
    Copy,
    Check,
    Code,
    ArrowsClockwise
  } from 'phosphor-svelte';
  import { language, toggleLanguage } from '../../lib/i18n';

  // Active navigation section state
  let activeSection = 'overview';

  function scrollTo(id: string) {
    activeSection = id;
    const el = document.getElementById(id);
    if (el) {
      el.scrollIntoView({ behavior: 'smooth', block: 'start' });
    }
  }

  // Code snippets tab state per endpoint
  let marketCodeTab: 'curl' | 'python' | 'node' | 'json' = 'curl';
  let goldCodeTab: 'curl' | 'python' | 'node' | 'json' = 'curl';
  let chatCodeTab: 'curl' | 'python' | 'node' | 'json' = 'curl';
  let webhookCodeTab: 'curl' | 'python' | 'node' | 'json' = 'curl';

  // 1-Click Copy state management
  let copiedSnippet: string | null = null;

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

  // Code snippet definitions with anonymized placeholder recipient numbers
  const snippets = {
    marketSystem: {
      curl: `curl -X GET "http://localhost:8000/api/v1/market-system" \\
  -H "Authorization: Bearer idx_live_secret_key_prod" \\
  -H "Accept: application/json"`,
      python: `import requests

url = "http://localhost:8000/api/v1/market-system"
headers = {
    "Authorization": "Bearer idx_live_secret_key_prod",
    "Accept": "application/json"
}

response = requests.get(url, headers=headers)
data = response.json()
print(f"IHSG: {data['data']['market_indices']['ihsg']['price']}")`,
      node: `const response = await fetch("http://localhost:8000/api/v1/market-system", {
  headers: {
    "Authorization": "Bearer idx_live_secret_key_prod",
    "Accept": "application/json"
  }
});

const result = await response.json();
console.log(result.data.market_indices.ihsg);`,
      json: `{
  "status": "success",
  "code": 200,
  "timestamp": "2026-11-21T18:45:00Z",
  "data": {
    "market_indices": {
      "ihsg": {
        "ticker": "^JKSE",
        "name": "IHSG Composite",
        "price": 8421.50,
        "change_pct": 0.85,
        "status": "MARKET_OPEN"
      },
      "sp500": {
        "ticker": "^GSPC",
        "name": "S&P 500",
        "price": 6012.30,
        "change_pct": 0.42,
        "status": "MARKET_CLOSED"
      }
    },
    "macro_currencies": {
      "usd_idr": 15850.0,
      "dxy_index": 104.2
    },
    "commodities": {
      "gold_xau": 2715.40,
      "oil_brent": 73.80
    }
  }
}`
    },
    goldAnalysis: {
      curl: `curl -X GET "http://localhost:8000/api/v1/gold-analysis" \\
  -H "Authorization: Bearer idx_live_secret_key_prod"`,
      python: `import requests

res = requests.get(
    "http://localhost:8000/api/v1/gold-analysis",
    headers={"Authorization": "Bearer idx_live_secret_key_prod"}
)
gold_data = res.json()
print("Sinyal Emas:", gold_data["data"]["recommendation"]["action"])`,
      node: `const res = await fetch("http://localhost:8000/api/v1/gold-analysis", {
  headers: { "Authorization": "Bearer idx_live_secret_key_prod" }
});
const data = await res.json();
console.log(data.data.spot_price);`,
      json: `{
  "status": "success",
  "code": 200,
  "data": {
    "spot_price": {
      "usd_oz": 2715.40,
      "idr_gram": 1385000,
      "change_24h_pct": 1.15
    },
    "macro_ratios": {
      "gold_silver_ratio": 84.5,
      "gold_oil_ratio": 36.8,
      "us_10y_real_yield": 1.85
    },
    "recommendation": {
      "action": "BUY_ON_WEAKNESS",
      "target_price": 2780.0,
      "rationale": "Likuiditas global M2 meningkat dan pembelian bank sentral berlanjut."
    }
  }
}`
    },
    chat: {
      curl: `curl -X POST "http://localhost:8000/api/v1/chat" \\
  -H "Authorization: Bearer idx_live_secret_key_prod" \\
  -H "Content-Type: application/json" \\
  -d '{
    "message": "Bagaimana korelasi pergerakan IHSG terhadap DXY dan harga minyak saat ini?",
    "stream": false
  }'`,
      python: `import requests

payload = {
    "message": "Bagaimana korelasi pergerakan IHSG terhadap DXY saat ini?",
    "stream": False
}
res = requests.post(
    "http://localhost:8000/api/v1/chat",
    headers={
        "Authorization": "Bearer idx_live_secret_key_prod",
        "Content-Type": "application/json"
    },
    json=payload
)
print(res.json()["data"]["reply"])`,
      node: `const res = await fetch("http://localhost:8000/api/v1/chat", {
  method: "POST",
  headers: {
    "Authorization": "Bearer idx_live_secret_key_prod",
    "Content-Type": "application/json"
  },
  body: JSON.stringify({
    message: "Analisis dampak akuisisi Barito Group terhadap pergerakan sektor energi.",
    stream: false
  })
});
const result = await res.json();
console.log(result.data.reply);`,
      json: `{
  "status": "success",
  "code": 200,
  "data": {
    "session_id": "session_88492041",
    "reply": "Dolar AS DXY saat ini berada di level 104.2, memberikan sentimen moderat bagi rupiah dan IHSG. Pada saat yang sama, harga minyak mentah Brent di level 73.8 USD menopang valuasi saham emiten energi.",
    "citations": [
      { "source": "Yahoo Finance Realtime", "timestamp": "2026-11-21T18:40:00Z" },
      { "source": "IDX Corporate Feed", "timestamp": "2026-11-21T17:15:00Z" }
    ]
  }
}`
    },
    webhook: {
      curl: `curl -X POST "http://localhost:8000/api/v1/webhooks/alerts" \\
  -H "Authorization: Bearer idx_live_secret_key_prod" \\
  -H "Content-Type: application/json" \\
  -d '{
    "target_channel": "WHATSAPP",
    "recipient": "6281234567890",
    "category": "KONGLO_MOVE",
    "ticker": "BREN",
    "headline": "Crossing Negosiasi Jumbo Rp 1.2 Triliun"
  }'`,
      python: `import requests

payload = {
    "target_channel": "WHATSAPP",
    "recipient": "6281234567890",
    "category": "KONGLO_MOVE",
    "ticker": "BREN",
    "headline": "Crossing Negosiasi Jumbo Rp 1.2 Triliun"
}
res = requests.post(
    "http://localhost:8000/api/v1/webhooks/alerts",
    headers={"Authorization": "Bearer idx_live_secret_key_prod"},
    json=payload
)
print("Notifikasi Terkirim:", res.status_code == 200)`,
      node: `await fetch("http://localhost:8000/api/v1/webhooks/alerts", {
  method: "POST",
  headers: {
    "Authorization": "Bearer idx_live_secret_key_prod",
    "Content-Type": "application/json"
  },
  body: JSON.stringify({
    target_channel: "WHATSAPP",
    recipient: "6281234567890",
    category: "KONGLO_MOVE",
    ticker: "BREN",
    headline: "Crossing Negosiasi Jumbo Rp 1.2 Triliun"
  })
});`,
      json: `{
  "status": "success",
  "code": 200,
  "data": {
    "delivery_id": "waha_msg_9941029",
    "recipient": "6281234567890",
    "channel": "WHATSAPP",
    "delivered_at": "2026-11-21T18:46:12Z"
  }
}`
    }
  };
</script>

<svelte:head>
  <title>API Documentation & Developer Reference - Market Intel Terminal</title>
  <meta
    name="description"
    content="Official API Documentation and Reference for Market Intel Terminal platform. Complete guides, parameters, cURL examples, and endpoints."
  />
</svelte:head>

<div class="min-h-screen bg-[#090D16] text-white flex flex-col font-inter">
  <!-- Minimalist Developer Header (DeepSeek style: no public landing navbar, arrow left to previous page) -->
  <header class="sticky top-0 z-50 backdrop-blur-md bg-[#090D16]/95 border-b border-white/5 px-4 md:px-8 py-3.5">
    <div class="max-w-7xl w-full mx-auto flex items-center justify-between gap-4">
      <!-- Left: Back Arrow Button to Previous Page -->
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
          class="inline-flex items-center gap-2 px-3 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 border border-white/10 text-xs font-semibold text-slate-200 hover:text-white transition-all shadow-sm cursor-pointer min-h-[44px] sm:min-h-0"
          aria-label={$language === 'en' ? 'Back to previous page' : 'Kembali ke halaman sebelumnya'}
        >
          <CaretLeft size={16} class="text-[#E1242E]" />
          <span>{$language === 'en' ? 'Back' : 'Kembali'}</span>
        </button>

        <div class="h-4 w-px bg-white/10 hidden sm:block"></div>

        <!-- Brand Identity -->
        <div class="flex items-center gap-2">
          <span class="font-outfit font-extrabold text-base md:text-lg text-white tracking-tight">
            Market Intel Terminal
          </span>
          <span class="px-2 py-0.5 rounded-full text-[10px] font-mono font-semibold bg-emerald-500/15 text-emerald-300 border border-emerald-500/30">
            API v1.1
          </span>
        </div>
      </div>

      <!-- Right: Operational Status, WhatsApp API Key CTA, Language Toggle -->
      <div class="flex items-center gap-2 sm:gap-3">
        <div class="hidden lg:flex items-center gap-2 px-2.5 py-1 rounded-full bg-slate-900/80 border border-white/5 text-[11px] font-mono text-emerald-400">
          <span class="w-1.5 h-1.5 rounded-full bg-emerald-400 animate-pulse"></span>
          <span>{$language === 'en' ? 'System Operational' : 'Sistem Operasional'}</span>
        </div>

        <!-- Direct WhatsApp API Key Link Button (No raw phone number text) -->
        <a
          href="https://wa.me/6285183071646?text=Halo%20Admin%20Index%20Intelligence%2C%20saya%20ingin%20meminta%20kunci%20akses%20API%20resmi"
          target="_blank"
          rel="noopener noreferrer"
          class="inline-flex items-center gap-1.5 px-3 py-1.5 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold transition-all shadow-md shadow-emerald-950/40 no-underline cursor-pointer"
        >
          <WhatsappLogo size={15} weight="fill" />
          <span class="hidden sm:inline">{$language === 'en' ? 'Request API Key' : 'Minta Kunci API'}</span>
          <span class="sm:hidden">API Key</span>
        </a>

        <!-- Language Toggle -->
        <button
          on:click={toggleLanguage}
          type="button"
          class="inline-flex items-center gap-1.5 text-xs font-bold px-3 py-1.5 rounded-xl bg-slate-900 hover:bg-slate-800 text-white transition-all shadow-sm cursor-pointer border border-white/10"
          title="Ganti Bahasa / Switch Language"
        >
          <span>{$language === 'id' ? '🇮🇩 ID' : '🇺🇸 EN'}</span>
        </button>
      </div>
    </div>
  </header>

  <!-- DeepSeek Dual-Column Master Container -->
  <div class="max-w-7xl w-full mx-auto px-4 sm:px-6 md:px-8 flex-1 flex flex-col md:flex-row gap-8">
    <!-- Left Column: Sticky Sidebar Tree Navigation -->
    <aside class="w-full md:w-64 lg:w-72 flex-shrink-0 md:sticky md:top-16 md:h-[calc(100vh-4rem)] md:overflow-y-auto py-6 pr-2 border-b md:border-b-0 md:border-r border-white/5 scrollbar-none">
      <nav class="space-y-6 text-xs">
        <!-- 1. Panduan Mulai -->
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
              <span>{$language === 'en' ? 'System Overview' : 'Ikhtisar Sistem'}</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('authentication')}
              class={`w-full flex items-center gap-2.5 px-3 py-1.5 rounded-lg font-medium transition-all text-left cursor-pointer ${
                activeSection === 'authentication' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <ShieldCheck size={14} class="text-slate-400" />
              <span>{$language === 'en' ? 'Authentication' : 'Autentikasi & Kunci'}</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('base-url')}
              class={`w-full flex items-center gap-2.5 px-3 py-1.5 rounded-lg font-medium transition-all text-left cursor-pointer ${
                activeSection === 'base-url' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <Globe size={14} class="text-slate-400" />
              <span>{$language === 'en' ? 'Base URL & Environment' : 'Base URL & Lingkungan'}</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('rate-limits')}
              class={`w-full flex items-center gap-2.5 px-3 py-1.5 rounded-lg font-medium transition-all text-left cursor-pointer ${
                activeSection === 'rate-limits' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <Lightning size={14} class="text-slate-400" />
              <span>{$language === 'en' ? 'Rate Limits' : 'Batas Panggilan'}</span>
            </button>
          </div>
        </div>

        <!-- 2. Core Market Endpoints -->
        <div>
          <p class="px-3 text-[11px] font-mono font-bold uppercase tracking-wider text-slate-500 mb-2">
            {$language === 'en' ? 'MARKET APIS' : 'ENDPOINT PASAR'}
          </p>
          <div class="space-y-1 font-mono text-[11px]">
            <button
              type="button"
              on:click={() => scrollTo('endpoint-market-system')}
              class={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg transition-all text-left cursor-pointer ${
                activeSection === 'endpoint-market-system' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span class="truncate">/market-system</span>
              <span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400">GET</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('endpoint-gold-analysis')}
              class={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg transition-all text-left cursor-pointer ${
                activeSection === 'endpoint-gold-analysis' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span class="truncate">/gold-analysis</span>
              <span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400">GET</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('endpoint-news-feed')}
              class={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg transition-all text-left cursor-pointer ${
                activeSection === 'endpoint-news-feed' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span class="truncate">/news-feed</span>
              <span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400">GET</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('endpoint-corporate-actions')}
              class={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg transition-all text-left cursor-pointer ${
                activeSection === 'endpoint-corporate-actions' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span class="truncate">/corporate-actions</span>
              <span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-emerald-500/20 text-emerald-400">GET</span>
            </button>
          </div>
        </div>

        <!-- 3. AI & Agent Endpoints -->
        <div>
          <p class="px-3 text-[11px] font-mono font-bold uppercase tracking-wider text-slate-500 mb-2">
            {$language === 'en' ? 'AI & WORKFLOWS' : 'AI & WORKFLOWS'}
          </p>
          <div class="space-y-1 font-mono text-[11px]">
            <button
              type="button"
              on:click={() => scrollTo('endpoint-chat')}
              class={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg transition-all text-left cursor-pointer ${
                activeSection === 'endpoint-chat' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span class="truncate">/chat</span>
              <span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-sky-500/20 text-sky-400">POST</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('endpoint-webhooks')}
              class={`w-full flex items-center justify-between px-3 py-1.5 rounded-lg transition-all text-left cursor-pointer ${
                activeSection === 'endpoint-webhooks' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <span class="truncate">/webhooks/alerts</span>
              <span class="text-[9px] font-bold px-1.5 py-0.5 rounded bg-sky-500/20 text-sky-400">POST</span>
            </button>
          </div>
        </div>

        <!-- 4. Schemas & Status -->
        <div>
          <p class="px-3 text-[11px] font-mono font-bold uppercase tracking-wider text-slate-500 mb-2">
            {$language === 'en' ? 'REFERENCES' : 'REFERENSI'}
          </p>
          <div class="space-y-1">
            <button
              type="button"
              on:click={() => scrollTo('schemas')}
              class={`w-full flex items-center gap-2.5 px-3 py-1.5 rounded-lg font-medium transition-all text-left cursor-pointer ${
                activeSection === 'schemas' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <Database size={14} class="text-slate-400" />
              <span>{$language === 'en' ? 'Data Schemas' : 'Skema Data Model'}</span>
            </button>
            <button
              type="button"
              on:click={() => scrollTo('status-codes')}
              class={`w-full flex items-center gap-2.5 px-3 py-1.5 rounded-lg font-medium transition-all text-left cursor-pointer ${
                activeSection === 'status-codes' ? 'bg-white/10 text-white font-bold' : 'text-slate-400 hover:text-white hover:bg-white/5'
              }`}
            >
              <FileText size={14} class="text-slate-400" />
              <span>{$language === 'en' ? 'HTTP Status Codes' : 'Daftar Kode Status'}</span>
            </button>
          </div>
        </div>

        <!-- User Requested Feature: Contact Developer Button Below Sidebar (No phone number mentioned) -->
        <div class="pt-4 border-t border-white/5">
          <div class="p-3.5 rounded-2xl bg-slate-900/80 border border-white/10 text-center">
            <p class="text-[11px] font-semibold text-slate-300 mb-1">
              {$language === 'en' ? 'Need Direct Integration?' : 'Butuh Integrasi Langsung?'}
            </p>
            <p class="text-[10px] text-slate-400 mb-3">
              {$language === 'en' ? 'Reach our engineering team for custom keys & quotas.' : 'Hubungi teknisi kami untuk kunci khusus dan kuota enterprise.'}
            </p>
            <a
              href="https://wa.me/6285183071646?text=Halo%20Admin%20Index%20Intelligence%2C%20saya%20tertarik%20mengintegrasikan%20API%20Anda"
              target="_blank"
              rel="noopener noreferrer"
              class="w-full inline-flex items-center justify-center gap-2 px-3 py-2 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white text-xs font-bold transition-all shadow-md shadow-emerald-950/40 no-underline cursor-pointer"
            >
              <WhatsappLogo size={16} weight="fill" />
              <span>{$language === 'en' ? 'Contact on WhatsApp' : 'Hubungi via WhatsApp'}</span>
            </a>
          </div>
        </div>
      </nav>
    </aside>

    <!-- Right Column: Main Content Documentation & Code Console -->
    <main class="flex-1 min-w-0 py-6 md:py-8 space-y-14">
      <!-- 1. Overview -->
      <section id="overview" class="scroll-mt-24 space-y-4">
        <div class="inline-flex items-center gap-2 px-3 py-1 rounded-full bg-slate-900 text-[11px] font-mono text-slate-400 border border-white/10">
          <Sparkle size={13} class="text-[#E1242E]" />
          <span>INDEX INTELLIGENCE API PLATFORM</span>
        </div>
        
        <h1 class="text-2xl sm:text-3xl md:text-4xl font-extrabold text-white font-outfit tracking-tight">
          {$language === 'en' ? 'API Documentation & Reference' : 'Dokumentasi & Referensi API'}
        </h1>
        
        <p class="text-sm text-slate-300 leading-relaxed font-inter max-w-3xl">
          {$language === 'en'
            ? 'Market Intel Terminal provides clean RESTful endpoints delivering structured multi-asset market data, autonomous Smart Money classification, and quantitative LLM agents.'
            : 'Market Intel Terminal menyediakan endpoint RESTful berkinerja tinggi untuk data pasar multi-aset terstruktur, klasifikasi otomatis Smart Money konglomerat, dan agen kuantitatif berbasis LLM.'}
        </p>

        <!-- Quick Spec Highlights -->
        <div class="grid grid-cols-1 sm:grid-cols-3 gap-3 pt-2">
          <div class="p-4 rounded-xl bg-[#0A0E17] border border-white/5">
            <span class="text-[11px] font-mono text-slate-400">DATA FORMAT</span>
            <p class="text-sm font-bold text-white font-mono mt-1">JSON / UTF-8</p>
          </div>
          <div class="p-4 rounded-xl bg-[#0A0E17] border border-white/5">
            <span class="text-[11px] font-mono text-slate-400">DEFAULT RATE LIMIT</span>
            <p class="text-sm font-bold text-emerald-400 font-mono mt-1">60 req / min</p>
          </div>
          <div class="p-4 rounded-xl bg-[#0A0E17] border border-white/5">
            <span class="text-[11px] font-mono text-slate-400">LATENCY BENCHMARK</span>
            <p class="text-sm font-bold text-sky-400 font-mono mt-1">&lt; 45ms (P99)</p>
          </div>
        </div>
      </section>

      <!-- 2. Authentication -->
      <section id="authentication" class="scroll-mt-24 space-y-4">
        <h2 class="text-xl sm:text-2xl font-bold text-white font-outfit flex items-center gap-2">
          <ShieldCheck size={20} class="text-emerald-400" />
          <span>{$language === 'en' ? 'Authentication' : 'Autentikasi & Otorisasi'}</span>
        </h2>
        <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
          {$language === 'en'
            ? 'Authenticate your API requests by including your secret API key in the Authorization header using standard HTTP Bearer token syntax.'
            : 'Kirimkan kunci API rahasia Anda pada setiap pemanggilan endpoint melalui header HTTP Authorization dengan format Bearer token standar.'}
        </p>

        <div class="p-4 rounded-xl bg-[#0A0E17] border border-white/5 font-mono text-xs text-slate-200 overflow-x-auto">
          <span class="text-slate-500">Authorization:</span> Bearer idx_live_secret_key_prod
        </div>

        <div class="p-4 rounded-xl bg-slate-900/60 border border-white/5 flex flex-col sm:flex-row items-start sm:items-center justify-between gap-3 text-xs">
          <div>
            <p class="font-bold text-white">{$language === 'en' ? 'Need an official API key?' : 'Belum memiliki kunci API resmi?'}</p>
            <p class="text-slate-400 text-[11px] mt-0.5">{$language === 'en' ? 'Direct request to our developer desk.' : 'Permintaan instan langsung ke tim pengembang kami.'}</p>
          </div>
          <a
            href="https://wa.me/6285183071646?text=Halo%20Admin%20Index%20Intelligence%2C%20saya%20ingin%20meminta%20kunci%20akses%20API%20resmi"
            target="_blank"
            rel="noopener noreferrer"
            class="inline-flex items-center gap-2 px-3.5 py-1.5 rounded-lg bg-emerald-600 hover:bg-emerald-500 text-white font-bold no-underline cursor-pointer"
          >
            <WhatsappLogo size={14} weight="fill" />
            <span>{$language === 'en' ? 'Contact Developer' : 'Hubungi Pengembang'}</span>
          </a>
        </div>
      </section>

      <!-- 3. Base URL & Environments -->
      <section id="base-url" class="scroll-mt-24 space-y-4">
        <h2 class="text-xl sm:text-2xl font-bold text-white font-outfit flex items-center gap-2">
          <Globe size={20} class="text-sky-400" />
          <span>{$language === 'en' ? 'Base URL & Environments' : 'Base URL & Lingkungan'}</span>
        </h2>
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs border border-white/5 rounded-xl overflow-hidden bg-[#0A0E17]">
            <thead class="bg-white/5 text-slate-400 font-mono text-[11px]">
              <tr>
                <th class="py-2.5 px-4 font-semibold">{$language === 'en' ? 'Environment' : 'Lingkungan'}</th>
                <th class="py-2.5 px-4 font-semibold">Base URL</th>
                <th class="py-2.5 px-4 font-semibold">Status</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-white/5 font-mono text-[11px]">
              <tr>
                <td class="py-2.5 px-4 text-white font-bold">{$language === 'en' ? 'Production' : 'Produksi'}</td>
                <td class="py-2.5 px-4 text-emerald-300">https://api.indexintel.id/api/v1</td>
                <td class="py-2.5 px-4 text-slate-400">{$language === 'en' ? 'Active' : 'Aktif'}</td>
              </tr>
              <tr>
                <td class="py-2.5 px-4 text-white font-bold">{$language === 'en' ? 'Local Dev' : 'Lokal Dev'}</td>
                <td class="py-2.5 px-4 text-sky-300">http://localhost:8000/api/v1</td>
                <td class="py-2.5 px-4 text-slate-400">Sandbox</td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- 4. Rate Limits -->
      <section id="rate-limits" class="scroll-mt-24 space-y-4">
        <h2 class="text-xl sm:text-2xl font-bold text-white font-outfit flex items-center gap-2">
          <Lightning size={20} class="text-amber-400" />
          <span>{$language === 'en' ? 'Rate Limits' : 'Batas Panggilan'}</span>
        </h2>
        <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
          {$language === 'en'
            ? 'Free tier requests are limited to 60 calls per minute per API key. When exceeded, the server returns HTTP 429 Too Many Requests with a Retry-After header.'
            : 'Paket standar dibatasi 60 panggilan per menit untuk setiap kunci API. Jika kuota terlampaui, server mengembalikan status HTTP 429 Too Many Requests disertai header Retry-After.'}
        </p>
      </section>

      <!-- 5. Endpoint: GET /api/v1/market-system -->
      <section id="endpoint-market-system" class="scroll-mt-24 space-y-6 pt-4 border-t border-white/5">
        <div class="flex flex-wrap items-center gap-3">
          <span class="px-2 py-0.5 rounded font-mono font-bold text-xs bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
            GET
          </span>
          <code class="text-sm sm:text-base font-mono font-bold text-white">/api/v1/market-system</code>
        </div>
        
        <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
          {$language === 'en'
            ? 'Retrieve full snapshot of global and domestic market benchmarks: IHSG, S&P 500, Spot Gold, Crude Oil, and Currency rates.'
            : 'Mengambil snapshot data komprehensif pasar saham domestik dan global: IHSG, S&P 500, Emas Dunia XAU, Minyak Mentah, dan Kurs Valas.'}
        </p>

        <!-- Two Column DeepSeek Spec: Left Table, Right Code Snippet -->
        <div class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <!-- Parameter Table (5 cols on lg) -->
          <div class="lg:col-span-6 space-y-4">
            <h4 class="text-xs font-mono font-bold uppercase tracking-wider text-slate-400">Headers</h4>
            <div class="overflow-x-auto">
              <table class="w-full text-left text-xs border border-white/5 rounded-xl overflow-hidden bg-[#0A0E17]">
                <tbody class="divide-y divide-white/5 font-mono text-[11px]">
                  <tr>
                    <td class="py-2 px-3 text-slate-400">Authorization</td>
                    <td class="py-2 px-3 text-white">Bearer &lt;API_KEY&gt;</td>
                    <td class="py-2 px-3 text-red-400">{$language === 'en' ? 'Required' : 'Wajib'}</td>
                  </tr>
                  <tr>
                    <td class="py-2 px-3 text-slate-400">Accept</td>
                    <td class="py-2 px-3 text-white">application/json</td>
                    <td class="py-2 px-3 text-slate-500">{$language === 'en' ? 'Optional' : 'Opsional'}</td>
                  </tr>
                </tbody>
              </table>
            </div>

            <h4 class="text-xs font-mono font-bold uppercase tracking-wider text-slate-400 pt-2">
              {$language === 'en' ? 'Query Parameters' : 'Parameter Kueri'}
            </h4>
            <div class="overflow-x-auto">
              <table class="w-full text-left text-xs border border-white/5 rounded-xl overflow-hidden bg-[#0A0E17]">
                <tbody class="divide-y divide-white/5 text-[11px]">
                  <tr>
                    <td class="py-2 px-3 font-mono text-emerald-300">symbols</td>
                    <td class="py-2 px-3 font-mono text-slate-400">string</td>
                    <td class="py-2 px-3 text-slate-400">
                      {$language === 'en' ? 'Filter specific tickers such as ^JKSE, ^GSPC' : 'Filter ticker spesifik seperti ^JKSE, ^GSPC'}
                    </td>
                  </tr>
                  <tr>
                    <td class="py-2 px-3 font-mono text-emerald-300">fresh</td>
                    <td class="py-2 px-3 font-mono text-slate-400">boolean</td>
                    <td class="py-2 px-3 text-slate-400">
                      {$language === 'en' ? 'Force scraper bypass Redis cache' : 'Force scraper bypass cache Redis'}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <!-- Code Snippet Console (6 cols on lg) -->
          <div class="lg:col-span-6 rounded-2xl bg-[#0A0E17] border border-white/10 overflow-hidden shadow-xl">
            <!-- Code Tab Bar -->
            <div class="flex items-center justify-between px-3 py-2 bg-slate-900/90 border-b border-white/5">
              <div class="flex items-center gap-1 font-mono text-[11px]">
                <button
                  type="button"
                  on:click={() => (marketCodeTab = 'curl')}
                  class={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                    marketCodeTab === 'curl' ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  cURL
                </button>
                <button
                  type="button"
                  on:click={() => (marketCodeTab = 'python')}
                  class={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                    marketCodeTab === 'python' ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Python
                </button>
                <button
                  type="button"
                  on:click={() => (marketCodeTab = 'node')}
                  class={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                    marketCodeTab === 'node' ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Node.js
                </button>
                <button
                  type="button"
                  on:click={() => (marketCodeTab = 'json')}
                  class={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                    marketCodeTab === 'json' ? 'bg-emerald-500/20 text-emerald-300 font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  200 OK
                </button>
              </div>

              <!-- Copy Button -->
              <button
                type="button"
                on:click={() => copyText(snippets.marketSystem[marketCodeTab], 'market-' + marketCodeTab)}
                class="inline-flex items-center gap-1 text-[10px] font-mono font-semibold px-2 py-0.5 rounded bg-white/5 hover:bg-white/10 text-slate-300 transition-all cursor-pointer"
                title="Salin kode"
              >
                {#if copiedSnippet === 'market-' + marketCodeTab}
                  <Check size={12} class="text-emerald-400" />
                  <span class="text-emerald-400">{$language === 'en' ? 'Copied' : 'Tersalin'}</span>
                {:else}
                  <Copy size={12} />
                  <span>{$language === 'en' ? 'Copy' : 'Salin'}</span>
                {/if}
              </button>
            </div>

            <!-- Code Body -->
            <pre class="p-4 text-xs font-mono text-slate-200 overflow-x-auto leading-relaxed max-h-80 scrollbar-none"><code>{snippets.marketSystem[marketCodeTab]}</code></pre>
          </div>
        </div>
      </section>

      <!-- 6. Endpoint: GET /api/v1/gold-analysis -->
      <section id="endpoint-gold-analysis" class="scroll-mt-24 space-y-6 pt-4 border-t border-white/5">
        <div class="flex flex-wrap items-center gap-3">
          <span class="px-2 py-0.5 rounded font-mono font-bold text-xs bg-emerald-500/20 text-emerald-400 border border-emerald-500/30">
            GET
          </span>
          <code class="text-sm sm:text-base font-mono font-bold text-white">/api/v1/gold-analysis</code>
        </div>
        
        <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
          {$language === 'en'
            ? 'Real-time spot gold pricing, multi-ratio macro indicators (Gold-to-Silver, Gold-to-Oil), and institutional algorithmic buy/sell recommendations.'
            : 'Harga spot emas dunia real-time, rasio makro multi-aset, dan rekomendasi beli atau jual berbasis sinyal kuantitatif.'}
        </p>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div class="lg:col-span-6 space-y-4">
            <h4 class="text-xs font-mono font-bold uppercase tracking-wider text-slate-400">
              {$language === 'en' ? 'Response Highlights' : 'Sorotan Respons'}
            </h4>
            <div class="space-y-2 text-xs">
              <div class="p-3 rounded-xl bg-[#0A0E17] border border-white/5">
                <span class="font-mono text-emerald-300">spot_price</span>
                <p class="text-slate-400 text-[11px] mt-0.5">
                  {$language === 'en' ? 'Spot prices per USD troy ounce and IDR per gram conversion.' : 'Harga spot per troy ounce USD dan konversi rupiah per gram.'}
                </p>
              </div>
              <div class="p-3 rounded-xl bg-[#0A0E17] border border-white/5">
                <span class="font-mono text-emerald-300">macro_ratios</span>
                <p class="text-slate-400 text-[11px] mt-0.5">
                  {$language === 'en' ? 'Gold/Silver and Gold/Oil risk rotation indicators.' : 'Rasio Gold/Silver dan Gold/Oil sebagai indikator rotasi risiko.'}
                </p>
              </div>
              <div class="p-3 rounded-xl bg-[#0A0E17] border border-white/5">
                <span class="font-mono text-emerald-300">recommendation</span>
                <p class="text-slate-400 text-[11px] mt-0.5">
                  {$language === 'en' ? 'Investment strategy classification with objective price targets.' : 'Klasifikasi strategi investasi beserta target harga objektif.'}
                </p>
              </div>
            </div>
          </div>

          <div class="lg:col-span-6 rounded-2xl bg-[#0A0E17] border border-white/10 overflow-hidden shadow-xl">
            <div class="flex items-center justify-between px-3 py-2 bg-slate-900/90 border-b border-white/5">
              <div class="flex items-center gap-1 font-mono text-[11px]">
                <button
                  type="button"
                  on:click={() => (goldCodeTab = 'curl')}
                  class={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                    goldCodeTab === 'curl' ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  cURL
                </button>
                <button
                  type="button"
                  on:click={() => (goldCodeTab = 'python')}
                  class={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                    goldCodeTab === 'python' ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Python
                </button>
                <button
                  type="button"
                  on:click={() => (goldCodeTab = 'json')}
                  class={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                    goldCodeTab === 'json' ? 'bg-emerald-500/20 text-emerald-300 font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  200 OK
                </button>
              </div>

              <button
                type="button"
                on:click={() => copyText(snippets.goldAnalysis[goldCodeTab], 'gold-' + goldCodeTab)}
                class="inline-flex items-center gap-1 text-[10px] font-mono font-semibold px-2 py-0.5 rounded bg-white/5 hover:bg-white/10 text-slate-300 transition-all cursor-pointer"
              >
                {#if copiedSnippet === 'gold-' + goldCodeTab}
                  <Check size={12} class="text-emerald-400" />
                  <span class="text-emerald-400">{$language === 'en' ? 'Copied' : 'Tersalin'}</span>
                {:else}
                  <Copy size={12} />
                  <span>{$language === 'en' ? 'Copy' : 'Salin'}</span>
                {/if}
              </button>
            </div>

            <pre class="p-4 text-xs font-mono text-slate-200 overflow-x-auto leading-relaxed max-h-80 scrollbar-none"><code>{snippets.goldAnalysis[goldCodeTab]}</code></pre>
          </div>
        </div>
      </section>

      <!-- 7. Endpoint: POST /api/v1/chat -->
      <section id="endpoint-chat" class="scroll-mt-24 space-y-6 pt-4 border-t border-white/5">
        <div class="flex flex-wrap items-center gap-3">
          <span class="px-2 py-0.5 rounded font-mono font-bold text-xs bg-sky-500/20 text-sky-400 border border-sky-500/30">
            POST
          </span>
          <code class="text-sm sm:text-base font-mono font-bold text-white">/api/v1/chat</code>
        </div>
        
        <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
          {$language === 'en'
            ? 'Interactive quantitative LLM analyst endpoint with memory context and autonomous cross-market reasoning capability.'
            : 'Endpoint asisten analis kuantitatif berbasis LLM dengan konteks memori dan kemampuan penalaran lintas pasar modal.'}
        </p>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div class="lg:col-span-6 space-y-4">
            <h4 class="text-xs font-mono font-bold uppercase tracking-wider text-slate-400">
              {$language === 'en' ? 'Request Body Payload' : 'Payload Permintaan'}
            </h4>
            <div class="overflow-x-auto">
              <table class="w-full text-left text-xs border border-white/5 rounded-xl overflow-hidden bg-[#0A0E17]">
                <tbody class="divide-y divide-white/5 text-[11px]">
                  <tr>
                    <td class="py-2 px-3 font-mono text-sky-300">message</td>
                    <td class="py-2 px-3 font-mono text-slate-400">string</td>
                    <td class="py-2 px-3 text-red-400 font-mono">{$language === 'en' ? 'Required' : 'Wajib'}</td>
                    <td class="py-2 px-3 text-slate-300">
                      {$language === 'en' ? 'Market research inquiry query' : 'Pertanyaan analisis pasar dari pengguna'}
                    </td>
                  </tr>
                  <tr>
                    <td class="py-2 px-3 font-mono text-sky-300">stream</td>
                    <td class="py-2 px-3 font-mono text-slate-400">boolean</td>
                    <td class="py-2 px-3 text-slate-500 font-mono">{$language === 'en' ? 'Optional' : 'Opsional'}</td>
                    <td class="py-2 px-3 text-slate-300">
                      {$language === 'en' ? 'Enable Server-Sent Events (SSE)' : 'Aktifkan server-sent events SSE'}
                    </td>
                  </tr>
                </tbody>
              </table>
            </div>
          </div>

          <div class="lg:col-span-6 rounded-2xl bg-[#0A0E17] border border-white/10 overflow-hidden shadow-xl">
            <div class="flex items-center justify-between px-3 py-2 bg-slate-900/90 border-b border-white/5">
              <div class="flex items-center gap-1 font-mono text-[11px]">
                <button
                  type="button"
                  on:click={() => (chatCodeTab = 'curl')}
                  class={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                    chatCodeTab === 'curl' ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  cURL
                </button>
                <button
                  type="button"
                  on:click={() => (chatCodeTab = 'python')}
                  class={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                    chatCodeTab === 'python' ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Python
                </button>
                <button
                  type="button"
                  on:click={() => (chatCodeTab = 'json')}
                  class={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                    chatCodeTab === 'json' ? 'bg-emerald-500/20 text-emerald-300 font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  200 OK
                </button>
              </div>

              <button
                type="button"
                on:click={() => copyText(snippets.chat[chatCodeTab], 'chat-' + chatCodeTab)}
                class="inline-flex items-center gap-1 text-[10px] font-mono font-semibold px-2 py-0.5 rounded bg-white/5 hover:bg-white/10 text-slate-300 transition-all cursor-pointer"
              >
                {#if copiedSnippet === 'chat-' + chatCodeTab}
                  <Check size={12} class="text-emerald-400" />
                  <span class="text-emerald-400">{$language === 'en' ? 'Copied' : 'Tersalin'}</span>
                {:else}
                  <Copy size={12} />
                  <span>{$language === 'en' ? 'Copy' : 'Salin'}</span>
                {/if}
              </button>
            </div>

            <pre class="p-4 text-xs font-mono text-slate-200 overflow-x-auto leading-relaxed max-h-80 scrollbar-none"><code>{snippets.chat[chatCodeTab]}</code></pre>
          </div>
        </div>
      </section>

      <!-- 8. Endpoint: POST /api/v1/webhooks/alerts -->
      <section id="endpoint-webhooks" class="scroll-mt-24 space-y-6 pt-4 border-t border-white/5">
        <div class="flex flex-wrap items-center gap-3">
          <span class="px-2 py-0.5 rounded font-mono font-bold text-xs bg-sky-500/20 text-sky-400 border border-sky-500/30">
            POST
          </span>
          <code class="text-sm sm:text-base font-mono font-bold text-white">/api/v1/webhooks/alerts</code>
        </div>
        
        <p class="text-xs sm:text-sm text-slate-300 leading-relaxed">
          {$language === 'en'
            ? 'Forward high-priority market alerts directly to WhatsApp via WAHA HTTP client integration for Konglomerat moves and critical price breaks.'
            : 'Mengirimkan notifikasi prioritas tinggi langsung ke nomor WhatsApp melalui integrasi klien WAHA untuk crossing konglomerat dan pergerakan ekstrem.'}
        </p>

        <div class="grid grid-cols-1 lg:grid-cols-12 gap-6 items-start">
          <div class="lg:col-span-6 space-y-4">
            <h4 class="text-xs font-mono font-bold uppercase tracking-wider text-slate-400">
              {$language === 'en' ? 'Alert Classifications' : 'Klasifikasi Notifikasi'}
            </h4>
            <div class="space-y-2 text-xs">
              <div class="p-3 rounded-xl bg-[#0A0E17] border border-white/5">
                <span class="font-mono text-amber-400 font-bold">KONGLO_MOVE</span>
                <p class="text-slate-400 text-[11px] mt-0.5">
                  {$language === 'en' ? 'Block crossing transactions by top conglomerates and controlling shareholders.' : 'Crossing transaksi jumbo pengendali dan konglomerat papan atas.'}
                </p>
              </div>
              <div class="p-3 rounded-xl bg-[#0A0E17] border border-white/5">
                <span class="font-mono text-emerald-400 font-bold">BACKDOOR_LISTING</span>
                <p class="text-slate-400 text-[11px] mt-0.5">
                  {$language === 'en' ? 'Acquisitions of shell companies or injections of major new business assets.' : 'Akuisisi emiten tidur atau injeksi aset bisnis baru.'}
                </p>
              </div>
              <div class="p-3 rounded-xl bg-[#0A0E17] border border-white/5">
                <span class="font-mono text-sky-400 font-bold">GOLD_BREAKOUT</span>
                <p class="text-slate-400 text-[11px] mt-0.5">
                  {$language === 'en' ? 'Breakouts past critical technical resistance on global spot gold.' : 'Penembusan level resistensi harga emas dunia XAU/USD.'}
                </p>
              </div>
            </div>
          </div>

          <div class="lg:col-span-6 rounded-2xl bg-[#0A0E17] border border-white/10 overflow-hidden shadow-xl">
            <div class="flex items-center justify-between px-3 py-2 bg-slate-900/90 border-b border-white/5">
              <div class="flex items-center gap-1 font-mono text-[11px]">
                <button
                  type="button"
                  on:click={() => (webhookCodeTab = 'curl')}
                  class={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                    webhookCodeTab === 'curl' ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  cURL
                </button>
                <button
                  type="button"
                  on:click={() => (webhookCodeTab = 'python')}
                  class={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                    webhookCodeTab === 'python' ? 'bg-white/15 text-white font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  Python
                </button>
                <button
                  type="button"
                  on:click={() => (webhookCodeTab = 'json')}
                  class={`px-2.5 py-1 rounded-md transition-all cursor-pointer ${
                    webhookCodeTab === 'json' ? 'bg-emerald-500/20 text-emerald-300 font-bold' : 'text-slate-400 hover:text-white'
                  }`}
                >
                  200 OK
                </button>
              </div>

              <button
                type="button"
                on:click={() => copyText(snippets.webhook[webhookCodeTab], 'wh-' + webhookCodeTab)}
                class="inline-flex items-center gap-1 text-[10px] font-mono font-semibold px-2 py-0.5 rounded bg-white/5 hover:bg-white/10 text-slate-300 transition-all cursor-pointer"
              >
                {#if copiedSnippet === 'wh-' + webhookCodeTab}
                  <Check size={12} class="text-emerald-400" />
                  <span class="text-emerald-400">{$language === 'en' ? 'Copied' : 'Tersalin'}</span>
                {:else}
                  <Copy size={12} />
                  <span>{$language === 'en' ? 'Copy' : 'Salin'}</span>
                {/if}
              </button>
            </div>

            <pre class="p-4 text-xs font-mono text-slate-200 overflow-x-auto leading-relaxed max-h-80 scrollbar-none"><code>{snippets.webhook[webhookCodeTab]}</code></pre>
          </div>
        </div>
      </section>

      <!-- 9. Data Schemas -->
      <section id="schemas" class="scroll-mt-24 space-y-4 pt-4 border-t border-white/5">
        <h2 class="text-xl sm:text-2xl font-bold text-white font-outfit flex items-center gap-2">
          <Database size={20} class="text-purple-400" />
          <span>{$language === 'en' ? 'Core Data Schemas' : 'Skema Data & Model'}</span>
        </h2>
        <div class="grid grid-cols-1 sm:grid-cols-2 gap-4 text-xs">
          <div class="p-4 rounded-xl bg-[#0A0E17] border border-white/5 space-y-2">
            <h4 class="font-mono font-bold text-white">MarketQuote Model</h4>
            <p class="text-slate-400 text-[11px]">
              {$language === 'en'
                ? 'Stores ticker, exchange name, spot price, daily change percentage, trading volume, and validation timestamps.'
                : 'Menyimpan ticker, nama bursa, harga spot, persentase perubahan harian, volume transaksi, dan timestamp validasi sumber data.'}
            </p>
          </div>
          <div class="p-4 rounded-xl bg-[#0A0E17] border border-white/5 space-y-2">
            <h4 class="font-mono font-bold text-white">CorporateAction Model</h4>
            <p class="text-slate-400 text-[11px]">
              {$language === 'en'
                ? 'Stores 3-category classification, target ticker, transaction valuation, conglomerate entity, and executive AI summary.'
                : 'Menyimpan klasifikasi 3 kategori, emiten terkait, nilai transaksi, aktor konglomerat, dan ringkasan eksekutif AI.'}
            </p>
          </div>
        </div>
      </section>

      <!-- 10. HTTP Status Codes -->
      <section id="status-codes" class="scroll-mt-24 space-y-4 pt-4 border-t border-white/5">
        <h2 class="text-xl sm:text-2xl font-bold text-white font-outfit flex items-center gap-2">
          <FileText size={20} class="text-slate-400" />
          <span>{$language === 'en' ? 'HTTP Status Codes' : 'Daftar Kode Status HTTP'}</span>
        </h2>
        <div class="overflow-x-auto">
          <table class="w-full text-left text-xs border border-white/5 rounded-xl overflow-hidden bg-[#0A0E17]">
            <thead class="bg-white/5 text-slate-400 font-mono text-[11px]">
              <tr>
                <th class="py-2.5 px-4 font-semibold">{$language === 'en' ? 'Code' : 'Kode'}</th>
                <th class="py-2.5 px-4 font-semibold">Status</th>
                <th class="py-2.5 px-4 font-semibold">{$language === 'en' ? 'Explanation & Resolution' : 'Penjelasan & Solusi'}</th>
              </tr>
            </thead>
            <tbody class="divide-y divide-white/5 text-[11px]">
              <tr>
                <td class="py-2.5 px-4 font-mono font-bold text-emerald-400">200</td>
                <td class="py-2.5 px-4 font-mono text-white">OK</td>
                <td class="py-2.5 px-4 text-slate-300">
                  {$language === 'en' ? 'Request was successful and payload is fully returned.' : 'Permintaan berhasil diproses dan data dikembalikan secara lengkap.'}
                </td>
              </tr>
              <tr>
                <td class="py-2.5 px-4 font-mono font-bold text-amber-400">400</td>
                <td class="py-2.5 px-4 font-mono text-white">Bad Request</td>
                <td class="py-2.5 px-4 text-slate-300">
                  {$language === 'en' ? 'Invalid JSON payload structure or required fields missing.' : 'Format payload JSON tidak valid atau parameter wajib belum disertakan.'}
                </td>
              </tr>
              <tr>
                <td class="py-2.5 px-4 font-mono font-bold text-red-400">401</td>
                <td class="py-2.5 px-4 font-mono text-white">Unauthorized</td>
                <td class="py-2.5 px-4 text-slate-300">
                  {$language === 'en' ? 'Missing API key or expired Bearer token.' : 'Kunci API tidak ditemukan atau token Bearer kedaluwarsa.'}
                </td>
              </tr>
              <tr>
                <td class="py-2.5 px-4 font-mono font-bold text-amber-400">429</td>
                <td class="py-2.5 px-4 font-mono text-white">Too Many Requests</td>
                <td class="py-2.5 px-4 text-slate-300">
                  {$language === 'en' ? 'Rate limit exceeded. Retry following the Retry-After header.' : 'Batas kuota panggilan terlampaui. Tunggu sesuai header Retry-After.'}
                </td>
              </tr>
              <tr>
                <td class="py-2.5 px-4 font-mono font-bold text-red-400">500</td>
                <td class="py-2.5 px-4 font-mono text-white">Internal Server Error</td>
                <td class="py-2.5 px-4 text-slate-300">
                  {$language === 'en' ? 'Unexpected backend exception or scraper connection fault.' : 'Gangguan tak terduga pada server backend atau koneksi scraper bursa.'}
                </td>
              </tr>
            </tbody>
          </table>
        </div>
      </section>

      <!-- Bottom Contact Callout Banner (User Requirement: Contact Developer on WhatsApp, No phone number text) -->
      <section class="p-6 sm:p-8 rounded-2xl bg-gradient-to-r from-slate-900 to-[#0A0E17] border border-white/10 flex flex-col sm:flex-row items-center justify-between gap-6 shadow-2xl">
        <div class="space-y-1 text-center sm:text-left">
          <div class="inline-flex items-center gap-2 px-2.5 py-0.5 rounded-full bg-emerald-500/10 text-emerald-400 text-[10px] font-mono border border-emerald-500/20 mb-1">
            <WhatsappLogo size={13} weight="fill" />
            <span>{$language === 'en' ? 'FAST DEVELOPER RESPONSE' : 'RESPONS CEPAT PENGEMBANG'}</span>
          </div>
          <h3 class="text-lg sm:text-xl font-bold text-white font-outfit">
            {$language === 'en' ? 'Questions About API Architecture or Custom Feeds?' : 'Punya Pertanyaan Arsitektur atau Custom Feeds?'}
          </h3>
          <p class="text-xs sm:text-sm text-slate-400 max-w-xl">
            {$language === 'en'
              ? 'Our quantitative engineering desk is ready to assist with integration, sandbox credentials, or high-throughput enterprise pipelines.'
              : 'Tim teknis kami siap membantu integrasi langsung, kredensial sandbox pengujian, atau pipeline enterprise throughput tinggi.'}
          </p>
        </div>

        <a
          href="https://wa.me/6285183071646?text=Halo%20Admin%20Index%20Intelligence%2C%20saya%20ingin%20berkonsultasi%20terkait%20integrasi%20API"
          target="_blank"
          rel="noopener noreferrer"
          class="flex-shrink-0 inline-flex items-center gap-2.5 px-5 py-3 rounded-xl bg-emerald-600 hover:bg-emerald-500 text-white font-bold text-xs sm:text-sm transition-all shadow-lg shadow-emerald-950/50 no-underline cursor-pointer"
        >
          <WhatsappLogo size={18} weight="fill" />
          <span>{$language === 'en' ? 'Contact Developer on WhatsApp' : 'Hubungi Tim Pengembang via WhatsApp'}</span>
        </a>
      </section>
    </main>
  </div>

  <Footer />
</div>

<style>
  /* Clean scrollbar styling for modern docs */
  .scrollbar-none::-webkit-scrollbar {
    display: none;
  }
  .scrollbar-none {
    -ms-overflow-style: none;
    scrollbar-width: none;
  }
</style>
