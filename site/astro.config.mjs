// @ts-check
import { defineConfig } from 'astro/config';

// GitHub Pages serves a project site at https://<user>.github.io/<repo>/.
// The deploy workflow passes the real values from actions/configure-pages.
export default defineConfig({
  site: process.env.SITE_ORIGIN || 'https://bplenzen.github.io',
  base: process.env.SITE_BASE_PATH || '/morgan-bowl',
  trailingSlash: 'always',
});
