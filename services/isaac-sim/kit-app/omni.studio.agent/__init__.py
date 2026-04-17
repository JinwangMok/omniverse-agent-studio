import os
import omni.ext
import omni.usd


class StudioAgentExtension(omni.ext.IExt):
    def on_startup(self, ext_id: str) -> None:
        stage_path = os.environ.get("DEFAULT_STAGE", "/workspace/stages/default.usda")
        omni.usd.get_context().open_stage(stage_path)

    def on_shutdown(self) -> None:
        pass
