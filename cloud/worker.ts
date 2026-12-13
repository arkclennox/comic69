/**
 * comic69 in the cloud: this Worker runs comic69's MCP server (Python, AI-free tools) in a Cloudflare Container.
 *
 *   POST /mcp            Authorization: Bearer <COMIC69_KEY>
 *   POST /mcp/<key>      the key in the address, for apps that only take a URL (claude.ai, ChatGPT)
 *   GET  /file/<path>?exp=...&sig=...   files the agent exported (signed links made by comic69, valid until exp)
 *
 * Note: with /mcp/<key> the key is part of the address, so it can show up wherever URLs are recorded
 * (browser history, proxies, Cloudflare's real-time logs and Tail Workers). Invocation logs, which hold the
 * request URL, are off in wrangler.jsonc. Prefer the Authorization header where the app allows it.
 *
 * The container's disk is wiped when it sleeps, so comic69 keeps its comics folder in R2 through
 * http://store.comic69, which this Worker answers. The container never holds R2 credentials.
 */
import { Container, getContainer } from "@cloudflare/containers";

interface Env {
  COMIC69: DurableObjectNamespace;
  STORE: R2Bucket;
  COMIC69_KEY?: string;
  MANGATERS_URL?: string;
  MANGATERS_API_KEY?: string;
}

function keys(env: Env): string[] {
  return (env.COMIC69_KEY || "").split(",").map((k) => k.trim()).filter((k) => k.length >= 16);
}

async function digest(s: string): Promise<Uint8Array> {
  return new Uint8Array(await crypto.subtle.digest("SHA-256", new TextEncoder().encode(s)));
}

async function same(a: string, b: string): Promise<boolean> {
  const [x, y] = await Promise.all([digest(a), digest(b)]);
  let d = 0;
  for (let i = 0; i < x.length; i++) d |= x[i] ^ y[i];
  return d === 0;
}

async function sign(secret: string, path: string): Promise<string> {
  const k = await crypto.subtle.importKey("raw", new TextEncoder().encode(secret), { name: "HMAC", hash: "SHA-256" }, false, ["sign"]);
  const mac = new Uint8Array(await crypto.subtle.sign("HMAC", k, new TextEncoder().encode(path)));
  return Array.from(mac, (b) => b.toString(16).padStart(2, "0")).join("").slice(0, 32);
}

function json(body: unknown, status = 200): Response {
  return Response.json(body, { status, headers: { "access-control-allow-origin": "*" } });
}

export class Comic69 extends Container<Env> {
  defaultPort = 8080;
  sleepAfter = "20m";
  enableInternet = true; // to download pages from links and to publish to Mangaters

  constructor(ctx: ConstructorParameters<typeof Container<Env>>[0], env: Env) {
    super(ctx, env);
    this.envVars = {
      COMIC69_MCP_TOKEN: keys(env)[0] || "",
      COMIC69_STORE: "http://store.comic69",
      MANGATERS_URL: env.MANGATERS_URL || "",
      MANGATERS_API_KEY: env.MANGATERS_API_KEY || "",
    };
  }

  override async fetch(request: Request): Promise<Response> {
    const body = await request.arrayBuffer();
    for (let attempt = 0; ; attempt++) {
      try {
        const res = await this.containerFetch(request.url, { method: request.method, headers: request.headers, body }, this.defaultPort);
        // comic69 answers its own errors with 200; a 5xx here means it is still starting (cold start)
        if (res.status < 500 || attempt >= 8) return res;
      } catch (e) {
        if (attempt >= 8) throw e;
      }
      await new Promise((r) => setTimeout(r, 750 * (attempt + 1)));
    }
  }
}

