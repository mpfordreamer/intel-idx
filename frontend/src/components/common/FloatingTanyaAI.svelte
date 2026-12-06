<script lang="ts">
  import { onMount, onDestroy, tick } from 'svelte';
  import { page } from '$app/stores';
  import { t, language } from '../../lib/i18n';
  import {
    chatMessages,
    inputChatText,
    isChatLoading,
    landingChatMessages,
    landingInputChatText,
    isLandingChatLoading,
    lastAiCompleted,
    submitChatMessage,
    ensureChatHistory,
    resetChatSession,
    type ChatScope,
  } from '../../controllers/chatController';
  import {
    ArrowsClockwise,
    ChatCircleDots,
    X,
    PaperPlaneRight,
    Robot,
  } from 'phosphor-svelte';

  let isChatOpen = false;
  let chatBodyRef: HTMLDivElement | null = null;
  let chatInputRef: HTMLInputElement | null = null;
  let openThinkingIds: Record<string, boolean> = {};
  let showGreenDoneAnim = false;
  let lastSeenCompletionId = '';
  let greenAnimTimer: ReturnType<typeof setTimeout> | null = null;
  let isResetSpinning = false;
  let resetSpinTimer: ReturnType<typeof setTimeout> | null = null;

  $: activeScope = ($page.url.pathname === '/' ? 'landing' : 'market') as ChatScope;
  $: ensureChatHistory(activeScope);
  $: isLanding = activeScope === 'landing';

  onMount(() => {
    ensureChatHistory(activeScope);
  });
  $: activeMessages = isLanding ? $landingChatMessages : $chatMessages;
  $: activeLoading = isLanding ? $isLandingChatLoading : $isChatLoading;
  $: activeInputValue = isLanding ? $landingInputChatText : $inputChatText;

  function clearGreenTimer() {
    if (greenAnimTimer) {
      clearTimeout(greenAnimTimer);
      greenAnimTimer = null;
    }
  }

  $: if ($lastAiCompleted && $lastAiCompleted.id !== lastSeenCompletionId) {
    lastSeenCompletionId = $lastAiCompleted.id;
    showGreenDoneAnim = true;
    clearGreenTimer();
    if (isChatOpen) {
      greenAnimTimer = setTimeout(() => {
        showGreenDoneAnim = false;
      }, 4000);
    }
  }

  function clearResetSpinTimer() {
    if (resetSpinTimer) {
      clearTimeout(resetSpinTimer);
      resetSpinTimer = null;
    }
  }

  onDestroy(() => {
    clearGreenTimer();
    clearResetSpinTimer();
  });

  function setActiveInput(val: string) {
    if (isLanding) {
      landingInputChatText.set(val);
    } else {
      inputChatText.set(val);
    }
  }

  function handleInputChange(e: Event) {
    setActiveInput((e.currentTarget as HTMLInputElement).value);
  }

  function toggleThinking(id: string) {
    openThinkingIds[id] = !openThinkingIds[id];
  }

  async function scrollToBottom() {
    await tick();
    if (chatBodyRef) {
      chatBodyRef.scrollTop = chatBodyRef.scrollHeight;
    }
  }

  $: if (isChatOpen && (activeMessages || activeLoading)) {
    scrollToBottom();
  }

  function toggleChat() {
    isChatOpen = !isChatOpen;
    if (isChatOpen) {
      showGreenDoneAnim = false;
      clearGreenTimer();
      scrollToBottom();
    }
  }

  async function handleResetChat() {
    resetChatSession(activeScope);
    openThinkingIds = {};
    showGreenDoneAnim = false;
    clearGreenTimer();
    isResetSpinning = true;
    clearResetSpinTimer();
    resetSpinTimer = setTimeout(() => {
      isResetSpinning = false;
    }, 300);
    await scrollToBottom();
    chatInputRef?.focus();
  }

  async function handleSend(e: Event) {
    e.preventDefault();
    await submitChatMessage(activeScope);
  }
</script>

