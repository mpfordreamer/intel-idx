"use client";

import React, { useState, useRef, useEffect } from "react";
import Link from "next/link";
import { Navbar } from "../../components/layout/Navbar";
import { Footer } from "../../components/layout/Footer";
import { aiChatService } from "../../services/aiChatService";
import {
  PaperPlaneRight,
  Sparkle,
  Copy,
  Check,
  Robot,
  User,
  CaretLeft,
} from "@phosphor-icons/react";

interface MessageItem {
  id: string;
  sender: "user" | "ai";
  text: string;
  socialText?: string;
  personaName?: string;
  timestamp: string;
}

export default function ChatTerminalPage() {
  const [messages, setMessages] = useState<MessageItem[]>([
    {
      id: "init",
      sender: "ai",
      text: "Inisialisasi sistem berhasil. Memuat data intelijen pasar BEI & Wall Street...\n\n💡 Ketik pertanyaan Anda atau gunakan perintah cepat seperti 'Bagaimana moat BBCA?' atau 'Analisis rasio PEG NVDA'. Sistem AUTO_HERMES akan merutekan konteks Anda secara cerdas.",
      timestamp: "Baru saja",
    },
  ]);
  const [inputMessage, setInputMessage] = useState("");
  const [selectedPersona, setSelectedPersona] = useState("AUTO_HERMES");
  const [selectedTicker, setSelectedTicker] = useState("");
  const [loading, setLoading] = useState(false);
  const [copiedId, setCopiedId] = useState<string | null>(null);

  const messagesEndRef = useRef<HTMLDivElement>(null);

  useEffect(() => {
    messagesEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  const handleSend = async (e: React.FormEvent) => {
    e.preventDefault();
    if (!inputMessage.trim() || loading) return;

    const userText = inputMessage.trim();
    const nowStr = new Date().toLocaleTimeString([], {
      hour: "2-digit",
      minute: "2-digit",
    });

    const userMsg: MessageItem = {
      id: `usr_${Date.now()}`,
      sender: "user",
      text: userText,
      timestamp: nowStr,
    };

    setMessages((prev) => [...prev, userMsg]);
    setInputMessage("");
    setLoading(true);

    try {
      const resp = await aiChatService.sendMessage({
        session_id: "web_session_nextjs",
        message: userText,
        persona: selectedPersona,
        ticker: selectedTicker || undefined,
        include_scraped_context: true,
      });

      const aiMsg: MessageItem = {
        id: `ai_${Date.now()}`,
        sender: "ai",
        text: resp.reply,
        socialText: resp.social_text,
        personaName: resp.persona_name || resp.routed_persona,
        timestamp: new Date().toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        }),
      };

      setMessages((prev) => [...prev, aiMsg]);
    } catch (err: any) {
      const errMsg: MessageItem = {
        id: `err_${Date.now()}`,
        sender: "ai",
        text: `Terjadi kendala saat menghubungi AI Gateway: ${err.message}. Pastikan server backend port 8002 sedang berjalan.`,
        timestamp: new Date().toLocaleTimeString([], {
          hour: "2-digit",
          minute: "2-digit",
        }),
      };
      setMessages((prev) => [...prev, errMsg]);
    } finally {
      setLoading(false);
    }
  };

  const copySocialText = (id: string, text?: string) => {
    if (!text) return;
    navigator.clipboard.writeText(text);
    setCopiedId(id);
    setTimeout(() => setCopiedId(null), 2500);
  };

  return (
    <div className="min-h-screen flex flex-col bg-[#090D16]">
      <Navbar />

      <main className="flex-1 max-w-5xl w-full mx-auto px-4 py-8 flex flex-col">
        {/* Top Navigation Breadcrumb */}
        <div className="flex items-center justify-between mb-4">
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white transition-colors"
          >
            <CaretLeft size={16} />
            Kembali ke Dashboard
          </Link>
          <div className="flex items-center gap-2">
            <span className="w-2.5 h-2.5 rounded-full bg-emerald-500 animate-pulse" />
            <span className="text-xs font-bold text-emerald-400 tracking-wider">
              ONLINE · Qwen-3.8 / Hermes
            </span>
          </div>
        </div>

        {/* AI Terminal Console Shell */}
        <div className="glass-card flex-1 flex flex-col rounded-2xl overflow-hidden border-[#E1242E]/35 shadow-[0_20px_50px_rgba(0,0,0,0.6)] min-h-[70vh]">
          {/* Console Header */}
          <div className="bg-[#0F172A]/95 px-6 py-4 border-b border-slate-800 flex flex-wrap items-center justify-between gap-4">
            <div className="flex items-center gap-3">
              <div className="w-10 h-10 rounded-xl bg-gradient-to-br from-[#E1242E] to-[#B91C1C] flex items-center justify-center text-white font-extrabold shadow-[0_0_15px_rgba(225,36,46,0.45)]">
                <Robot size={22} weight="fill" />
              </div>
              <div>
                <h1 className="font-outfit font-bold text-base md:text-lg text-white">
                  Terminal Konsultasi AI Pasar Modal
                </h1>
                <p className="text-[11px] text-slate-400">
                  Didukung 7 Persona Ahli + AUTO_HERMES Autonomous Context Classifier
                </p>
              </div>
            </div>

            {/* Persona & Ticker Selector Bar */}
            <div className="flex items-center gap-2">
              <select
                value={selectedPersona}
                onChange={(e) => setSelectedPersona(e.target.value)}
                className="bg-slate-900 border border-slate-700 text-slate-200 text-xs rounded-lg px-3 py-1.5 outline-none focus:border-[#E1242E]"
              >
                <option value="AUTO_HERMES">🧠 AUTO_HERMES (Rute Otomatis)</option>
                <option value="WARREN_BUFFETT">🏦 Warren Buffett (Moat & Value)</option>
                <option value="PETER_LYNCH">📊 Peter Lynch (GARP & PEG)</option>
                <option value="JEROME_POWELL">🇺🇸 Jerome Powell (Kebijakan The Fed)</option>
                <option value="THE_FED">🏛️ The Fed (Likuiditas & Repo Desk)</option>
                <option value="VETERAN_TRADER_30Y">📈 Trader Veteran 30 Tahun</option>
                <option value="TRADER_EXPERT_SMC">🎯 Trader Expert (SMC & Likuiditas)</option>
                <option value="CUSTOMER_SERVICE">💬 Layanan Pelanggan</option>
              </select>

              <input
                type="text"
                value={selectedTicker}
                onChange={(e) => setSelectedTicker(e.target.value.toUpperCase())}
                placeholder="Ticker (e.g. BBCA, NVDA)"
                className="w-28 bg-slate-900 border border-slate-700 text-slate-200 text-xs rounded-lg px-2.5 py-1.5 outline-none focus:border-[#E1242E] uppercase"
              />
            </div>
          </div>

          {/* Conversation Body */}
          <div className="flex-1 p-4 md:p-6 overflow-y-auto space-y-4 max-h-[55vh]">
            {messages.map((m) => (
              <div
                key={m.id}
                className={`flex flex-col ${
                  m.sender === "user" ? "items-end" : "items-start"
                }`}
              >
                <div
                  className={`max-w-[85%] md:max-w-[75%] rounded-2xl px-5 py-3.5 text-sm md:text-base leading-relaxed whitespace-pre-wrap ${
                    m.sender === "user"
                      ? "bg-gradient-to-r from-[#E1242E] to-[#B91C1C] text-white rounded-br-none shadow-[0_4px_15px_rgba(225,36,46,0.3)]"
                      : "bg-slate-800/80 text-slate-100 border border-slate-700/80 rounded-bl-none"
                  }`}
                >
                  {m.sender === "ai" && m.personaName && (
                    <div className="text-[11px] font-bold text-amber-400 mb-1 flex items-center gap-1.5">
                      <Sparkle size={13} weight="fill" />
                      <span>{m.personaName}</span>
                    </div>
                  )}
                  {m.text}

                  {/* Social copy button if available */}
                  {m.socialText && (
                    <div className="mt-3 pt-2.5 border-t border-slate-700/60 flex items-center justify-between">
                      <span className="text-[10px] text-slate-400">
                        Format Notifikasi WhatsApp:
                      </span>
                      <button
                        onClick={() => copySocialText(m.id, m.socialText)}
                        className="inline-flex items-center gap-1 text-[11px] font-bold text-emerald-400 hover:text-emerald-300 transition-colors"
                      >
                        {copiedId === m.id ? (
                          <>
                            <Check size={14} weight="bold" />
                            <span>Tersalin!</span>
                          </>
                        ) : (
                          <>
                            <Copy size={14} />
                            <span>Salin WhatsApp Copy</span>
                          </>
                        )}
                      </button>
                    </div>
                  )}
                </div>
                <span className="text-[10px] text-slate-500 mt-1 px-1">
                  {m.timestamp}
                </span>
              </div>
            ))}

            {loading && (
              <div className="flex items-center gap-3 text-slate-400 text-xs py-2 px-3">
                <div className="w-4 h-4 border-2 border-[#E1242E] border-t-transparent rounded-full animate-spin" />
                <span>AI sedang berpikir & menyaring data pasar...</span>
              </div>
            )}
            <div ref={messagesEndRef} />
          </div>

          {/* Console Footer / Input */}
          <form
            onSubmit={handleSend}
            className="p-4 bg-[#0F172A]/95 border-t border-slate-800 flex items-center gap-3"
          >
            <input
              type="text"
              value={inputMessage}
              onChange={(e) => setInputMessage(e.target.value)}
              placeholder="Ketik pertanyaan investasi (contoh: Bagaimana rasio PEG saham ASII?)..."
              disabled={loading}
              className="flex-1 bg-black/30 border border-slate-700/80 rounded-xl px-4 py-3 text-sm text-white placeholder-slate-500 outline-none focus:border-[#E1242E] transition-all"
            />
            <button
              type="submit"
              disabled={loading || !inputMessage.trim()}
              className="btn-patriot py-3 px-6 text-sm disabled:opacity-50 disabled:cursor-not-allowed"
            >
              <PaperPlaneRight size={18} weight="fill" />
              <span className="hidden sm:inline">Kirim</span>
            </button>
          </form>
        </div>
      </main>

      <Footer />
    </div>
  );
}

