# stages/

This directory is the shared USD workspace mounted into every container.

## Shared Volume Pattern

All services mount `./stages` at `/workspace/stages` (read-write):

| Service     | Mount path          | Access |
|-------------|---------------------|--------|
| isaac-sim   | /workspace/stages   | rw     |
| usd-mcp     | /workspace/stages   | rw     |
| blender-mcp | /workspace/stages   | rw     |
| agent       | /workspace/stages   | rw     |

Changes written by any service are immediately visible to all others — no Nucleus or LiveSync required.

## Workflow

1. **Agent** calls USD MCP tools to create/edit prims → saves `.usda` on the shared volume.
2. **Isaac Sim** detects the file change and reloads the stage (or is notified via custom event).
3. **Blender MCP** can import the `.usda`, apply geometry edits, and export back to the same path.
4. **Agent** can then re-open the stage to read the updated scene graph.

## Files

- `default.usda` — starter scene with a ground plane and distant light. Opened by Isaac Sim on launch.

## Known Gotchas

- USD binary (`.usdc`) files are faster but not human-readable; `.usda` (ASCII) is preferred here for debuggability.
- `*.usdc` and `*.usdz` are gitignored — only commit `.usda` source files.
- After a Blender round-trip, verify `metersPerUnit` metadata — scale drift (~350x) is a known issue. See `docs/TROUBLESHOOTING.md`.
