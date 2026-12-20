from pathlib import Path

import yaml


ROOT = Path(__file__).resolve().parents[1]


def test_broad_adoption_is_check_only():
    plays = yaml.safe_load((ROOT / "ansible/adopt_all.yml").read_text())
    assert isinstance(plays, list) and len(plays) == 1
    gates = [
        task
        for task in plays[0].get("pre_tasks", [])
        if task.get("name") == "Keep broad adoption read-only"
    ]
    assert len(gates) == 1
    assertion = gates[0]["ansible.builtin.assert"]
    assert assertion["that"] == ["ansible_check_mode"]
    assert "service-specific deployment path" in assertion["fail_msg"]
