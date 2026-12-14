/**
 * chatController.ts — Controller Layer for Scoped AI Chat (Landing Guide vs Market Analyst).
 */

import { writable, get, type Writable } from 'svelte/store';
import { aiChatService } from '../services/aiChatService';
import { t, language } from '../lib/i18n';

export type ChatScope = 'market' | 'landing';

export interface ChatMessage {
  id: string;
  sender: 'user' | 'ai';
  text: string;
  thinking?: string;
  socialText?: string;
  personaName?: string;
  timestamp: string;
}

export interface CompletedAiSignal {
  scope: ChatScope;
  id: string;
}

function getInitialMessage(scope: ChatScope): ChatMessage {
  const currentT = get(t);
  const currentLang = get(language);
  const welcomeKey = scope === 'landing' ? 'floating.landing.welcome' : 'chat.welcome.message';
  return {
    id: 'init',
    sender: 'ai',
    text: currentT(welcomeKey),
    timestamp: currentLang === 'en' ? 'Just now' : 'Baru saja',
  };
}

export const chatMessages = writable<ChatMessage[]>([getInitialMessage('market')]);
export const inputChatText = writable<string>('');
export const selectedChatPersona = writable<string>('AUTO_HERMES');
export const selectedChatTicker = writable<string>('');
export const activeChatMarketContext = writable<string>('home');
export const pendingFloatingPrompt = writable<{
  prompt: string;
  ticker?: string;
  marketContext?: string;
  nonce: number;
} | null>(null);
export const isChatLoading = writable<boolean>(false);

export const landingChatMessages = writable<ChatMessage[]>([getInitialMessage('landing')]);
export const landingInputChatText = writable<string>('');
export const isLandingChatLoading = writable<boolean>(false);

export const lastAiCompleted = writable<CompletedAiSignal | null>(null);

function refreshInitialWelcome(store: Writable<ChatMessage[]>, scope: ChatScope) {
  store.update((msgs) => {
    if (msgs.length === 1 && msgs[0].id === 'init') {
      return [getInitialMessage(scope)];
    }
    return msgs;
  });
}

language.subscribe(() => {
  refreshInitialWelcome(chatMessages, 'market');
  refreshInitialWelcome(landingChatMessages, 'landing');
});

const CHAT_TTL_MS = 15 * 60 * 1000;
const SESSION_KEY_PREFIX = 'idx_chat_sid_';
const MSGS_KEY_PREFIX = 'idx_chat_msgs_';
const hydratedScopes = new Set<ChatScope>();
let expiryTickerStarted = false;
let autoBriefPromise: Promise<void> | null = null;
const AUTO_BRIEF_DONE_PREFIX = 'idx_chat_autobrief_';

export function triggerFloatingMarketAnalysis(
  prompt: string,
  ticker?: string,
  marketContext?: string
): void {
  if (marketContext) activeChatMarketContext.set(marketContext);
  selectedChatTicker.set(ticker || '');
  pendingFloatingPrompt.set({
    prompt,
    ticker,
    marketContext,
    nonce: Date.now(),
  });
}

function splitAnalysisAndFollowup(
  replyText: string,
  isEn: boolean
): [string, string] {
  const defaultQuestion = isEn
    ? 'Which market or ticker would you like me to analyze deeper next: IDX stocks (e.g. BBCA/BMRI), Wall Street (NVDA/S&P 500), Bitcoin, Gold/Commodities, or USD/IDR Macro?'
    : 'Market atau emiten mana yang ingin Anda bedah lebih dalam sekarang? Pilih fokus IHSG (mis. BBCA/BMRI), Wall Street (NVDA/S&P 500), Bitcoin, Emas/Komoditas, atau ketik langsung ticker yang ingin dicek.';
  const paragraphs = replyText
    .split(/\n{2,}/)
    .map((p) => p.trim())
    .filter(Boolean);
  if (paragraphs.length >= 2) {
    const lastPara = paragraphs[paragraphs.length - 1];
    if (lastPara.endsWith('?') && lastPara.length <= 280) {
      return [paragraphs.slice(0, -1).join('\n\n'), lastPara];
    }
  }
  return [replyText.trim(), defaultQuestion];
}

