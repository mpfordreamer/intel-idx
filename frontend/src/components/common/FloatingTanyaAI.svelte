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
    selectedChatTicker,
    activeChatMarketContext,
    pendingFloatingPrompt,
    submitChatMessage,
    ensureChatHistory,
    resetChatSession,
    type ChatScope,
  } from '../../controllers/chatController';
  import { resolveChatMarketContext } from '../../utils/marketRoutes';
  import {
    ArrowsClockwise,
    ChatCircleDots,
    X,
    PaperPlaneRight,
    Robot,
    Heart,
    Users,
  } from 'phosphor-svelte';

  let isChatOpen = false;
  let isSpeedDialOpen = false;
  let fabContainerRef: HTMLDivElement | null = null;
  let chatBodyRef: HTMLDivElement | null = null;
  let chatInputRef: HTMLInputElement | null = null;
  let openThinkingIds: Record<string, boolean> = {};
  let showGreenDoneAnim = false;
  let lastSeenCompletionId = '';
  let isResetSpinning = false;
  let resetSpinTimer: ReturnType<typeof setTimeout> | null = null;

  $: activeScope = ($page.url.pathname === '/' ? 'landing' : 'market') as ChatScope;
  $: {
    const pathname = $page.url.pathname;
    const marketParam = $page.url.searchParams.get('market');
    activeChatMarketContext.set(resolveChatMarketContext(pathname, marketParam));
  }
  $: ensureChatHistory(activeScope);
  $: isLanding = activeScope === 'landing';

  onMount(() => {
    ensureChatHistory(activeScope);
  });

  $: if ($pendingFloatingPrompt && !isLanding) {
    const req = $pendingFloatingPrompt;
    pendingFloatingPrompt.set(null);
    isSpeedDialOpen = false;
    isChatOpen = true;
    showGreenDoneAnim = false;
    lastAiCompleted.set(null);
    activeChatMarketContext.set(req.marketContext || 'all');
    if (req.ticker !== undefined) {
      selectedChatTicker.set(req.ticker);
    }
    inputChatText.set(req.prompt);
    void submitChatMessage('market').then(() => scrollToBottom());
  }
  $: activeMessages = isLanding ? $landingChatMessages : $chatMessages;
  $: activeLoading = isLanding ? $isLandingChatLoading : $isChatLoading;
  $: activeInputValue = isLanding ? $landingInputChatText : $inputChatText;

  $: if ($lastAiCompleted && $lastAiCompleted.id !== lastSeenCompletionId) {
    lastSeenCompletionId = $lastAiCompleted.id;
    if (isChatOpen) {
      showGreenDoneAnim = false;
      lastAiCompleted.set(null);
    } else {
      showGreenDoneAnim = true;
    }
  }

  $: if (isChatOpen && (showGreenDoneAnim || $lastAiCompleted)) {
    showGreenDoneAnim = false;
    lastAiCompleted.set(null);
  }

  function clearResetSpinTimer() {
    if (resetSpinTimer) {
      clearTimeout(resetSpinTimer);
      resetSpinTimer = null;
    }
  }

  onDestroy(() => {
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

  function toggleMainFab() {
    if (isChatOpen) {
      isChatOpen = false;
      isSpeedDialOpen = false;
      return;
    }
    isSpeedDialOpen = !isSpeedDialOpen;
  }

  function openChatFromSpeedDial() {
    isSpeedDialOpen = false;
    isChatOpen = true;
    showGreenDoneAnim = false;
    lastAiCompleted.set(null);
    scrollToBottom();
  }

  function handleWindowKeydown(e: KeyboardEvent) {
    if (e.key !== 'Escape') return;
    if (isSpeedDialOpen) {
      isSpeedDialOpen = false;
    } else if (isChatOpen) {
      isChatOpen = false;
    }
  }

  function handleWindowClick(e: MouseEvent) {
    if (!isSpeedDialOpen || !fabContainerRef) return;
    const target = e.target as Node | null;
    if (target && !fabContainerRef.contains(target)) {
      isSpeedDialOpen = false;
    }
  }

  async function handleResetChat() {
    resetChatSession(activeScope);
    openThinkingIds = {};
    showGreenDoneAnim = false;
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

<svelte:window on:keydown={handleWindowKeydown} on:click={handleWindowClick} />

{#if $page.url.pathname !== '/chat'}
  <!-- Floating In-Page Chat Popup Modal Dialog -->
  {#if isChatOpen}
    <div
      class="fixed bottom-[88px] sm:bottom-[94px] right-4 sm:right-6 z-[100] w-[92vw] sm:w-[420px] h-[min(530px,calc(100dvh-7.5rem))] max-h-[80dvh] flex flex-col rounded bg-[#0B1120]/95 border border-slate-700/80 shadow-[0_20px_60px_rgba(0,0,0,0.8)] backdrop-blur-2xl overflow-hidden pointer-events-auto transition-all duration-200"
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

  <!-- Modern Circular Floating Action Button + 3-Action Speed Dial -->
  <div bind:this={fabContainerRef} class="fixed bottom-6 right-6 z-[90] flex flex-col items-end group">
    <!-- Pop-Up 3 Action Buttons (AI Chat, Donation, Join Community) -->
    {#if isSpeedDialOpen && !isChatOpen}
      <div
        role="menu"
        aria-label={$t("floating.speedDial.openMenu")}
        class="mb-3 flex flex-col items-stretch gap-2.5 max-w-[calc(100vw-2rem)] ai-bubble-animate"
      >
        <button
          type="button"
          role="menuitem"
          on:click|stopPropagation={openChatFromSpeedDial}
          class="terminal-lamp-border w-full inline-flex rounded-full transition-transform hover:-translate-y-0.5 cursor-pointer group focus-visible:outline focus-visible:outline-2 focus-visible:outline-offset-2 focus-visible:outline-amber-300 shadow-2xl"
        >
          <span class="terminal-lamp-inner w-full inline-flex items-center gap-2.5 px-4 py-2 min-h-[44px] rounded-full bg-[#09090B] group-hover:bg-[#141418] text-xs font-extrabold text-white transition-colors whitespace-nowrap">
            <span class="w-7 h-7 rounded-full {isLanding ? 'bg-emerald-600' : 'bg-[#E1242E]'} flex items-center justify-center text-white shrink-0">
              <Robot size={16} weight="fill" aria-hidden="true" />
            </span>
            <span>{$t("floating.speedDial.chat")}</span>
          </span>
        </button>

        <a
          href="/donate"
          role="menuitem"
          on:click={() => (isSpeedDialOpen = false)}
          class="w-full min-h-[44px] inline-flex items-center gap-2.5 px-4 py-2 rounded-full bg-[#0B1120]/95 hover:bg-slate-800 border border-white/15 text-xs font-semibold text-white shadow-2xl backdrop-blur-xl transition-all cursor-pointer whitespace-nowrap"
        >
          <span class="w-7 h-7 rounded-full bg-[#E1242E]/20 text-rose-400 flex items-center justify-center shrink-0">
            <Heart size={16} weight="fill" aria-hidden="true" />
          </span>
          <span>{$t("floating.speedDial.donate")}</span>
        </a>

        <a
          href="/connect"
          role="menuitem"
          on:click={() => (isSpeedDialOpen = false)}
          class="w-full min-h-[44px] inline-flex items-center gap-2.5 px-4 py-2 rounded-full bg-[#0B1120]/95 hover:bg-slate-800 border border-white/15 text-xs font-semibold text-white shadow-2xl backdrop-blur-xl transition-all cursor-pointer whitespace-nowrap"
        >
          <span class="w-7 h-7 rounded-full bg-emerald-500/20 text-emerald-400 flex items-center justify-center shrink-0">
            <Users size={16} weight="fill" aria-hidden="true" />
          </span>
          <span>{$t("floating.speedDial.community")}</span>
        </a>
      </div>
    {:else if !isChatOpen}
      <!-- Tooltip on hover (hidden when speed-dial or chat open) -->
      <div
        class="mb-3 px-3.5 py-1.5 rounded bg-slate-900/95 border border-slate-700/80 shadow-2xl text-xs text-slate-200 whitespace-nowrap opacity-0 translate-y-1 group-hover:opacity-100 group-hover:translate-y-0 transition-all duration-200 pointer-events-none"
      >
        <div class="flex items-center gap-1.5 font-medium">
          <span>{isLanding ? $t("floating.landing.tooltip") : $t("floating.tooltip")}</span>
        </div>
      </div>
    {/if}

    <button
      type="button"
      on:click|stopPropagation={toggleMainFab}
      aria-expanded={isSpeedDialOpen || isChatOpen}
      aria-label={isSpeedDialOpen || isChatOpen ? $t("floating.speedDial.closeMenu") : $t("floating.speedDial.openMenu")}
      title={isSpeedDialOpen || isChatOpen ? $t("floating.speedDial.closeMenu") : $t("floating.speedDial.openMenu")}
      class="relative flex items-center justify-center w-12 h-12 md:w-14 md:h-14 rounded-full {isLanding ? 'bg-slate-900 border border-emerald-500/60 hover:border-emerald-400' : 'bg-[#09090B] border border-[#E1242E]/50 hover:border-[#E1242E]'} text-white shadow-xl hover:scale-105 active:scale-95 transition-all duration-200 cursor-pointer focus-visible:outline-none focus-visible:ring-2 focus-visible:ring-white/60"
    >
      <span class="absolute -top-0.5 -right-0.5 flex h-3.5 w-3.5 items-center justify-center">
        {#if showGreenDoneAnim}
          <span class="animate-ping absolute inline-flex h-full w-full rounded-full bg-emerald-400 opacity-80"></span>
        {:else if activeLoading}
          <span class="animate-pulse absolute inline-flex h-full w-full rounded-full bg-emerald-400/60"></span>
        {/if}
        <span class="relative inline-flex rounded-full h-3 w-3 bg-emerald-500 border-2 border-zinc-950 transition-transform duration-300 {showGreenDoneAnim ? 'scale-110 shadow-[0_0_8px_rgba(16,185,129,0.85)]' : ''}"></span>
      </span>

      {#if isChatOpen || isSpeedDialOpen}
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
