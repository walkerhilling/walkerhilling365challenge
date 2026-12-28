"""Public-release stub for the omitted BE01 cohort execution path."""


def run_visit(request):
    return {
        "error": "Private cohort inputs are not included in this release.",
        "code": "E_BE01_PRIVATE_INPUTS_NOT_INCLUDED",
    }
