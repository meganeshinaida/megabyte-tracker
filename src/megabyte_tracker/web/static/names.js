// SPDX-License-Identifier: GPL-3.0-or-later
// Friendly names and byte formatting shared by the dashboard and the recap.

const FRIENDLY = {
  "Hotspot / tethering": "Hotspot sharing",
  "com.whatsapp": "WhatsApp",
  "com.whatsapp.w4b": "WhatsApp Business",
  "com.zhiliaoapp.musically": "TikTok",
  "com.ss.android.ugc.trill": "TikTok",
  "com.instagram.android": "Instagram",
  "com.facebook.katana": "Facebook",
  "com.facebook.lite": "Facebook Lite",
  "com.facebook.orca": "Messenger",
  "com.facebook.appmanager": "Facebook App Manager",
  "com.google.android.youtube": "YouTube",
  "com.android.vending": "Play Store",
  "com.google.android.apps.photos": "Google Photos",
  "com.google.android.gms": "Google Play services",
  "com.google.android.apps.tachyon": "Google Meet",
  "com.android.chrome": "Chrome",
  "org.mozilla.firefox": "Firefox",
  "org.telegram.messenger": "Telegram",
  "com.snapchat.android": "Snapchat",
  "com.linkedin.android": "LinkedIn",
  "com.twitter.android": "X (Twitter)",
  "com.spotify.music": "Spotify",
  "com.netflix.mediaclient": "Netflix",
  "cn.xender": "Xender",
  "com.transsion.magazineservice.hios": "Tecno lock-screen Magazine",
};

export function prettyName(label) {
  if (FRIENDLY[label]) return FRIENDLY[label];
  const shared = label.match(/^(\S+) \(\+(\d+) shared\)$/);
  if (shared && FRIENDLY[shared[1]]) return `${FRIENDLY[shared[1]]} (+${shared[2]})`;
  return label;
}

export function formatBytes(bytes) {
  const mb = bytes / 2 ** 20;
  if (mb >= 1024) return `${(mb / 1024).toFixed(mb >= 10240 ? 0 : 1)} GB`;
  if (mb >= 1) return `${Math.round(mb)} MB`;
  return `${Math.round(bytes / 1024)} KB`;
}

export function pct(x) {
  return `${Math.round(x * 100)}%`;
}
