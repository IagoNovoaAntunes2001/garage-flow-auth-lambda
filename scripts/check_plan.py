"""Reject Terraform plans that are incomplete or would delete/replace resources.

Usage: terraform show -json plan.out | python3 scripts/check_plan.py
"""
import json
import sys


def validate(plan):
    if not isinstance(plan, dict) or plan.get("errored") is not False or plan.get("complete") is not True:
        raise ValueError("Terraform plan is incomplete or errored")
    changes = plan.get("resource_changes")
    if not isinstance(changes, list):
        raise ValueError("Terraform plan has no resource change list")
    counts = {"create": 0, "update": 0, "delete": 0}
    for item in changes:
        actions = set(item.get("change", {}).get("actions", ()))
        if "delete" in actions:
            raise ValueError(f"Destructive change blocked: {item.get('address')} {sorted(actions)}")
        for key in ("create", "update"):
            counts[key] += key in actions
    return counts


def main():
    try:
        counts = validate(json.load(sys.stdin))
    except (ValueError, json.JSONDecodeError) as error:
        print(f"Plan rejected: {error}", file=sys.stderr)
        return 1
    print(f"Plan accepted: add={counts['create']} change={counts['update']} destroy={counts['delete']}")
    return 0


if __name__ == "__main__":
    sys.exit(main())
