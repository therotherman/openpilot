"""The comma 4 (mici) NAP page must offer every setting the comma 3X page does.

The follow-the-car-in-front toggle existed only on the comma 3X page, so on a
comma 4 it could only be reached once, through guided setup. These checks read
the two layout files as source, so they need no display or raylib.
"""
import ast
from pathlib import Path

ROOT = Path(__file__).resolve().parents[2]
BIG_UI = ROOT / "selfdrive/ui/layouts/settings/nap.py"
MICI_UI = ROOT / "selfdrive/ui/mici/layouts/settings/nap.py"


def _nap_param_keys(path: Path) -> set[str]:
  """NAPParamKeys.X attributes passed to a toggle widget in this file."""
  keys = set()
  for node in ast.walk(ast.parse(path.read_text())):
    if isinstance(node, ast.Call):
      func = node.func
      name = func.attr if isinstance(func, ast.Attribute) else getattr(func, "id", "")
      if name in ("_add_toggle", "BigParamControl", "toggle_item"):
        for arg in node.args:
          if isinstance(arg, ast.Attribute) and isinstance(arg.value, ast.Name) and arg.value.id == "NAPParamKeys":
            keys.add(arg.attr)
  return keys


def test_follow_toggle_on_both_devices():
  assert "FOLLOW_LEAD_ENABLED" in _nap_param_keys(BIG_UI)
  assert "FOLLOW_LEAD_ENABLED" in _nap_param_keys(MICI_UI)


def test_every_3x_nap_toggle_is_on_the_comma_4():
  missing = _nap_param_keys(BIG_UI) - _nap_param_keys(MICI_UI)
  assert not missing, f"on the comma 3X NAP page but not the comma 4 page: {sorted(missing)}"


def test_comma_4_follow_toggle_restarts_and_keeps_setup_in_step():
  src = MICI_UI.read_text()
  assert "restart_needed_callback" in src
  assert '"NAPSetupFollowChoice"' in src
