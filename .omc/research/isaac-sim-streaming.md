# Isaac Sim WebRTC Streaming — Build Reference

> Researched: 2026-04-17. Based on Isaac Sim 6.0.0 (latest at time of research).
> Source docs moved to: https://docs.isaacsim.omniverse.nvidia.com/latest/

---

## 1. WebRTC Streaming Extension & Ports

**Extension:** `omni.services.livestream.webrtc` (depends on `omni.kit.livestream.app` and `omni.kit.livestream.webrtc`)

**Ports:**

| Port  | Protocol | Purpose                  |
|-------|----------|--------------------------|
| 49100 | TCP      | WebRTC signaling         |
| 47998 | UDP      | WebRTC media stream      |
| 8210  | TCP      | Web viewer (Docker only) |

**Signaling protocol:** Custom NVIDIA signaling over TCP. STUN/TURN are configurable for NAT traversal.

**Enable in .kit config:**
```toml
[dependencies]
"omni.services.livestream.webrtc" = {}
```

**Browser client URL (Docker Compose):** `http://<host-ip>:8210`

**Official docs:**
- https://docs.isaacsim.omniverse.nvidia.com/latest/installation/manual_livestream_clients.html
- https://docs.omniverse.nvidia.com/extensions/latest/ext_livestream/webrtc.html
- https://docs.omniverse.nvidia.com/kit/docs/omni.services.livestream.webrtc/latest/Overview.html

**Constraint:** Only one streaming method active at a time; only one simultaneous client.

---

## 2. Browser JS SDK

**NPM package:** `@nvidia/omniverse-webrtc-streaming-library`

**Registry config (`.npmrc`):**
```
registry=https://registry.npmjs.org
@nvidia:registry=https://edge.urm.nvidia.com:443/artifactory/api/npm/omniverse-client-npm/
```

**Install via official sample:**
```bash
git clone -b 1.5.2 https://github.com/NVIDIA-Omniverse/web-viewer-sample.git
cd web-viewer-sample
npm install   # Node >=18, npm >=10
```

**Core usage (TypeScript):**
```typescript
import { AppStreamer } from '@nvidia/omniverse-webrtc-streaming-library';

AppStreamer.connect(streamConfig, {
  onCustomEvent: (msg) => handleEvent(msg),
  onStateChange: (msg) => handleState(msg),
});
```

**`stream.config.json` key fields:**
```json
{
  "source": "local",
  "server": "<kit-host-ip>",
  "signalingPort": 49100,
  "mediaPort": 47998
}
```

For cloud/OKAS deployments use `"source": "stream"` with `streamServer` and `appServer` URLs.

**Bi-directional messaging** (Kit ↔ browser):
```typescript
// Browser → Kit
AppStreamer.sendMessage({ event_type: "myEvent", payload: { key: value } });
```

**Sources:**
- https://github.com/NVIDIA-Omniverse/web-viewer-sample (sample app, tag 1.5.2)
- https://docs.omniverse.nvidia.com/ovas/latest/developer/web-development/connect_stream.html
- https://docs.omniverse.nvidia.com/ov-web-sdk/latest/web-streaming-library/overview.html

---

## 3. Isaac Sim Docker Container (NGC)

