# MarketPlayground phone app (App Store and Google Play)

This folder wraps the MarketPlayground web app (`../frontend`) in a thin native shell made with
[Capacitor](https://capacitorjs.com) 8. The app is the same React code as the website, bundled inside the phone app,
and it talks to the same server (`https://marketplayground-backend-18mm.onrender.com`). Sign-up, log-in and the
required User Agreement work inside it exactly as on the website.

- App id: `com.mulabs.marketplayground` (iOS bundle id and Android package). App name: MarketPlayground.
- `android/` is the Android Studio project, `ios/` the Xcode project (Swift Package Manager, no CocoaPods).
- Icons, splash screens and store pictures are made from the SVG masters in `assets/` by `scripts/render-assets.mjs`
  (see the top of that script). The PNGs are committed (the repo ignores `*.png` elsewhere).
- Store readiness (Apple + Google rules, listings, what's left for Murad): `STORE_CHECKLIST.md`.

## Build it (needs a Mac for iPhone; any computer for Android)

```
cd mobile
npm install
npm run ios        # builds the website, copies it in, opens Xcode   (needs Xcode 26+: Apple's minimum)
npm run android    # same, opens Android Studio                     (needs Android Studio + JDK 21)
```

Then press Run in Xcode / Android Studio to try it on a phone or simulator. After any change to `frontend/`, run
`npm run sync` again: the app carries its own copy of the website, so **website deploys don't update the store app**;
a new store version does.

## What's different inside the app (handled in the web code, `frontend/src/lib/native.js`)

- It always talks to the Render server (the page itself is served from `localhost` on the phone).
- Share links and share cards point to the website, not to the app's own address.
- No "Put it on your home screen" card, no web-push alerts and no passkey (Face ID) log-in: those are website
  features that don't work inside a store app. Native alerts and Face ID need Capacitor plugins (later).
- The server allows the app's two addresses, `capacitor://localhost` (iPhone) and `https://localhost` (Android).

## Before submitting to the stores (Murad)

1. Apple developer account ($99/year) and Google Play developer account ($25 once).
2. Signing: in Xcode pick your team; for Android create an upload key (keep it safe, it can't be replaced easily).
3. Store listing: screenshots, description, privacy policy URL (`https://marketplayground-web.onrender.com/privacy`),
   support email, age rating, and the "finance" category questions. Apple may ask for a demo account.
4. Apple often refuses apps that are only a website in a box (guideline 4.2). Native extras such as real alerts
   (push notifications) and Face ID log-in help; those are the next steps for the Builder.
5. Real-money trading (connecting a brokerage) is not wired for the app yet: it leaves the app for the broker's page.
   It stays off until the lawyers clear it.
