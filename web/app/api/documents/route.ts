import { forward } from "@/lib/gateway";

export async function POST(req: Request) {
  return forward("/api/documents", await req.json().catch(() => null));
}