// comic69's comics folder, kept in R2
Comic69.outboundByHost = {
  "store.comic69": async (req: Request, env: unknown) => {
    const store = (env as Env).STORE;
    const url = new URL(req.url);
    if (url.pathname === "/list") {
      const out: { key: string; size: number }[] = [];
      let cursor: string | undefined;
      do {
        const page = await store.list({ cursor, limit: 1000 });
        for (const o of page.objects) out.push({ key: o.key, size: o.size });
        cursor = page.truncated ? page.cursor : undefined;
      } while (cursor);
      return Response.json(out);
    }
    if (!url.pathname.startsWith("/o/")) return new Response("Not found", { status: 404 });
    const key = decodeURIComponent(url.pathname.slice(3));
    if (!key || key.includes("..")) return new Response("Bad key", { status: 400 });
    if (req.method === "GET") {
      const obj = await store.get(key);
      return obj ? new Response(obj.body) : new Response("Not found", { status: 404 });
    }
    if (req.method === "PUT") {
      await store.put(key, await req.arrayBuffer());
      return new Response("ok");
    }
    if (req.method === "DELETE") {
      await store.delete(key);
      return new Response("ok");
    }
    return new Response("Method not allowed", { status: 405 });
  },
};

export default {
  async fetch(req: Request, env: Env): Promise<Response> {
    const url = new URL(req.url);
    const parts = url.pathname.split("/").filter(Boolean);
    const all = keys(env);
    if (!all.length) return json({ error: "comic69 is not set up yet: add the COMIC69_KEY secret (16+ characters) to this Worker." }, 503);

    if (parts[0] === "file" && req.method === "GET") {
      let path = "";
      try {
        path = parts.slice(1).map(decodeURIComponent).join("/");
      } catch {
        return new Response("This link is not valid.", { status: 403 });
      }
      const exp = url.searchParams.get("exp") || "";
      // the signature covers the path and the expiry time, so neither can be changed
      if (!path || path.includes("..") || !/^\d{1,12}$/.test(exp) ||
          !(await same(url.searchParams.get("sig") || "", await sign(all[0], `${path}\n${exp}`))))
        return new Response("This link is not valid.", { status: 403 });
      if (Number(exp) * 1000 < Date.now()) return new Response("This link has expired. Ask the agent to export again.", { status: 410 });
      const obj = await env.STORE.get(path);
      if (!obj) return new Response("File not found.", { status: 404 });
      const name = path.split("/").pop() || "download";
      const plain = name.replace(/[^A-Za-z0-9._-]+/g, "-") || "download";
      return new Response(obj.body, {
        headers: {
          "content-disposition": `attachment; filename="${plain}"; filename*=UTF-8''${encodeURIComponent(name)}`,
          "cache-control": "private, no-store",
        },
      });
    }

    if (parts[0] !== "mcp") {
      return json({
        name: "comic69",
        mcp: `${url.origin}/mcp`,
        auth: "Authorization: Bearer <COMIC69_KEY>, or the key at the end of the address: /mcp/<COMIC69_KEY>",
      });
    }

    const m = /^Bearer\s+(.+)$/i.exec(req.headers.get("authorization") ?? "");
    const given = (parts[1] ? decodeURIComponent(parts[1]) : "") || url.searchParams.get("key") || m?.[1]?.trim() || "";
    let ok = false;
    for (const k of all) if (await same(given, k)) ok = true;
    if (!ok) return json({ jsonrpc: "2.0", id: null, error: { code: -32001, message: given ? "Wrong key." : "Key needed (COMIC69_KEY)." } }, 401);
    if (req.method !== "POST") return new Response(null, { status: 405, headers: { allow: "POST" } });

    const headers = new Headers({
      "content-type": "application/json",
      accept: "application/json, text/event-stream",
      authorization: `Bearer ${all[0]}`,
      "x-comic69-public": url.origin,
    });
    const pv = req.headers.get("mcp-protocol-version");
    if (pv) headers.set("mcp-protocol-version", pv);
    const body = await req.arrayBuffer();
    try {
      return await getContainer(env.COMIC69 as never, "main").fetch("http://comic69/mcp", { method: "POST", headers, body });
    } catch (e) {
      return json({ jsonrpc: "2.0", id: null, error: { code: -32603, message: `comic69 is starting, try again in a moment. (${String(e)})` } }, 503);
    }
  },
} satisfies ExportedHandler<Env>;

export { ContainerProxy } from "@cloudflare/containers";
