// Running inside the App Store / Google Play shell (Capacitor, see mobile/README.md)?
// The shell's native side puts `window.Capacitor` on the page, so the web code needs no Capacitor package.
// Inside it the page's own address is capacitor://localhost (iPhone) or https://localhost (Android), so anything
// meant for other people (share links) must use the public website instead.

export const WEB_ORIGIN = 'https://marketplayground-web.onrender.com';

export function isNativeApp() {
  try { return !!(typeof window !== 'undefined' && window.Capacitor?.isNativePlatform?.()); } catch { return false; }
}

/** 'ios' | 'android' | 'web' */
export function nativePlatform() {
  try { return isNativeApp() ? (window.Capacitor.getPlatform?.() || 'web') : 'web'; } catch { return 'web'; }
}

/** Address to put in links other people open: the website, even inside the app. */
export function publicOrigin() {
  if (isNativeApp() || typeof window === 'undefined') return WEB_ORIGIN;
  return window.location.origin;
}

/** Same, without https:// (for "try yours free: …" lines on share cards). */
export function publicHost() {
  return publicOrigin().replace(/^https?:\/\//, '');
}
