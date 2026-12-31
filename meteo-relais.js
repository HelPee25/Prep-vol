export default {
  async fetch(req) {
    const h = {'Access-Control-Allow-Origin': 'https://helpee25.github.io'};
    const ids = new URL(req.url).searchParams.get('ids') || '';
    if (!/^[A-Z]{4}(,[A-Z]{4}){0,39}$/.test(ids)) return new Response('Relais en service', {headers: h});
    const lire = async k => {
      const r = await fetch(`https://aviationweather.gov/api/data/${k}?ids=${ids}&format=raw`, {headers: {'User-Agent': 'prep-vol usage personnel'}});
      if (!r.ok) throw new Error(r.status);
      return r.text();
    };
    try { return Response.json({metar: await lire('metar'), taf: await lire('taf')}, {headers: h}); }
    catch (e) { return new Response('Source indisponible', {status: 502, headers: h}); }
  }
};
