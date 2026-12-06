// node src/lib/native.test.mjs : inside the store app, share links point at the website, not at localhost.
import assert from 'node:assert/strict';
import { isNativeApp, nativePlatform, publicOrigin, publicHost, WEB_ORIGIN } from './native.js';

globalThis.window = { location: { origin: 'https://marketplayground-web.onrender.com' } };
assert.equal(isNativeApp(), false);
assert.equal(nativePlatform(), 'web');
assert.equal(publicOrigin(), 'https://marketplayground-web.onrender.com');

window.location.origin = 'capacitor://localhost';
window.Capacitor = { isNativePlatform: () => true, getPlatform: () => 'ios' };
assert.equal(isNativeApp(), true);
assert.equal(nativePlatform(), 'ios');
assert.equal(publicOrigin(), WEB_ORIGIN);
assert.equal(publicHost(), 'marketplayground-web.onrender.com');

window.Capacitor = { isNativePlatform: () => false };   // the Capacitor web runtime in a normal browser
window.location.origin = 'http://localhost:5173';
assert.equal(isNativeApp(), false);
assert.equal(publicOrigin(), 'http://localhost:5173');
console.log('native ok');
