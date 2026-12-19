import sys
import types
import pathlib

# Expose the integration's HA-free modules (sender, events, const) without running
# its __init__.py, which needs Home Assistant installed.
_pkg = types.ModuleType("ha_posthog")
_pkg.__path__ = [str(pathlib.Path(__file__).parents[1] / "custom_components" / "posthog")]
sys.modules["ha_posthog"] = _pkg
