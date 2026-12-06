<script lang="ts">
import { t, language } from '../../lib/i18n';
  import { onMount, tick } from 'svelte';
  import Navbar from '../../components/layout/Navbar.svelte';
  import Footer from '../../components/layout/Footer.svelte';
  import {
    chatMessages,
    inputChatText,
    selectedChatTicker,
    isChatLoading,
    submitChatMessage,
    ensureChatHistory,
  } from '../../controllers/chatController';
  import {
    PaperPlaneRight,
    Sparkle,
    Copy,
    Check,
    Robot,
    CaretLeft,
  } from 'phosphor-svelte';

  let messagesEndRef: HTMLDivElement;
  let copiedId: string | null = null;

  onMount(() => {
    ensureChatHistory('market');
  });

  async function scrollToBottom() {
    await tick();
    messagesEndRef?.scrollIntoView({ behavior: 'smooth' });
  }

  $: if ($chatMessages || $isChatLoading) {
    scrollToBottom();
  }

  function copySocialText(id: string, text?: string) {
    if (!text) return;
    navigator.clipboard.writeText(text);
    copiedId = id;
    setTimeout(() => {
      copiedId = null;
    }, 2500);
  }

  async function handleSend(e: Event) {
    e.preventDefault();
    await submitChatMessage();
  }
</script>