export async function ensureInitialMarketBriefing(
  marketContext: string = 'home'
): Promise<void> {
  if (typeof window === 'undefined') return;
  await ensureChatHistory('market');
  const existing = get(chatMessages);
  if (existing.length > 1 || get(isChatLoading) || get(pendingFloatingPrompt)) return;

  const sessionId = getOrCreateSessionId('market');
  const briefKey = `${AUTO_BRIEF_DONE_PREFIX}${sessionId}`;
  if (sessionStorage.getItem(briefKey) === '1') return;
  if (autoBriefPromise) return autoBriefPromise;

  autoBriefPromise = (async () => {
    const isEn = get(language) === 'en';
    const promptText = isEn
      ? 'Provide a concise overview analyzing all 5 markets today (IHSG/IDX, Wall Street S&P 500/NASDAQ, Bitcoin BTC, Gold/Commodities, and USD/IDR Macro) using live data, then close with 1 follow-up question for the user.'
      : 'Berikan ringkasan analisa semua 5 market hari ini (IHSG/BEI, Wall Street S&P 500/NASDAQ, Bitcoin BTC, Emas/Komoditas, dan Makro USD/IDR) berbasis data live, lalu akhiri dengan 1 pertanyaan lanjutan kepada user.';

    isChatLoading.set(true);
    try {
      const res = await aiChatService.sendMessage({
        session_id: sessionId,
        message: promptText,
        persona: 'AUTO_HERMES',
        include_scraped_context: true,
        scope: 'market',
        market_context: marketContext || get(activeChatMarketContext) || 'home',
        is_initial_briefing: true,
        history: [],
      });
      if (getOrCreateSessionId('market') !== sessionId) return;
      if (get(chatMessages).length > 1) return;

      const rawReply = (res?.reply || '').replace(/\*\*/g, '').trim();
      if (!rawReply) return;

      sessionStorage.setItem(briefKey, '1');
      const [analysisBody, followupQuestion] = splitAnalysisAndFollowup(rawReply, isEn);
      const nowStr = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
      const analysisMsg: ChatMessage = {
        id: `ai_brief_${Date.now()}`,
        sender: 'ai',
        text: analysisBody,
        thinking: (res as any).thinking_process || undefined,
        socialText: res.social_text,
        personaName: isEn ? 'All-Market AI Analyst' : 'Analis AI Lintas Pasar',
        timestamp: nowStr,
      };
      const questionMsgId = `ai_q_${Date.now() + 1}`;
      const questionMsg: ChatMessage = {
        id: questionMsgId,
        sender: 'ai',
        text: followupQuestion,
        personaName: isEn ? 'All-Market AI Analyst' : 'Analis AI Lintas Pasar',
        timestamp: nowStr,
      };
      chatMessages.set([analysisMsg, questionMsg]);
      saveScopeMessages('market', [analysisMsg, questionMsg]);
      lastAiCompleted.set({ scope: 'market', id: questionMsgId });
    } catch {
      // Non-blocking: leave standard welcome state if backend is booting or busy
    } finally {
      isChatLoading.set(false);
      autoBriefPromise = null;
    }
  })();

  return autoBriefPromise;
}

function makeSessionId(scope: ChatScope): string {
  const rand = typeof crypto !== 'undefined' && crypto.randomUUID
    ? crypto.randomUUID().slice(0, 12)
    : `${Date.now().toString(36)}_${Math.random().toString(36).slice(2, 8)}`;
  return `${scope}_${rand}`;
}

function getOrCreateSessionId(scope: ChatScope, rotate = false): string {
  if (typeof window === 'undefined') return `${scope}_ssr`;
  const key = `${SESSION_KEY_PREFIX}${scope}`;
  if (!rotate) {
    const existing = localStorage.getItem(key);
    if (existing) return existing;
  }
  const fresh = makeSessionId(scope);
  localStorage.setItem(key, fresh);
  return fresh;
}

