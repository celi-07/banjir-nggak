/** Serves the site and passes /api to the Java API, so the browser sees one address. */

const SHARED = new Set(['/api/map.bin', '/api/summary']); // the same for every visitor, new once a week
const PASSED_ON = ['accept', 'authorization', 'content-type'];

export default {
  async fetch(request, env, ctx) {
    const url = new URL(request.url);
    if (!url.pathname.startsWith('/api/')) {
      return env.ASSETS.fetch(request);
    }

    const shared = request.method === 'GET' && SHARED.has(url.pathname);
    const key = new Request(url.origin + url.pathname);
    if (shared) {
      const kept = await caches.default.match(key);
      if (kept) {
        // Someone just opened the site: wake the API, so it is ready when they search.
        ctx.waitUntil(fetch(env.API_ORIGIN + '/actuator/health').catch(() => {}));
        return kept;
      }
    }

    const headers = new Headers({ 'x-visitor': request.headers.get('cf-connecting-ip') ?? '' });
    for (const name of PASSED_ON) {
      if (request.headers.has(name)) {
        headers.set(name, request.headers.get(name));
      }
    }
    let answer;
    try {
      const body = ['GET', 'HEAD'].includes(request.method)
        ? undefined
        : await request.arrayBuffer();

      answer = await fetch(env.API_ORIGIN + url.pathname + url.search, {
        method: request.method,
        headers,
        body,
        redirect: 'manual',
      });
    } catch {
      return Response.json({ title: 'API_DOWN' }, { status: 502 });
    }
    if (!shared || !answer.ok) {
      return answer;
    }

    const copy = new Response(answer.body, answer);
    copy.headers.set('cache-control', 'public, max-age=3600');
    ctx.waitUntil(caches.default.put(key, copy.clone()));
    return copy;
  },

  /** Once a day. The summary reads the database, so a free Supabase project is not paused. */
  async scheduled(_event, env) {
    const answer = await fetch(env.API_ORIGIN + '/api/summary');
    if (!answer.ok) {
      throw new Error(`Keep-alive got ${answer.status}`);
    }
  },
};
