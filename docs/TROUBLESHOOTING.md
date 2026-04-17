# Troubleshooting — Omniverse Agent Studio

## Installation & Startup

### Docker Permission Denied
**Error:** `permission denied while trying to connect to Docker daemon`

**Fix:**
```bash
sudo usermod -aG docker $USER
newgrp docker
docker ps  # should now work
```

### NVIDIA GPU Not Detected in Container
**Error:** `could not select device driver "" with capabilities: [[gpu]]`

**Diagnosis:**
```bash
docker run --rm --gpus all nvidia/cuda:12.4.1-runtime-ubuntu22.04 nvidia-smi
# If this fails, GPU support is not configured
```

**Fix:**
- Reinstall `nvidia-container-toolkit`:
  ```bash
  sudo apt-get remove nvidia-container-toolkit
  # Re-run install-linux.sh or manual steps in INSTALL.md
  sudo systemctl restart docker
  ```
- Verify NVIDIA driver: `nvidia-smi` (host command should work)

### NGC Authentication Failed
**Error:** `Error response from daemon: unauthorized: authentication required`

**Diagnosis:**
```bash
docker login nvcr.io  # test login
```

**Fix:**
- Visit https://ngc.nvidia.com/setup/api-key and generate a new key
- Log out and log back in:
  ```bash
  docker logout nccr.io
  docker login nccr.io
  # Username: $oauthtoken
  # Password: <paste your NGC API key>
  ```
- Retry pull:
  ```bash
  docker pull nccr.io/nvidia/isaac-sim:6.0.0-dev2
  ```

### Isaac Sim Image Pull Hangs/Timeout
**Error:** `failed to download manifest: manifest unknown`

**Reason:** NGC image is ~4GB; network interruptions are common.

**Fix:**
```bash
# Increase timeout and retry
timeout 3600 docker pull nccr.io/nvidia/isaac-sim:6.0.0-dev2

# Or use a background process
docker pull nccr.io/nvidia/isaac-sim:6.0.0-dev2 &
# Monitor with: watch docker images | grep isaac-sim
```

### Port Already in Use
**Error:** `port is already allocated` when starting containers

**Fix:**
```bash
# Find what's using the port (e.g., 3000)
lsof -i :3000
# Kill the process: kill <PID>
# Or change port in .env:
WEB_PORT=3001  # use 3001 instead
docker compose up
```

---

## Runtime Issues

### Isaac Sim WebRTC Not Connecting
**Symptom:** SimViewer shows "Connecting..." forever or disconnects immediately.

**Common Causes:**

1. **ISAACSIM_HOST mismatch**
   - Web browser tries to connect to `NEXT_PUBLIC_ISAAC_HOST` (default `localhost`)
   - If Isaac Sim is on a different machine, this fails
   
   **Fix:** Edit `.env`:
   ```bash
   ISAACSIM_HOST=<your-actual-ip>  # e.g., 192.168.1.100
   # Rebuild web container
   docker compose build web
   docker compose up web
   ```

2. **Firewall blocking ports 49100/TCP or 47998/UDP**
   
   **Fix:**
   ```bash
   # Linux: open firewall
   sudo ufw allow 49100/tcp
   sudo ufw allow 47998/udp
   # macOS: System Preferences > Security & Privacy > Firewall
   ```

3. **Isaac Sim container crashed or unhealthy**
   
   **Fix:**
   ```bash
   docker compose logs isaac-sim  # view errors
   docker compose restart isaac-sim
   ```

4. **GPU without NVENC (A100, H100)**
   
   **Fix:** Use a supported GPU (RTX 30xx or 40xx series).

### Agent Service Unhealthy
**Error:** Agent `/health` returns 500 or timeouts.

**Diagnosis:**
```bash
docker compose logs agent
curl http://localhost:8080/health
```

**Common Issues:**

1. **ANTHROPIC_API_KEY not set**
   ```bash
   echo $ANTHROPIC_API_KEY  # should not be empty
   # Edit .env and restart
   docker compose up agent
   ```

2. **USD or Blender MCP unreachable**
   ```bash
   # Check if services are running
   docker compose ps
   # Verify internal DNS
   docker compose exec agent curl http://usd-mcp:8001/health
   docker compose exec agent curl http://blender-mcp:8002/health
   ```

3. **Out of memory**
   ```bash
   docker stats  # monitor memory usage
   # Increase Docker memory limit in settings or reduce concurrent requests
   ```

### USD MCP Returns "Invalid Stage"
**Error:** Chat response: "Error: Prim not found" or "Stage not found"

**Common Causes:**

