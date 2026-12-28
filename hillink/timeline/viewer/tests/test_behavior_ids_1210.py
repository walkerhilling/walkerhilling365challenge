"""analysis/behavior.py가 부정 행동·호텔 밖 선택을 action_id 문자열로 센다(analysis는 hillink를 import하지 않음).
그 id가 엔진에서 사라지거나 바뀌면 집계가 조용히 0이 되므로, 엔진 소스에 그대로 있는지 고정한다.
호텔 밖 산책·저녁 id는 autonomy_v1이 아니라 stay_planner에 정의되어 있어 함께 읽는다."""
import importlib.util
import re
from pathlib import Path

HILLINK = Path(__file__).resolve().parents[3]
AV = HILLINK / "timeline/experiments/persona_live/operator_choice/autonomy_v1"


def behavior():
    spec = importlib.util.spec_from_file_location("behavior", HILLINK.parent / "analysis/behavior.py")
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


def test_counted_action_ids_still_exist_in_the_engine():
    files = sorted(AV.glob("*.py")) + [AV.parent / "operator_world_v1_1/stay_planner.py"]
    source = "\n".join(p.read_text(encoding="utf-8") for p in files)
    B = behavior()
    ids = set(B.NEGATIVE) | set(B.OUTSIDE)
    missing = sorted(i for i in ids if not re.search(r"""['"]%s['"]""" % re.escape(i), source))
    assert ids and not missing, missing
