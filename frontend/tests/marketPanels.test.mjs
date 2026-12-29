import test from 'node:test';
import assert from 'node:assert/strict';
import fs from 'node:fs';
import path from 'node:path';
import {
  compareNullableNumbers,
  rangePosition,
  volumeGeometry,
  getChartVolumeSeries,
  alignVolumeToPrice,
  shouldPersistMarketPanel,
  formatMarketPercent,
  formatMarketNumber,
  formatMarketTime,
  formatMarketReason,
} from '../src/utils/marketPanels.ts';
import { calculateMovingAverageReversals } from '../src/utils/technicalIndicators.ts';
import {
  MARKET_ROUTE_BY_TYPE,
  resolveMarketTypeFromSlug,
  resolveEnterpriseMarketPath,
  resolveChatMarketContext,
  detectDesktopPlatform,
  resolveDesktopReleaseUrl,
  getDesktopDownloadLabel,
  isAuthRoute,
  isTerminalRoute,
  resolveDesktopAppRedirect,
  shouldShowDocsNav,
  getVerifiedDonationUrl,
  shouldShowDesktopBanner,
  buildDesktopLauncherHtml,
  resolveMarketStreamWsUrl,
} from '../src/utils/marketRoutes.ts';

const candle = (volume, close = 10) => ({time: 100, open: close, high: close, low: close, close, volume});

test('numeric sorts retain genuine zero and put missing/nonfinite values last both ways', () => {
  const values = [null, 3, 0, -2, undefined, NaN, Infinity];
  for (const direction of ['asc', 'desc']) {
    const sorted = values.filter(v => v !== undefined).sort((a, b) => compareNullableNumbers(a, b, direction));
    assert.deepEqual(sorted.slice(0, 3), direction === 'asc' ? [-2, 0, 3] : [3, 0, -2]);
    assert.equal(compareNullableNumbers(undefined, 0, direction), 1);
    assert.equal(compareNullableNumbers(null, NaN, direction), 0);
  }
});

test('equal numeric values have stable symbol tie breaking', () => {
  const rows = [{symbol:'B', value:1}, {symbol:'A', value:1}, {symbol:'C', value:null}];
  const sorted = rows.slice().sort((a,b) => compareNullableNumbers(a.value,b.value,'desc') || a.symbol.localeCompare(b.symbol, 'en'));
  assert.deepEqual(sorted.map(r => r.symbol), ['A','B','C']);
  assert.deepEqual(rows.map(r => r.symbol), ['B','A','C']);
});

test('52W marker clamps boundaries and rejects missing/flat/reversed ranges', () => {
  assert.equal(rangePosition(15, 10, 20), 50);
  assert.equal(rangePosition(5, 10, 20), 0);
  assert.equal(rangePosition(25, 10, 20), 100);
  assert.equal(rangePosition(10, 10, 10), null);
  assert.equal(rangePosition(10, 20, 10), null);
  assert.equal(rangePosition(NaN, 10, 20), null);
});

test('volume uses parent X positions and a separate zero-based Y scale', () => {
  const bars = volumeGeometry([candle(5),candle(null),candle(10)], [20,50,90], 10, 80);
  assert.deepEqual(bars.map(b => [b.index,b.x,b.y,b.height,b.value]), [[0,20,50,40,5],[2,90,10,80,10]]);
});

test('genuine zero is not missing; missing/negative/nonfinite volumes never become bars', () => {
  assert.deepEqual(volumeGeometry([candle(0),candle(0)], [10,30], 5, 60).map(b => [b.height,b.y,b.value]), [[0,65,0],[0,65,0]]);
  assert.deepEqual(volumeGeometry([candle(null),candle(undefined),candle(-1),candle(NaN)], [10,20,30,40], 0, 60), []);
  assert.deepEqual(volumeGeometry([candle(5)], [NaN], 0, 60), []);
  assert.deepEqual(volumeGeometry([candle(5)], [10], 0, -1), []);
});

test('volume-only observations render without constructing OHLC candles', () => {
  const series = getChartVolumeSeries({ volume_points: [{ time: 100, volume: 5, end_time: 200, source_bar_count: 2 }] });
  assert.deepEqual(series, [{ time: 100, volume: 5, end_time: 200, source_bar_count: 2 }]);
  assert.equal('open' in series[0], false);
  assert.deepEqual(volumeGeometry(series, [20], 10, 80), [{ index: 0, x: 20, y: 10, height: 80, value: 5 }]);
});

test('explicit volume series wins over candles and survives JSON persistence', () => {
  const chart = { volume_points: [{ time: 200, volume: 0 }], candles: [candle(999)] };
  assert.deepEqual(getChartVolumeSeries(chart), [{ time: 200, volume: 0 }]);
  assert.deepEqual(getChartVolumeSeries(JSON.parse(JSON.stringify(chart))), [{ time: 200, volume: 0 }]);
  assert.deepEqual(chart.candles, [candle(999)]);
});

