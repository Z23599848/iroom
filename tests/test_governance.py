import json
from pathlib import Path
import shutil
import tempfile
import unittest
from tools.validate_governance import ROOT, validate


class GovernanceTest(unittest.TestCase):
    def test_repository(self):
        requirements, risks = validate()
        self.assertGreaterEqual(requirements, 24)
        self.assertGreater(risks, 0)

    def test_rejects_missing_trace(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "repo"
            shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv"))
            path = root / "specifications/traceability/rtm.json"
            data = json.loads(path.read_text())
            data["traceability"].pop()
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "RTM coverage mismatch"):
                validate(root)

    def test_rejects_dependency_cycle(self):
        with tempfile.TemporaryDirectory() as directory:
            root = Path(directory) / "repo"
            shutil.copytree(ROOT, root, ignore=shutil.ignore_patterns(".git", "__pycache__", ".venv"))
            path = root / "specifications/requirements.json"
            data = json.loads(path.read_text())
            first = data["requirements"][0]
            first["dependencies"] = [first["id"]]
            path.write_text(json.dumps(data))
            with self.assertRaisesRegex(ValueError, "Dependency cycle"):
                validate(root)
