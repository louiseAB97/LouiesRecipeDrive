import assert from "node:assert/strict";
import { afterEach, test } from "node:test";

import { onRequestGet, onRequestPost } from "../functions/api/comments.js";
import {
  onRequestGet as adminGet,
  onRequestPost as adminPost,
} from "../functions/api/admin/comments.js";

const originalFetch = globalThis.fetch;
afterEach(() => { globalThis.fetch = originalFetch; });

const url = "https://louiesrecipedrive.com/api/comments";
const id = "00000000-0000-4000-8000-000000000001";

function postRequest(path, body, token) {
  return new Request(`https://louiesrecipedrive.com${path}`, {
    method: "POST",
    headers: {
      "Origin": "https://louiesrecipedrive.com",
      "Content-Type": "application/json",
      ...(token && { "Authorization": `Bearer ${token}` }),
    },
    body: JSON.stringify(body),
  });
}

test("public API returns only the approved-comment query and a public sitekey", async () => {
  let sql = "";
  const env = {
    TURNSTILE_SITE_KEY: "public-key",
    TURNSTILE_SECRET: "private-key",
    COMMENTS_DB: {
      prepare(query) {
        sql = query;
        return { bind: () => ({ all: async () => ({ results: [] }) }) };
      },
    },
  };
  const response = await onRequestGet({
    request: new Request(`${url}?slug=bibimbap`), env,
  });
  assert.equal(response.status, 200);
  assert.match(sql, /status = 'approved'/);
  assert.deepEqual(await response.json(), { comments: [], sitekey: "public-key" });
  assert.equal((await onRequestGet({
    request: new Request(`${url}?slug=../admin`), env,
  })).status, 400);
});

test("submission checks Turnstile hostname and keeps comments pending", async () => {
  let stored = null;
  const env = {
    TURNSTILE_SECRET: "secret",
    COMMENTS_DB: {
      prepare(sql) {
        assert.match(sql, /INSERT INTO comments/);
        return { bind: (...values) => ({
          run: async () => { stored = values; },
        }) };
      },
    },
  };
  const data = {
    slug: "bibimbap", page_path: "/en/recipes/bibimbap/", language: "en",
    name: "<b>Ada</b>", email: "ada@example.com", notify: true,
    body: "<script>alert(1)</script>", token: "token",
  };
  globalThis.fetch = async () => Response.json({
    success: true, hostname: "evil.example",
  });
  assert.equal((await onRequestPost({
    request: postRequest("/api/comments", data), env,
  })).status, 403);
  assert.equal(stored, null);
  globalThis.fetch = async () => Response.json({
    success: true, hostname: "louiesrecipedrive.com",
  });
  assert.equal((await onRequestPost({
    request: postRequest("/api/comments", data), env,
  })).status, 201);
  assert.equal(stored[1], "bibimbap");
  assert.equal(stored[5], "ada@example.com");
  assert.equal(stored[7], "<script>alert(1)</script>");
  assert.equal((await onRequestPost({
    request: postRequest("/api/comments", { ...data, notify: true, email: "" }), env,
  })).status, 400);
});

test("admin requires a secret and sends a reply notification once", async () => {
  let deleted = false;
  const comment = {
    id, slug: "bibimbap", page_path: "/recepten/bibimbap", language: "nl",
    status: "approved", name: "Ada", body: "Lekker", email: "ada@example.com",
    notify: 1, reply: null, notified_at: null,
  };
  const env = {
    COMMENTS_ADMIN_KEY: "long-private-token",
    RESEND_API_KEY: "resend-secret",
    COMMENTS_FROM_EMAIL: "Louie <reacties@mail.louiesrecipedrive.com>",
    COMMENTS_DB: {
      prepare(sql) {
        return {
          run: async () => {},
          bind(...values) {
            return {
              first: async () => comment,
              run: async () => {
                if (sql.includes("SET reply")) comment.reply = values[0];
                if (sql.startsWith("DELETE")) deleted = true;
                if (sql.includes("notified_at =")) {
                  comment.notified_at = "2026-12-16";
                  comment.email = null;
                  comment.notify = 0;
                }
              },
            };
          },
        };
      },
    },
  };
  assert.equal((await adminGet({ request: new Request(url), env })).status, 401);
  let sends = 0;
  globalThis.fetch = async (_target, options) => {
    sends++;
    assert.equal(options.headers["Idempotency-Key"], `comment-reply-${id}`);
    assert.equal(JSON.parse(options.body).to[0], "ada@example.com");
    return Response.json({ id: "sent" });
  };
  const request = (action, reply) => postRequest(
    "/api/admin/comments", { id, action, reply }, "long-private-token",
  );
  const response = await adminPost({ request: request("reply", "Dankjewel!"), env });
  assert.equal(response.status, 200);
  assert.equal((await response.json()).notified, true);
  assert.equal(comment.email, null);
  await adminPost({ request: request("notify"), env });
  assert.equal(sends, 1);
  assert.equal((await adminPost({ request: request("delete"), env })).status, 200);
  assert.equal(deleted, true);
});
