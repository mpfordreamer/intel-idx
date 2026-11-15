<script lang="ts">
  import { onMount, tick } from 'svelte';
  import { page } from '$app/stores';
  import { t, language } from '../../lib/i18n';
  import {
    chatMessages,
    inputChatText,
    isChatLoading,
    submitChatMessage,
  } from '../../controllers/chatController';
  import {
    ChatCircleDots,
    X,
    PaperPlaneRight,
    Sparkle,
    Robot,
  } from 'phosphor-svelte';

  let isChatOpen = false;
  let chatBodyRef: HTMLDivElement | null = null;
  let openThinkingIds: Record<string, boolean> = {};

  function toggleThinking(id: string) {
    openThinkingIds[id] = !openThinkingIds[id];
  }

  async function scrollToBottom() {
    await tick();
    if (chatBodyRef) {
      chatBodyRef.scrollTop = chatBodyRef.scrollHeight;
    }
  }

  $: if (isChatOpen && ($chatMessages || $isChatLoading)) {
    scrollToBottom();
  }

  function toggleChat() {
    isChatOpen = !isChatOpen;
    if (isChatOpen) {
      scrollToBottom();
    }
  }

  async function handleSend(e: Event) {
    e.preventDefault();
    await submitChatMessage();
  }
</script>

