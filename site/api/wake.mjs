// Runs once a day (see vercel.json). A free Supabase project is paused after a quiet week, so ask it a few real questions.
const URL_ = 'https://maszixwhcmjtjtchupoj.supabase.co/rest/v1/rpc/nw_today', KEY = 'sb_publishable_xCYpSTNUB4o1m-xoQ-e6HA_QxLueiEq';
export default async function handler(req, res) {
  let ok = 0;
  for (let i = 0; i < 5; i++) try { const r = await fetch(URL_, { method: 'POST', headers: { apikey: KEY, 'content-type': 'application/json' }, body: '{}' }); if (r.ok) ok++; } catch {}
  res.setHeader('cache-control', 'public, s-maxage=3600'); res.status(ok ? 200 : 502).json({ ok });
}
