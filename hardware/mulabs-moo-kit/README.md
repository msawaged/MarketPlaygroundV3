# MuLabs Moo kit (design v0.1)

Our own learn-to-solder kit: a cow-shaped circuit board, the MuLabs cow in white silkscreen on a black board,
whose eyes blink and nose glows when you flip the switch. About 10 solder joints: Level 1, a first-ever build.
Becomes the first kit in the MuLabs Learn to Solder set; later levels can be our own boards too.

Status: design spec only. No board drawn or ordered yet. Nothing bought.

## Circuit (deliberately simple: no chip to place, nothing to get backwards except LEDs and the battery)
- 2x 5 mm self-flashing red LEDs (eyes) - each has a tiny flasher built in, so no timer chip is needed
- 1x 3 mm pink LED (nose), steady
- 3x resistors (47 ohm for each flashing LED, 100 ohm for the nose; values to confirm on the first prototype)
- 1x CR2032 coin cell holder (through-hole) + 1x CR2032 battery
- 1x small slide switch (on/off)
- Keychain hole in the cow's ear

All parts through-hole, polarity marked in silkscreen (the long leg goes in the "+" hoof).

## Board
- 2-layer, ~60 x 45 mm cow outline, black solder mask, white silkscreen of the MuLabs cow + "MuLabs Moo kit" + mulabs.co
- Made at a hobby PCB fab (JLCPCB / PCBWay class). Rough cost at 50 boards: about $0.50-1.00 each plus shipping and
  China tariffs (12.5-37.5% on top). Estimate only; quote when the design is drawn.

## Bill of materials per kit (estimates)
| Part | Est. cost |
|---|---|
| Board | $0.60-1.00 |
| LEDs, resistors | ~$0.40 |
| Coin cell holder + CR2032 | ~$0.60 |
| Slide switch | ~$0.20 |
| Bag, MuLabs card with QR to the build video | ~$0.40 |
| **Total** | **~$2.20-2.60** (+ shipping/tariffs on boards) |

Compare: a bought beginner kit costs us ~$7-11 wholesale. Planned retail for the Moo kit alone: $12-15.

## Safety and rules
- Ages 14+ (soldering irons are hot; also keeps it out of children's-product rules, see the Kits page).
- Coin cells are a swallowing hazard: the battery ships separately bagged with the coin-cell warning label,
  and the holder needs a tool or screw to open (Reese's Law, 16 CFR 1263, applies to products with button/coin cells).
- No mains power anywhere in the kit.

## Next
1. Draw the cow outline from site/assets/img/mu-cow.svg and lay out the board (KiCad).
2. Order 5-10 prototype boards + parts (~$30-50 with shipping) - needs Murad's OK.
3. Build one on camera: that's the "How it's made" post in the launch plan.