**Image:** `nvcr.io/nvidia/isaac-sim:6.0.0-dev2`  
(Check https://catalog.ngc.nvidia.com/orgs/nvidia/containers/isaac-sim for latest stable tag)

**Pull:**
```bash
docker pull nvcr.io/nvidia/isaac-sim:6.0.0-dev2
```

**Docker run (headless + streaming):**
```bash
docker run --name isaac-sim --entrypoint bash -it \
  --gpus all \
  --network=host \
  -e "ACCEPT_EULA=Y" \
  -e "PRIVACY_CONSENT=Y" \
  -e "ISAACSIM_HOST=<YOUR_HOST_IP>" \
  -e "ISAACSIM_SIGNAL_PORT=49100" \
  -e "ISAACSIM_STREAM_PORT=47998" \
  --rm \
  -v ~/docker/isaac-sim/cache/main:/isaac-sim/.cache:rw \
  -v ~/docker/isaac-sim/cache/computecache:/isaac-sim/.nv/ComputeCache:rw \
  -v ~/docker/isaac-sim/logs:/isaac-sim/.nvidia-omniverse/logs:rw \
  -v ~/docker/isaac-sim/config:/isaac-sim/.nvidia-omniverse/config:rw \
  -v ~/docker/isaac-sim/data:/isaac-sim/.local/share/ov/data:rw \
  nvcr.io/nvidia/isaac-sim:6.0.0-dev2
```

**Critical:** `--network=host` is required. The NVIDIA streaming SDK binds its UDP media socket to `ISAACSIM_HOST`, which must be a real network interface inside the container. Bridge networking will break streaming.

**OS:** Linux x86_64 only for containers (Windows container not supported).

**Required driver (Linux):** 580.65.06+  
No explicit CUDA toolkit version stated; driver version implies CUDA 12.x.

**IsaacSim-dockerfiles repo** (now deprecated/archived Mar 2026); canonical source moved to:  
https://github.com/isaac-sim/IsaacSim/tree/main/tools/docker

**NGC catalog:** https://catalog.ngc.nvidia.com/orgs/nvidia/containers/isaac-sim

---

## 4. Launch Scripts & Flags

**Inside container or workstation install:**

```bash
# Headless with livestream (primary)
./runheadless.sh -v

# Workstation (Linux)
./isaac-sim.streaming.sh

# Windows
isaac-sim.streaming.bat

# PIP install
isaacsim isaacsim.exp.full.streaming --no-window

# Standalone Python
./python.sh standalone_examples/api/isaacsim.simulation_app/livestream.py
```

**Remote/public endpoint flags** (append to any launch script):
```bash
--/exts/omni.kit.livestream.app/primaryStream/publicIp=<PUBLIC_IP> \
--/exts/omni.kit.livestream.app/primaryStream/signalPort=49100 \
--/exts/omni.kit.livestream.app/primaryStream/streamPort=47998
```

**Dynamic resolution** (in .kit config or CLI):
```
exts."omni.kit.livestream.app".primaryStream.allowDynamicResize = true
```

**Resolution via URL params** (passed to AppStreamer):
```
&resolution=1920x1080&fps=60
```

Bitrate control is not documented in official references; it appears to be managed internally by the NVENC encoder.

**Source:** https://docs.isaacsim.omniverse.nvidia.com/latest/installation/manual_livestream_clients.html

---

## 5. Minimum GPU Requirements (Isaac Sim 6.0)

| Tier        | GPU               | VRAM  |
|-------------|-------------------|-------|
| Minimum     | GeForce RTX 4080  | 16 GB |
| Recommended | RTX Ada 6000      | 48 GB |

**Hard constraints:**
- GPUs without RT Cores (A100, H100) are **not supported** — NVENC is required for livestreaming.
- RTX 30xx series: community-confirmed working but below official minimum for 6.0.
- For earlier Isaac Sim 4.x: RTX 3070 / 8 GB was the stated minimum.

**Driver:** Linux 580.65.06, Windows 580.88  
**OS for containers:** Linux Ubuntu 22.04/24.04 only  
**RAM:** 32 GB minimum, **Storage:** 50 GB SSD

**Source:** https://docs.isaacsim.omniverse.nvidia.com/latest/installation/requirements.html

---

## 6. Programmatic USD Stage Loading

**Method A — Standalone Python (SimulationApp):**
```python
from isaacsim import SimulationApp

app = SimulationApp({"headless": True, "livestream": 2})  # 2 = WebRTC

import omni.usd

omni.usd.get_context().open_stage("/path/to/scene.usd")

while app.is_running():
    app.update()

app.close()
```

**Method B — Python extension `setup_post_load` hook:**
```python
import omni.ext
import omni.usd

class MyExt(omni.ext.IExt):
    def on_startup(self, ext_id):
        omni.usd.get_context().open_stage("omniverse://localhost/path/scene.usd")
```

**Method C — Kit app launch flag:**
```bash
./runheadless.sh --/app/defaultScene="omniverse://localhost/path/scene.usd"
```

**isaacsim-app-template:** https://github.com/isaac-sim/isaacsim-app-template  
Pre-built base and full templates; extend with custom extensions that load USD at startup.

**Sources:**
- https://forums.developer.nvidia.com/t/how-to-load-a-usd-as-stage-in-extension/329917
- https://github.com/isaac-sim/isaacsim-app-template

---

## Quick Reference: Key URLs

| Topic | URL |
|-------|-----|
| Livestream clients doc | https://docs.isaacsim.omniverse.nvidia.com/latest/installation/manual_livestream_clients.html |
| System requirements | https://docs.isaacsim.omniverse.nvidia.com/latest/installation/requirements.html |
| Container install | https://docs.isaacsim.omniverse.nvidia.com/latest/installation/install_container.html |
| WebRTC extension ref | https://docs.omniverse.nvidia.com/extensions/latest/ext_livestream/webrtc.html |
| omni.services.livestream.webrtc | https://docs.omniverse.nvidia.com/kit/docs/omni.services.livestream.webrtc/latest/Overview.html |
| Web Streaming Library | https://docs.omniverse.nvidia.com/ov-web-sdk/latest/web-streaming-library/overview.html |
| Web Viewer Sample (GitHub) | https://github.com/NVIDIA-Omniverse/web-viewer-sample |
| Kit App Streaming | https://docs.omniverse.nvidia.com/ovas/latest/developer/web-development/connect_stream.html |
| NGC Isaac Sim container | https://catalog.ngc.nvidia.com/orgs/nvidia/containers/isaac-sim |
| IsaacSim Docker tools | https://github.com/isaac-sim/IsaacSim/tree/main/tools/docker |
| isaacsim-app-template | https://github.com/isaac-sim/isaacsim-app-template |
