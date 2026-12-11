// The Worker that sends the demo's files compressed, against assets in memory.
import { expect, test } from "@playwright/test";

import handler from "../worker";

const FILE = "https://djlint.com/static/py/python_stdlib.zip";
const TINY = "https://djlint.com/static/py/tiny.json";
const ASSETS: Record<string, string> = {
  "/static/py/python_stdlib.zip": "file",
  "/static/py/python_stdlib.zip.br": "brotli",
  "/static/py/tiny.json": "{}",
};
const ETAG = '"abc"';
const CHROME = "gzip, deflate, br, zstd";

// Like Workers assets: the tag is strong, and a revalidation matches it weakly.
const env = {
  ASSETS: {
    fetch: async (request: Request | URL): Promise<Response> => {
      const { headers, method, url } = request instanceof Request ? request : new Request(request);
      const body = ASSETS[new URL(url).pathname];
      if (body == null) {
        return new Response("not found", { status: 404 });
      }
      if (headers.get("If-None-Match")?.replace(/^W\//u, "") === ETAG) {
        return new Response(null, { status: 304, headers: { ETag: ETAG } });
      }
      return new Response(method === "HEAD" ? null : body, {
        headers: { "Cache-Control": "public", "Content-Type": "application/zip", ETag: ETAG },
      });
    },
  },
};

// A request as a Worker gets it: Cloudflare puts `gzip, br` in its header, and what the
// browser sent in `cf.clientAcceptEncoding`.
async function get(url: string, codings: string | null, init: RequestInit = {}): Promise<Response> {
  const headers = new Headers(init.headers);
  headers.set("Accept-Encoding", "gzip, br");
  const request = Object.assign(
    new Request(url, { ...init, headers }),
    codings === null ? {} : { cf: { clientAcceptEncoding: codings } },
  );
  return handler.fetch(request, env);
}

test("a browser that takes brotli gets the copy, which Cloudflare mustn't recompress", async () => {
  const response = await get(FILE, CHROME);
  expect(await response.text()).toBe("brotli");
  expect(response.headers.get("Content-Encoding")).toBe("br");
  expect(response.headers.get("Content-Type")).toBe("application/zip");
  expect(response.headers.get("Cache-Control")).toBe("public, no-transform");
  expect(response.headers.get("ETag")).toBe(`W/${ETAG}`);
  expect(response.headers.get("Vary")).toBe("Accept-Encoding");
});

test("the browser's own header decides, and only brotli counts", async () => {
  for (const [codings, brotli] of [
    ["gzip, deflate, br", true],
    ["BR;Q=0.5", true],
    ["*", true],
    ["gzip, deflate", false],
    ["zstd", false],
    ["br;q=0, gzip", false],
    ["br;q=0.0, *", false],
    ["identity", false],
    ["", false],
    [null, true],
  ] as const) {
    const response = await get(FILE, codings);
    expect(await response.text(), String(codings)).toBe(brotli ? "brotli" : "file");
    expect(response.headers.get("Content-Encoding"), String(codings)).toBe(brotli ? "br" : null);
    expect(response.headers.get("Cache-Control"), String(codings)).toBe(
      brotli ? "public, no-transform" : "public",
    );
    expect(response.headers.get("Vary")).toBe("Accept-Encoding");
  }
});

test("a HEAD and a revalidation answer for the copy too", async () => {
  const head = await get(FILE, CHROME, { method: "HEAD" });
  expect(head.status).toBe(200);
  expect(head.headers.get("Content-Encoding")).toBe("br");
  expect(head.headers.get("ETag")).toBe(`W/${ETAG}`);
  expect(await head.text()).toBe("");

  const revalidated = await get(FILE, CHROME, { headers: { "If-None-Match": `W/${ETAG}` } });
  expect(revalidated.status).toBe(304);
  expect(revalidated.headers.get("ETag")).toBe(`W/${ETAG}`);
  expect(revalidated.headers.get("Vary")).toBe("Accept-Encoding");
  expect(revalidated.headers.get("Content-Encoding")).toBeNull();
  expect(await revalidated.text()).toBe("");
});

test("a file without a copy goes out as the assets answer", async () => {
  const tiny = await get(TINY, CHROME);
  expect(tiny.headers.get("Content-Encoding")).toBeNull();
  expect(tiny.headers.get("ETag")).toBe(ETAG);
  expect(await tiny.text()).toBe("{}");

  const revalidated = await get(TINY, CHROME, { headers: { "If-None-Match": ETAG } });
  expect(revalidated.status).toBe(304);
  expect(revalidated.headers.get("ETag")).toBe(ETAG);
});
