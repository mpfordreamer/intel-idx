/**
 * chatController.ts — Controller Layer for AI Chat Terminal & AUTO_HERMES (MVC Controller).
 */

import { writable, get } from 'svelte/store';
import { aiChatService } from '../services/aiChatService';
import { t, language } from '../lib/i18n';

export interface ChatMessage {
  id: string;
  sender: 'user' | 'ai';
  text: string;
  thinking?: string;
  socialText?: string;
  personaName?: string;
  timestamp: string;
}

function getInitialMessage(): ChatMessage {
  const currentT = get(t);
  const currentLang = get(language);
  return {
    id: "init",
    sender: "ai",
    text: currentT("chat.welcome.message"),
    timestamp: currentLang === 'en' ? "Just now" : "Baru saja",
  };
}

export const chatMessages = writable<ChatMessage[]>([getInitialMessage()]);

// Keep initial welcome message reactive to language toggle before user interacts
language.subscribe(($lang) => {
  chatMessages.update((msgs) => {
    if (msgs.length === 1 && msgs[0].id === 'init') {
      const currentT = get(t);
      return [
        {
          id: 'init',
          sender: 'ai',
          text: currentT('chat.welcome.message'),
          timestamp: $lang === 'en' ? 'Just now' : 'Baru saja',
        },
      ];
    }
    return msgs;
  });
});

export const inputChatText = writable<string>('');
export const selectedChatPersona = writable<string>('AUTO_HERMES');
export const selectedChatTicker = writable<string>('');
export const isChatLoading = writable<boolean>(false);

export async function submitChatMessage(): Promise<void> {
  const text = get(inputChatText).trim();
  if (!text || get(isChatLoading)) return;

  const now = new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' });
  const userMsg: ChatMessage = {
    id: `usr_${Date.now()}`,
    sender: 'user',
    text,
    timestamp: now,
  };

  chatMessages.update((prev) => [...prev, userMsg]);
  inputChatText.set('');
  isChatLoading.set(true);

  const isEn = get(language) === 'en';

  try {
    const res = await aiChatService.sendMessage({
      message: text,
      persona: get(selectedChatPersona),
      ticker: get(selectedChatTicker) || undefined,
      include_scraped_context: true,
    });

    const cleanReply = res.reply
      ? res.reply.replace(/\*\*/g, '')
      : (isEn ? 'Analysis data is currently unavailable.' : 'Data analisis tidak tersedia saat ini.');

    const cleanPersona = (res.persona_name && !res.persona_name.toLowerCase().includes('hermes') && res.persona_name !== 'AUTO_HERMES')
      ? res.persona_name
      : 'AI Analyst';

    const aiMsg: ChatMessage = {
      id: `ai_${Date.now()}`,
      sender: 'ai',
      text: cleanReply,
      thinking: (res as any).thinking_process || undefined,
      socialText: res.social_text,
      personaName: cleanPersona,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };

    chatMessages.update((prev) => [...prev, aiMsg]);
  } catch (err: any) {
    const errorMsg: ChatMessage = {
      id: `err_${Date.now()}`,
      sender: 'ai',
      text: isEn
        ? `⚠️ Sorry, an issue occurred while processing your request: ${err?.message || 'Backend server is currently busy.'}`
        : `⚠️ Maaf, terjadi kendala saat memproses permintaan: ${err?.message || 'Server backend sedang sibuk.'}`,
      timestamp: new Date().toLocaleTimeString([], { hour: '2-digit', minute: '2-digit' }),
    };
    chatMessages.update((prev) => [...prev, errorMsg]);
  } finally {
    isChatLoading.set(false);
  }
}