function saveScopeMessages(scope: ChatScope, msgs: ChatMessage[]): void {
  if (typeof window === 'undefined') return;
  const nonInit = msgs.filter((m) => m.id !== 'init').slice(-30);
  if (nonInit.length === 0) {
    localStorage.removeItem(`${MSGS_KEY_PREFIX}${scope}`);
    return;
  }
  try {
    localStorage.setItem(`${MSGS_KEY_PREFIX}${scope}`, JSON.stringify({ updatedAt: Date.now(), messages: nonInit }));
  } catch {
    // storage quota fallback
  }
}

function expireIfStale(scope: ChatScope): boolean {
  if (typeof window === 'undefined') return false;
  const msgStore = scope === 'landing' ? landingChatMessages : chatMessages;
  const raw = localStorage.getItem(`${MSGS_KEY_PREFIX}${scope}`);
  if (!raw) return false;
  try {
    const parsed = JSON.parse(raw);
    const updatedAt = Number(parsed?.updatedAt || 0);
    if (!updatedAt || Date.now() - updatedAt > CHAT_TTL_MS) {
      localStorage.removeItem(`${MSGS_KEY_PREFIX}${scope}`);
      getOrCreateSessionId(scope, true);
      msgStore.set([getInitialMessage(scope)]);
      return true;
    }
  } catch {
    localStorage.removeItem(`${MSGS_KEY_PREFIX}${scope}`);
  }
  return false;
}

function startExpiryWatcher(): void {
  if (typeof window === 'undefined' || expiryTickerStarted) return;
  expiryTickerStarted = true;
  setInterval(() => {
    expireIfStale('market');
    expireIfStale('landing');
  }, 60_000);
}

export function resetChatSession(scope: ChatScope = 'market'): void {
  const isLanding = scope === 'landing';
  const msgStore = isLanding ? landingChatMessages : chatMessages;
  const inputStore = isLanding ? landingInputChatText : inputChatText;
  const loadingStore = isLanding ? isLandingChatLoading : isChatLoading;

    if (typeof window !== 'undefined') {
      const prevSid = localStorage.getItem(`${SESSION_KEY_PREFIX}${scope}`);
      if (prevSid) sessionStorage.removeItem(`${AUTO_BRIEF_DONE_PREFIX}${prevSid}`);
      localStorage.removeItem(`${MSGS_KEY_PREFIX}${scope}`);
      getOrCreateSessionId(scope, true);
    }
  hydratedScopes.add(scope);
  loadingStore.set(false);
  inputStore.set('');
  msgStore.set([getInitialMessage(scope)]);
  if (get(lastAiCompleted)?.scope === scope) {
    lastAiCompleted.set(null);
  }
}

export async function ensureChatHistory(scope: ChatScope = 'market'): Promise<void> {
  if (typeof window === 'undefined') return;
  startExpiryWatcher();
  const msgStore = scope === 'landing' ? landingChatMessages : chatMessages;
  const expired = expireIfStale(scope);
  if (expired) {
    hydratedScopes.add(scope);
    return;
  }
  const raw = localStorage.getItem(`${MSGS_KEY_PREFIX}${scope}`);
  if (raw) {
    try {
      const parsed = JSON.parse(raw);
      if (Array.isArray(parsed?.messages) && parsed.messages.length > 0) {
        msgStore.set([getInitialMessage(scope), ...parsed.messages]);
        hydratedScopes.add(scope);
        return;
      }
    } catch {}
  }
  if (hydratedScopes.has(scope)) return;
  hydratedScopes.add(scope);

  const sid = getOrCreateSessionId(scope);
  try {
    const res = await aiChatService.getHistory(sid);
    if (res?.messages?.length) {
      const restored: ChatMessage[] = res.messages.map((m, idx) => ({
        id: `hist_${idx}_${Date.now()}`,
        sender: m.role === 'user' ? 'user' : 'ai',
        text: m.content,
        personaName: m.persona || undefined,
        timestamp: m.created_at
          ? new Date(m.created_at).toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' })
          : '',
      }));
      msgStore.set([getInitialMessage(scope), ...restored]);
      saveScopeMessages(scope, restored);
    }
  } catch {
    // fallback to welcome state when history endpoint unreachable
  }
}

