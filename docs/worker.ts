// Sends the files of the demo, public/static/py/, in the smallest coding the
// browser takes, from the copies demo-lock.mjs compresses next to each at the
// highest level. Cloudflare compresses on the fly at a lower level, Pyodide's
// WebAssembly coming out a quarter bigger with brotli, and archives not at all.

interface Env {
  readonly ASSETS: { fetch: (request: Request | URL) => Promise<Response> };
}

// The codings of the copies and their suffixes, smallest first.
const CODINGS = [
  ["br", ".br"],
  ["gzip", ".gz"],
] as const;

/**
 * @param request - A request for a file.
 * @returns A function that tells whether the request takes a coding.
 */
function takes(request: Request): (coding: string) => boolean {
  // Whether it takes each coding it names, `*` standing for the others.
  const named = new Map<string, boolean>();
  for (const coding of (request.headers.get("Accept-Encoding") ?? "").split(",")) {
    const [name = "", ...params] = coding.split(";").map((part) => part.trim().toLowerCase());
    named.set(name, !params.some((param) => /^q=0(?:\.0*)?$/u.test(param)));
  }
  return (coding) => named.get(coding) ?? named.get("*") ?? false;
}

const handler = {
  async fetch(request: Request, env: Env): Promise<Response> {
    const response = await env.ASSETS.fetch(request);
    if (request.method !== "GET" || response.status !== 200) {
      return response;
    }
    const headers = new Headers(response.headers);
    headers.append("Vary", "Accept-Encoding");
    headers.set("X-Debug-AE", request.headers.get("Accept-Encoding") ?? "(none)");
    const accepts = takes(request);
    for (const [coding, suffix] of CODINGS) {
      if (!accepts(coding)) {
        continue;
      }
      const url = new URL(request.url);
      url.pathname += suffix;
      const compressed = await env.ASSETS.fetch(url);
      if (!compressed.ok) {
        await compressed.body?.cancel();
        continue;
      }
      await response.body?.cancel();
      headers.set("Content-Encoding", coding);
      headers.delete("Content-Length");
      // The tag stays the file's, so a revalidation still matches it, but weak:
      // the bytes differ from the file's.
      const etag = headers.get("ETag");
      if (etag?.startsWith('"') === true) {
        headers.set("ETag", `W/${etag}`);
      }
      // The body is compressed already: Workers sends it as it is.
      const init: ResponseInit & { encodeBody: "manual" } = { encodeBody: "manual", headers };
      return new Response(compressed.body, init);
    }
    return new Response(response.body, { headers });
  },
};

// Workers runs the default export.
export default handler;
