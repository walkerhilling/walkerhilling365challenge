"""Public-release stub for the omitted profile-cohort operation experiment."""

import json
import sys


def main():
    print(json.dumps({
        "error": "Private profile cohort inputs are not included in this release.",
        "code": "E_OPX_PRIVATE_INPUTS_NOT_INCLUDED",
    }))
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
