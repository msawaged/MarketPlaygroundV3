# MuLabs Custom: build notes

Status: planning. Nothing here has been bought or built yet. All prices are estimates to re-check
before launch (memory-chip shortage: Raspberry Pi 5 16GB went from $120 at launch to $385 in Nov 2026).

Public pages: `/products/machines/#custom` and the planner at `/products/machines/custom/`.

## The idea

Brain (board) + Shell (MuLabs printed case) + Personality (software we install and set up).
Each personality lives on its own boot media ("personality card"), so a customer changes what the box does
by swapping the card. Extra cards are a cheap, repeatable sale.

- Pi-class brain: the card is a microSD card.
- Intel / refurbished brain: the card is a small USB boot stick (the internal SSD keeps the data).

## Planned prices (on the site)

| Item | Planned price | Est. parts cost | Notes |
|---|---|---|---|
| Pi-class, built | $229 | ~$115 | Pi 5 2GB $77.50 + PSU ~$12 + active cooler ~$5 + card ~$10-15 + printed case ~$5 |
| Pi-class, DIY kit | $149 | ~$115 | Thin margin on purpose: it's the entry ticket to cards and Care |
| Small Intel board, built | $349 | TBD | Price-check N100/N150 boards (Radxa X4 8GB listed at $265.99 in Apr 2026, RS UK) |
| Refurbished office mini PC, built | $279 | TBD (est. $100-200) | Off-lease 1-liter business PCs. Price-check before committing |
| Front screen | +$29 | TBD | Small SPI/HDMI display, mounted in the shell |
| Extra-quiet fan | +$9 | TBD | |
| Fast storage | +$49 | TBD | NVMe; Pi needs an M.2 HAT |
| Name on the front | +$15 | ~$1 | Printed inlay, needs the printer |
| Extra personality card | +$25 | ~$8-12 | Flashed from our golden image |
| MuLabs Care, first year | +$49 | time | Updates, help, one free personality swap |

Margin comes from setup, cards and Care, not parts markup. Stripe takes 2.9% + 30c (+0.5% Stripe Tax).

## Personalities

| Personality | Software (open source) | Best brain | License / legal check before launch |
|---|---|---|---|
| Arcade | RetroArch-based front end, controllers | Pi or better | **Big one.** Many emulator cores are non-commercial only. Ship only cores whose licenses allow selling on a device; ship no games and no BIOS files. Don't bundle distros whose license forbids commercial preinstall. |
| Home hub | Home Assistant OS (Apache-2.0) | Pi 4GB+ or Intel | Say "runs Home Assistant"; don't use their name or logo as our product name. |
| Network guard | Pi-hole or AdGuard Home | Pi | Fine to preinstall; keep their notices. |
| Media box | Jellyfin (GPL) | Intel / refurbished (hardware video transcoding) | No Plex resale. Customer supplies their own media. |
| Desk dashboard | MuLabs software (ours) | Pi | Keep "Practice money only. Not investment advice." on MarketPlayground screens. |
| Learn to code | Raspberry Pi OS + Thonny + MuLabs project guides | Pi | Market 14+ (avoids children's-product rules). |
| Private AI (later) | Local model runner | 16GB+ | Parked until memory prices drop. |

For any GPL software we preinstall, we must offer the source (a link to upstream plus our changes is the usual way).

## How we build (plan)

1. **Golden images.** One master image per personality, kept in the repo's release storage, with a first-boot
   setup page (join WiFi, set a password, pick a name). No default passwords ship.
2. **Flash and burn-in.** Flash the card, boot, run a 30-minute stress and network test, log the serial number.
3. **Shell.** Print the case in the chosen color; add the screen, fan and name inlay.
4. **Pack.** Box, quick-start card, the cow sticker.

Target build time: under 45 minutes for a Pi build once the images exist. Measure this on the first sample.

## Compliance notes (to confirm before selling built units)

- **FCC:** a finished computer we assemble is an unintentional radiator (Part 15). Refurbished business PCs sold
  with only RAM/SSD swaps keep their existing authorization, which makes the refurbished route the lightest.
  Pi-based finished units likely need our own SDoC testing. Parts kits are lighter. Confirm before launch.
- **Trademarks:** write "for Raspberry Pi"; never call the product a Raspberry Pi.
- **Shipping:** honest ship times (FTC Mail Order Rule); build-to-order lead time on every listing.

## First sample (waiting on Murad)

- A: Pi 5 2GB as Arcade + Network guard, ~$115.
- B: One refurbished office mini PC as a Media box, est. $100-200 (price-check first).
- C: A, but after the printer arrives, so the sample has a real MuLabs shell.
