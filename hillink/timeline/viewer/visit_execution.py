"""Public execution boundary; stored response replay is excluded."""
import copy, os

LIVE_POLICY = 'LLM_AUTONOMOUS_CUSTOMER_V18'
POLICY = LIVE_POLICY
POLICIES = (LIVE_POLICY,)
POLICY_NOTES = {LIVE_POLICY: '현재 판단 기준(V18)'}
MODES = ('rules', 'live')
def live_status():
    return False, 'EXTERNAL_CREDENTIALS_NOT_INCLUDED'


def configure(payload):
    """Return a child-only environment and enforce the explicitly chosen mode."""
    mode=payload.get('judgment_mode')
    if mode is None:return payload,dict(os.environ),None  # compatible internal/test callers
    if mode not in MODES:raise ValueError('INVALID_JUDGMENT_MODE')
    request=copy.deepcopy(payload);request.pop('judgment_mode',None)
    env=dict(os.environ)
    if mode=='rules':
        request.pop('hybrid_policy',None)
        env.update(HILLINK_AUTONOMOUS_AGENT='0',HILLINK_AGENT_MODE='off',HILLINK_LLM_ENABLED='0',HILLINK_LLM_EXTERNAL_OPT_IN='0')
    else:
        if request.get('behavior_engine')!='m4_c01' or request.get('catalog_policy')!='C01_HOTEL_CATALOG_V1' or request.get('hybrid_policy') not in POLICIES:
            raise ValueError('V16_PRODUCT_CONTRACT_REQUIRED')
        if os.environ.get('HILLINK_AUTONOMOUS_AGENT')!='1':raise ValueError('AUTONOMOUS_ENGINE_DISABLED')
        env.update(HILLINK_AUTONOMOUS_AGENT='1',HILLINK_AGENT_MODE=mode)
        ok,reason=live_status()
        if not ok:raise ValueError(reason)
    return request,env,mode


def describe(flow,mode,policy=None):
    if mode is None:return flow
    plans=flow.get('plans') or {}; customers={}; blocked=[]
    policy=policy if policy in POLICIES else POLICY
    for pid,plan in plans.items():
        records=plan.get('autonomous_decisions') or []
        origins=[a['provider'].get('execution') for d in records for a in d.get('attempts',[]) if a.get('provider')]
        holds=[d.get('fallback_reason') or d.get('hold_reason') or d.get('execution_state') for d in records if d.get('execution_state') not in ('VALIDATED','EXECUTED')]
        customers[pid]=dict(decisions=len(records),origins=origins,holds=holds)
        required='LIVE_RESPONSES'
        if mode!='rules' and (not records or holds or not origins or any(o!=required for o in origins)):
            blocked.append(pid)
    flow['judgment']=dict(requested=mode,actual='rules' if mode=='rules' else ('BLOCKED' if blocked or not plans else mode),
        policy=policy if mode!='rules' else 'RULE_ONLY',customers=customers,
        policy_note=None if mode=='rules' else POLICY_NOTES[policy],
        current_paid_calls=None,human_approval=False)
    if mode!='rules' and (blocked or not plans):
        # 12/8 S8: name the policy that actually ran; the code value stays (run summaries and reports read it).
        flow.update(error=f'LLM 판단({policy})을 완료하지 못했습니다. 현재 조건과 일치하는 승인 응답·호출 권한·예산을 확인해 주세요. 규칙으로 대체하지 않았습니다.',
                    code='V16_EXECUTION_HOLD')
    return flow
