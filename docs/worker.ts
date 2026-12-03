// Sends the files of the demo, public/static/py/, as the brotli copies
// demo-lock.mjs compresses next to each at the highest level, to a browser that
// takes brotli. Cloudflare compresses on the fly at a lower level, Pyodide's
// WebAssembly coming out a quarter bigger, and archives not at all.
//
// A Worker sees `Accept-Encoding: gzip, br` whatever the browser sent, and
// `cf.clientAcceptEncoding` holds what it did send. Cloudflare decompresses a
// brotli answer and compresses it again for a browser that prefers zstd, at its
// lower level, unless the answer says `no-transform`. So the copy goes with
// `no-transform`, and only to a browser that takes brotli: any other gets the
// file, for Cloudflare to compress as that browser takes.

interface Env {
  readonly ASSETS: { fetch: (request: Request | URL) => Promise<Response> };
}

/** A request, with the coding header the browser sent if Cloudflare changed it. */
type IncomingRequest = Request & { readonly cf?: { readonly clientAcceptEncoding?: string } };

/**
 * @param request - A request for a file.
 * @returns Whether the browser takes brotli.
 */
function takesBrotli(request: IncomingRequest): boolean {
  const codings = request.cf?.clientAcceptEncoding ?? request.headers.get("Accept-Encoding") ?? "";
  // Whether it takes each coding it names, `*` standing for the others.
  const named = new Map<string, boolean>();
  for (const coding of codings.split(",")) {
    const [name = "", ...params] = coding.split(";").map((part) => part.trim().toLowerCase());
    named.set(name, !params.some((param) => /^q=0(?:\.0*)?$/u.test(param)));
  }
  return named.get("br") ?? named.get("*") ?? false;
}

const handler = {
  async fetch(request: IncomingRequest, env: Env): Promise<Response> {
    const response = await env.ASSETS.fetch(request);
    const full = response.status === 200;
    if (
      (request.method !== "GET" && request.method !== "HEAD") ||
      (!full && response.status !== 304)
    ) {
      return response;
    }
    const headers = new Headers(response.headers);
    headers.append("Vary", "Accept-Encoding");
    if (!takesBrotli(request)) {
      return new Response(response.body, { headers, status: response.status });
    }
    // The copy answers for the file: in full, to a HEAD, and in a 304 to a
    // revalidation. Only a full answer to a GET needs its bytes.
    const sendsBody = full && request.method === "GET";
    const url = new URL(request.url);
    url.pathname += ".br";
    const compressed = await env.ASSETS.fetch(
      new Request(url, { method: sendsBody ? "GET" : "HEAD" }),
    );
    if (!compressed.ok) {
      await compressed.body?.cancel();
      return new Response(response.body, { headers, status: response.status });
    }
    await response.body?.cancel();
    const cacheControl = headers.get("Cache-Control");
    headers.set("Cache-Control", cacheControl ? `${cacheControl}, no-transform` : "no-transform");
    // The tag stays the file's, so a revalidation still matches it, but weak:
    // the bytes differ from the file's.
    const etag = headers.get("ETag");
    if (etag?.startsWith('"') === true) {
      headers.set("ETag", `W/${etag}`);
    }
    if (full) {
      headers.set("Content-Encoding", "br");
      headers.delete("Content-Length");
    }
    // The body is brotli already: Workers sends it as it is.
    const init: ResponseInit & { encodeBody: "manual" } = {
      encodeBody: "manual",
      headers,
      status: response.status,
    };
    return new Response(sendsBody ? compressed.body : null, init);
  },
};

// Workers runs the default export.
export default handler;
