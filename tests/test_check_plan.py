import sys
import unittest
from pathlib import Path

sys.path.insert(0, str(Path(__file__).resolve().parents[1] / "scripts"))
from check_plan import validate  # noqa: E402


def plan(*actions):
    return {"errored": False, "complete": True,
            "resource_changes": [{"address": f"r.{i}", "change": {"actions": a}} for i, a in enumerate(actions)]}


class CheckPlanTest(unittest.TestCase):
    def test_accepts_create_update_and_noop(self):
        self.assertEqual(validate(plan(["create"], ["update"], ["no-op"])), {"create": 1, "update": 1, "delete": 0})

    def test_rejects_delete_and_replace(self):
        for actions in (["delete"], ["delete", "create"], ["create", "delete"]):
            with self.assertRaises(ValueError):
                validate(plan(actions))

    def test_rejects_incomplete_plan(self):
        with self.assertRaises(ValueError):
            validate({"errored": True, "complete": False, "resource_changes": []})


if __name__ == "__main__":
    unittest.main()
