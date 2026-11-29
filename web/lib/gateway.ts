/** Server-side only: the API key never reaches the browser, and there is no CORS to configure. */
export async function forward(path: string, body: unknown): Promise<Response> {
  if (body === null) return Response.json({ detail: "Invalid JSON body" }, { status: 400 });
  const base = process.env.GATEWAY_URL ?? "http://localhost:8080";
  try {
    const r = await fetch(`${base}${path}`, {
      method: "POST",
      headers: { "Content-Type": "application/json", "X-API-Key": process.env.GATEWAY_API_KEY ?? "" },
      body: JSON.stringify(body),
      cache: "no-store",
      signal: AbortSignal.timeout(25_000),
    });
    const text = await r.text();
    return new Response(text || "{}", {
      status: r.status,
      headers: { "Content-Type": r.headers.get("content-type") ?? "application/json" },
    });
  } catch {
    return Response.json({ detail: "Gateway unreachable" }, { status: 502 });
  }
}