{#if $page.url.pathname !== '/chat'}
  <!-- Floating In-Page Chat Popup Modal Dialog -->
  {#if isChatOpen}
    <div
      class="fixed bottom-[88px] sm:bottom-[94px] right-4 sm:right-6 z-[100] w-[92vw] sm:w-[420px] h-[530px] max-h-[80vh] flex flex-col rounded-2xl bg-[#0B1120]/95 border border-slate-700/80 shadow-[0_20px_60px_rgba(0,0,0,0.8)] backdrop-blur-2xl overflow-hidden pointer-events-auto transition-all duration-200"
    >
      <!-- Chat Dialog Header -->
      <div class="px-4 py-3 bg-[#0F172A] border-b border-slate-800 flex items-center justify-between gap-2 shrink-0">
        <div class="flex items-center gap-2.5">
          <div class="w-8 h-8 rounded-lg bg-gradient-to-br from-[#E1242E] to-[#B91C1C] flex items-center justify-center text-white shadow-[0_0_12px_rgba(225,36,46,0.4)]">
            <Robot size={18} weight="fill" />
          </div>
          <div>
            <div class="flex items-center gap-1.5">
              <span class="font-outfit font-bold text-sm text-white">{$t("floating.tanyaAi")}</span>
              <span class="relative flex h-2 w-2" title={$t("floating.onlineStatus")}>
                <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
                <span class="relative inline-flex rounded-full h-2 w-2 bg-emerald-500"></span>
              </span>
            </div>
            <p class="text-[10px] text-slate-400 leading-none mt-0.5">
              {$language === 'en' ? "Autonomous Market Intelligence" : "Didukung AI Autonomous Mode"}
            </p>
          </div>
        </div>

        <div class="flex items-center gap-2">
          <!-- Autonomous AI Engine Badge (Replaces manual persona select) -->
          <div
            class="flex items-center gap-1.5 px-2.5 py-1 rounded-full bg-[#E1242E]/10 border border-[#E1242E]/25 text-[#E1242E] text-[10px] font-semibold"
            title="AI Autonomous Mode Active"
          >
            <Sparkle size={12} weight="fill" />
            <span class="hidden sm:inline">AI Autonomous Mode</span>
            <span class="sm:hidden">AI</span>
          </div>

          <!-- Close Modal Button -->
          <button
            type="button"
            on:click={() => (isChatOpen = false)}
            class="p-1.5 rounded-lg text-slate-400 hover:text-white hover:bg-slate-800 transition-colors cursor-pointer"
            aria-label={$language === 'en' ? "Close Chat" : "Tutup Chat"}
          >
            <X size={18} />
          </button>
        </div>
      </div>

      <!-- Chat Messages Scrollable Body -->
      <div
        bind:this={chatBodyRef}
        class="flex-1 overflow-y-auto p-3.5 space-y-3 text-xs leading-relaxed"
      >
        {#each $chatMessages as msg (msg.id)}
          {#if msg.sender === 'user'}
            <div class="flex justify-end">
              <div class="max-w-[85%] bg-[#E1242E] text-white px-3.5 py-2 rounded-2xl rounded-tr-sm shadow-md">
                <p class="whitespace-pre-wrap">{msg.text}</p>
                <div class="text-[9px] text-white/70 text-right mt-1 font-mono">
                  {msg.timestamp}
                </div>
              </div>
            </div>
          {:else}
            <div class="flex items-start gap-2 ai-bubble-animate">
              <div class="w-6 h-6 rounded-md bg-slate-800 border border-slate-700/80 text-[#E1242E] flex items-center justify-center shrink-0 mt-0.5 shadow-[0_0_8px_rgba(225,36,46,0.15)]">
                <Sparkle size={12} weight="fill" />
              </div>
              <div class="max-w-[85%] bg-slate-900/90 border border-slate-700/70 text-slate-200 px-3.5 py-2.5 rounded-2xl rounded-tl-sm shadow-[0_4px_20px_rgba(0,0,0,0.35),0_0_12px_rgba(225,36,46,0.12)] hover:border-slate-600/80 transition-all duration-300">
                {#if msg.personaName}
                  <div class="text-[10px] font-bold text-amber-400 mb-1 flex items-center gap-1">
                    <span>✦ {msg.personaName && !msg.personaName.toLowerCase().includes('hermes') && msg.personaName !== 'AUTO_HERMES' ? msg.personaName : 'AI Analyst'}</span>
                  </div>
                {/if}
                {#if msg.thinking}
                  <div class="mb-2 rounded-xl bg-slate-950/80 border border-slate-800 p-2 text-[11px]">
                    <button
                      type="button"
                      on:click={() => toggleThinking(msg.id)}
                      class="flex items-center justify-between w-full text-slate-400 hover:text-slate-200 cursor-pointer font-medium"
                    >
                      <span class="flex items-center gap-1.5">
                        <span class="w-1.5 h-1.5 rounded-full bg-amber-400 animate-pulse"></span>
                        <span>{$language === 'en' ? "Market Analysis Reasoning" : "Proses Berpikir Analisis Pasar"}</span>
                      </span>
                      <span class="text-[10px] text-slate-500">{openThinkingIds[msg.id] ? ($language === 'en' ? "Hide" : "Tutup") : ($language === 'en' ? "View" : "Lihat")}</span>
                    </button>
                    {#if openThinkingIds[msg.id]}
                      <div class="mt-2 pt-2 border-t border-slate-800/80 text-slate-400 font-mono text-[10px] whitespace-pre-wrap leading-relaxed max-h-48 overflow-y-auto">
                        {msg.thinking}
                      </div>
                    {/if}
                  </div>
                {/if}
                <div class="whitespace-pre-wrap font-sans text-xs sm:text-sm leading-relaxed text-slate-200">{msg.text.replace(/\*\*/g, '')}</div>
                <div class="text-[9px] text-slate-500 mt-1 font-mono">
                  {msg.timestamp}
                </div>
              </div>
            </div>
          {/if}
        {/each}

        {#if $isChatLoading}
          <div class="flex items-start gap-2">
            <div class="w-6 h-6 rounded-md bg-slate-800 border border-slate-700 text-[#E1242E] flex items-center justify-center shrink-0 animate-pulse">
              <Sparkle size={12} weight="fill" />
            </div>
            <div class="bg-slate-900/90 border border-slate-800 text-slate-400 px-3.5 py-2 rounded-2xl rounded-tl-sm flex items-center gap-2">
              <span class="w-1.5 h-1.5 rounded-full bg-[#E1242E] animate-ping"></span>
              <span class="text-[11px]">{$language === 'en' ? "Analyzing market dynamics in depth..." : "Menganalisis pasar secara mendalam..."}</span>
            </div>
          </div>
        {/if}
      </div>

      <!-- Quick Prompt Suggestion Pills if only welcome message exists -->
      {#if $chatMessages.length === 1 && $chatMessages[0].id === 'init' && !$isChatLoading}
        <div class="px-3 pb-2 flex items-center gap-1.5 overflow-x-auto no-scrollbar shrink-0">
          <button
            type="button"
            on:click={() => { $inputChatText = $language === 'en' ? 'How is BBCA economic moat and valuation?' : 'Bagaimana moat dan valuasi saham BBCA?'; }}
            class="px-2.5 py-1 rounded-lg bg-slate-800/80 hover:bg-slate-700 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white whitespace-nowrap transition-colors cursor-pointer"
          >
            📊 BBCA
          </button>
          <button
            type="button"
            on:click={() => { $inputChatText = $language === 'en' ? 'What is the macro outlook for Spot Gold XAU/USD?' : 'Bagaimana prospek makro emas spot XAU/USD?'; }}
            class="px-2.5 py-1 rounded-lg bg-slate-800/80 hover:bg-slate-700 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white whitespace-nowrap transition-colors cursor-pointer"
          >
            🥇 Gold XAU
          </button>
          <button
            type="button"
            on:click={() => { $inputChatText = $language === 'en' ? 'Analyze NVDA forward PE and PEG ratio' : 'Analisis rasio forward PE dan PEG NVDA'; }}
            class="px-2.5 py-1 rounded-lg bg-slate-800/80 hover:bg-slate-700 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white whitespace-nowrap transition-colors cursor-pointer"
          >
            🚀 NVDA PEG
          </button>
        </div>
      {/if}

      <!-- Chat Input Footer -->
      <form
        on:submit={handleSend}
        class="p-2.5 bg-[#0F172A] border-t border-slate-800 flex items-center gap-2 shrink-0"
      >
        <input
          type="text"
          bind:value={$inputChatText}
          placeholder={$t("chat.input.placeholder")}
          class="flex-1 bg-slate-900 border border-slate-700/80 rounded-xl px-3 py-2 text-xs text-white placeholder-slate-500 outline-none focus:border-[#E1242E] transition-colors"
          disabled={$isChatLoading}
        />
        <button
          type="submit"
          disabled={$isChatLoading || !$inputChatText.trim()}
          class="p-2 rounded-xl bg-[#E1242E] hover:bg-[#B91C1C] disabled:opacity-50 disabled:cursor-not-allowed text-white transition-all cursor-pointer shadow-md shadow-[#E1242E]/30"
          aria-label={$language === 'en' ? "Send Message" : "Kirim Pesan"}
        >
          <PaperPlaneRight size={16} weight="fill" />
        </button>
      </form>
    </div>
  {/if}

  <!-- Modern Circular Icon-Only Floating Action Button (FAB) Toggle -->
  <div class="fixed bottom-6 right-6 z-[90] group">
    <!-- Tooltip on hover (hidden when chat open) -->
    {#if !isChatOpen}
      <div
        class="absolute bottom-full right-0 mb-3 px-3.5 py-1.5 rounded-lg bg-slate-900/95 border border-slate-700/80 shadow-2xl text-xs text-slate-200 whitespace-nowrap opacity-0 translate-y-1 group-hover:opacity-100 group-hover:translate-y-0 transition-all duration-200 pointer-events-none"
      >
        <div class="flex items-center gap-1.5 font-medium">
          <span class="text-[#E1242E]">✦</span>
          <span>{$t("floating.tooltip")}</span>
        </div>
        <div class="absolute top-full right-5 -mt-1 border-4 border-transparent border-t-slate-900/95"></div>
      </div>
    {/if}

    <button
      type="button"
      on:click|stopPropagation={toggleChat}
      aria-label={$t("floating.tanyaAi")}
      class="relative flex items-center justify-center w-12 h-12 md:w-14 md:h-14 rounded-full bg-slate-900/90 backdrop-blur-md border border-[#E1242E]/50 text-white shadow-2xl shadow-[#E1242E]/30 hover:shadow-[#E1242E]/60 hover:border-[#E1242E] hover:scale-105 active:scale-95 transition-all duration-300 cursor-pointer"
    >
      <!-- Pulsing Active Status Indicator in Top-Right Corner -->
      <span class="absolute -top-0.5 -right-0.5 flex h-3 w-3">
        <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-75"></span>
        <span class="relative inline-flex rounded-full h-3 w-3 bg-emerald-500 border-2 border-slate-950"></span>
      </span>

      <!-- AI Chat Icon Only (Toggles between Chat Icon and Close X) -->
      {#if isChatOpen}
        <X size={24} class="text-white transition-all duration-300" />
      {:else}
        <ChatCircleDots
          size={24}
          weight="fill"
          class="text-[#E1242E] group-hover:scale-110 group-hover:rotate-6 transition-all duration-300"
        />
      {/if}
    </button>
  </div>
{/if}

<style>
  @keyframes aiMessagePop {
    0% {
      opacity: 0;
      transform: translateY(6px) scale(0.98);
    }
    60% {
      transform: translateY(-1px) scale(1.005);
    }
    100% {
      opacity: 1;
      transform: translateY(0) scale(1);
    }
  }

  .ai-bubble-animate {
    animation: aiMessagePop 0.3s cubic-bezier(0.16, 1, 0.3, 1) forwards;
  }
</style>
