"""Provision DataHub once, then release one image for the web app and jobs."""

import argparse
import json
import re
import shutil
import subprocess
from pathlib import Path
from urllib.request import urlopen


ROOT = Path(__file__).resolve().parents[1]
RUNTIME = ["DATABASE_URL", "INTEGRATION_ENCRYPTION_KEY", "CALENDAR_SERVICE_ACCOUNT_EMAIL"]
WEB = [*RUNTIME, "GOOGLE_CLIENT_ID"]
WORKER = [*RUNTIME, "DIRECT_DATABASE_URL"]
MIGRATE = ["DATABASE_URL", "DIRECT_DATABASE_URL", "INITIAL_ADMIN_EMAIL"]


def secret_name(key):
    return "datahub-" + key.lower().replace("_", "-")


def bindings(keys):
    return ",".join(f"{key}={secret_name(key)}:latest" for key in keys)


def run(*args, stdin=None, capture=False):
    result = subprocess.run(
        list(args), cwd=ROOT, check=True, input=stdin, text=True,
        stdout=subprocess.PIPE if capture else None,
    )
    return result.stdout.strip() if capture else None


class CloudRun:
    def __init__(self, project, region):
        self.project = project
        self.region = region
        self.registry = f"{region}-docker.pkg.dev"
        self.app = f"datahub-app@{project}.iam.gserviceaccount.com"
        self.scheduler = f"datahub-scheduler@{project}.iam.gserviceaccount.com"

    def gcloud(self, *args, **kwargs):
        return run(shutil.which("gcloud") or "gcloud", "--quiet",
                   f"--project={self.project}", *args, **kwargs)

    def check(self):
        enabled = self.gcloud(
            "billing", "projects", "describe", self.project,
            "--format=value(billingEnabled)", capture=True
        )
        if enabled.lower() != "true":
            raise SystemExit(f"Billing is disabled for {self.project}. No resources changed.")
        print(f"Billing enabled for {self.project}. Target region {self.region}.")

    def setup(self):
        # Only the local setup step sees secret values. Never send .env to a build.
        from dotenv import dotenv_values

        config = dotenv_values(ROOT / "backend" / ".env")
        keys = sorted(set(WEB + WORKER + MIGRATE))
        missing = [key for key in keys if not config.get(key)]
        if missing:
            raise SystemExit("Missing configuration for " + ", ".join(missing))

        self.gcloud("services", "enable", "run.googleapis.com", "iam.googleapis.com",
                    "iamcredentials.googleapis.com", "artifactregistry.googleapis.com",
                    "secretmanager.googleapis.com", "cloudscheduler.googleapis.com",
                    "cloudresourcemanager.googleapis.com")
        location = f"--location={self.region}"
        repos = self.gcloud("artifacts", "repositories", "list", location,
                            "--format=value(name)", capture=True)
        if "datahub" not in {name.split("/")[-1] for name in repos.splitlines()}:
            self.gcloud("artifacts", "repositories", "create", "datahub",
                        "--repository-format=docker", location)
        accounts = self.gcloud("iam", "service-accounts", "list",
                               "--format=value(email)", capture=True).splitlines()
        for email in (self.app, self.scheduler):
            if email not in accounts:
                self.gcloud("iam", "service-accounts", "create", email.split("@")[0])

        secrets = self.gcloud("secrets", "list", "--format=value(name)", capture=True)
        existing = {name.split("/")[-1] for name in secrets.splitlines()}
        for key in keys:
            name = secret_name(key)
            if name not in existing:
                self.gcloud("secrets", "create", name, "--replication-policy=automatic",
                            "--data-file=-", stdin=config[key])
            self.gcloud("secrets", "add-iam-policy-binding", name,
                        f"--member=serviceAccount:{self.app}",
                        "--role=roles/secretmanager.secretAccessor", "--format=none")
        self.gcloud("iam", "service-accounts", "add-iam-policy-binding",
                    config["CALENDAR_SERVICE_ACCOUNT_EMAIL"],
                    f"--member=serviceAccount:{self.app}",
                    "--role=roles/iam.serviceAccountTokenCreator", "--format=none")

    def release(self, tag, local_image=None):
        image = f"{self.registry}/{self.project}/datahub/app:{tag}"
        if local_image:
            run("docker", "tag", local_image, image)
        else:
            run("docker", "build", "--platform=linux/amd64", "-t", image, ".")
        self.gcloud("auth", "configure-docker", self.registry)
        run("docker", "push", image)
        # Pin all three workloads to the exact digest that was pushed.
        digest = self.gcloud("artifacts", "docker", "images", "describe", image,
                             "--format=value(image_summary.digest)", capture=True)
        if not re.fullmatch(r"sha256:[0-9a-f]{64}", digest):
            raise SystemExit("Could not verify pushed image digest")
        pinned = image.rsplit(":", 1)[0] + "@" + digest
        region = f"--region={self.region}"
        shared = [region, f"--image={pinned}", f"--service-account={self.app}",
                  "--set-env-vars=APP_ENV=production", "--memory=1Gi", "--cpu=1"]
        job = [*shared, "--command=python", "--tasks=1", "--max-retries=0"]
        self.gcloud("run", "jobs", "deploy", "datahub-migrate", *job,
                    "--args=-m,scripts.prepare_db", "--task-timeout=600s",
                    "--set-secrets=" + bindings(MIGRATE))
        self.gcloud("run", "jobs", "execute", "datahub-migrate", region, "--wait")
        self.gcloud("run", "jobs", "deploy", "datahub-sync", *job,
                    "--args=-m,scripts.sync_worker,--auto", "--task-timeout=1800s",
                    "--set-secrets=" + bindings(WORKER))
        self.gcloud("run", "deploy", "datahub", *shared, "--port=8080",
                    "--max-instances=3", "--min-instances=0", "--concurrency=20",
                    "--no-invoker-iam-check", "--set-secrets=" + bindings(WEB))
        url = self.gcloud("run", "services", "describe", "datahub", region,
                          "--format=value(status.url)", capture=True)
        with urlopen(url + "/api/health/db", timeout=60) as response:
            if json.load(response).get("database") != "connected":
                raise SystemExit("Database health check failed")
        print(f"Web and database ready. Register {url} as a Google OAuth JavaScript origin.")

    def schedule(self):
        self.gcloud("run", "jobs", "add-iam-policy-binding", "datahub-sync",
                    f"--region={self.region}", f"--member=serviceAccount:{self.scheduler}",
                    "--role=roles/run.invoker", "--format=none")
        location = f"--location={self.region}"
        jobs = self.gcloud("scheduler", "jobs", "list", location,
                           "--format=value(name)", capture=True)
        exists = any(job.split("/")[-1] == "datahub-sync" for job in jobs.splitlines())
        uri = (f"https://run.googleapis.com/v2/projects/{self.project}"
               f"/locations/{self.region}/jobs/datahub-sync:run")
        self.gcloud("scheduler", "jobs", "update" if exists else "create", "http",
                    "datahub-sync", location, "--schedule=*/5 * * * *", "--time-zone=UTC",
                    "--http-method=POST", f"--uri={uri}",
                    f"--oauth-service-account-email={self.scheduler}")


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("operation", choices=["check", "setup", "release", "schedule"])
    parser.add_argument("--project", required=True)
    parser.add_argument("--region", required=True)
    parser.add_argument("--tag")
    parser.add_argument("--local-image")
    args = parser.parse_args()
    if not re.fullmatch(r"[a-z][a-z0-9-]{4,28}[a-z0-9]", args.project):
        parser.error("Invalid project ID")
    if not re.fullmatch(r"[a-z]+-[a-z]+[0-9]+", args.region):
        parser.error("Invalid region")
    target = CloudRun(args.project, args.region)
    if args.operation == "release":
        if not args.tag or not re.fullmatch(r"[A-Za-z0-9][A-Za-z0-9._-]{0,127}", args.tag):
            parser.error("Pass a unique image tag with --tag")
        target.release(args.tag, args.local_image)
    else:
        target.check()
        if args.operation == "setup":
            target.setup()
        elif args.operation == "schedule":
            target.schedule()


if __name__ == "__main__":
    main()