test('only an absent volume_points field permits genuine candle fallback', () => {
  assert.deepEqual(getChartVolumeSeries({ candles: [candle(0)] }), [{ time: 100, volume: 0 }]);
  assert.deepEqual(getChartVolumeSeries({ volume_points: undefined, candles: [candle(null)] }), [{ time: 100, volume: null }]);
  for (const volume_points of [[], null, {}, 'invalid']) {
    assert.deepEqual(getChartVolumeSeries({ volume_points, candles: [candle(999)] }), []);
  }
  assert.deepEqual(getChartVolumeSeries(null), []);
  assert.deepEqual(getChartVolumeSeries(undefined), []);
});

test('volume normalization retains zero and rejects invalid times without coercion', () => {
  const raw = [
    { time: 100, volume: 0 }, { time: 200 }, { time: 300, volume: -1 },
    { time: 400, volume: NaN }, { time: 500, volume: Infinity },
    { time: 600, volume: '12' }, { time: 700, volume: true },
    null, {}, { time: 0, volume: 5 }, { time: -1, volume: 5 },
    { time: NaN, volume: 5 }, { time: Infinity, volume: 5 }, { time: '800', volume: 5 },
  ];
  assert.deepEqual(getChartVolumeSeries({ volume_points: raw }), [
    { time: 100, volume: 0 }, { time: 200, volume: null }, { time: 300, volume: null },
    { time: 400, volume: null }, { time: 500, volume: null },
    { time: 600, volume: null }, { time: 700, volume: null },
  ]);
});

test('volume range metadata is preserved only when valid, without fabricated counts', () => {
  const series = getChartVolumeSeries({ volume_points: [
    { time: 100, volume: 3, end_time: 150, source_bar_count: 2 },
    { time: 200, volume: 4, end_time: 100, source_bar_count: 0 },
    { time: 300, volume: 5, end_time: Infinity, source_bar_count: 1.5 },
  ] });
  assert.deepEqual(series, [
    { time: 100, volume: 3, end_time: 150, source_bar_count: 2 },
    { time: 200, volume: 4 }, { time: 300, volume: 5 },
  ]);
});

test('timestamp alignment follows actual price indices, not volume array order', () => {
  const series = [{ time: 300, volume: 10 }, { time: 100, volume: 0 }];
  const aligned = alignVolumeToPrice(series, [100, 200, 300], [20, 50, 90]);
  assert.deepEqual(aligned, { hoverIndices: [2, 0], xPositions: [90, 20] });
  assert.deepEqual(volumeGeometry(series, aligned.xPositions, 10, 80).map(b => [b.index, b.x, b.height]), [[0, 90, 80], [1, 20, 0]]);
});

test('unmatched volume times and invalid price positions are not interpolated', () => {
  const series = [{ time: 100, volume: 5 }, { time: 150, volume: 9 }, { time: 200, volume: 10 }];
  const aligned = alignVolumeToPrice(series, [100, 200], [20, NaN]);
  assert.deepEqual(aligned.hoverIndices, [0, -1, 1]);
  assert.equal(aligned.xPositions[0], 20);
  assert.ok(Number.isNaN(aligned.xPositions[1]));
  assert.ok(Number.isNaN(aligned.xPositions[2]));
  assert.equal(volumeGeometry(series, aligned.xPositions, 10, 80).length, 1);
  assert.deepEqual(alignVolumeToPrice([], [], []), { hoverIndices: [], xPositions: [] });
});

test('duplicate price times retain first-match hover behavior', () => {
  assert.deepEqual(alignVolumeToPrice([{ time: 100, volume: 1 }], [100, 100], [20, 50]), {
    hoverIndices: [0], xPositions: [20],
  });
});

test('single/two volume-only zeros retain zero height and partial missing values stay missing', () => {
  const series = getChartVolumeSeries({ volume_points: [{ time: 100, volume: 0 }, { time: 200, volume: null }] });
  const aligned = alignVolumeToPrice(series, [100, 200], [10, 30]);
  assert.deepEqual(volumeGeometry(series, aligned.xPositions, 5, 60), [{ index: 0, x: 10, y: 65, height: 0, value: 0 }]);
  assert.equal(series[1].volume, null);
  assert.deepEqual(volumeGeometry(getChartVolumeSeries({ volume_points: [{ time: 100, volume: 0 }, { time: 200, volume: 0 }] }), [10, 30], 5, 60).map(b => b.height), [0, 0]);
});

test('finite extreme values do not overflow plotting ratios', () => {
  assert.ok(Math.abs(rangePosition(2e307, 1, 1e308) - 20) < 1e-10);
  const result = volumeGeometry([candle(1e308)], [10], 0, 80);
  assert.equal(result[0].height, 80);
  const indicator = calculateMovingAverageReversals([candle(1e308),candle(1e308),candle(1e308)], 'VWMA', 2, 2);
  assert.ok(indicator.distance.every(v => v === null));
});

test('VWMA preserves zero weight instead of replacing it with one', () => {
  const result = calculateMovingAverageReversals([candle(1,10),candle(0,100),candle(1,30)], 'VWMA', 2, 2);
  assert.equal(result.distance[1], 900);
  assert.equal(result.distance[2], 0);
});

