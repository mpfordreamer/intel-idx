import { error } from '@sveltejs/kit';
import { resolveMarketTypeFromSlug } from '../../../utils/marketRoutes';

export const prerender = true;

export function entries() {
  return [
    { sector: 'idx' },
    { sector: 'us' },
    { sector: 'crypto' },
    { sector: 'commodities' },
    { sector: 'gold' },
    { sector: 'macro' },
  ];
}

export function load({ params }: { params: { sector: string } }) {
  const market = resolveMarketTypeFromSlug(params.sector);
  if (!market) {
    throw error(404, 'Market view not found');
  }
  return { market };
}
