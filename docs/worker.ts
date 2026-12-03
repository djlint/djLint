// Sends the files of the demo, public/static/py/, as the brotli copies
// demo-lock.mjs compresses next to each at the highest level. Cloudflare
// compresses on the fly at a lower level, Pyodide's WebAssembly coming out a
// quarter bigger, and archives not at all.
//
// Whatever a browser sends, a Worker sees `Accept-Encoding: gzip, br`, and
// Cloudflare decodes the answer for a browser that doesn't take brotli,
// compressing it again on the fly with what that one takes. So every request
// gets the copy, and the Worker has no coding to choose.

interface Env {
  readonly ASSETS: { fetch: (request: Request | URL) => Promise<Response> };
}

const handler = {
  async fetch(request: Request, env: Env): Promise<Response> {
    const response = await env.ASSETS.fetch(request);
    if (request.method !== "GET" || response.status !== 200) {
      return response;
    }
    const url = new URL(request.url);
    url.pathname += ".br";
    const compressed = await env.ASSETS.fetch(url);
    if (!compressed.ok) {
      await compressed.body?.cancel();
      return response;
    }
    await response.body?.cancel();
    const headers = new Headers(response.headers);
    headers.set("Content-Encoding", "br");
    headers.delete("Content-Length");
    headers.append("Vary", "Accept-Encoding");
    // The tag stays the file's, so a revalidation still matches it, but weak:
    // the bytes differ from the file's.
    const etag = headers.get("ETag");
    if (etag?.startsWith('"') === true) {
      headers.set("ETag", `W/${etag}`);
    }
    // The body is brotli already: Workers sends it as it is.
    const init: ResponseInit & { encodeBody: "manual" } = { encodeBody: "manual", headers };
    return new Response(compressed.body, init);
  },
};

// Workers runs the default export.
export default handler;
