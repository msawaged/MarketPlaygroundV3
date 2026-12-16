# MuLabs company website

Plain static site (HTML/CSS, no build step), served by the Render static site `mulabs-site` (publish path `site`).
Owned by the HQ agent `web` (Website manager). Auto-deploy is OFF so site changes don't rebuild the app:
commit site changes with "[skip render]" and deploy only this site with Render trigger_deploy on its service id
(see docs/hq/agents.json, key `web`). Never redeploy or change the app's services from here.

## Layout
- `assets/style.css`: the one shared stylesheet. `assets/layout.js`: the shared header and footer (edit its NAV and
  FOOT lists and every page updates). Each page has `<div id="site-header">`, `<div id="site-footer">` and loads both.
- Adding a product: one new card in the "Our products" grid on `index.html` + one new folder `products/<name>/index.html`
  (copy an existing page's head/header/footer).

## Search and link previews
- Every page head has a canonical link, Open Graph/Twitter tags (preview image `assets/img/og.jpg`, 1200x630) and the
  icon `assets/img/apple-touch-icon.png`; `favicon.ico`, `sitemap.xml` and `robots.txt` sit at the root.
- They use the full address https://mulabs-site.onrender.com. When mulabs.co is connected, replace that address
  everywhere in `site/` (one find-and-replace) and redeploy. A new page needs the same head tags and a sitemap line.

## Fonts and accessibility
- The headline font (Instrument Serif, SIL Open Font License) is served from `assets/fonts/` and preloaded in every page
  head; there is no call to Google Fonts. A new page copies the same preload line.
- Buttons use `--accent-btn` (#4f5fe6), a touch darker than the brand indigo so white button text passes WCAG AA
  contrast. Scrollable rows (like the screenshots) get `tabindex="0"`, `role="region"` and an `aria-label`.
- Check: every page passes axe-core (WCAG 2.1 AA + best practice) at 390 and 1280 wide.

## Images
- Screenshots on product pages come in three widths (`name-360.webp`, `name-480.webp`, `name.webp` at 600) and use
  `srcset` + `sizes`, so phones download the small one. A new screenshot: save the 600 wide original, make the 360 and
  480 copies (Pillow, webp quality 82), copy an existing `<img>` line. Images below the first screen get `loading="lazy"`.
- Speed check: Lighthouse on every page (all four scores 100 locally). Caching headers and compression are set by
  Render, not by files here.
