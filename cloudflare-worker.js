// Cloudflare Worker (ücretsiz) — hakikat.com için küçük CORS proxy.
// 1) dash.cloudflare.com -> Workers & Pages -> Create Worker -> bu kodu yapıştırın -> Deploy
// 2) Uygulamada Ayarlar -> Bağlantı alanına:  https://SIZIN-WORKER.workers.dev/?url=
// Yalnızca hakikat.com adreslerine izin verir.
const CORS = { 'Access-Control-Allow-Origin': '*', 'Access-Control-Allow-Methods': 'GET, OPTIONS' };

export default {
  async fetch(req) {
    if (req.method === 'OPTIONS') return new Response(null, { headers: CORS });
    const target = new URL(req.url).searchParams.get('url') || '';
    if (!/^https:\/\/(www\.)?hakikat\.com\//.test(target)) return new Response('Geçersiz adres', { status: 400, headers: CORS });
    const r = await fetch(target, { headers: { 'User-Agent': 'Mozilla/5.0 HakikatOkuyucu' }, cf: { cacheTtl: 600 } });
    return new Response(r.body, { status: r.status, headers: { ...CORS, 'Content-Type': r.headers.get('content-type') || 'text/html; charset=utf-8' } });
  }
};
