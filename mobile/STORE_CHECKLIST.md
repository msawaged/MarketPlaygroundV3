# App Store and Google Play checklist

Murad asked (Dec 31, via the chair): "get it ready based on their vendor specs for both". Every rule below was checked
against Apple's and Google's own pages on **Dec 31, 2026** (links at the bottom). Nothing has been submitted, no store
account created, nothing paid.

Legend: **Done** (in this repo) · **To do** (an agent can do it) · **Murad** (only Murad can).

## The one thing to know first

Apple's guidelines say apps for "financial trading, investing, or money management should be submitted by the financial
institution performing such services" (3.2.1(viii)), and apps in "highly regulated fields (such as banking and financial
services ...) should be submitted by a legal entity ... and not by an individual developer" (5.1.1(ix)).
MarketPlayground today is **practice money only**, and that's what to submit: a learning app with simulated trading, real
money hidden. Even so, submit it from a **company (organization) developer account** (MuLabs), not a personal one: a
reviewer may still file it under finance. A company account needs a D-U-N-S number (free from Dun & Bradstreet, can take
days). Real-money trading in the store app would need the broker partner's permission and licences: leave it off for the
first version.

## Both stores

| Item | Status |
|---|---|
| App id `com.mulabs.marketplayground`, name MarketPlayground, version 1.0 (build 1) | Done |
| Sharp app icon from a 1024 px source, MuLabs look (blue tile, white M) | Done: `mobile/assets/icon.svg`; iOS `AppIcon-512@2x.png` 1024x1024, no transparency; Android legacy + adaptive icons, all densities |
| Splash screen (white with the logo) | Done: iOS `Splash.imageset`, Android `drawable*/splash.png` |
| Icons and splashes actually in git | Done today. Before, the repo's `*.png` ignore rule left them out, so a fresh checkout had **no app icon and no splash** (Android would not build: `@drawable/splash` missing). `.gitignore` now keeps `mobile/**/*.png` |
| Remake icons after a logo change | `cd mobile && NODE_PATH=<playwright> node scripts/render-assets.mjs`, then `npx @capacitor/assets generate --assetPath assets/png ...` (full command at the top of the script) |
| Delete account inside the app | Done: Account page > "Delete my account" (password, then gone) |
| Deleting an account also stops its alerts | Done today (`push.forget_account`, called by `/v4/auth/delete`) |
| Public web page to delete an account without the app | Done today: https://marketplayground-web.onrender.com/delete-account |
| Privacy policy URL | Done: https://marketplayground-web.onrender.com/privacy |
| Terms (User Agreement) URL | Done: https://marketplayground-web.onrender.com/terms |
| Practice money labelled clearly, 18+ in the agreement | Done (welcome, agreement, Portfolio) |
| Support email | Done: hello.marketplayground@gmail.com (a mulabs.co address would look more serious to reviewers: Murad's call) |
| Store screenshots | **To do** (next Builder run): Apple 1206x2622 (iPhone 6.3"), Google 1080x1920+; Welcome, a belief turned into picks, Close Call, Brain page, Portfolio |

## Apple App Store

| Item | Status |
|---|---|
| Build with Xcode 26 / iOS 26 SDK (required since Apr 28, 2026) | **Murad**: needs a Mac with Xcode 26. Capacitor 8 supports it |
| Privacy manifest `PrivacyInfo.xcprivacy` | Done today: in the app target; no tracking; email, name, user id, device id, what people write, what they tap, all "app functionality" only. Capacitor's own parts carry their own manifests |
| App Privacy answers (App Store Connect) | Answer to match the manifest: Data linked to you = Contact info (email, name), Identifiers (user id, device id), User content (beliefs), Usage data (product interaction). Used for app functionality. **Not used to track you.** No ads, no data sold |
| 4.2 "more than a repackaged website" | **To do / Murad**. Already app-like: practice portfolio, graded calls, Close Call, Brain page. Apple often still asks for native features. Ideas, easiest first: (1) local reminders when a Close Call settles (no server keys needed, next Builder job); (2) the native share sheet for share cards; (3) push alerts through Apple (needs an APNs key from Murad's developer account); (4) Face ID log-in in the app (changes sign-in, so the Builder needs Murad's OK first) |
| 5.1.1(v) account deletion in the app | Done |
| 5.1.1(ix) / 3.2.1(viii) finance apps from a company | **Murad**: Apple developer account as an organization (MuLabs), $99/year, D-U-N-S number |
| Screenshots | Required: at least one for iPhone with Dynamic Island, medium display (1206x2622 or 1179x2556), up to 10, PNG/JPEG, no transparency. The app also runs on iPad today (`TARGETED_DEVICE_FAMILY = "1,2"`), which makes 13" iPad screenshots (2064x2752) required too. **Murad's call:** iPhone only (simpler review) or iPhone + iPad |
| Age rating | Answer Apple's updated age questions (required since Jan 31, 2026). No gambling, no user chat, no mature content. Simulated trading is not "simulated gambling" (no bets, no prizes); our agreement also says 18+ |
| Review notes + demo account | **Murad** creates a reviewer test account (the Builder never creates accounts). Suggested note below |
| Signing | **Murad**: pick the MuLabs team in Xcode, Archive, upload |

Suggested App Review note:
> MarketPlayground is a learning app. Users type a belief about the world ("people will travel more next summer");
> the app finds the stocks and funds it affects and lets them try it with practice money only. No real money moves in
> this version, no brokerage connection is offered, and nothing is bought or sold for real. Demo account: (Murad adds).
> Account deletion: Account > Delete my account. Privacy: /privacy. Built by MuLabs.

## Google Play

| Item | Status |
|---|---|
| Target API level 36 (Android 16; required for new apps since Aug 31, 2026) | Done: `targetSdkVersion = 36` |
| Android App Bundle (.aab) with Play App Signing | **Murad**: Android Studio > Build > Generate Signed App Bundle; create and keep the upload key safe |
| App icon 512x512 PNG (up to 1 MB) | Done: `mobile/assets/store/google-play-icon-512.png` |
| Feature graphic 1024x500, no transparency | Done: `mobile/assets/store/google-play-feature-graphic.png` |
| Phone screenshots: 2 to 8, 9:16, each side 320-3840 px | **To do** (with the Apple ones) |
| Data safety form | Same facts as Apple's: collects email, name, user id/device id, app interactions, user-generated content; all for app functionality and account management; encrypted in transit (HTTPS); users can ask for deletion (web link above); not shared, not sold |
| Account deletion web link | Done: `/delete-account` (names the app and MuLabs, gives the in-app steps and an email route that needs no app) |
| Financial features declaration (every app must fill it in) | Practice money only: closest honest answer is "My app doesn't provide any financial features", with a note that it's simulated trading for learning. If Google pushes back, pick "Stock trading and portfolio management". Turning real money on later means updating this first |
| New personal accounts: closed test with **12 testers for 14 days in a row** before going public | **Murad**: applies to personal accounts made after Nov 13, 2023. An organization account (MuLabs) is the way to skip it; otherwise line up 12 testers |
| Developer account | **Murad**: $25 once; organization account needs a D-U-N-S number too |

## Draft store listings

**Name:** MarketPlayground
**Subtitle (Apple, 30 chars):** Turn hunches into practice trades
**Short description (Google, 80 chars):** Type a hunch about the world. See the stocks it moves. Practice money, free.
**Keywords (Apple, 100 chars):** stocks,investing,practice,paper trading,learn,market,ideas,portfolio,simulator,finance
**Category:** Finance (primary), Education (secondary)
**Full description:**
> Got an idea about the world? Trade it, with practice money.
>
> Type a belief, like "people will travel more next summer" or "chip demand keeps growing". MarketPlayground finds the
> real companies and funds it moves and shows you ways to act on it: buy shares, a basket, or an options idea, all with
> practice money. Then it grades every call honestly against the S&P 500, so you learn what works.
>
> - Close Call: pick a stock, a price and a day. See the market's own odds, answer yes or no, and see who was right.
> - The Brain: see how the app's ideas have really done, including the calls that went wrong.
> - Your portfolio and record: every practice trade, graded.
>
> Practice money only. Nothing here is investment advice, and practice results aren't real results. For adults 18+.
> Made by MuLabs.

**Privacy URL:** https://marketplayground-web.onrender.com/privacy
**Support:** hello.marketplayground@gmail.com

## Sources (checked Dec 31, 2026)
- Apple App Review Guidelines (4.2, 5.1.1(v), 5.1.1(ix), 3.2.1(viii)): https://developer.apple.com/app-store/review/guidelines/
- Apple screenshot specifications: https://developer.apple.com/help/app-store-connect/reference/app-information/screenshot-specifications
- Apple upcoming requirements (Xcode 26 SDK, age ratings): https://developer.apple.com/news/upcoming-requirements/
- Capacitor privacy manifest: https://capacitorjs.com/docs/v8/ios/privacy-manifest
- Google Play target API level: https://support.google.com/googleplay/android-developer/answer/11926878
- Google Play account deletion: https://support.google.com/googleplay/android-developer/answer/13327111
- Google Play testing for new personal accounts: https://support.google.com/googleplay/android-developer/answer/14151465
- Google Play graphic assets: https://support.google.com/googleplay/android-developer/answer/9866151
- Google Play financial features declaration: https://support.google.com/googleplay/android-developer/answer/13849271