test('VWMA windows with missing or zero total volume stay unavailable', () => {
  const missing = calculateMovingAverageReversals([candle(1,10),candle(null,100),candle(1,30)], 'VWMA', 2, 2);
  assert.equal(missing.distance[1], null);
  assert.equal(missing.distance[2], null);
  const zero = calculateMovingAverageReversals([candle(0),candle(0),candle(0)], 'VWMA', 2, 2);
  assert.ok(zero.distance.every(v => v === null));
});

test('non-volume indicators still work without volume', () => {
  const result = calculateMovingAverageReversals([candle(null,10),candle(null,20),candle(null,30)], 'EMA', 2, 2);
  assert.ok(result.distance.some(v => v !== null));
});

test('enterprise market route slug resolution handles valid slugs and rejects invalid inputs', () => {
  assert.equal(resolveMarketTypeFromSlug('idx'), 'idx');
  assert.equal(resolveMarketTypeFromSlug('US'), 'us');
  assert.equal(resolveMarketTypeFromSlug('crypto'), 'btc');
  assert.equal(resolveMarketTypeFromSlug('commodities'), 'all');
  assert.equal(resolveMarketTypeFromSlug('gold'), 'xau');
  assert.equal(resolveMarketTypeFromSlug('macro'), 'macro');

  // Negative scenarios: unknown, empty, whitespace, null
  assert.equal(resolveMarketTypeFromSlug('unknown'), null);
  assert.equal(resolveMarketTypeFromSlug('home'), null);
  assert.equal(resolveMarketTypeFromSlug(''), null);
  assert.equal(resolveMarketTypeFromSlug(null), null);
  assert.equal(resolveMarketTypeFromSlug('../admin'), null);
});

test('legacy /market-system query mapping resolves enterprise paths and falls back safely', () => {
  assert.equal(resolveEnterpriseMarketPath('home'), MARKET_ROUTE_BY_TYPE.home);
  assert.equal(resolveEnterpriseMarketPath('idx'), '/terminal/idx');
  assert.equal(resolveEnterpriseMarketPath('us'), '/terminal/us');
  assert.equal(resolveEnterpriseMarketPath('btc'), '/terminal/crypto');
  assert.equal(resolveEnterpriseMarketPath('all'), '/terminal/commodities');
  assert.equal(resolveEnterpriseMarketPath('xau'), '/terminal/gold');
  assert.equal(resolveEnterpriseMarketPath('macro'), '/terminal/macro');

  // Negative scenarios: missing or unknown market parameter
  assert.equal(resolveEnterpriseMarketPath(null), '/terminal');
  assert.equal(resolveEnterpriseMarketPath(''), '/terminal');
  assert.equal(resolveEnterpriseMarketPath('invalid-market'), '/terminal');
});

test('chat market context resolves both /terminal/*, /markets/*, and legacy /market-system routes cleanly', () => {
  assert.equal(resolveChatMarketContext('/terminal/idx'), 'idx');
  assert.equal(resolveChatMarketContext('/terminal/us'), 'us');
  assert.equal(resolveChatMarketContext('/terminal/crypto'), 'btc');
  assert.equal(resolveChatMarketContext('/terminal/gold'), 'xau');
  assert.equal(resolveChatMarketContext('/terminal/macro'), 'macro');
  assert.equal(resolveChatMarketContext('/terminal/commodities'), 'all');
  assert.equal(resolveChatMarketContext('/terminal'), 'all');
  assert.equal(resolveChatMarketContext('/markets/idx'), 'idx');
  assert.equal(resolveChatMarketContext('/markets/us'), 'us');
  assert.equal(resolveChatMarketContext('/markets/crypto'), 'btc');
  assert.equal(resolveChatMarketContext('/markets/gold'), 'xau');
  assert.equal(resolveChatMarketContext('/markets/macro'), 'macro');
  assert.equal(resolveChatMarketContext('/markets/commodities'), 'all');
  assert.equal(resolveChatMarketContext('/markets'), 'all');
  assert.equal(resolveChatMarketContext('/gold-analysis'), 'xau');
  assert.equal(resolveChatMarketContext('/market-system', 'us'), 'us');

  // Negative scenarios: unrecognized path or legacy param stays safe on 'all'
  assert.equal(resolveChatMarketContext('/market-system', 'unknown'), 'all');
  assert.equal(resolveChatMarketContext('/account', null), 'all');
  assert.equal(resolveChatMarketContext('', undefined), 'all');
});