1. **DEFAULT_STAGE path is wrong**
   ```bash
   docker compose logs usd-mcp | grep "default"
   # Verify path in .env: DEFAULT_STAGE=/workspace/stages/default.usda
   ls -la ./stages/  # check local file exists
   ```

2. **Prim path is malformed**
   ```
   # Correct: /World, /World/Robot, /World/Robot/Body
   # Wrong: World, Robot, /World/Robot/, //World
   ```

3. **Stage file corrupted**
   ```bash
   # Recreate a fresh stage
   chat: "Create a new stage at /workspace/stages/fresh.usda"
   # Then use it: DEFAULT_STAGE=/workspace/stages/fresh.usda
   ```

### Blender MCP Not Responding
**Error:** Tool calls to Blender tools hang or timeout.

**Diagnosis:**
```bash
docker compose logs blender-mcp
# Check if Blender subprocess is running inside container
docker compose exec blender-mcp ps aux | grep blender
```

**Common Causes:**

1. **Blender process crashed**
   ```bash
   # Restart blender-mcp service
   docker compose restart blender-mcp
   ```

2. **Bridge socket not listening**
   ```bash
   docker compose exec blender-mcp lsof -i :9876
   # Should show Blender listening on 9876 (internal)
   ```

3. **Main thread deadlock (rare)**
   ```bash
   # Blender may hang on certain bpy operations. Timeout and restart:
   docker compose kill blender-mcp
   docker compose up blender-mcp
   ```

### Web Frontend Not Loading
**Error:** Browser shows blank page or 502 Bad Gateway.

**Diagnosis:**
```bash
docker compose logs web
curl http://localhost:3000
```

**Common Causes:**

1. **Next.js build failed (missing NVIDIA registry)**
   ```bash
   # Check logs for: "Failed to fetch @nvidia/omniverse-webrtc-streaming-library"
   # This is expected without NVIDIA registry. Web still builds with stub types.
   docker compose logs web | grep -i nvidia
   ```

2. **Agent URL misconfigured**
   ```bash
   # Verify NEXT_PUBLIC_AGENT_URL in env or docker-compose.yml
   # Should be http://localhost:8080 (browser-side) or http://agent:8080 (container-side for server routes)
   ```

3. **Port 3000 occupied**
   ```bash
   lsof -i :3000
   # Change WEB_PORT=3001 in .env
   ```

### Chat Response is Slow or Timeout
**Error:** Agent takes >30s to respond or returns `504 Gateway Timeout`.

**Causes:**

1. **Large stage with many prims**
   - USD MCP must traverse entire stage to list prims. Stages with >5000 prims are slow.
   
   **Fix:** Break into smaller stages or use tool-specific queries (e.g., `get_prim_info` instead of `list_prims`).

2. **LLM API latency**
   - Claude API call itself is slow.
   
   **Fix:** Check https://status.anthropic.com/ or retry.

3. **Tool execution timeout**
   - A tool call (e.g., Blender render) may take >30s.
   
   **Fix:** Increase timeout in agent config (see `services/agent/src/agent/config.py`).

---

## USD & Blender Editing

### Prim Changes Not Visible in Isaac Sim
**Symptom:** Chat confirms prim creation, Scene Graph shows prim, but Isaac Sim viewer is blank.

**Causes:**

1. **Stage not saved**
   - Agent must call `save_stage()` after prim operations.
   - **Fix:** Add "Save the stage" to your chat message.

2. **Isaac Sim viewing old stage**
   - Isaac Sim loaded stage at startup; doesn't hot-reload from disk.
   - **Fix:** Restart Isaac Sim or send `reload_stage` event (not yet implemented in this version).

3. **Prim outside visible bounds**
   - Object created at position far from camera view.
   - **Fix:** Chat: "List all prims and their transforms" to find location. Then adjust or set camera focus.

### Blender ↔ Isaac Sim Round-Trip Issues

#### Material Loss on Export
**Issue:** Materials assigned in Blender don't appear in Isaac Sim after USD export.

**Reason:** Blender uses Principled BSDF (Cycles); USD expects USD Preview Surface or OmniPBR. Conversion is lossy.

**Workaround:**
- Re-apply materials inside Isaac Sim after import
- Or use Blender's "USD Preview Surface" shader directly for better fidelity

#### Collision Meshes Not Transferred
**Issue:** Physics rigid bodies in Blender don't import as collision shapes in Isaac Sim.

**Reason:** Blender doesn't export `UsdPhysics.CollisionAPI` prim info.

