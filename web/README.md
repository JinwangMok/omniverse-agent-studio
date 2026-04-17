# Omniverse Agent Studio — Web Frontend

Next.js 15 + React 19 + Tailwind v4 frontend providing:

- **SimViewer** — WebRTC stream from Isaac Sim via `@nvidia/omniverse-webrtc-streaming-library`
- **ChatPanel** — SSE-streaming chat with the FastAPI agent service
- **SceneGraphPanel** — USD scene tree, auto-refreshed every 5 s

## Layout

3-column dark UI: Scene Graph (left) | Isaac Sim Viewer (center) | Agent Chat (right)

## Dev

```bash
npm install          # requires NVIDIA edge registry for @nvidia/omniverse-webrtc-streaming-library
npm run dev          # http://localhost:3000
npm run typecheck    # tsc --noEmit
```

## Environment variables

| Variable | Default | Description |
|---|---|---|
| `NEXT_PUBLIC_AGENT_URL` | `http://localhost:8080` | Agent API base URL (browser-side) |
| `NEXT_PUBLIC_ISAAC_HOST` | `localhost` | Isaac Sim host for WebRTC signaling |
| `NEXT_PUBLIC_ISAAC_SIGNAL_PORT` | `49100` | Signaling port |
| `NEXT_PUBLIC_ISAAC_MEDIA_PORT` | `47998` | UDP media port |
| `AGENT_URL` | `http://agent:8080` | Agent URL for server-side API proxy routes |

## NVIDIA registry

The `@nvidia/omniverse-webrtc-streaming-library` package is hosted at:

```
https://edge.urm.nvidia.com:443/artifactory/api/npm/omniverse-client-npm/
```

Without registry access, the app builds and type-checks using the stub in
`types/nvidia-omniverse-webrtc.d.ts`. The SimViewer will show a "Not Connected"
placeholder until the real package is installed.

## Docker

```bash
docker build -t omniverse-studio-web .
docker run -p 3000:3000 \
  -e NEXT_PUBLIC_AGENT_URL=http://localhost:8080 \
  -e NEXT_PUBLIC_ISAAC_HOST=<your-host-ip> \
  omniverse-studio-web
```
