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

export async function submitChatMessage(scope: ChatScope = 'market'): Promise<void> {
  const isLanding = scope === 'landing';
  const msgStore = isLanding ? landingChatMessages : chatMessages;
  const inputStore = isLanding ? landingInputChatText : inputChatText;
  const loadingStore = isLanding ? isLandingChatLoading : isChatLoading;

  const text = get(inputStore).trim();
  if (!text || get(loadingStore)) return;

  const userMsg: ChatMessage = {
    id: `usr_${Date.now()}`,
    sender: 'user',
    text,
    timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
  };

  msgStore.update((prev) => [...prev, userMsg]);
  inputStore.set('');
  loadingStore.set(true);

  const isEn = get(language) === 'en';
  const persona = isLanding ? 'CUSTOMER_SERVICE' : get(selectedChatPersona);

  try {
    const res = await aiChatService.sendMessage({
      session_id: isLanding ? 'landing_guide_session' : 'market_terminal_session',
      message: text,
      persona,
      ticker: isLanding ? undefined : get(selectedChatTicker) || undefined,
      include_scraped_context: true,
      scope,
    });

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

    msgStore.update((prev) => [...prev, aiMsg]);
    lastAiCompleted.set({ scope, id: msgId });
  } catch (err: any) {
    const errId = `err_${Date.now()}`;
    const errorMsg: ChatMessage = {
      id: errId,
      sender: 'ai',
      text: isEn
        ? `⚠️ Sorry, an issue occurred while processing your request: ${err?.message || 'Backend server is currently busy.'}`
        : `⚠️ Maaf, terjadi kendala saat memproses permintaan: ${err?.message || 'Server backend sedang sibuk.'}`,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };
    msgStore.update((prev) => [...prev, errorMsg]);
    lastAiCompleted.set({ scope, id: errId });
  } finally {
    loadingStore.set(false);
  }
}
