import sys
import unittest
from pathlib import Path

SRC = Path(__file__).resolve().parents[1] / "src"
sys.path.insert(0, str(SRC))
import experiment_service


class CD15ReleaseTests(unittest.TestCase):
    def test_private_cohort_entry_points_fail_explicitly(self):
        for entry_point in (
            experiment_service.default_request,
            lambda: experiment_service.run_request({}),
        ):
            with self.subTest(entry_point=entry_point):
                with self.assertRaisesRegex(
                    RuntimeError, "PRIVATE_PROFILE_INPUTS_NOT_INCLUDED"
                ):
                    entry_point()


if __name__ == "__main__":
    unittest.main()
