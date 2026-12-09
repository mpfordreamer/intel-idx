/**
 * Shared UI formatting helpers across all Market System pages.
 * Ensures zero raw underscore enums or raw JSON API errors reach users.
 */

export function formatCleanLabel(value?: string | null, fallback = '-'): string {
  if (value === null || value === undefined) return fallback;
  const cleaned = String(value)
    .replace(/_/g, ' ')
    .replace(/\s+/g, ' ')
    .trim();
  return cleaned || fallback;
}

const HEALTH_LABELS: Record<string, { en: string; id: string }> = {
  PRIMA: { en: 'Prime', id: 'Prima' },
  KUAT: { en: 'Strong', id: 'Kuat' },
  SEHAT: { en: 'Healthy', id: 'Sehat' },
  MODERAT: { en: 'Moderate', id: 'Moderat' },
  WASPADA: { en: 'Caution', id: 'Waspada' },
  KRITIS: { en: 'High Risk', id: 'Kritis' },
  ALIHKAN: { en: 'Deploy', id: 'Alihkan' },
  BELANJAKAN: { en: 'Deploy', id: 'Belanjakan' },
};

export function formatHealthLabel(value?: string | null, lang: 'id' | 'en' = 'id', fallback = '-'): string {
  const cleaned = formatCleanLabel(value, '');
  if (!cleaned) return fallback;
  const hit = HEALTH_LABELS[cleaned.toUpperCase()];
  return hit ? hit[lang] : cleaned;
}

export function formatUiError(err: unknown, lang: 'id' | 'en' = 'id'): string {
  const raw = err instanceof Error ? err.message : String(err || '');
  const trimmed = raw.trim();
  if (!trimmed) {
    return lang === 'en'
      ? 'Data service is temporarily synchronizing. Please refresh in a moment.'
      : 'Layanan data sedang menyinkronkan pembaruan. Silakan muat ulang sebentar lagi.';
  }

  const low = trimmed.toLowerCase();
  if (low.includes('404') || low.includes('not found')) {
    return lang === 'en'
      ? 'Advisor endpoint is not active on this server yet. Restart the backend container and click Refresh.'
      : 'Layanan analisis belum aktif pada server yang berjalan. Muat ulang container backend lalu klik tombol segarkan.';
  }

  if (low.includes('api error') || trimmed.startsWith('{') || low.includes('failed to fetch') || low.includes('networkerror')) {
    return lang === 'en'
      ? 'Connection to the live data service was interrupted. Click Refresh to retry.'
      : 'Koneksi ke server data live terganggu sementara. Klik tombol muat ulang untuk mencoba lagi.';
  }

  return formatCleanLabel(trimmed);
}

export function formatRelativeTime(publishedAt?: string | null, lang: 'id' | 'en' = 'id'): string {
  if (!publishedAt) return lang === 'en' ? 'Recent' : 'Baru saja';
  const parsed = Date.parse(publishedAt);
  if (Number.isNaN(parsed)) return formatCleanLabel(publishedAt);

  const diffMs = Math.max(0, Date.now() - parsed);
  const mins = Math.floor(diffMs / 60000);
  if (mins < 1) return lang === 'en' ? 'Just now' : 'Baru saja';
  if (mins < 60) return lang === 'en' ? `${mins}m ago` : `${mins} menit lalu`;
  const hours = Math.floor(mins / 60);
  if (hours < 24) return lang === 'en' ? `${hours}h ago` : `${hours} jam lalu`;
  const days = Math.floor(hours / 24);
  return lang === 'en' ? `${days}d ago` : `${days} hari lalu`;
}

export function getFearGreedBadgeClass(zone?: string | null): string {
  switch (zone) {
    case 'extreme_fear':
    case 'fear':
      return 'bg-rose-950/60 text-rose-300 border-rose-500/40';
    case 'extreme_greed':
    case 'greed':
      return 'bg-emerald-950/60 text-emerald-300 border-emerald-500/40';
    default:
      return 'bg-slate-900/80 text-slate-300 border-white/10';
  }
}

export function formatFearGreedText(
  fg: { zone?: string | null; label_en?: string } | null | undefined
): string {
  if (!fg) return '';
  if (fg.zone === 'extreme_fear' || fg.label_en === 'Extreme Fear') return 'Fear';
  if (fg.zone === 'extreme_greed' || fg.label_en === 'Extreme Greed') return 'Greed';
  return fg.label_en || '';
}
