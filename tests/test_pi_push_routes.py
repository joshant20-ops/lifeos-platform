"""Exercise the workflow's actual route table and selector offline."""
import os
from pathlib import Path
import re
import textwrap
import unittest


class PushRoutes(unittest.TestCase):
    def test_selector(self):
        path = Path(__file__).resolve().parents[1] / ".github/workflows/lifeos-pi-deploy.yml"
        text = path.read_text()
        script = textwrap.dedent(text.split("<<'PYTHON'\n", 1)[1].split("\n          PYTHON", 1)[0])
        compile(script, "push", "exec")
        ns = {"os": os}
        exec(script.split("before, after = ", 1)[0], ns)
        routes, resolve = ns["routes"], ns["resolve"]
        paths = re.findall(r"^      - '([^']+)'$", text.split("  issues:", 1)[0], re.M)
        self.assertEqual(len(paths), 18)
        self.assertEqual(set(routes), set(paths))
        self.assertNotIn("github.event.head_commit.modified", text)
        self.assertIn('test "$(git rev-parse origin/main)" = "$GITHUB_SHA"', text)
        for p in paths:
            if p in ("governor/autonomous_agent.py", "governor/systemd/lifeos-autonomous-agent.service"):
                with self.assertRaises(SystemExit):
                    resolve(os.fsencode(p))
            else:
                expected = {"deploy-triggers/house-status-dashboard": "deploy-house-status-dashboard",
                            "deploy-triggers/ha-control-bridge": "deploy-ha-control-bridge",
                            "deploy-triggers/tower-metrics": "deploy-tower-metrics",
                            "governor/privacy-domain-policy.json": "deploy-governor-managed-engineer"}
                self.assertEqual(resolve(os.fsencode(p)), expected.get(p, "deploy-energy-opportunity-api"))
        for selected in [[], ["README.md"], [paths[0], paths[12]], [paths[0], paths[15]]]:
            with self.assertRaises(SystemExit):
                resolve(b"\0".join(map(os.fsencode, selected)))
        self.assertEqual(resolve(os.fsencode(paths[0]) + b"\0" + os.fsencode(paths[1])), "deploy-energy-opportunity-api")
