import os
import subprocess
import sys
import unittest
from pathlib import Path

import api.main as api_main

ROOT = Path(__file__).resolve().parents[1]


def clean_env(**overrides):
    env = {k: v for k, v in os.environ.items()
           if k != "WEB_CONCURRENCY" and not k.startswith("AEGIS_SHARED_STATE_")}
    env.update(overrides)
    return env


class WorkerGuardTests(unittest.TestCase):
    def test_single_worker_allowed(self):
        api_main.ensure_worker_safety(clean_env(WEB_CONCURRENCY="1"))

    def test_multi_worker_without_shared_backend_refused(self):
        with self.assertRaises(RuntimeError):
            api_main.ensure_worker_safety(clean_env(WEB_CONCURRENCY="2"))

    def test_multi_worker_with_incomplete_shared_config_refused(self):
        with self.assertRaises(RuntimeError):
            api_main.ensure_worker_safety(clean_env(
                WEB_CONCURRENCY="4", AEGIS_SHARED_STATE_BACKEND="redis"))
        with self.assertRaises(RuntimeError):
            api_main.ensure_worker_safety(clean_env(
                WEB_CONCURRENCY="4", AEGIS_SHARED_STATE_BACKEND="unknown",
                AEGIS_SHARED_STATE_URL="redis://example:6379/0"))

    def test_multi_worker_with_shared_backend_allowed(self):
        api_main.ensure_worker_safety(clean_env(
            WEB_CONCURRENCY="4", AEGIS_SHARED_STATE_BACKEND="redis",
            AEGIS_SHARED_STATE_URL="redis://example:6379/0"))

    def test_import_fails_fast_in_subprocess(self):
        p = subprocess.run([sys.executable, "-c", "import api.main"], cwd=str(ROOT),
                           env=clean_env(WEB_CONCURRENCY="2"), capture_output=True, text=True)
        self.assertNotEqual(p.returncode, 0)
        self.assertIn("WEB_CONCURRENCY", p.stderr)

    def test_import_allowed_in_subprocess_with_shared_backend(self):
        p = subprocess.run([sys.executable, "-c", "import api.main"], cwd=str(ROOT),
                           env=clean_env(WEB_CONCURRENCY="2",
                                         AEGIS_SHARED_STATE_BACKEND="postgresql",
                                         AEGIS_SHARED_STATE_URL="postgresql://example/aegis"),
                           capture_output=True, text=True)
        self.assertEqual(p.returncode, 0, p.stderr)


if __name__ == "__main__":
    unittest.main()
