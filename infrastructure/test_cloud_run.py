"""Exercise rollout ordering without using cloud credentials or provisioning anything."""

import unittest
from unittest.mock import MagicMock, patch

import cloud_run


class ReleaseTests(unittest.TestCase):
    def setUp(self):
        self.target = cloud_run.CloudRun("example-project", "asia-south1")
        self.target.gcloud = MagicMock()

    def test_billing_preflight_stops_before_setup(self):
        self.target.gcloud.return_value = "False"
        with self.assertRaisesRegex(SystemExit, "Billing is disabled"):
            self.target.check()
        self.target.gcloud.assert_called_once()

    @patch("cloud_run.run")
    def test_migration_failure_stops_release(self, run):
        def command(*args, **kwargs):
            if "describe" in args:
                return "sha256:" + "a" * 64
            if "execute" in args:
                raise RuntimeError("Migration stopped")
        self.target.gcloud.side_effect = command
        with self.assertRaisesRegex(RuntimeError, "Migration stopped"):
            self.target.release("candidate")
        calls = self.target.gcloud.call_args_list
        self.assertEqual(calls[-1].args[:4], ("run", "jobs", "execute", "datahub-migrate"))
        self.assertIn("--wait", calls[-1].args)

    @patch("cloud_run.run")
    @patch("cloud_run.urlopen")
    def test_same_digest_and_scoped_secrets(self, urlopen, run):
        digest = "sha256:" + "a" * 64
        self.target.gcloud.side_effect = lambda *args, **kw: (
            digest if "images" in args else "https://test.example"
        )
        urlopen.return_value.__enter__.return_value.read.return_value = b'{"database":"connected"}'
        self.target.release("candidate")
        commands = [c.args for c in self.target.gcloud.call_args_list if "deploy" in c.args]
        self.assertEqual(len(commands), 3)
        for command in commands:
            self.assertIn("--image=asia-south1-docker.pkg.dev/example-project/datahub/app@" + digest, command)
        self.assertIn("--args=-m,scripts.sync_worker,--auto", commands[1])
        self.assertNotIn("DIRECT_DATABASE_URL", " ".join(commands[2]))
        self.assertNotIn("INITIAL_ADMIN_EMAIL", " ".join(commands[1]))
        urlopen.assert_called_once_with("https://test.example/api/health/db", timeout=60)

    def test_schedule_uses_existing_job_and_oauth(self):
        self.target.gcloud.return_value = "projects/example/locations/asia-south1/jobs/datahub-sync"
        self.target.schedule()
        args = self.target.gcloud.call_args.args
        self.assertIn("update", args)
        self.assertIn("--oauth-service-account-email=" + self.target.scheduler, args)
        self.assertIn("--schedule=*/5 * * * *", args)
