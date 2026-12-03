// The Worker that sends the demo's files compressed, against assets in memory.
import { expect, test } from "@playwright/test";

import handler from "../worker";

const FILE = "https://djlint.com/static/py/python_stdlib.zip";
const ASSETS: Record<string, string> = {
  "/static/py/python_stdlib.zip": "file",
  "/static/py/python_stdlib.zip.br": "brotli",
  "/static/py/python_stdlib.zip.gz": "gzip",
  "/static/py/tiny.json": "{}",
};
const ETAG = '"abc"';

const env = {
  ASSETS: {
    fetch: async (request: Request | URL): Promise<Response> => {
      const url = new URL(request instanceof Request ? request.url : request);
      const body = ASSETS[url.pathname];
      if (body == null) {
        return new Response("not found", { status: 404 });
      }
      if (request instanceof Request && request.headers.get("If-None-Match") === ETAG) {
        return new Response(null, { status: 304, headers: { ETag: ETAG } });
      }
      return new Response(body, {
        headers: { "Cache-Control": "public", "Content-Type": "application/zip", ETag: ETAG },
      });
    },
  },
};

async function get(acceptEncoding: string | null, url = FILE, method = "GET"): Promise<Response> {
  const headers = new Headers();
  if (acceptEncoding !== null) {
    headers.set("Accept-Encoding", acceptEncoding);
  }
  return handler.fetch(new Request(url, { headers, method }), env);
}

test("a browser that takes brotli gets the brotli copy, with the file's headers", async () => {
  const response = await get("gzip, deflate, br, zstd");
  expect(await response.text()).toBe("brotli");
  expect(response.headers.get("Content-Encoding")).toBe("br");
  expect(response.headers.get("Content-Type")).toBe("application/zip");
  expect(response.headers.get("Cache-Control")).toBe("public");
  expect(response.headers.get("ETag")).toBe(`W/${ETAG}`);
  expect(response.headers.get("Vary")).toBe("Accept-Encoding");
});

test("each request gets the smallest coding it takes", async () => {
  for (const [acceptEncoding, coding, body] of [
    ["gzip, deflate", "gzip", "gzip"],
    ["br;q=0, gzip", "gzip", "gzip"],
    ["BR;Q=0.5", "br", "brotli"],
    ["*", "br", "brotli"],
    ["br;q=0.0, *", "gzip", "gzip"],
    ["gzip;q=0, *;q=0", null, "file"],
    ["identity", null, "file"],
    ["", null, "file"],
    [null, null, "file"],
  ] as const) {
    const response = await get(acceptEncoding);
    expect(response.headers.get("Content-Encoding"), String(acceptEncoding)).toBe(coding);
    expect(await response.text(), String(acceptEncoding)).toBe(body);
    expect(response.headers.get("Vary")).toBe("Accept-Encoding");
  }
});

test("a file without copies, a revalidation and a HEAD go out as the assets answer", async () => {
  const tiny = await get("br, gzip", "https://djlint.com/static/py/tiny.json");
  expect(tiny.headers.get("Content-Encoding")).toBeNull();
  expect(await tiny.text()).toBe("{}");

  const headers = new Headers({ "Accept-Encoding": "br", "If-None-Match": ETAG });
  const revalidated = await handler.fetch(new Request(FILE, { headers }), env);
  expect(revalidated.status).toBe(304);

  const head = await get("br", FILE, "HEAD");
  expect(head.headers.get("Content-Encoding")).toBeNull();
});
