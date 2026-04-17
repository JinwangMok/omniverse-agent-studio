import { type NextRequest, NextResponse } from 'next/server';

const AGENT_URL = process.env.AGENT_URL ?? 'http://agent:8080';

export async function GET(_req: NextRequest) {
  try {
    const upstream = await fetch(`${AGENT_URL}/scene-graph`, {
      headers: { Accept: 'application/json' },
      next: { revalidate: 0 },
    });

    if (!upstream.ok) {
      return NextResponse.json({ nodes: [] }, { status: 200 });
    }

    const data = await upstream.json();
    return NextResponse.json(data);
  } catch {
    // Agent not yet available — return empty graph so UI renders gracefully
    return NextResponse.json({ nodes: [] });
  }
}
