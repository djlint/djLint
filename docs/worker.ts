// Sends the files of the demo, public/static/py/, compressed with the .br that
// demo-lock.mjs writes next to each, to a browser that takes brotli. Cloudflare
// compresses them on the fly at a lower level: Pyodide's WebAssembly comes out
// a quarter bigger, and the archives, which it doesn't compress at all, would
// have to stay deflated, file by file.

interface Env {
  readonly ASSETS: { fetch: (request: Request | URL) => Promise<Response> };
}

/**
 * @param request - A request for a file.
 * @returns Whether the request takes brotli.
 */
function takesBrotli(request: Request): boolean {
  return (request.headers.get("Accept-Encoding") ?? "")
    .split(",")
    .some((coding) => {
      const [name = "", ...params] = coding.split(";").map((part) => part.trim().toLowerCase());
      return name === "br" && !params.some((param) => /^q=0(?:\.0*)?$/u.test(param));
    });
}

const handler = {
  async fetch(request: Request, env: Env): Promise<Response> {
    const response = await env.ASSETS.fetch(request);
    if (request.method !== "GET" || response.status !== 200 || !takesBrotli(request)) {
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
