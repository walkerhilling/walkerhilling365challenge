"""12/8 S8: the hold message names the policy that ran; the code value is unchanged (summaries and reports read it)."""
import sys
from pathlib import Path
sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
import visit_execution as VE


def test_hold_names_the_policy_that_ran():
    flow = dict(plans={'A01': dict(autonomous_decisions=[])})
    out = VE.describe(flow, 'live', policy=VE.LIVE_POLICY)
    assert out['code'] == 'V16_EXECUTION_HOLD'
    assert VE.LIVE_POLICY in out['error'] and 'V16 판단' not in out['error']