export async function submitChatMessage(scope: ChatScope = 'market'): Promise<void> {
  const isLanding = scope === 'landing';
  const msgStore = isLanding ? landingChatMessages : chatMessages;
  const inputStore = isLanding ? landingInputChatText : inputChatText;
  const loadingStore = isLanding ? isLandingChatLoading : isChatLoading;

  const text = get(inputStore).trim();
  if (!text || get(loadingStore)) return;

  expireIfStale(scope);
  const sessionId = getOrCreateSessionId(scope);
  const historyTurns = get(msgStore)
    .filter((m) => m.id !== 'init' && !m.id.startsWith('err_') && m.text.trim())
    .slice(-10)
    .map((m) => ({
      role: (m.sender === 'user' ? 'user' : 'assistant') as 'user' | 'assistant',
      content: m.text.slice(0, 1200),
    }));

  const userMsg: ChatMessage = {
    id: `usr_${Date.now()}`,
    sender: 'user',
    text,
    timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
  };

  msgStore.update((prev) => {
    const next = [...prev, userMsg];
    saveScopeMessages(scope, next);
    return next;
  });
  inputStore.set('');
  loadingStore.set(true);

  const isEn = get(language) === 'en';
  const persona = isLanding ? 'CUSTOMER_SERVICE' : get(selectedChatPersona);

  try {
    const res = await aiChatService.sendMessage({
      session_id: sessionId,
      message: text,
      persona,
      ticker: isLanding ? undefined : get(selectedChatTicker) || undefined,
      include_scraped_context: true,
      scope,
      market_context: isLanding ? undefined : get(activeChatMarketContext) || undefined,
      history: historyTurns,
    });
    if (getOrCreateSessionId(scope) !== sessionId) return;

    const cleanReply = res.reply
      ? res.reply.replace(/\*\*/g, '')
      : (isEn ? 'Analysis data is currently unavailable.' : 'Data analisis tidak tersedia saat ini.');

    const defaultPersonaLabel = isLanding
      ? (isEn ? 'Platform Guide AI' : 'Panduan Platform AI')
      : 'AI Analyst';
    const cleanPersona =
      res.persona_name &&
      !res.persona_name.toLowerCase().includes('hermes') &&
      res.persona_name !== 'AUTO_HERMES'
        ? res.persona_name
        : defaultPersonaLabel;

    const msgId = `ai_${Date.now()}`;
    const aiMsg: ChatMessage = {
      id: msgId,
      sender: 'ai',
      text: cleanReply,
      thinking: (res as any).thinking_process || undefined,
      socialText: res.social_text,
      personaName: cleanPersona,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    msgStore.update((prev) => {
      const next = [...prev, aiMsg];
      saveScopeMessages(scope, next);
      return next;
    });
    lastAiCompleted.set({ scope, id: msgId });
  } catch (err: any) {
    if (getOrCreateSessionId(scope) !== sessionId) return;
    const errId = `err_${Date.now()}`;
    const errorMsg: ChatMessage = {
      id: errId,
      sender: 'ai',
      text: isEn
        ? `⚠️ Sorry, an issue occurred while processing your request: ${err?.message || 'Backend server is currently busy.'}`
        : `⚠️ Maaf, terjadi kendala saat memproses permintaan: ${err?.message || 'Server backend sedang sibuk.'}`,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };
    msgStore.update((prev) => {
      const next = [...prev, errorMsg];
      saveScopeMessages(scope, next);
      return next;
    });
    lastAiCompleted.set({ scope, id: errId });
  } finally {
    if (getOrCreateSessionId(scope) === sessionId) {
      loadingStore.set(false);
    }
  }
}