test('desktop download OS detection, release URL lookup, and permanent dismiss guard', () => {
  assert.equal(detectDesktopPlatform('Mozilla/5.0 (Windows NT 10.0; Win64; x64)'), 'windows');
  assert.equal(detectDesktopPlatform('Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7)'), 'mac');

  // Negative OS checks: mobile/Linux must never misidentify as Windows/macOS desktop
  assert.equal(detectDesktopPlatform('Mozilla/5.0 (iPhone; CPU iPhone OS 17_0 like Mac OS X)'), 'other');
  assert.equal(detectDesktopPlatform('Mozilla/5.0 (Linux; Android 14)'), 'other');
  assert.equal(detectDesktopPlatform('Mozilla/5.0 (X11; Linux x86_64)'), 'other');
  assert.equal(detectDesktopPlatform(''), 'other');

  assert.equal(resolveDesktopReleaseUrl('windows', ' https://dl.example/app.exe ', ''), 'https://dl.example/app.exe');
  assert.equal(resolveDesktopReleaseUrl('mac', 'https://dl.example/app.exe', 'https://dl.example/app.dmg'), 'https://dl.example/app.dmg');
  assert.equal(resolveDesktopReleaseUrl('windows', '', 'https://dl.example/app.dmg'), null);
  assert.equal(resolveDesktopReleaseUrl('other', 'https://dl.example/app.exe', 'https://dl.example/app.dmg'), null);

  assert.equal(getDesktopDownloadLabel('windows', 'id'), 'Dapatkan Versi Desktop Windows');
  assert.equal(getDesktopDownloadLabel('mac', 'id'), 'Dapatkan Versi Desktop macOS');
  assert.equal(getDesktopDownloadLabel('mac', 'en'), 'Get macOS Desktop App');
  assert.equal(getDesktopDownloadLabel('other', 'en'), 'Get Desktop App');

  assert.equal(isTerminalRoute('/terminal'), true);
  assert.equal(isTerminalRoute('/terminal/commodities'), true);
  assert.equal(isTerminalRoute('/markets'), true);
  assert.equal(isTerminalRoute('/markets/commodities'), true);
  assert.equal(isTerminalRoute('/gold-analysis'), true);
  assert.equal(isTerminalRoute('/admin'), true);
  assert.equal(isTerminalRoute('/'), false);
  assert.equal(isTerminalRoute('/login'), false);
  assert.equal(isTerminalRoute('/docs'), false);
  assert.equal(isTerminalRoute('/articles/idx-intel-ai'), false);
  assert.equal(isTerminalRoute(null), false);

  assert.equal(shouldShowDesktopBanner({ isDismissed: false, isStandalone: false, authenticated: true, inTerminal: true }), true);
  assert.equal(shouldShowDesktopBanner({ isDismissed: true, isStandalone: false, authenticated: true, inTerminal: true }), false);
  assert.equal(shouldShowDesktopBanner({ isDismissed: false, isStandalone: true, authenticated: true, inTerminal: true }), false);
  assert.equal(shouldShowDesktopBanner({ isDismissed: false, isStandalone: false, authenticated: false, inTerminal: true }), false);
  assert.equal(shouldShowDesktopBanner({ isDismissed: false, isStandalone: false, authenticated: true, inTerminal: false }), false);

  const winLauncher = buildDesktopLauncherHtml('https://alteraimarket.com/', 'windows');
  assert.equal(winLauncher.filename, 'AlterAI-Market-ID-Windows.html');
  assert.match(winLauncher.content, /https:\/\/alteraimarket\.com\/terminal/);
  const macLauncher = buildDesktopLauncherHtml('https://alteraimarket.com', 'mac');
  assert.equal(macLauncher.filename, 'AlterAI-Market-ID-Mac.html');

  assert.equal(formatMarketPercent(2.5, 'N/A'), '+2.50%');
  assert.equal(formatMarketPercent(-1.25, 'N/A'), '-1.25%');
  assert.equal(formatMarketPercent(null, 'N/A'), 'N/A');
  assert.equal(formatMarketPercent(Number.NaN, 'N/A'), 'N/A');
  assert.equal(formatMarketNumber(null, 'id', 2, 'N/A'), 'N/A');
  assert.equal(formatMarketTime(null, 'id', 'N/A'), 'N/A');
});

test('market overview SWR cache persists valid data only and rejects unavailable/empty payloads', () => {
  assert.equal(
    shouldPersistMarketPanel({
      availability: 'available',
      rows: [{ symbol: 'IHSG', price: 7350.25 }],
    }),
    true,
  );
  assert.equal(
    shouldPersistMarketPanel({
      availability: 'partial',
      rows: [{ symbol: 'IHSG', price: null }, { symbol: 'SPX', price: 6012.5 }],
    }),
    true,
  );
  assert.equal(
    shouldPersistMarketPanel({
      availability: 'available',
      gainers: [{ symbol: 'BRENT', price: 76.5 }],
      losers: [],
    }),
    true,
  );
  assert.equal(
    shouldPersistMarketPanel({
      availability: 'available',
      gainers: [],
      losers: [],
    }),
    true,
  );

  // Negative scenarios: never poison cache with unavailable or empty/null payloads
  assert.equal(
    shouldPersistMarketPanel({
      availability: 'unavailable',
      rows: [{ symbol: 'IHSG', price: 7350.25 }],
    }),
    false,
  );
  assert.equal(
    shouldPersistMarketPanel({
      availability: 'partial',
      rows: [],
    }),
    false,
  );
  assert.equal(
    shouldPersistMarketPanel({
      availability: 'partial',
      rows: [{ symbol: 'IHSG', price: null }],
    }),
    false,
  );
  assert.equal(shouldPersistMarketPanel(null), false);
  assert.equal(shouldPersistMarketPanel(undefined), false);
  assert.equal(shouldPersistMarketPanel({}), false);
});

