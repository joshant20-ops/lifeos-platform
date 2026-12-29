"""Execute the canonical checkout step only, using disposable local repositories."""
import os
from pathlib import Path
import subprocess
import tempfile
import textwrap
import unittest


class CanonicalCheckout(unittest.TestCase):
    def test_checkout(self):
        workflow = Path(__file__).resolve().parents[1] / ".github/workflows/lifeos-pi-deploy.yml"
        section = workflow.read_text().split("Verify runner identity and canonical checkout\n", 1)[1]
        script = textwrap.dedent(section.split("run: |\n", 1)[1].split("\n      - name:", 1)[0])
        self.assertEqual(script.count("cd /home/joshan/lifeos-platform"), 1)
        script = script.replace("cd /home/joshan/lifeos-platform", "cd .")
        self.assertNotIn("reset --hard", script)
        with tempfile.TemporaryDirectory() as tmp:
            remote = Path(tmp) / "remote"
            env = dict(PATH=os.environ["PATH"], HOME=tmp, GIT_CONFIG_NOSYSTEM="1",
                       GIT_AUTHOR_NAME="Test", GIT_AUTHOR_EMAIL="test@example.invalid",
                       GIT_COMMITTER_NAME="Test", GIT_COMMITTER_EMAIL="test@example.invalid",
                       RUNNER_NAME="fixture", RUNNER_ARCH="ARM64", LIFEOS_OPERATION="discover-house-status",
                       GITHUB_EVENT_NAME="issues")

            def git(repo, *args):
                return subprocess.run(["git", *args], cwd=repo, env=env, text=True,
                                      capture_output=True, check=True).stdout.strip()

            git(tmp, "init", "-b", "main", str(remote))
            (remote / "file").write_text("old")
            (remote / ".gitignore").write_text("ignored\n")
            git(remote, "add", ".")
            git(remote, "commit", "-m", "base")
            base = git(remote, "rev-parse", "HEAD")
            for name in ("clean", "dirty", "staged", "ahead", "branch", "detached",
                         "untracked", "ignored", "stale", "push", "dispatch"):
                git(tmp, "clone", str(remote), name)
            (remote / "file").write_text("new")
            (remote / "ignored").write_text("new")
            git(remote, "add", "-f", "ignored", "file")
            git(remote, "commit", "-m", "change")
            head = git(remote, "rev-parse", "HEAD")
            for name in sorted(os.listdir(tmp)):
                if name == "remote":
                    continue
                with self.subTest(name=name):
                    repo = Path(tmp) / name
                    if name in ("dirty", "staged", "ahead"):
                        (repo / "file").write_text("mine")
                    if name == "staged":
                        git(repo, "add", "file")
                    if name == "ahead":
                        git(repo, "commit", "-am", "local")
                    if name == "branch":
                        git(repo, "checkout", "-b", "topic")
                    if name == "detached":
                        git(repo, "checkout", "--detach")
                    if name in ("untracked", "ignored"):
                        (repo / name).write_text("mine")
                    before = git(repo, "rev-parse", "HEAD")
                    files = {p: p.read_bytes() for p in repo.iterdir() if p.is_file()}
                    event = {"push": "push", "dispatch": "workflow_dispatch"}.get(name, "issues")
                    result = subprocess.run(["bash", "-c", script], cwd=repo, capture_output=True,
                                            env=dict(env, GITHUB_SHA=base if name == "stale" else head,
                                                     GITHUB_EVENT_NAME=event))
                    if name in ("clean", "push", "dispatch"):
                        self.assertEqual(result.returncode, 0, result.stderr)
                        self.assertEqual(git(repo, "rev-parse", "HEAD"), head)
                    else:
                        self.assertNotEqual(result.returncode, 0)
                        self.assertEqual(git(repo, "rev-parse", "HEAD"), before)
                        self.assertEqual(files, {p: p.read_bytes() for p in repo.iterdir() if p.is_file()})
