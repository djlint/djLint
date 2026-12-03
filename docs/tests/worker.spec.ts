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

async function get(url: string, init: RequestInit = {}): Promise<Response> {
  return handler.fetch(new Request(url, init), env);
}

test("a file goes out as its brotli copy, with the file's headers", async () => {
  const response = await get(FILE);
  expect(await response.text()).toBe("brotli");
  expect(response.headers.get("Content-Encoding")).toBe("br");
  expect(response.headers.get("Content-Type")).toBe("application/zip");
  expect(response.headers.get("Cache-Control")).toBe("public");
  expect(response.headers.get("ETag")).toBe(`W/${ETAG}`);
  expect(response.headers.get("Vary")).toBe("Accept-Encoding");
});

test("a HEAD and a revalidation answer for the copy too", async () => {
  const head = await get(FILE, { method: "HEAD" });
  expect(head.status).toBe(200);
  expect(head.headers.get("Content-Encoding")).toBe("br");
  expect(head.headers.get("ETag")).toBe(`W/${ETAG}`);
  expect(await head.text()).toBe("");

  const revalidated = await get(FILE, { headers: { "If-None-Match": `W/${ETAG}` } });
  expect(revalidated.status).toBe(304);
  expect(revalidated.headers.get("ETag")).toBe(`W/${ETAG}`);
  expect(revalidated.headers.get("Vary")).toBe("Accept-Encoding");
  expect(revalidated.headers.get("Content-Encoding")).toBeNull();
  expect(await revalidated.text()).toBe("");
});

test("a file without a copy goes out as the assets answer", async () => {
  const tiny = await get(TINY);
  expect(tiny.headers.get("Content-Encoding")).toBeNull();
  expect(tiny.headers.get("ETag")).toBe(ETAG);
  expect(await tiny.text()).toBe("{}");

  const revalidated = await get(TINY, { headers: { "If-None-Match": ETAG } });
  expect(revalidated.status).toBe(304);
  expect(revalidated.headers.get("ETag")).toBe(ETAG);
});