{#if $page.url.pathname !== '/chat'}
  <!-- Floating In-Page Chat Popup Modal Dialog -->
  {#if isChatOpen}
    <div
      class="fixed bottom-[88px] sm:bottom-[94px] right-4 sm:right-6 z-[100] w-[92vw] sm:w-[420px] h-[530px] max-h-[80vh] flex flex-col rounded bg-[#0B1120]/95 border border-slate-700/80 shadow-[0_20px_60px_rgba(0,0,0,0.8)] backdrop-blur-2xl overflow-hidden pointer-events-auto transition-all duration-200"
    >
      <!-- Chat Dialog Header -->
      <div class="px-4 py-3 bg-[#0F172A] border-b border-slate-800 flex items-center justify-between gap-2 shrink-0">
        <div class="flex items-center gap-2.5">
          <div class="w-8 h-8 rounded {isLanding ? 'bg-emerald-600' : 'bg-[#E1242E]'} flex items-center justify-center text-white transition-colors">
            <Robot size={18} weight="fill" />
          </div>
          <div>
            <div class="flex items-center gap-1.5">
              <span class="font-outfit font-bold text-sm text-white">{$t("floating.tanyaAi")}</span>
              {#if isLanding}
                <span class="px-1.5 py-0.5 rounded bg-emerald-500/15 border border-emerald-500/30 text-[9px] font-semibold text-emerald-300 uppercase tracking-wider">
                  {$language === 'en' ? 'Guide' : 'Panduan'}
                </span>
              {/if}
              <span class="relative inline-flex rounded-full h-2 w-2 bg-emerald-500" title={$t("floating.onlineStatus")}></span>
            </div>
            <p class="text-[10px] text-slate-400 leading-none mt-0.5">
              {isLanding ? $t("floating.landing.subtitle") : ($language === 'en' ? "Market Intelligence Assistant" : "Asisten Intelijen Pasar")}
            </p>
          </div>
        </div>

        <div class="flex items-center gap-1.5 shrink-0">
          <!-- Restart / New Chat Button (icon-only, left of Close) -->
          <button
            type="button"
            on:click={handleResetChat}
            class="w-8 h-8 rounded flex items-center justify-center bg-slate-900/90 text-slate-300 hover:text-white hover:bg-slate-800 border border-white/10 transition-all cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-emerald-400"
            aria-label={$language === 'en' ? "Restart Chat" : "Mulai Chat Baru"}
            title={$language === 'en' ? "Restart Chat" : "Mulai Chat Baru"}
          >
            <ArrowsClockwise
              size={15}
              class="transition-transform duration-300 motion-reduce:transition-none {isResetSpinning ? 'rotate-180' : ''}"
              aria-hidden="true"
            />
          </button>

          <!-- Close Modal Button -->
          <button
            type="button"
            on:click={() => (isChatOpen = false)}
            class="w-8 h-8 rounded flex items-center justify-center text-slate-400 hover:text-white hover:bg-slate-800 transition-colors cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/40"
            aria-label={$language === 'en' ? "Close Chat" : "Tutup Chat"}
            title={$language === 'en' ? "Close Chat" : "Tutup Chat"}
          >
            <X size={18} aria-hidden="true" />
          </button>
        </div>
      </div>

      <!-- Chat Messages Scrollable Body -->
      <div
        bind:this={chatBodyRef}
        class="flex-1 overflow-y-auto p-3.5 space-y-3 text-xs leading-relaxed"
      >
        {#each activeMessages as msg (msg.id)}
          {#if msg.sender === 'user'}
            <div class="flex justify-end">
              <div class="max-w-[85%] bg-[#E1242E] text-white px-3.5 py-2 rounded rounded-tr-sm shadow-md">
                <p class="whitespace-pre-wrap">{msg.text}</p>
                <div class="text-[9px] text-white/70 text-right mt-1 font-mono">
                  {msg.timestamp}
                </div>
              </div>
            </div>
          {:else}
            <div class="flex items-start gap-2 ai-bubble-animate">
              <div class="w-6 h-6 rounded bg-slate-800 border border-slate-700/80 {isLanding ? 'text-emerald-400' : 'text-[#E1242E]'} flex items-center justify-center shrink-0 mt-0.5">
                <Robot size={12} weight="fill" aria-hidden="true" />
              </div>
              <div class="max-w-[85%] bg-slate-900/90 border border-slate-700/70 text-slate-200 px-3.5 py-2.5 rounded rounded-tl-sm hover:border-slate-600/80 transition-colors">
                {#if msg.personaName}
                  <div class="text-[10px] font-bold {isLanding ? 'text-emerald-400' : 'text-amber-400'} mb-1 flex items-center gap-1">
                    <span>{msg.personaName && !msg.personaName.toLowerCase().includes('hermes') && msg.personaName !== 'AUTO_HERMES' ? msg.personaName : ($language === 'en' ? 'AI Analyst' : 'Analis AI')}</span>
                  </div>
                {/if}
                {#if msg.thinking}
                  <div class="mb-2 rounded bg-slate-950/80 border border-slate-800 p-2 text-[11px]">
                    <button
                      type="button"
                      on:click={() => toggleThinking(msg.id)}
                      class="flex items-center justify-between w-full text-slate-400 hover:text-slate-200 cursor-pointer font-medium"
                    >
                      <span class="flex items-center gap-1.5">
                        <span class="w-1.5 h-1.5 rounded-full bg-amber-400"></span>
                        <span>{$language === 'en' ? "Market Analysis Reasoning" : "Proses Berpikir Analisis Pasar"}</span>
                      </span>
                      <span class="text-[10px] text-slate-400">{openThinkingIds[msg.id] ? ($language === 'en' ? "Hide" : "Tutup") : ($language === 'en' ? "View" : "Lihat")}</span>
                    </button>
                    {#if openThinkingIds[msg.id]}
                      <div class="mt-2 pt-2 border-t border-slate-800/80 text-slate-400 font-mono text-[10px] whitespace-pre-wrap leading-relaxed max-h-48 overflow-y-auto">
                        {msg.thinking}
                      </div>
                    {/if}
                  </div>
                {/if}
                <div class="whitespace-pre-wrap font-sans text-xs sm:text-sm leading-relaxed text-slate-200">{msg.text.replace(/\*\*/g, '')}</div>
                <div class="text-[9px] text-slate-400 mt-1 font-mono">
                  {msg.timestamp}
                </div>
              </div>
            </div>
          {/if}
        {/each}

        {#if activeLoading}
          <div class="flex items-start gap-2 ai-bubble-animate" role="status" aria-live="polite">
            <div class="w-6 h-6 rounded bg-slate-800 border {isLanding ? 'border-emerald-500/50 text-emerald-400' : 'border-[#E1242E]/50 text-[#E1242E]'} flex items-center justify-center shrink-0 animate-pulse">
              <Robot size={12} weight="fill" aria-hidden="true" />
            </div>
            <div class="bg-slate-900/90 border border-slate-700/70 text-slate-300 px-3.5 py-2.5 rounded rounded-tl-sm flex items-center gap-2.5">
              <div class="flex items-center gap-1" aria-hidden="true">
                <span class="tanya-typing-dot" style="animation-delay: 0ms"></span>
                <span class="tanya-typing-dot" style="animation-delay: 160ms"></span>
                <span class="tanya-typing-dot" style="animation-delay: 320ms"></span>
              </div>
              <span class="text-[11px]">
                {isLanding
                  ? ($language === 'en' ? "Finding platform guide answer..." : "Mencari panduan platform...")
                  : ($language === 'en' ? "Analyzing market dynamics in depth..." : "Menganalisis pasar secara mendalam...")}
              </span>
            </div>
          </div>
        {/if}
      </div>

      <!-- Quick Prompt Suggestion Pills if only welcome message exists -->
      {#if activeMessages.length === 1 && activeMessages[0].id === 'init' && !activeLoading}
        <div class="px-3 pb-2 flex items-center gap-1.5 overflow-x-auto no-scrollbar shrink-0">
          {#if isLanding}
            <button
              type="button"
              on:click={() => setActiveInput($language === 'en' ? 'What is Market Intel Terminal and its features?' : 'Apa itu Market Intel Terminal dan fiturnya?')}
              class="px-2.5 py-1 rounded bg-slate-800/80 hover:bg-slate-700 border border-emerald-500/20 text-[10px] text-slate-300 hover:text-white whitespace-nowrap transition-colors cursor-pointer"
            >
              {$language === 'en' ? 'Platform Features' : 'Fitur Platform'}
            </button>
            <button
              type="button"
              on:click={() => setActiveInput($language === 'en' ? 'How do I join the WhatsApp alerts?' : 'Bagaimana cara gabung grup WhatsApp?')}
              class="px-2.5 py-1 rounded bg-slate-800/80 hover:bg-slate-700 border border-emerald-500/20 text-[10px] text-slate-300 hover:text-white whitespace-nowrap transition-colors cursor-pointer"
            >
              {$language === 'en' ? 'Join WhatsApp' : 'Gabung WhatsApp'}
            </button>
            <button
              type="button"
              on:click={() => setActiveInput($language === 'en' ? 'Is access completely free?' : 'Apakah aksesnya gratis Rp 0?')}
              class="px-2.5 py-1 rounded bg-slate-800/80 hover:bg-slate-700 border border-emerald-500/20 text-[10px] text-slate-300 hover:text-white whitespace-nowrap transition-colors cursor-pointer"
            >
              {$language === 'en' ? 'Free Access?' : 'Gratis Rp 0?'}
            </button>
          {:else}
            <button
              type="button"
              on:click={() => setActiveInput($language === 'en' ? 'How is BBCA economic moat and valuation?' : 'Bagaimana moat dan valuasi saham BBCA?')}
              class="px-2.5 py-1 rounded bg-slate-800/80 hover:bg-slate-700 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white whitespace-nowrap transition-colors cursor-pointer"
            >
              BBCA Moat
            </button>
            <button
              type="button"
              on:click={() => setActiveInput($language === 'en' ? 'What is the macro outlook for Spot Gold XAU/USD?' : 'Bagaimana prospek makro emas spot XAU/USD?')}
              class="px-2.5 py-1 rounded bg-slate-800/80 hover:bg-slate-700 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white whitespace-nowrap transition-colors cursor-pointer"
            >
              Gold XAU
            </button>
            <button
              type="button"
              on:click={() => setActiveInput($language === 'en' ? 'Analyze NVDA forward PE and PEG ratio' : 'Analisis rasio forward PE dan PEG NVDA')}
              class="px-2.5 py-1 rounded bg-slate-800/80 hover:bg-slate-700 border border-slate-700/60 text-[10px] text-slate-300 hover:text-white whitespace-nowrap transition-colors cursor-pointer"
            >
              NVDA PEG
            </button>
          {/if}
        </div>
      {/if}

      <!-- Chat Input Footer -->
      <form
        on:submit={handleSend}
        class="p-2.5 bg-[#0F172A] border-t border-slate-800 flex items-center gap-2 shrink-0"
      >
        <input
          bind:this={chatInputRef}
          type="text"
          value={activeInputValue}
          on:input={handleInputChange}
          placeholder={isLanding ? $t("floating.landing.placeholder") : $t("chat.input.placeholder")}
          aria-label={isLanding ? $t("floating.landing.placeholder") : $t("chat.input.placeholder")}
          class="flex-1 bg-slate-900 border border-slate-700/80 rounded px-3 py-2 text-xs text-white placeholder-slate-400 focus:outline-none focus-visible:ring-2 focus-visible:ring-[#E1242E] transition-colors"
          disabled={activeLoading}
        />
        <button
          type="submit"
          disabled={activeLoading || !activeInputValue.trim()}
          class="p-2 rounded {isLanding ? 'bg-emerald-600 hover:bg-emerald-500 shadow-emerald-600/30' : 'bg-[#E1242E] hover:bg-[#B91C1C] shadow-[#E1242E]/30'} disabled:opacity-50 disabled:cursor-not-allowed text-white transition-all cursor-pointer shadow-md"
          aria-label={$language === 'en' ? "Send Message" : "Kirim Pesan"}
        >
          {#if activeLoading}
            <span class="inline-block w-4 h-4 border-2 border-white border-t-transparent rounded-full animate-spin" aria-hidden="true"></span>
          {:else}
            <PaperPlaneRight size={16} weight="fill" />
          {/if}
        </button>
      </form>
    </div>
  {/if}

  <!-- Modern Circular Icon-Only Floating Action Button (FAB) Toggle -->
  <div class="fixed bottom-6 right-6 z-[90] group">
    <!-- Tooltip on hover (hidden when chat open) -->
    {#if !isChatOpen}
      <div
        class="absolute bottom-full right-0 mb-3 px-3.5 py-1.5 rounded bg-slate-900/95 border border-slate-700/80 shadow-2xl text-xs text-slate-200 whitespace-nowrap opacity-0 translate-y-1 group-hover:opacity-100 group-hover:translate-y-0 transition-all duration-200 pointer-events-none"
      >
        <div class="flex items-center gap-1.5 font-medium">
          <span>{isLanding ? $t("floating.landing.tooltip") : $t("floating.tooltip")}</span>
        </div>
        <div class="absolute top-full right-5 -mt-1 border-4 border-transparent border-t-slate-900/95"></div>
      </div>
    {/if}

    <button
      type="button"
      on:click|stopPropagation={toggleChat}
      aria-label={$t("floating.tanyaAi")}
      class="relative flex items-center justify-center w-12 h-12 md:w-14 md:h-14 rounded-full bg-slate-900 border {isLanding ? 'border-emerald-500/60 hover:border-emerald-400' : 'border-[#E1242E]/50 hover:border-[#E1242E]'} text-white shadow-xl hover:scale-105 active:scale-95 transition-all duration-200 cursor-pointer"
    >
      <span class="absolute -top-0.5 -right-0.5 flex h-3.5 w-3.5 items-center justify-center">
        {#if showGreenDoneAnim}
          <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-80"></span>
        {:else if activeLoading}
          <span class="animate-pulse absolute inline-flex h-full w-full rounded-full bg-emerald-400/60"></span>
        {/if}
        <span class="relative inline-flex rounded-full h-3 w-3 bg-emerald-500 border-2 border-slate-950 transition-transform duration-300 {showGreenDoneAnim ? 'scale-110 shadow-[0_0_8px_rgba(16,185,129,0.85)]' : ''}"></span>
      </span>

      <!-- AI Chat Icon Only (Toggles between Chat Icon and Close X) -->
      {#if isChatOpen}
        <X size={24} class="text-white transition-all duration-300" />
      {:else}
        <ChatCircleDots
          size={24}
          weight="fill"
          class="{isLanding ? 'text-emerald-400' : 'text-[#E1242E]'} group-hover:scale-110 group-hover:rotate-6 transition-all duration-300"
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
