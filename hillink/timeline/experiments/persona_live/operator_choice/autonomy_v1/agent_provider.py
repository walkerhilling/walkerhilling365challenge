"""Public provider boundary; external credentials and stored responses are excluded."""
from __future__ import annotations

import hashlib
import json
import os

REQUEST_POLICY = 'RESPONSES_CANONICAL_CONTEXT_V2'
PRICES = {'gpt-6-luna': {'input': .10, 'cached': .01, 'output': .50, 'write': .125}}


class ProviderUnavailable(RuntimeError):
    """Safe diagnostic code only; never propagate HTTP bodies or credentials."""


def digest(value):
    return hashlib.sha256(json.dumps(value, ensure_ascii=False, sort_keys=True,
                                     separators=(',', ':'), allow_nan=False).encode()).hexdigest()


def serialize_context(context, stable_prefix=False):
    """Sorted keys everywhere (the stored V16 wire format), or, for stable_prefix,
    the caller's top-level order with nested keys sorted, so the stable blocks
    (profile, visit) lead the user message and the provider can cache that prefix.
    Both are exact wire formats: the identity hash covers the resulting string."""
    if not stable_prefix:
        return json.dumps(context, ensure_ascii=False, sort_keys=True, separators=(',', ':'), allow_nan=False)
    ordered = {k: json.loads(json.dumps(v, ensure_ascii=False, sort_keys=True, allow_nan=False)) for k, v in context.items()}
    return json.dumps(ordered, ensure_ascii=False, separators=(',', ':'), allow_nan=False)


def request(*, policy, system, context, schema, purpose, model=None, effort=None, max_output=6000, stable_prefix=False):
    """One attempt. The caller may replan, but each attempt reserves independently."""
    model = model or os.environ.get('HILLINK_AGENT_MODEL', 'gpt-6-luna')
    effort = effort or os.environ.get('HILLINK_AGENT_EFFORT', 'high')
    if model not in PRICES:
        raise ProviderUnavailable('MODEL_PRICE_NOT_VERIFIED')
    if effort not in ('low', 'medium', 'high') or not 256 <= max_output <= 16000:
        raise ValueError('INVALID_INFERENCE_SETTINGS')
    payload = dict(model=model, store=False, reasoning={'effort': effort}, max_output_tokens=max_output,
        input=[{'role':'system', 'content':system}, {'role':'user', 'content':serialize_context(context, stable_prefix)}],
        text={'format':{'type':'json_schema', 'name':'hillink_agent', 'strict':True, 'schema':schema}})
    identity = digest({'request_policy':REQUEST_POLICY, 'policy':policy, 'purpose':purpose, 'request':payload})
    mode = os.environ.get('HILLINK_AGENT_MODE', 'off')
    if mode != 'live':
        raise ProviderUnavailable('PROVIDER_DISABLED')
    if os.environ.get('HILLINK_LLM_EXTERNAL_OPT_IN') != '1':
        raise ProviderUnavailable('EXTERNAL_CALL_NOT_AUTHORIZED')
    raise ProviderUnavailable('EXTERNAL_CREDENTIALS_NOT_INCLUDED')
