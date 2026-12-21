// Basit sunucu: uygulamayı yayınlar + /hk/... isteklerini hakikat.com'a aktarır (CORS sorunu olmaz).
// Çalıştırma:  node server.js     ->  http://localhost:8080  (aynı Wi-Fi'deki telefondan: http://BILGISAYAR-IP:8080)
// Bağımlılık gerektirmez. Android'de Termux ile de çalışır.
const http = require('http'), https = require('https'), fs = require('fs'), path = require('path');
const PORT = process.env.PORT || 8080, ROOT = __dirname;
const TYPES = { '.html': 'text/html; charset=utf-8', '.js': 'text/javascript; charset=utf-8', '.webmanifest': 'application/manifest+json',
  '.svg': 'image/svg+xml', '.png': 'image/png', '.json': 'application/json', '.md': 'text/plain; charset=utf-8' };

function proxy(target, res, hops = 0) {
  https.get(target, { headers: { 'User-Agent': 'Mozilla/5.0 (Linux; Android 13) HakikatOkuyucu', 'Accept': 'text/html' } }, r => {
    if (r.statusCode >= 300 && r.statusCode < 400 && r.headers.location && hops < 3) {
      r.resume(); return proxy(new URL(r.headers.location, target).href, res, hops + 1);
    }
    res.writeHead(r.statusCode, { 'Content-Type': r.headers['content-type'] || 'text/html; charset=utf-8', 'Access-Control-Allow-Origin': '*', 'Cache-Control': 'no-store' });
    r.pipe(res);
  }).on('error', e => { res.writeHead(502); res.end('Proxy hatası: ' + e.message); });
}

http.createServer((req, res) => {
  const u = new URL(req.url, 'http://x');
  const i = u.pathname.indexOf('/hk/');
  if (i >= 0) return proxy('https://www.hakikat.com/' + u.pathname.slice(i + 4) + u.search, res);
  let p = decodeURIComponent(u.pathname).replace(/^\/+/, '') || 'index.html';
  const f = path.normalize(path.join(ROOT, p));
  if (!f.startsWith(ROOT)) { res.writeHead(403); return res.end(); }
  fs.readFile(f, (e, d) => {
    if (e) { res.writeHead(404); return res.end('404'); }
    res.writeHead(200, { 'Content-Type': TYPES[path.extname(f)] || 'application/octet-stream' });
    res.end(d);
  });
}).listen(PORT, '0.0.0.0', () => console.log('Hakikat Okuyucu: http://localhost:' + PORT));
