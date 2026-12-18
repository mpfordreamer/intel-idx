import type { MarketType } from '../models/stockGrid.types';

export type DesktopOsPlatform = 'windows' | 'mac' | 'other';

export const MARKET_ROUTE_BY_TYPE: Record<MarketType, string> = {
  home: '/terminal',
  idx: '/terminal/idx',
  us: '/terminal/us',
  btc: '/terminal/crypto',
  all: '/terminal/commodities',
  xau: '/terminal/gold',
  macro: '/terminal/macro',
  congress: '/terminal/us',
};

export const MARKET_TYPE_BY_SLUG: Record<string, MarketType> = {
  idx: 'idx',
  us: 'us',
  crypto: 'btc',
  commodities: 'all',
  gold: 'xau',
  macro: 'macro',
};

export function resolveMarketTypeFromSlug(slug: string | null | undefined): MarketType | null {
  if (!slug || typeof slug !== 'string') return null;
  const normalized = slug.trim().toLowerCase();
  return MARKET_TYPE_BY_SLUG[normalized] ?? null;
}

export function resolveEnterpriseMarketPath(marketParam: string | null | undefined): string {
  if (!marketParam || typeof marketParam !== 'string') return MARKET_ROUTE_BY_TYPE.home;
  const key = marketParam.trim().toLowerCase() as MarketType;
  return MARKET_ROUTE_BY_TYPE[key] ?? MARKET_ROUTE_BY_TYPE.home;
}

export function resolveChatMarketContext(pathname: string, searchMarketParam?: string | null): string {
  const path = (pathname || '').trim().toLowerCase();
  if (path.startsWith('/gold-analysis') || path.startsWith('/terminal/gold') || path.startsWith('/markets/gold')) return 'xau';
  if (path.startsWith('/terminal/idx') || path.startsWith('/markets/idx')) return 'idx';
  if (path.startsWith('/terminal/us') || path.startsWith('/markets/us')) return 'us';
  if (path.startsWith('/terminal/crypto') || path.startsWith('/markets/crypto')) return 'btc';
  if (path.startsWith('/terminal/macro') || path.startsWith('/markets/macro')) return 'macro';
  if (
    path.startsWith('/terminal/commodities') ||
    path === '/terminal' ||
    path === '/terminal/' ||
    path.startsWith('/markets/commodities') ||
    path === '/markets' ||
    path === '/markets/'
  ) {
    return 'all';
  }
  if (path.startsWith('/market-system')) {
    const param = (searchMarketParam || '').trim().toLowerCase();
    if (['idx', 'us', 'btc', 'xau', 'macro'].includes(param)) return param;
  }
  return 'all';
}

export function detectDesktopPlatform(userAgent: string): DesktopOsPlatform {
  const ua = (userAgent || '').toLowerCase();
  if (!ua || /iphone|ipad|ipod|android/.test(ua)) return 'other';
  if (ua.includes('win')) return 'windows';
  if (ua.includes('mac')) return 'mac';
  return 'other';
}

export function resolveDesktopReleaseUrl(
  platform: DesktopOsPlatform,
  winUrl?: string | null,
  macUrl?: string | null,
): string | null {
  const win = typeof winUrl === 'string' ? winUrl.trim() : '';
  const mac = typeof macUrl === 'string' ? macUrl.trim() : '';
  if (platform === 'windows' && win) return win;
  if (platform === 'mac' && mac) return mac;
  return null;
}

export function getDesktopDownloadLabel(platform: DesktopOsPlatform, lang: string): string {
  const isEn = lang === 'en';
  if (platform === 'windows') return isEn ? 'Get Windows Desktop App' : 'Dapatkan Versi Desktop Windows';
  if (platform === 'mac') return isEn ? 'Get macOS Desktop App' : 'Dapatkan Versi Desktop macOS';
  return isEn ? 'Get Desktop App' : 'Dapatkan Versi Desktop';
}

export const TERMINAL_ROUTE_PREFIXES = [
  '/terminal',
  '/markets',
  '/market-system',
  '/stocks',
  '/gold-analysis',
  '/broker-analysis',
  '/news',
  '/account',
  '/admin',
];

export const AUTH_ROUTE_PREFIXES = [
  '/login',
  '/register',
  '/forgot-password',
  '/reset-password',
  '/verify-email',
];

export const DESKTOP_APP_STORAGE_KEY = 'alterai_desktop_app_mode';

export function isAuthRoute(pathname: string | null | undefined): boolean {
  if (!pathname || typeof pathname !== 'string') return false;
  return AUTH_ROUTE_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
  );
}

export function isTerminalRoute(pathname: string | null | undefined): boolean {
  if (!pathname || typeof pathname !== 'string') return false;
  return TERMINAL_ROUTE_PREFIXES.some(
    (prefix) => pathname === prefix || pathname.startsWith(`${prefix}/`),
  );
}