test('UI templates enforce circle download badge, hidden partial notices, and empty initial chat state', () => {
  const srcRoot = path.resolve(import.meta.dirname, '../src');
  const readSrc = (rel) => fs.readFileSync(path.join(srcRoot, rel), 'utf8');

  const desktopFloating = readSrc('components/common/DesktopAppFloating.svelte');
  assert.match(desktopFloating, /w-9 h-9 rounded-full bg-\[#E1242E\]/);
  assert.doesNotMatch(desktopFloating, /rounded-lg bg-\[#E1242E\]/);

  const movers = readSrc('components/stocks/MarketMoversPanels.svelte');
  assert.doesNotMatch(movers, /data\.availability !== 'available'/);
  assert.doesNotMatch(movers, /market\.partial/);
  assert.match(movers, /data\.availability === 'unavailable'/);

  const table = readSrc('components/stocks/MarketPerformanceTable.svelte');
  assert.doesNotMatch(table, /availability === 'partial'/);
  assert.doesNotMatch(table, /market\.partial/);
  assert.match(table, /availability === 'unavailable'/);

  const hero = readSrc('components/stocks/MarketChartHero.svelte');
  assert.doesNotMatch(hero, /availability === 'partial'/);
  assert.doesNotMatch(hero, /atau parsial/);
  assert.match(hero, /points\.length > 0 && \(chartResponse\?\.session_status === 'closed' \|\| chartResponse\?\.availability === 'stale'\)/);

  const chatCtrl = readSrc('controllers/chatController.ts');
  assert.match(chatCtrl, /export const chatMessages = writable<ChatMessage\[\]>\(\[\]\)/);
  assert.match(chatCtrl, /export const landingChatMessages = writable<ChatMessage\[\]>\(\[\]\)/);
  assert.doesNotMatch(chatCtrl, /getInitialMessage/);
  assert.doesNotMatch(chatCtrl, /Baru saja/);

  const advisorSuite = readSrc('components/stocks/MacroAssetAdvisorSuite.svelte');
  assert.doesNotMatch(advisorSuite, /Ruang Analisis AI Lintas Pasar/);
  assert.doesNotMatch(advisorSuite, /IHSG · S&amp;P 500 · BTC · FX · XAU/);
  assert.doesNotMatch(advisorSuite, /Analisa Semua Pasar dalam Satu Ruang AI/);
  const slotIdx = advisorSuite.indexOf('<slot name="before-news" />');
  const newsIdx = advisorSuite.indexOf('<CategorizedNewsSummarySection');
  assert.ok(slotIdx !== -1 && newsIdx !== -1 && slotIdx < newsIdx);

  const terminalView = readSrc('components/markets/MarketTerminalView.svelte');
  assert.match(terminalView, /<div slot="before-news">\s*<MarketPerformanceTable[\s\S]*?variant="indices"/);

  const council = readSrc('components/stocks/MacroNewsCouncilSuite.svelte');
  assert.doesNotMatch(council, /TOP ASIA • MACRO WIRE/);
  assert.doesNotMatch(council, /LIVE FEED/);

  const topDown = readSrc('components/stocks/TopDownMacroNewsSection.svelte');
  assert.doesNotMatch(topDown, /DAMPAK PASAR TINGGI/);
  assert.doesNotMatch(topDown, /THE FED POLICY/);

  const hotNews = readSrc('components/stocks/HotNewsSection.svelte');
  assert.doesNotMatch(hotNews, /news\.sources_verified/);
  assert.doesNotMatch(hotNews, /Sparkle size=\{18\} class="text-amber-400 animate-pulse"/);

  assert.doesNotMatch(movers, /market\.source/);

  assert.match(advisorSuite, /AlterAI Market Expert Feature/);
  assert.doesNotMatch(advisorSuite, /AI Trader Expert Feature/);
  assert.doesNotMatch(advisorSuite, /text-red-400 shrink-0/);
  assert.match(advisorSuite, /Tanya Alter AI Market/);
  assert.doesNotMatch(advisorSuite, /aimarket-logo\.webp/);
  assert.match(advisorSuite, /<Robot size=\{14\}/);
  assert.match(advisorSuite, /w-6 h-6 rounded-full bg-\[#E1242E\]/);
  assert.doesNotMatch(advisorSuite, /w-6 h-6 rounded bg-\[#E1242E\]/);
  assert.match(advisorSuite, /grid-cols-2 sm:grid-cols-3 lg:grid-cols-5/);
  assert.match(advisorSuite, /<GoldAnalysisCtaCard \/>/);

  const goldCta = readSrc('components/stocks/GoldAnalysisCtaCard.svelte');
  assert.doesNotMatch(goldCta, /MESIN ARBITRASE DATA/);
  assert.doesNotMatch(goldCta, /DATA ARBITRAGE ENGINE/);
  assert.match(goldCta, /flex items-center gap-2 flex-wrap/);

  const navbarSrc = readSrc('components/layout/Navbar.svelte');
  assert.match(navbarSrc, /flex items-center gap-1\.5 group/);
  assert.match(navbarSrc, /min-h-\[44px\]/);

  const dashNavSrc = readSrc('components/layout/DashboardNavbar.svelte');
  assert.match(dashNavSrc, /flex items-center gap-1\.5 group/);
  assert.match(dashNavSrc, /w-11 h-11 lg:w-9 lg:h-9/);

  assert.match(desktopFloating, /before:-inset-2/);

  const floatingChat = readSrc('components/common/FloatingTanyaAI.svelte');
  assert.match(floatingChat, /<ChatCircleDots/);
  assert.match(floatingChat, /100dvh/);

  const turnstileSrc = readSrc('components/auth/TurnstileWidget.svelte');
  assert.match(turnstileSrc, /data-cfasync",\s*"false"/);

  const i18nSrc = readSrc('lib/i18n.ts');
  assert.doesNotMatch(i18nSrc, /"floating\.tanyaAi": "Tanya Market AI"/);
  assert.doesNotMatch(i18nSrc, /"floating\.tanyaAi": "Ask Market AI"/);
  assert.equal((i18nSrc.match(/"floating\.tanyaAi": "AlterAI Market"/g) || []).length, 2);

  // P8: Positive investor-friendly mapping of internal reason codes (ID & EN) without 'limited' text
  assert.match(formatMarketReason('provider_rate_limited', 'id') || '', /menyelaraskan antrean/i);
  assert.match(formatMarketReason('provider_rate_limited', 'en') || '', /syncing request queue/i);
  assert.doesNotMatch(formatMarketReason('provider_rate_limited', 'id') || '', /limited|membatasi|_/i);
  assert.doesNotMatch(formatMarketReason('provider_rate_limited', 'en') || '', /limited|_/i);
  assert.match(formatMarketReason('stale_cached_daily', 'id') || '', /harian terverifikasi/i);
  assert.match(formatMarketReason('provider_unavailable', 'id') || '', /tidak dapat dijangkau/i);
  assert.match(formatMarketReason('history_deadline_exceeded', 'en') || '', /timed out/i);

  // N6: Unknown internal snake_case sanitized, blank/null returns null, UI guards valid charts
  assert.equal(formatMarketReason(null, 'id'), null);
  assert.equal(formatMarketReason('   ', 'en'), null);
  assert.doesNotMatch(formatMarketReason('some_internal_snake_code', 'id') || '', /_/);
  const heroSrc = readSrc('components/stocks/MarketChartHero.svelte');
  const tableSrc = readSrc('components/stocks/MarketPerformanceTable.svelte');
  assert.match(heroSrc, /formatMarketReason\(chartError,\s*\$language\)/);
  assert.match(heroSrc, /points\.length > 0 && \(chartResponse\?\.session_status === 'closed' \|\| chartResponse\?\.availability === 'stale'\)/);
  // One stored price is not a chart: say so and show the price instead of an empty grid.
  assert.match(heroSrc, /\{#if points\.length > 1\}\s*<button type="button" class="sr-only/);
  assert.match(heroSrc, /\{#if points\.length === 1 && !isTimeframeLoading\}[\s\S]{0,400}formatYPrice\(activePrice/);
  assert.match(heroSrc, /if\s*\(isFiatChart && chartType !== 'line'\)\s*\{\s*chartType = 'line';/);
  assert.match(heroSrc, /\{#if !isFiatChart\}[\s\S]*?Candlestick chart[\s\S]*?\{\/if\}/);
  assert.match(tableSrc, /formatMarketReason\(error,\s*\$language\)/);
  assert.doesNotMatch(tableSrc, /\$t\('market\.details'\)/);
  assert.match(goldCta, /alt="Gold News Trade"/);
  assert.match(goldCta, /Open Gold News Trade/);
  assert.match(goldCta, /Buka Gold News Trade/);
  assert.doesNotMatch(goldCta, /Open Gold Analysis|Buka Gold Analysis|alt="Gold \(XAU\)"/);
  assert.equal((i18nSrc.match(/"macro\.xau_analysis\.title": "Gold News Trade"/g) || []).length, 2);
  const goldPageSrc = readSrc('routes/gold-analysis/+page.svelte');
  assert.match(goldPageSrc, /<title>Gold News Trade - AlterAI Market ID<\/title>/);
});

test('server and local WebSocket stream URL resolution never appends :8045 on production HTTPS', () => {
  // Positive production HTTPS domain (port === "")
  assert.equal(
    resolveMarketStreamWsUrl({
      protocol: 'https:',
      hostname: 'alteraimarket.com',
      port: '',
      host: 'alteraimarket.com',
    }),
    'wss://alteraimarket.com/ws/market-stream',
  );
  // Positive local Vite dev server (port 3001 / 3000 / 5173)
  assert.equal(
    resolveMarketStreamWsUrl({
      protocol: 'http:',
      hostname: 'localhost',
      port: '3001',
      host: 'localhost:3001',
    }),
    'ws://localhost:8045/ws/market-stream',
  );
  // Explicit VITE_WS_URL override wins
  assert.equal(
    resolveMarketStreamWsUrl({
      protocol: 'https:',
      hostname: 'alteraimarket.com',
      port: '',
      host: 'alteraimarket.com',
      envWsUrl: 'wss://stream.alteraimarket.com/ws/market-stream',
    }),
    'wss://stream.alteraimarket.com/ws/market-stream',
  );
  // Explicit non-standard IP port (e.g. direct VPS :8045) preserved without double port
  assert.equal(
    resolveMarketStreamWsUrl({
      protocol: 'http:',
      hostname: '43.156.248.9',
      port: '8045',
      host: '43.156.248.9:8045',
    }),
    'ws://43.156.248.9:8045/ws/market-stream',
  );
});

test('desktop app restricts routes to auth and terminal only, never landing page', () => {
  // Normal web browser allows all routes
  assert.equal(resolveDesktopAppRedirect('/', false, false), null);
  assert.equal(resolveDesktopAppRedirect('/articles/idx-intel-ai', false, false), null);
  assert.equal(resolveDesktopAppRedirect('/terminal', true, false), null);

  // Desktop App unauthenticated: only login/register/recovery routes permitted
  assert.equal(resolveDesktopAppRedirect('/', false, true), '/login');
  assert.equal(resolveDesktopAppRedirect('/articles/idx-intel-ai', false, true), '/login');
  assert.equal(resolveDesktopAppRedirect('/docs', false, true), '/login');
  assert.equal(resolveDesktopAppRedirect('/demo', false, true), '/login');
  assert.equal(resolveDesktopAppRedirect('/terminal', false, true), '/login');
  assert.equal(resolveDesktopAppRedirect('/markets', false, true), '/login');
  assert.equal(resolveDesktopAppRedirect('/login', false, true), null);
  assert.equal(resolveDesktopAppRedirect('/register', false, true), null);
  assert.equal(resolveDesktopAppRedirect('/forgot-password', false, true), null);

  // Desktop App authenticated: goes straight to terminal, blocking landing & auth pages
  assert.equal(resolveDesktopAppRedirect('/', true, true), '/terminal');
  assert.equal(resolveDesktopAppRedirect('/login', true, true), '/terminal');
  assert.equal(resolveDesktopAppRedirect('/register', true, true), '/terminal');
  assert.equal(resolveDesktopAppRedirect('/docs', true, true), '/terminal');
  assert.equal(resolveDesktopAppRedirect('/terminal', true, true), null);
  assert.equal(resolveDesktopAppRedirect('/terminal/macro', true, true), null);
  assert.equal(resolveDesktopAppRedirect('/markets', true, true), null);
  assert.equal(resolveDesktopAppRedirect('/gold-analysis', true, true), null);
  assert.equal(resolveDesktopAppRedirect('/account', true, true), null);
  assert.equal(resolveDesktopAppRedirect('/donate', true, true), null);
  assert.equal(resolveDesktopAppRedirect('/connect', true, true), null);

  // Launcher HTML embeds ?desktop_app=1
  const winLauncher = buildDesktopLauncherHtml('https://alteraimarket.com', 'windows');
  assert.match(winLauncher.content, /\/terminal\?desktop_app=1/);

  // UI template enforcement: no flash of blocked pages & landing links hidden in Desktop App
  const srcRoot = path.resolve(import.meta.dirname, '../src');
  const readSrc = (rel) => fs.readFileSync(path.join(srcRoot, rel), 'utf8');
  const layoutSrc = readSrc('routes/+layout.svelte');
  const dashNavSrc = readSrc('components/layout/DashboardNavbar.svelte');
  const authFormSrc = readSrc('components/auth/AuthCardForm.svelte');

  assert.match(layoutSrc, /resolveDesktopAppRedirect/);
  assert.match(layoutSrc, /\{#if !hidePageForDesktopRedirect\}\s*<slot \/>\s*\{\/if\}/);
  assert.match(dashNavSrc, /showBackButton = isAccountPage \|\| isPasswordPage \|\| !desktopApp/);
  assert.match(dashNavSrc, /shouldShowDocsNav/);
  assert.match(dashNavSrc, /\{#if showDocsNav\}[\s\S]*?href="\/docs"/);
  assert.match(authFormSrc, /\{#if desktopApp\}[\s\S]*?<\/div>[\s\S]*?\{:else\}[\s\S]*?href="\/"/);
  assert.equal(isAuthRoute('/login'), true);
  assert.equal(isAuthRoute('/terminal'), false);
});

test('navbar docs role gate hides /docs for member and allows pro/admin on web', () => {
  assert.equal(shouldShowDocsNav('member', false), false);
  assert.equal(shouldShowDocsNav('MEMBER', false), false);
  assert.equal(shouldShowDocsNav(null, false), false);
  assert.equal(shouldShowDocsNav(undefined, false), false);
  assert.equal(shouldShowDocsNav('pro', false), true);
  assert.equal(shouldShowDocsNav('admin', false), true);
  assert.equal(shouldShowDocsNav('admin', true), false);
  assert.equal(shouldShowDocsNav('pro', true), false);
});

test('donation url validator allows https only and rejects unsafe schemes', () => {
  assert.equal(getVerifiedDonationUrl('https://saweria.co/ternakautomation'), 'https://saweria.co/ternakautomation');
  assert.equal(getVerifiedDonationUrl('  https://trakteer.id/alterai/tip  '), 'https://trakteer.id/alterai/tip');
  assert.equal(getVerifiedDonationUrl(''), null);
  assert.equal(getVerifiedDonationUrl('http://insecure.example.com/donate'), null);
  assert.equal(getVerifiedDonationUrl('javascript:alert(1)'), null);
  assert.equal(getVerifiedDonationUrl('data:text/html,<script>alert(1)</script>'), null);

  const srcRoot = path.resolve(import.meta.dirname, '../src');
  const floatingSrc = fs.readFileSync(path.join(srcRoot, 'components/common/FloatingTanyaAI.svelte'), 'utf8');
  const donateSrc = fs.readFileSync(path.join(srcRoot, 'routes/donate/+page.svelte'), 'utf8');
  const i18nSrc = fs.readFileSync(path.join(srcRoot, 'lib/i18n.ts'), 'utf8');
  const chatCtrlSrc = fs.readFileSync(path.join(srcRoot, 'controllers/chatController.ts'), 'utf8');
  const qrisStaticPath = path.resolve(import.meta.dirname, '../static/assets/qris-ternakautomation.jpeg');

  assert.match(floatingSrc, /floating\.speedDial\.chat/);
  assert.match(floatingSrc, /items-stretch[\s\S]*?terminal-lamp-border[\s\S]*?rounded-full[\s\S]*?terminal-lamp-inner[\s\S]*?rounded-full[\s\S]*?<Robot[\s\S]*?floating\.speedDial\.chat/);
  assert.match(floatingSrc, /href="\/donate"[\s\S]*?rounded-full/);
  assert.match(floatingSrc, /href="\/connect"[\s\S]*?rounded-full/);
  assert.match(floatingSrc, /isChatOpen \|\| isSpeedDialOpen/);
  assert.equal(fs.existsSync(qrisStaticPath), true);
  assert.match(donateSrc, /\/assets\/qris-ternakautomation\.jpeg/);
  assert.match(donateSrc, /005449034471/);
  assert.match(donateSrc, /I Dewa Gede Mahesta Parawangsa/);
  assert.match(donateSrc, /BLU \( BCA Digital \)/);
  assert.match(donateSrc, /https:\/\/wa\.me\/6285128071646/);
  assert.match(donateSrc, /donate\.whatsappAriaLabel/);
  assert.match(i18nSrc, /langganan token AI/);
  assert.match(i18nSrc, /AI token subscriptions/);
  assert.match(i18nSrc, /Halo Investor! Ada yang bisa saya bantu/);
  assert.match(i18nSrc, /Hello Investor! How can I assist you/);
  assert.match(i18nSrc, /\+6285128071646/);
  assert.match(i18nSrc, /terminal\.backToTerminal/);
  assert.match(i18nSrc, /terminal\.redirecting/);
  assert.match(donateSrc, /getVerifiedDonationUrl/);
  assert.match(donateSrc, /rel="noopener noreferrer"/);
  assert.match(chatCtrlSrc, /function getInitialMessage\(scope: ChatScope\)/);
  assert.match(chatCtrlSrc, /chat\.welcome\.message/);
  assert.doesNotMatch(floatingSrc, /ensureInitialMarketBriefing/);
  assert.doesNotMatch(chatCtrlSrc, /ensureInitialMarketBriefing/);
  assert.match(chatCtrlSrc, /!mid\.startsWith\('ai_brief_'\) && !mid\.startsWith\('ai_q_'\)/);
});

test('gold AI team section shows only when the backend reports a team result', () => {
  const srcRoot = path.resolve(import.meta.dirname, '../src');
  const gold = fs.readFileSync(path.join(srcRoot, 'components/stocks/GoldAnalysisSuite.svelte'), 'utf8');
  const section = gold.match(/\{#if arbitrageResult\?\.agent_team\}[\s\S]*?<\/section>/)?.[0] ?? '';
  assert.match(section, /'AI team analysis' : 'Analisis tim AI'/);
  for (const field of ['agents_completed', 'agents_total', 'created_at', 'summary', 'note', 'invalidation']) {
    assert.ok(section.includes(`agent_team.${field}`), field);
  }
  assert.doesNotMatch(section, /\u2014/);
});

test('gold persona cards say they are simulations, in both languages', () => {
  const srcRoot = path.resolve(import.meta.dirname, '../src');
  const gold = fs.readFileSync(path.join(srcRoot, 'components/stocks/GoldAnalysisSuite.svelte'), 'utf8');
  const beforeCards = gold.split('{#each specialistDesks as desk}')[0].slice(-600);
  assert.match(beforeCards, /Simulated persona viewpoints, not statements by the real people\./);
  assert.match(beforeCards, /Simulasi sudut pandang persona, bukan ucapan tokoh aslinya\./);
});
