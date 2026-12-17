"""Deploy the DataHub API and bounded sync worker using one Lambda image."""

import argparse
import json
import os
from pathlib import Path
import shutil
import subprocess
import tempfile

ROOT = Path(__file__).resolve().parents[1]
FUNCTIONS = ("datahub-api", "datahub-sync")


class Deployment:
    def __init__(self, profile, region):
        self.region = region
        self.cli = shutil.which("aws") or str(Path(os.environ["LOCALAPPDATA"]) / "Programs/Amazon/AWSCLIV2/aws.exe")
        self.options = ["--region", region, "--no-cli-pager", "--output", "json"]
        if profile:
            self.options += ["--profile", profile]
        self.account = self.aws("sts", "get-caller-identity")["Account"]
        self.role_name = "datahubCalendarRole"
        self.role_arn = f"arn:aws:iam::{self.account}:role/{self.role_name}"

    def aws(self, *args, payload=None):
        with tempfile.TemporaryDirectory(prefix="datahub-deploy-") as directory:
            command = [self.cli, *args, *self.options]
            if payload is not None:
                filename = Path(directory) / "request.json"
                filename.write_text(json.dumps(payload), encoding="utf-8")
                command += ["--cli-input-json", "file://" + str(filename)]
            result = subprocess.run(command, capture_output=True, text=True)
            if result.returncode:
                raise RuntimeError(result.stderr.strip())
            return json.loads(result.stdout) if result.stdout.strip() else {}

    def trust(self, service):
        statement = {
            "Effect": "Allow", "Principal": {"Service": service}, "Action": "sts:AssumeRole",
        }
        if service == "scheduler.amazonaws.com":
            statement["Condition"] = {"StringEquals": {"aws:SourceAccount": self.account}}
        return {"Version": "2012-10-17", "Statement": [statement]}

    def setup(self):
        roles = {role["RoleName"] for role in self.aws("iam", "list-roles")["Roles"]}
        if self.role_name not in roles:
            self.aws("iam", "create-role", payload={"RoleName": self.role_name, "AssumeRolePolicyDocument": json.dumps(self.trust("lambda.amazonaws.com"))})
        else:
            self.aws("iam", "update-assume-role-policy", payload={"RoleName": self.role_name, "PolicyDocument": json.dumps(self.trust("lambda.amazonaws.com"))})
        self.aws("iam", "put-role-policy", payload={
            "RoleName": self.role_name, "PolicyName": "DataHubLambdaLogs",
            "PolicyDocument": json.dumps({"Version": "2012-10-17", "Statement": [{
                "Effect": "Allow", "Action": ["logs:CreateLogStream", "logs:PutLogEvents"],
                "Resource": [f"arn:aws:logs:{self.region}:{self.account}:log-group:/aws/lambda/{name}:*" for name in FUNCTIONS],
            }]}),
        })
        groups = self.aws("logs", "describe-log-groups", "--log-group-name-prefix", "/aws/lambda/datahub-")["logGroups"]
        for name in FUNCTIONS:
            group = "/aws/lambda/" + name
            if group not in {item["logGroupName"] for item in groups}:
                self.aws("logs", "create-log-group", "--log-group-name", group)
            self.aws("logs", "put-retention-policy", "--log-group-name", group, "--retention-in-days", "3")
        repositories = self.aws("ecr", "describe-repositories")["repositories"]
        if not any(item["repositoryName"] == "datahub" for item in repositories):
            self.aws("ecr", "create-repository", "--repository-name", "datahub", "--image-tag-mutability", "IMMUTABLE")
        self.aws("ecr", "put-lifecycle-policy", payload={"repositoryName": "datahub", "lifecyclePolicyText": json.dumps({"rules": [{
            "rulePriority": 1, "description": "Retain the two latest releases",
            "selection": {"tagStatus": "any", "countType": "imageCountMoreThan", "countNumber": 2}, "action": {"type": "expire"},
        }]})})
        print("Lambda role, three-day logs and private image repository configured")

    def google(self):
        from dotenv import dotenv_values
        config = dotenv_values(ROOT / "backend/.env")
        project = config["GCP_PROJECT_ID"]
        service_account = config["CALENDAR_SERVICE_ACCOUNT_EMAIL"]
        executable = shutil.which("gcloud.cmd") or shutil.which("gcloud")

        def gcloud(*args):
            result = subprocess.run([executable, *args, "--project=" + project, "--quiet", "--format=json"], capture_output=True, text=True)
            if result.returncode:
                raise RuntimeError(result.stderr.strip())
            return json.loads(result.stdout) if result.stdout.strip() else {}

        gcloud("services", "enable", "iam.googleapis.com", "sts.googleapis.com", "iamcredentials.googleapis.com")
        number = gcloud("projects", "describe", project)["projectNumber"]
        pools = gcloud("iam", "workload-identity-pools", "list", "--location=global")
        if not any(item["name"].endswith("/datahub-aws-current") for item in pools):
            gcloud("iam", "workload-identity-pools", "create", "datahub-aws-current", "--location=global", "--display-name=DataHub AWS")
        providers = gcloud("iam", "workload-identity-pools", "providers", "list", "--workload-identity-pool=datahub-aws-current", "--location=global")
        if not any(item["name"].endswith("/lambda") for item in providers):
            gcloud("iam", "workload-identity-pools", "providers", "create-aws", "lambda", "--location=global", "--workload-identity-pool=datahub-aws-current", "--account-id=" + self.account,
                   "--attribute-condition=assertion.arn.startsWith('arn:aws:sts::" + self.account + ":assumed-role/" + self.role_name + "/')")
        member = f"principalSet://iam.googleapis.com/projects/{number}/locations/global/workloadIdentityPools/datahub-aws-current/attribute.aws_role/arn:aws:sts::{self.account}:assumed-role/{self.role_name}"
        gcloud("iam", "service-accounts", "add-iam-policy-binding", service_account, "--role=roles/iam.workloadIdentityUser", "--member=" + member)
        audience = f"//iam.googleapis.com/projects/{number}/locations/global/workloadIdentityPools/datahub-aws-current/providers/lambda"
        self.aws("ssm", "put-parameter", "--name", "/datahub/google-audience", "--type", "String", "--value", audience, "--overwrite")
        print("Calendar federation configured for " + self.role_name)

    def publish(self, tag):
        registry = f"{self.account}.dkr.ecr.{self.region}.amazonaws.com"
        image = f"{registry}/datahub:{tag}"
        subprocess.run(["docker", "build", "--platform", "linux/amd64", "--provenance=false", "-f", "Dockerfile.lambda", "-t", image, "."], cwd=ROOT, check=True)
        token = self.aws("ecr", "get-authorization-token")["authorizationData"][0]["authorizationToken"]
        with tempfile.TemporaryDirectory(prefix="datahub-docker-") as directory:
            Path(directory, "config.json").write_text(json.dumps({"auths": {registry: {"auth": token}}}), encoding="utf-8")
            result = subprocess.run(["docker", "--config", directory, "push", image], capture_output=True, text=True)
            if result.returncode:
                raise RuntimeError(result.stderr[-2000:])
        print("Published " + image)

    def environment(self):
        from dotenv import dotenv_values
        config = dotenv_values(ROOT / "backend/.env")
        keys = ("DATABASE_URL", "DIRECT_DATABASE_URL", "INTEGRATION_ENCRYPTION_KEY", "GOOGLE_CLIENT_ID", "CALENDAR_SERVICE_ACCOUNT_EMAIL")
        missing = [key for key in keys if not config.get(key)]
        if missing:
            raise RuntimeError("Missing configuration for " + ", ".join(missing))
        values = {key: config[key] for key in keys}
        values["APP_ENV"] = "production"
        values["GOOGLE_WORKLOAD_IDENTITY_AUDIENCE"] = self.aws("ssm", "get-parameter", "--name", "/datahub/google-audience")["Parameter"]["Value"]
        return {"Variables": values}

    def deploy(self, tag):
        image = f"{self.account}.dkr.ecr.{self.region}.amazonaws.com/datahub:{tag}"
        functions = {item["FunctionName"] for item in self.aws("lambda", "list-functions")["Functions"]}
        for name, command, memory, timeout in (
            ("datahub-api", "app.entrypoints.lambda_api.handler", 256, 30),
            ("datahub-sync", "app.entrypoints.lambda_worker.handler", 512, 300),
        ):
            settings = {"FunctionName": name, "Role": self.role_arn, "MemorySize": memory, "Timeout": timeout,
                        "Environment": self.environment(), "ImageConfig": {"Command": [command]}, "LoggingConfig": {"LogFormat": "Text"}}
            if name not in functions:
                self.aws("lambda", "create-function", payload={**settings, "PackageType": "Image", "Code": {"ImageUri": image}, "Architectures": ["x86_64"]})
                self.aws("lambda", "wait", "function-active-v2", "--function-name", name)
            else:
                self.aws("lambda", "update-function-code", "--function-name", name, "--image-uri", image)
                self.aws("lambda", "wait", "function-updated-v2", "--function-name", name)
                self.aws("lambda", "update-function-configuration", payload=settings)
                self.aws("lambda", "wait", "function-updated-v2", "--function-name", name)
            try:
                self.aws("lambda", "put-function-concurrency", "--function-name", name, "--reserved-concurrent-executions", "2" if name == "datahub-api" else "1")
            except RuntimeError as exc:
                if "UnreservedConcurrentExecution" not in str(exc) and "minimum" not in str(exc).lower():
                    raise
                print("Account quota prevents reserved concurrency for " + name + ". Account concurrency remains limited to 10.")
            self.aws("lambda", "put-function-event-invoke-config", "--function-name", name, "--maximum-retry-attempts", "0", "--maximum-event-age-in-seconds", "300")
            print("Deployed " + name)

    def url(self):
        configs = self.aws("lambda", "list-function-url-configs", "--function-name", "datahub-api")["FunctionUrlConfigs"]
        if configs:
            url = configs[0]["FunctionUrl"]
        else:
            url = self.aws("lambda", "create-function-url-config", "--function-name", "datahub-api", "--auth-type", "NONE")["FunctionUrl"]
        for statement, action, extra in (
            ("FunctionURLPublic", "lambda:InvokeFunctionUrl", ["--function-url-auth-type", "NONE"]),
            ("FunctionURLInvoke", "lambda:InvokeFunction", ["--invoked-via-function-url"]),
        ):
            try:
                self.aws("lambda", "add-permission", "--function-name", "datahub-api", "--statement-id", statement, "--action", action, "--principal", "*", *extra)
            except RuntimeError as exc:
                if "ResourceConflictException" not in str(exc):
                    raise
        config = {"$schema": "https://openapi.vercel.sh/vercel.json", "framework": "vite", "buildCommand": "npm run build", "installCommand": "npm ci", "outputDirectory": "dist",
                  "rewrites": [{"source": "/api/:path*", "destination": url.rstrip("/") + "/api/:path*"}, {"source": "/(.*)", "destination": "/index.html"}],
                  "headers": [{"source": "/api/:path*", "headers": [{"key": "Cache-Control", "value": "private, no-store"}, {"key": "x-vercel-enable-rewrite-caching", "value": "0"}]}]}
        (ROOT / "frontend/vercel.json").write_text(json.dumps(config, indent=2) + "\n", encoding="utf-8")
        print("API URL " + url)
        print("Vercel configuration written to frontend/vercel.json")

    def schedule(self):
        name = "datahubLambdaSchedulerRole"
        roles = {role["RoleName"] for role in self.aws("iam", "list-roles")["Roles"]}
        if name not in roles:
            self.aws("iam", "create-role", payload={"RoleName": name, "AssumeRolePolicyDocument": json.dumps(self.trust("scheduler.amazonaws.com"))})
        worker = f"arn:aws:lambda:{self.region}:{self.account}:function:datahub-sync"
        self.aws("iam", "put-role-policy", payload={"RoleName": name, "PolicyName": "InvokeDataHubSync", "PolicyDocument": json.dumps({"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Action": "lambda:InvokeFunction", "Resource": worker}]})})
        payload = {"Name": "datahub-sync", "ScheduleExpression": "rate(5 minutes)", "FlexibleTimeWindow": {"Mode": "OFF"}, "State": "ENABLED",
                   "Target": {"Arn": worker, "RoleArn": f"arn:aws:iam::{self.account}:role/{name}", "Input": "{}", "RetryPolicy": {"MaximumEventAgeInSeconds": 300, "MaximumRetryAttempts": 0}}}
        schedules = self.aws("scheduler", "list-schedules", "--name-prefix", "datahub-sync")["Schedules"]
        self.aws("scheduler", "update-schedule" if schedules else "create-schedule", payload=payload)
        print("Scheduled sync queue processing every five minutes")

    def update_code(self, tag):
        image = f"{self.account}.dkr.ecr.{self.region}.amazonaws.com/datahub:{tag}"
        for name in FUNCTIONS:
            self.aws("lambda", "update-function-code", "--function-name", name, "--image-uri", image)
            self.aws("lambda", "wait", "function-updated-v2", "--function-name", name)
            print("Released " + name + " from image " + tag)

    def github(self):
        provider = f"arn:aws:iam::{self.account}:oidc-provider/token.actions.githubusercontent.com"
        providers = self.aws("iam", "list-open-id-connect-providers")["OpenIDConnectProviderList"]
        if not any(item["Arn"] == provider for item in providers):
            self.aws("iam", "create-open-id-connect-provider", "--url", "https://token.actions.githubusercontent.com", "--client-id-list", "sts.amazonaws.com")
        name = "datahubGitHubDeployRole"
        trust = {"Version": "2012-10-17", "Statement": [{"Effect": "Allow", "Principal": {"Federated": provider}, "Action": "sts:AssumeRoleWithWebIdentity",
                 "Condition": {"StringEquals": {"token.actions.githubusercontent.com:aud": "sts.amazonaws.com", "token.actions.githubusercontent.com:sub": "repo:bestorbust@155546102/team-data-hub@1496490044:ref:refs/heads/main"}}}]}
        roles = self.aws("iam", "list-roles")["Roles"]
        if not any(item["RoleName"] == name for item in roles):
            self.aws("iam", "create-role", payload={"RoleName": name, "AssumeRolePolicyDocument": json.dumps(trust)})
        else:
            self.aws("iam", "update-assume-role-policy", payload={"RoleName": name, "PolicyDocument": json.dumps(trust)})
        policy = {"Version": "2012-10-17", "Statement": [
            {"Effect": "Allow", "Action": "ecr:GetAuthorizationToken", "Resource": "*"},
            {"Effect": "Allow", "Action": ["ecr:BatchCheckLayerAvailability", "ecr:GetDownloadUrlForLayer", "ecr:BatchGetImage", "ecr:InitiateLayerUpload", "ecr:UploadLayerPart", "ecr:CompleteLayerUpload", "ecr:PutImage"], "Resource": f"arn:aws:ecr:{self.region}:{self.account}:repository/datahub"},
            {"Effect": "Allow", "Action": ["lambda:UpdateFunctionCode", "lambda:GetFunction", "lambda:GetFunctionConfiguration"], "Resource": [f"arn:aws:lambda:{self.region}:{self.account}:function:{function}" for function in FUNCTIONS]},
        ]}
        self.aws("iam", "put-role-policy", payload={"RoleName": name, "PolicyName": "ReleaseDataHubImage", "PolicyDocument": json.dumps(policy)})
        print("GitHub main branch deployment role configured")

    def budget(self):
        name = "DataHub-monthly-INR100-target"
        budgets = self.aws("budgets", "describe-budgets", "--account-id", self.account).get("Budgets", [])
        if any(item["BudgetName"] == name for item in budgets):
            print("Budget already configured")
            return
        self.aws("budgets", "create-budget", payload={"AccountId": self.account,
            "Budget": {"BudgetName": name, "BudgetType": "COST", "TimeUnit": "MONTHLY", "BudgetLimit": {"Amount": "0.75", "Unit": "USD"}, "CostTypes": {"IncludeCredit": False, "IncludeRefund": False}},
            "NotificationsWithSubscribers": [{"Notification": {"NotificationType": "ACTUAL", "ComparisonOperator": "GREATER_THAN", "ThresholdType": "PERCENTAGE", "Threshold": threshold}, "Subscribers": [{"SubscriptionType": "EMAIL", "Address": "priyadarshinip658@gmail.com"}]} for threshold in (50, 80, 100)]})
        print("USD0.75 monthly alert configured with credit exclusions and three email thresholds")


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("action", choices=("setup", "google", "publish", "deploy", "url", "schedule", "budget", "github", "update_code"))
    parser.add_argument("--profile", default="datahub-deploy")
    parser.add_argument("--region", default="ap-southeast-2")
    parser.add_argument("--tag")
    args = parser.parse_args()
    deployment = Deployment(args.profile, args.region)
    if args.action in {"publish", "deploy", "update_code"}:
        if not args.tag:
            parser.error("--tag is required for image publishing and deployment")
        getattr(deployment, args.action)(args.tag)
    else:
        getattr(deployment, args.action)()


if __name__ == "__main__":
    main()