export function isDesktopAppMode(): boolean {
  if (typeof window === 'undefined') return false;
  try {
    const params = new URLSearchParams(window.location.search || '');
    if (params.get('desktop_app') === '1' || params.get('app') === 'desktop') {
      window.sessionStorage?.setItem(DESKTOP_APP_STORAGE_KEY, '1');
      return true;
    }
    if (window.sessionStorage?.getItem(DESKTOP_APP_STORAGE_KEY) === '1') {
      return true;
    }
  } catch {
    // Session storage / URL inspection can be restricted in strict environments.
  }
  const standaloneDisplay =
    window.matchMedia?.('(display-mode: standalone)').matches ||
    window.matchMedia?.('(display-mode: window-controls-overlay)').matches ||
    Boolean((navigator as { standalone?: boolean } | undefined)?.standalone);
  if (standaloneDisplay) return true;
  const ua = (navigator.userAgent || '').toLowerCase();
  return ua.includes('electron') || ua.includes('tauri');
}

export function shouldShowDocsNav(
  role: string | null | undefined,
  desktopApp: boolean,
): boolean {
  if (desktopApp) return false;
  return (role || 'member').trim().toLowerCase() !== 'member';
}

export function getVerifiedDonationUrl(rawUrl?: string | null): string | null {
  const trimmed = String(rawUrl || '').trim();
  if (!trimmed) return null;
  try {
    const parsed = new URL(trimmed);
    if (parsed.protocol !== 'https:' || !parsed.hostname) return null;
    return parsed.toString();
  } catch {
    return null;
  }
}

export function resolveDesktopAppRedirect(
  pathname: string | null | undefined,
  authenticated: boolean,
  desktopApp: boolean,
): string | null {
  if (!desktopApp) return null;
  const path = (pathname || '/').trim() || '/';
  const isUtilityAllowed =
    path === '/chat' ||
    path.startsWith('/chat/') ||
    path === '/donate' ||
    path.startsWith('/donate/') ||
    path === '/connect' ||
    path.startsWith('/connect/');
  if (authenticated) {
    return isTerminalRoute(path) || isUtilityAllowed ? null : MARKET_ROUTE_BY_TYPE.home;
  }
  return isAuthRoute(path) ? null : '/login';
}

export function shouldShowDesktopBanner(opts: {
  isDismissed: boolean;
  isStandalone: boolean;
  authenticated: boolean;
  inTerminal: boolean;
}): boolean {
  return opts.authenticated && opts.inTerminal && !opts.isDismissed && !opts.isStandalone;
}

export function buildDesktopLauncherHtml(
  originUrl: string,
  platform: DesktopOsPlatform,
): { filename: string; content: string } {
  const safeBase = (originUrl || 'https://alteraimarket.com').replace(/\/+$/, '');
  const targetUrl = `${safeBase}/terminal?desktop_app=1`;
  const osSuffix = platform === 'windows' ? 'Windows' : platform === 'mac' ? 'Mac' : 'Desktop';
  const escaped = targetUrl.replace(/["<>]/g, '');
  const content = `<!doctype html>
<html lang="en">
<head>
  <meta charset="utf-8" />
  <meta http-equiv="refresh" content="0;url=${escaped}" />
  <title>AlterAI Market ID Desktop</title>
  <style>
    body{margin:0;min-height:100vh;display:grid;place-items:center;background:#090D16;color:#f8fafc;font-family:-apple-system,BlinkMacSystemFont,Segoe UI,Roboto,sans-serif}
    a{color:#fff;background:#E1242E;padding:12px 20px;border-radius:10px;text-decoration:none;font-weight:600}
  </style>
</head>
<body>
  <a href="${escaped}">Open AlterAI Market ID Terminal</a>
  <script>window.location.replace(${JSON.stringify(targetUrl)});</script>
</body>
</html>`;
  return {
    filename: `AlterAI-Market-ID-${osSuffix}.html`,
    content,
  };
}

export function resolveMarketStreamWsUrl(opts: {
  protocol?: string;
  hostname?: string;
  port?: string;
  host?: string;
  envWsUrl?: string;
}): string {
  const override = String(opts.envWsUrl || '').trim();
  if (override) return override;
  const wsProto = opts.protocol === 'https:' ? 'wss:' : 'ws:';
  const hostname = (opts.hostname || 'localhost').trim().toLowerCase();
  const port = String(opts.port || '').trim();
  const isLocalDevPort =
    (hostname === 'localhost' || hostname === '127.0.0.1') &&
    (port === '3000' || port === '3001' || port === '5173');
  if (isLocalDevPort) {
    return `${wsProto}//${hostname}:8045/ws/market-stream`;
  }
  const hostHeader = (opts.host || (port ? `${hostname}:${port}` : hostname)).trim();
  return `${wsProto}//${hostHeader}/ws/market-stream`;
}
