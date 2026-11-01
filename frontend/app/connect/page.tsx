"use client";

import React, { useState, useEffect } from "react";
import Link from "next/link";
import { Navbar } from "../../components/layout/Navbar";
import { Footer } from "../../components/layout/Footer";
import { wahaService } from "../../services/wahaService";
import {
  QrCode,
  ArrowsClockwise,
  WhatsappLogo,
  CheckCircle,
  CaretLeft,
  WarningCircle,
} from "@phosphor-icons/react";

export default function ConnectWhatsAppPage() {
  const [sessionId, setSessionId] = useState("default");
  const [qrImageUrl, setQrImageUrl] = useState<string | null>(null);
  const [state, setState] = useState<string>("INITIALIZING");
  const [connected, setConnected] = useState<boolean>(false);
  const [message, setMessage] = useState<string>("Menghubungkan ke gateway WhatsApp...");
  const [loading, setLoading] = useState<boolean>(true);

  const fetchSessionQr = async (sid = sessionId) => {
    try {
      setLoading(true);
      const res = await wahaService.getSessionQr(sid);
      setState(res.state || "UNKNOWN");
      setConnected(res.connected || res.state === "WORKING");
      setQrImageUrl(res.qr_image_url || null);
      setMessage(res.message || "");
    } catch (err: any) {
      console.debug("WAHA QR fetch error:", err);
      setState("OFFLINE");
      setMessage("Gateway WAHA lokal belum aktif atau socket sedang inisialisasi.");
    } finally {
      setLoading(false);
    }
  };

  useEffect(() => {
    fetchSessionQr();
    // Poll every 5 seconds if not yet connected
    const timer = setInterval(() => {
      if (!connected) {
        fetchSessionQr();
      }
    }, 5000);
    return () => clearInterval(timer);
  }, [sessionId, connected]);

  return (
    <div className="min-h-screen flex flex-col bg-[#090D16]">
      <Navbar />

      <main className="flex-1 max-w-4xl w-full mx-auto px-4 py-12 flex flex-col items-center">
        {/* Back Link */}
        <div className="w-full flex items-center justify-between mb-8">
          <Link
            href="/"
            className="inline-flex items-center gap-1.5 text-xs text-slate-400 hover:text-white transition-colors"
          >
            <CaretLeft size={16} />
            Kembali ke Dashboard
          </Link>
          <div className="text-xs text-slate-400">
            Sesi WAHA: <span className="font-mono text-white font-bold">{sessionId}</span>
          </div>
        </div>

        {/* Connect Card */}
        <div className="glass-card w-full p-8 md:p-12 border-[#E1242E]/30 text-center shadow-[0_20px_50px_rgba(0,0,0,0.5)]">
          <div className="w-16 h-16 rounded-2xl bg-[#22c55e]/15 border border-[#22c55e]/30 text-[#22c55e] flex items-center justify-center mx-auto mb-6">
            <WhatsappLogo size={36} weight="fill" />
          </div>

          <h1 className="font-outfit font-extrabold text-2xl md:text-3xl text-white mb-3">
            Tautkan Perangkat WhatsApp Intelijen Pasar
          </h1>
          <p className="text-slate-300 text-sm md:text-base max-w-xl mx-auto mb-8">
            Pindai QR code di bawah menggunakan menu Perangkat Tertaut di WhatsApp Anda untuk menerima ringkasan keterbukaan informasi bursa secara real-time.
          </p>

          {/* QR Container */}
          <div className="w-64 h-64 bg-white rounded-2xl mx-auto p-4 flex items-center justify-center shadow-2xl relative border-2 border-slate-700">
            {connected ? (
              <div className="flex flex-col items-center justify-center text-center p-4">
                <CheckCircle size={56} weight="fill" className="text-emerald-500 mb-2" />
                <span className="text-sm font-bold text-slate-900">
                  WhatsApp Terhubung
                </span>
                <span className="text-[11px] text-slate-600 mt-1">
                  Status: WORKING (Siap Alert)
                </span>
              </div>
            ) : qrImageUrl ? (
              <img
                src={qrImageUrl}
                alt="WAHA QR Code"
                className="w-full h-full object-contain rounded-lg"
              />
            ) : loading ? (
              <div className="flex flex-col items-center justify-center text-slate-800 text-xs gap-2">
                <div className="w-8 h-8 border-3 border-[#E1242E] border-t-transparent rounded-full animate-spin" />
                <span>Memuat QR Code...</span>
              </div>
            ) : (
              <div className="flex flex-col items-center justify-center text-slate-600 text-xs p-4 text-center">
                <WarningCircle size={36} className="text-amber-500 mb-2" />
                <span>{message}</span>
              </div>
            )}
          </div>

          {/* State Badge */}
          <div className="mt-6 flex items-center justify-center gap-3">
            <span
              className={`text-xs font-bold px-3 py-1 rounded-full uppercase tracking-wider border ${
                connected
                  ? "bg-emerald-500/15 border-emerald-500/30 text-emerald-400"
                  : state === "SCAN_QR_CODE"
                  ? "bg-amber-500/15 border-amber-500/30 text-amber-400"
                  : "bg-slate-800 border-slate-700 text-slate-400"
              }`}
            >
              Status: {state}
            </span>

            <button
              onClick={() => fetchSessionQr()}
              className="inline-flex items-center gap-1.5 text-xs text-slate-300 hover:text-white px-3 py-1 rounded-full border border-slate-700 bg-slate-800/80 transition-colors"
            >
              <ArrowsClockwise size={14} />
              <span>Muat Ulang QR</span>
            </button>
          </div>

          {/* Setup Instructions */}
          <div className="mt-10 bg-slate-900/60 border border-slate-800 rounded-xl p-6 text-left max-w-xl mx-auto">
            <h3 className="font-outfit font-bold text-sm text-white mb-3">
              Petunjuk Langkah Menghubungkan:
            </h3>
            <ol className="list-decimal list-inside text-xs md:text-sm text-slate-300 space-y-2">
              <li>Buka aplikasi WhatsApp di ponsel pintar Anda.</li>
              <li>
                Ketuk <b className="text-white">Pengaturan (Settings)</b> atau titik tiga di kanan atas ➔ pilih <b className="text-white">Perangkat Tertaut (Linked Devices)</b>.
              </li>
              <li>Ketuk tombol <b className="text-white">Tautkan Perangkat</b>.</li>
              <li>Arahkan kamera ponsel Anda ke QR Code di atas hingga terhubung.</li>
            </ol>
          </div>
        </div>
      </main>

      <Footer />
    </div>
  );
}

