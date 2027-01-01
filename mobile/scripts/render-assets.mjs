// Renders the app's icon, splash and store pictures from the SVG masters in mobile/assets/ (sharp, 1024 px+).
// Run from mobile/:  node scripts/render-assets.mjs   (needs Playwright; set NODE_PATH to where it is installed)
// then:              npx @capacitor/assets generate --assetPath assets/png \
//                      --iconBackgroundColor '#1f4fa3' --splashBackgroundColor '#ffffff' \
//                      --iconBackgroundColorDark '#1f4fa3' --splashBackgroundColorDark '#ffffff'
import { createRequire } from 'node:module';
const { chromium } = createRequire(import.meta.url)('playwright');
import { mkdirSync, readFileSync, writeFileSync, rmSync } from 'node:fs';
import { resolve, dirname } from 'node:path';
import { fileURLToPath } from 'node:url';

const here = dirname(fileURLToPath(import.meta.url));
const src = resolve(here, '../assets');
const out = resolve(src, 'png');
const store = resolve(src, 'store');
mkdirSync(out, { recursive: true });
mkdirSync(store, { recursive: true });

const jobs = [
  // [svg, png, width, height, transparent background?]
  ['icon.svg', `${out}/icon-only.png`, 1024, 1024, false],
  ['icon-foreground.svg', `${out}/icon-foreground.png`, 1024, 1024, true],
  ['icon-background.svg', `${out}/icon-background.png`, 1024, 1024, false],
  ['splash.svg', `${out}/splash.png`, 2732, 2732, false],
  ['splash.svg', `${out}/splash-dark.png`, 2732, 2732, false],
  ['icon.svg', `${store}/app-store-icon-1024.png`, 1024, 1024, false],      // Apple: no alpha
  ['icon.svg', `${store}/google-play-icon-512.png`, 512, 512, false],       // Google: 512x512
  ['feature-graphic.svg', `${store}/google-play-feature-graphic.png`, 1024, 500, false],
  // the website's own icons, same mark
  ['icon.svg', resolve(here, '../../frontend/public/icon-512.png'), 512, 512, false],
  ['icon.svg', resolve(here, '../../frontend/public/icon-192.png'), 192, 192, false],
  ['icon.svg', resolve(here, '../../frontend/public/apple-touch-icon.png'), 180, 180, false],
  ['icon-maskable.svg', resolve(here, '../../frontend/public/icon-maskable-512.png'), 512, 512, false],
];

const browser = await chromium.launch();
for (const [svg, png, w, h, transparent] of jobs) {
  const page = await browser.newPage({ viewport: { width: w, height: h }, deviceScaleFactor: 1 });
  // wrap the SVG in a page (so relative font links in it still resolve from mobile/assets/)
  const tmp = `${src}/.render-${svg}.html`;
  writeFileSync(tmp, `<!doctype html><style>html,body{margin:0;background:${transparent ? 'transparent' : '#fff'}}svg{display:block;width:${w}px;height:${h}px}</style>${readFileSync(`${src}/${svg}`, 'utf8')}`);
  await page.goto(`file://${tmp}`);
  await page.evaluate(() => document.fonts.ready);
  await page.screenshot({ path: png, omitBackground: transparent });
  await page.close();
  rmSync(tmp);
  console.log('wrote', png);
}
await browser.close();