**Workaround:**
- Add colliders inside Isaac Sim after import
- Or create separate collision mesh prims in USD and reference them in Isaac Sim

#### Scale Drift (e.g., 350x multiplication)
**Issue:** Prim size wrong after round-trip export/import.

**Reason:** `metersPerUnit` metadata mismatch. Blender default is 1 unit = 1 meter. Isaac Sim may differ.

**Fix:**
- Chat: "Check the metersPerUnit of /workspace/stages/scene.usda"
- Or normalize scales: chat "Set scale of all objects to [1,1,1]"

#### Armature/Skeleton Broken
**Issue:** Skeletal animations or joint hierarchies don't work in Isaac Sim.

**Reason:** Blender uses Armatures; Isaac Sim uses UsdSkel (different rig systems).

**Workaround:**
- Use URDF format for articulated robots (intermediate, more compatible)
- Or manually recreate skeleton in Isaac Sim using `create_xform` + constraints

### Variant Set Not Switching
**Error:** Chat calls `set_variant_selection()` but variant doesn't change in viewer.

**Diagnosis:**
```bash
# Verify variant set exists
chat: "List all variants on /World/MyPrim"
# Response should show the variant set and current selection
```

**Causes:**

1. **Variant set not authored**
   - `add_variant_set()` must be called first.

2. **Wrong variant name**
   - Variant names are case-sensitive.

3. **Isaac Sim not reloaded**
   - Isaac Sim may not live-update variant switches.
   - **Fix:** Restart Isaac Sim or reload stage.

---

## Performance & Optimization

### Slow Scene Graph Refresh
**Symptom:** Scene Graph panel lags or updates every 10+ seconds instead of 5.

**Fix:**
- Reduce prim count: delete unused prims with chat command
- Or increase refresh interval in web frontend (`components/SceneGraphPanel.tsx`)

### High Memory Usage
**Error:** Docker container kills itself with OOMKilled.

**Diagnosis:**
```bash
docker stats
# Isaac Sim alone uses ~6-8 GB; Blender + agent another 2-3 GB
```

**Fix:**
- Increase Docker memory limit
- Or run services on separate machines
- Or disable Blender MCP if not using Blender features

### WebRTC Bitrate / Quality
**Issue:** Isaac Sim stream is pixelated or freezes.

**Tuning:**
- Reduce resolution: `http://localhost:8210?resolution=1280x720&fps=30`
- Or adjust in Isaac Sim Kit config (not exposed via env var in this version)
- Check network bandwidth: `iperf3` or similar

---

## Logs & Debugging

### Enable Verbose Logging
```bash
# Agent debug logs
docker compose exec agent bash -c "export LOG_LEVEL=DEBUG && python -m agent.main"

# USD MCP debug
docker compose exec usd-mcp bash -c "python -m pxr.Usd DEBUG=1 ..."

# Isaac Sim logs
docker compose logs isaac-sim | grep -i error
```

### Capture MCP Tool Call Details
```bash
# Add print statements to server.py and rebuild
docker compose build usd-mcp
docker compose up usd-mcp
# Logs will show tool calls
docker compose logs usd-mcp
```

### Test MCP Servers Directly
```bash
# USD MCP health
curl -s http://localhost:8001/health | jq

# List all USD tools
curl -s -X POST http://localhost:8001/mcp \
  -H "Content-Type: application/json" \
  -d '{"jsonrpc":"2.0","id":1,"method":"list_tools","params":{}}' | jq .result.tools[].name

# Test create_stage tool
curl -s -X POST http://localhost:8001/mcp \
  -H "Content-Type: application/json" \
  -d '{
    "jsonrpc": "2.0",
    "id": 1,
    "method": "call_tool",
    "params": {
      "name": "create_stage",
      "arguments": {"stage_path": "/tmp/test.usda"}
    }
  }' | jq
```

---

## Getting Help

1. **Check logs first:**
   ```bash
   docker compose logs <service-name>
   ```

2. **Verify service health:**
   ```bash
   docker compose ps
   curl http://localhost:8080/health
   curl http://localhost:8001/health
   curl http://localhost:8002/health
   ```

3. **Test with simpler queries:**
   - Instead of: "Create a complex 10-prim structure"
   - Try: "Create a single cube"

4. **Review USAGE.md and AGENT-TOOLS.md** for tool input schemas and examples.

5. **Check Isaac Sim official docs:** https://docs.isaacsim.omniverse.nvidia.com/latest/

6. **Check OpenUSD docs:** https://openusd.org/release/tut_usd_tutorials.html

7. **Review task #8 research files:** `.omc/research/*.md` for deeper technical context.
