// Build-time access to the exported JSON. Run `uv run morgan-bowl build` (repo root)
// before `npm run build` / `npm run dev` so site/src/data exists.
import type { SeasonData, SiteIndex } from './types';

const indexFiles = import.meta.glob<SiteIndex>('../data/index.json', {
  eager: true,
  import: 'default',
});
const seasonFiles = import.meta.glob<SeasonData>('../data/seasons/*.json', {
  eager: true,
  import: 'default',
});

export function getIndex(): SiteIndex {
  const index = indexFiles['../data/index.json'];
  if (!index) {
    throw new Error('site/src/data/index.json is missing: run `uv run morgan-bowl build` first');
  }
  return index;
}

export function getSeason(slug: string, season: number): SeasonData {
  const data = seasonFiles[`../data/seasons/${slug}-${season}.json`];
  if (!data) throw new Error(`no exported data for ${slug} ${season}`);
  return data;
}

/** A link inside the site, respecting the configured base path. */
export function href(path = ''): string {
  const base = import.meta.env.BASE_URL.replace(/\/$/, '');
  const clean = path.replace(/^\/|\/$/g, '');
  return clean ? `${base}/${clean}/` : `${base}/`;
}