<div class="min-h-screen flex flex-col bg-[#090D16]">
  <Navbar />

  <main class="flex-1 max-w-5xl w-full mx-auto px-4 py-8 flex flex-col">
    <!-- Top Navigation Breadcrumb -->
    <div class="flex items-center justify-between mb-4">
      <a
        href="/"
        class="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white transition-colors"
      >
        <CaretLeft size={16} />
        {$language === 'en' ? 'Back to Dashboard' : 'Kembali ke Dashboard'}
      </a>
      <div class="flex items-center gap-2">
        <span class="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse"></span>
        <span class="text-xs font-bold text-emerald-400 tracking-wider">
          ONLINE · AI Intelligence
        </span>
      </div>
    </div>

    <!-- AI Terminal Console Shell -->
    <div class="glass-card !rounded flex-1 flex flex-col rounded overflow-hidden border-[#E1242E]/35 shadow-[0_20px_50px_rgba(0,0,0,0.6)] min-h-[70vh]">
      <!-- Console Header -->
      <div class="bg-[#0F172A]/95 px-6 py-4 border-b border-slate-800 flex flex-wrap items-center justify-between gap-4">
        <div class="flex items-center gap-3">
          <div class="w-10 h-10 rounded bg-gradient-to-br from-[#E1242E] to-[#B91C1C] flex items-center justify-center text-white font-extrabold shadow-[0_0_15px_rgba(225,36,46,0.45)]">
            <Robot size={22} weight="fill" />
          </div>
          <div>
            <h1 class="font-outfit font-bold text-base md:text-lg text-white">
              {$language === 'en' ? 'Capital Market AI Consultation Terminal' : 'Terminal Konsultasi AI Pasar Modal'}
            </h1>
            <p class="text-[11px] text-slate-400">
              {$language === 'en' ? 'Powered by Autonomous AI Mode Context & Intelligence Classifier' : 'Didukung AI Autonomous Mode Context & Intelligence Classifier'}
            </p>
          </div>
        </div>

        <!-- Persona Indicator & Ticker Selector Bar -->
        <div class="flex items-center gap-2 flex-wrap">
          <div
            class="flex items-center gap-1.5 px-3 py-1.5 rounded bg-[#E1242E]/10 border border-[#E1242E]/30 text-[#E1242E] text-xs font-semibold"
            title={$language === 'en' ? 'System autonomously identifies context and expert persona from your question' : 'Sistem mengenali konteks dan persona ahli secara otonom dari pertanyaan Anda'}
          >
            <Sparkle size={14} weight="fill" />
            <span>AI Autonomous Mode</span>
          </div>

          <input
            type="text"
            bind:value={$selectedChatTicker}
            placeholder={$language === 'en' ? 'Ticker (e.g. BBCA, NVDA)' : 'Ticker (mis. BBCA, NVDA)'}
            class="w-32 bg-slate-900 border border-slate-700 text-slate-200 text-xs rounded px-2.5 py-2 sm:py-1.5 min-h-[44px] sm:min-h-0 outline-none focus:border-[#E1242E] uppercase"
          />
        </div>
      </div>

      <!-- Conversation Body -->
      <div class="flex-1 p-4 md:p-6 overflow-y-auto space-y-4 max-h-[55vh]">
        {#each $chatMessages as m (m.id)}
          <div
            class={`flex flex-col ${
              m.sender === "user" ? "items-end" : "items-start"
            }`}
          >
            <div
              class={`max-w-[90%] sm:max-w-[85%] md:max-w-[75%] rounded px-4 sm:px-5 py-3.5 text-sm md:text-base leading-relaxed whitespace-pre-wrap transition-all duration-300 ${
                m.sender === "user"
                  ? "bg-gradient-to-r from-[#E1242E] to-[#B91C1C] text-white rounded-br-none shadow-[0_4px_15px_rgba(225,36,46,0.3)]"
                  : "ai-bubble-animate bg-slate-900/90 text-slate-100 border border-slate-700/70 rounded-bl-none shadow-[0_4px_20px_rgba(0,0,0,0.35),0_0_12px_rgba(225,36,46,0.12)] hover:border-slate-600/80"
              }`}
            >
              {#if m.sender === "ai" && m.personaName}
                <div class="text-[11px] font-bold text-amber-400 mb-1 flex items-center gap-1.5">
                  <Sparkle size={13} weight="fill" />
                  <span>{m.personaName && !m.personaName.toLowerCase().includes('hermes') && m.personaName !== 'AUTO_HERMES' ? m.personaName : ($language === 'en' ? 'AI Analyst' : 'Analis AI')}</span>
                </div>
              {/if}
              {m.text.replace(/\*\*/g, '')}

              <!-- Social copy button if available -->
              {#if m.socialText}
                <div class="mt-3 pt-2.5 border-t border-slate-700/60 flex items-center justify-between gap-2 flex-wrap">
                  <span class="text-[10px] text-slate-400">
                    {$language === 'en' ? 'WhatsApp Notification Format:' : 'Format Notifikasi WhatsApp:'}
                  </span>
                  <button
                    type="button"
                    on:click={() => copySocialText(m.id, m.socialText)}
                    class="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-400 hover:text-emerald-300 transition-colors min-h-[44px] sm:min-h-0 px-2 sm:px-0"
                  >
                    {#if copiedId === m.id}
                      <Check size={14} weight="bold" />
                      <span>{$language === 'en' ? 'Copied!' : 'Tersalin!'}</span>
                    {:else}
                      <Copy size={14} />
                      <span>{$language === 'en' ? 'Copy WhatsApp Text' : 'Salin WhatsApp Copy'}</span>
                    {/if}
                  </button>
                </div>
              {/if}
            </div>
            <span class="text-[10px] text-slate-400 mt-1 px-1">
              {m.timestamp}
            </span>
          </div>
        {/each}

        {#if $isChatLoading}
          <div class="flex items-center gap-3 text-slate-300 text-xs py-2.5 px-3.5 rounded bg-slate-900/80 border border-slate-800 w-fit ai-bubble-animate" role="status" aria-live="polite">
            <div class="flex items-center gap-1" aria-hidden="true">
              <span class="tanya-typing-dot" style="animation-delay: 0ms"></span>
              <span class="tanya-typing-dot" style="animation-delay: 160ms"></span>
              <span class="tanya-typing-dot" style="animation-delay: 320ms"></span>
            </div>
            <span>{$language === 'en' ? 'AI is analyzing & filtering market data...' : 'AI sedang berpikir & menyaring data pasar...'}</span>
          </div>
        {/if}
        <div bind:this={messagesEndRef}></div>
      </div>

      <!-- Console Footer / Input -->
      <form
        on:submit={handleSend}
        class="p-3 sm:p-4 bg-[#0F172A]/95 border-t border-slate-800 flex items-center gap-2 sm:gap-3"
      >
        <input
          type="text"
          bind:value={$inputChatText}
          placeholder={$language === 'en' ? 'Type an investment question (e.g. What is the PEG ratio of ASII?)...' : 'Ketik pertanyaan investasi (contoh: Bagaimana rasio PEG saham ASII?)...'}
          disabled={$isChatLoading}
          class="flex-1 bg-black/30 border border-slate-700/80 rounded px-4 py-3 text-sm text-white placeholder-slate-400 outline-none focus:border-[#E1242E] transition-all min-h-[44px]"
        />
        <button
          type="submit"
          disabled={$isChatLoading || !$inputChatText.trim()}
          aria-label={$language === 'en' ? 'Send message' : 'Kirim pesan'}
          class="btn-patriot py-3 px-4 sm:px-6 text-sm disabled:opacity-50 disabled:cursor-not-allowed min-h-[44px] min-w-[44px]"
        >
          <PaperPlaneRight size={18} weight="fill" />
          <span class="hidden sm:inline">{$language === 'en' ? 'Send' : 'Kirim'}</span>
        </button>
      </form>
    </div>
  </main>

  <Footer />
</div>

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

