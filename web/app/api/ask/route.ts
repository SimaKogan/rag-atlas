import { forward } from "@/lib/gateway";

export async function POST(req: Request) {
  return forward("/api/ask", await req.json().catch(() => null));
}
