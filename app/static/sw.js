// file: app/static/sw.js
self.addEventListener('install', function(evt) {
  self.skipWaiting();
});
self.addEventListener('activate', function(evt) {
  self.clients.claim();
});
self.addEventListener('fetch', function(evt) {
  // Simple pass-through (no caching). For demo only.
});
