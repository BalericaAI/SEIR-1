#!/usr/bin/env python3
"""
1-5GatesChecker.py

SEIR Foundations - Balerica Bank Cross-Cloud IAM
Read-only verifier for Gates 01-05.

Checks:
  Gate 01 - AWS Managed Microsoft AD
  Gate 02 - BALBANK-APP01 domain join / IAM / SSM / Windows trust
  Gate 03 - AWS Organizations + IAM Identity Center organization instance
  Gate 04 - Microsoft Entra AWS IAM Identity Center enterprise application
  Gate 05 - SAML readiness, matching test identity, and best-effort sign-in evidence

Design:
  * Python standard library only.
  * Uses installed AWS CLI and Azure CLI.
  * Does not create, update, or delete cloud resources.
  * Optional Windows verification uses AWS Systems Manager SendCommand only to
    execute read-only PowerShell queries on BALBANK-APP01.
  * Produces PASS / FAIL / ERROR / MANUAL results and a JSON report.

Examples:

  python 1-5GatesChecker.py

  python 1-5GatesChecker.py \
      --user-upn chewbacca@balerica-ai.org

  python 1-5GatesChecker.py \
      --aws-region us-east-1 \
      --sso-region us-east-1 \
      --directory-name corp.balericabank.com \
      --instance-tag BALBANK-APP01 \
      --role-name BalericaLegacyBankEC2Role \
      --user-upn chewbacca@balerica-ai.org

  python 1-5GatesChecker.py --skip-remote-windows

Exit codes:
  0 = no FAIL or ERROR results
  2 = one or more FAIL or ERROR results
"""

from __future__ import annotations

import argparse
import datetime as dt
import json
import os
import shutil
import subprocess
import sys
import time
import urllib.parse
from collections import Counter
from pathlib import Path
from typing import Any, Dict, List, Optional, Tuple


PASS = "PASS"
FAIL = "FAIL"
ERROR = "ERROR"
MANUAL = "MANUAL"


class Checker:
    def __init__(self, args: argparse.Namespace) -> None:
        self.args = args
        self.results: List[Dict[str, Any]] = []

        self.account_id: Optional[str] = None
        self.directory: Optional[Dict[str, Any]] = None
        self.directory_id: Optional[str] = None
        self.directory_vpc: Optional[str] = None
        self.directory_dns: List[str] = []

        self.instance: Optional[Dict[str, Any]] = None
        self.instance_id: Optional[str] = None

        self.org: Optional[Dict[str, Any]] = None
        self.management_account_id: Optional[str] = None

        self.sso_instance: Optional[Dict[str, Any]] = None
        self.sso_instance_arn: Optional[str] = None
        self.identity_store_id: Optional[str] = None

        self.entra_sp: Optional[Dict[str, Any]] = None
        self.entra_sp_id: Optional[str] = None
        self.entra_app_id: Optional[str] = None
        self.entra_user: Optional[Dict[str, Any]] = None

    def add(self, gate: int, check: str, status: str, detail: str,
            evidence: Optional[Any] = None) -> None:
        item: Dict[str, Any] = {
            "gate": gate,
            "check": check,
            "status": status,
            "detail": detail,
        }
        if evidence is not None:
            item["evidence"] = evidence
        self.results.append(item)

        label = f"[GATE {gate:02d}] {status:<6} {check}"
        print(label)
        print(f"           {detail}")

    def command(self, cmd: List[str], timeout: Optional[int] = None
                ) -> Tuple[int, str, str]:
        timeout = timeout or self.args.timeout
        try:
            proc = subprocess.run(
                cmd,
                text=True,
                capture_output=True,
                timeout=timeout,
                check=False,
                env={**os.environ, "AWS_PAGER": ""},
            )
            return proc.returncode, proc.stdout.strip(), proc.stderr.strip()
        except FileNotFoundError:
            return 127, "", f"Command not found: {cmd[0]}"
        except subprocess.TimeoutExpired:
            return 124, "", f"Command timed out after {timeout}s: {' '.join(cmd)}"
        except Exception as exc:
            return 125, "", f"{type(exc).__name__}: {exc}"

    def json_command(self, cmd: List[str], timeout: Optional[int] = None
                     ) -> Tuple[bool, Optional[Any], str]:
        rc, out, err = self.command(cmd, timeout=timeout)
        if rc != 0:
            return False, None, err or out or f"exit code {rc}"
        try:
            return True, json.loads(out or "{}"), ""
        except json.JSONDecodeError as exc:
            return False, None, f"Invalid JSON output: {exc}; raw={out[:500]}"

    def aws_json(self, args: List[str], region: Optional[str] = None,
                 timeout: Optional[int] = None
                 ) -> Tuple[bool, Optional[Any], str]:
        cmd = ["aws", *args]
        if region:
            cmd += ["--region", region]
        cmd += ["--output", "json", "--no-cli-pager"]
        return self.json_command(cmd, timeout=timeout)

    def az_json(self, args: List[str], timeout: Optional[int] = None
                ) -> Tuple[bool, Optional[Any], str]:
        cmd = ["az", *args, "--output", "json"]
        return self.json_command(cmd, timeout=timeout)

    def az_rest(self, uri: str, timeout: Optional[int] = None
                ) -> Tuple[bool, Optional[Any], str]:
        return self.az_json(
            ["rest", "--method", "GET", "--uri", uri],
            timeout=timeout,
        )

    # ------------------------------------------------------------------
    # Gate 01
    # ------------------------------------------------------------------

    def gate01(self) -> None:
        print("\n=== GATE 01: AWS MANAGED MICROSOFT AD ===")

        if not shutil.which("aws"):
            self.add(1, "AWS CLI installed", ERROR,
                     "aws executable was not found in PATH.")
            return
        self.add(1, "AWS CLI installed", PASS, shutil.which("aws") or "aws")

        ok, data, err = self.aws_json(["sts", "get-caller-identity"])
        if not ok:
            self.add(1, "AWS authentication", ERROR,
                     f"aws sts get-caller-identity failed: {err}")
            return

        self.account_id = str(data.get("Account", ""))
        self.add(
            1,
            "AWS authentication",
            PASS if self.account_id else FAIL,
            f"Authenticated to AWS account {self.account_id or 'UNKNOWN'}",
            evidence={"Account": self.account_id, "Arn": data.get("Arn")},
        )

        ok, data, err = self.aws_json(
            ["ds", "describe-directories"],
            region=self.args.aws_region,
        )
        if not ok:
            self.add(1, "Directory Service query", ERROR, err)
            return

        matches = [
            d for d in data.get("DirectoryDescriptions", [])
            if str(d.get("Name", "")).lower() == self.args.directory_name.lower()
        ]
        if not matches:
            self.add(
                1,
                "Managed Microsoft AD exists",
                FAIL,
                f"No directory named {self.args.directory_name!r} found in "
                f"{self.args.aws_region}.",
            )
            return

        self.directory = matches[0]
        self.directory_id = self.directory.get("DirectoryId")
        self.directory_vpc = (
            self.directory.get("VpcSettings", {}) or {}
        ).get("VpcId")
        self.directory_dns = list(self.directory.get("DnsIpAddrs", []) or [])

        self.add(
            1,
            "Managed Microsoft AD exists",
            PASS,
            f"{self.args.directory_name} -> {self.directory_id}",
            evidence={
                "DirectoryId": self.directory_id,
                "Name": self.directory.get("Name"),
                "ShortName": self.directory.get("ShortName"),
            },
        )

        stage = str(self.directory.get("Stage", ""))
        self.add(
            1,
            "Directory status",
            PASS if stage == "Active" else FAIL,
            f"Stage={stage!r}; expected 'Active'.",
        )

        edition = str(self.directory.get("Edition", ""))
        expected_edition = self.args.directory_edition
        self.add(
            1,
            "Directory edition",
            PASS if edition.lower() == expected_edition.lower() else FAIL,
            f"Edition={edition!r}; expected {expected_edition!r}.",
        )

        vpc_settings = self.directory.get("VpcSettings", {}) or {}
        subnets = list(vpc_settings.get("SubnetIds", []) or [])
        azs = list(vpc_settings.get("AvailabilityZones", []) or [])

        self.add(
            1,
            "Directory VPC recorded",
            PASS if self.directory_vpc else FAIL,
            f"VpcId={self.directory_vpc!r}",
        )

        self.add(
            1,
            "Two directory subnets",
            PASS if len(subnets) >= 2 else FAIL,
            f"Subnets={subnets}",
        )

        self.add(
            1,
            "Two distinct Availability Zones",
            PASS if len(set(azs)) >= 2 else FAIL,
            f"AvailabilityZones={azs}",
        )

        self.add(
            1,
            "Two directory DNS addresses",
            PASS if len(self.directory_dns) >= 2 else FAIL,
            f"DnsIpAddrs={self.directory_dns}",
        )

        if self.directory_vpc:
            ok, vpc_data, err = self.aws_json(
                ["ec2", "describe-vpcs", "--vpc-ids", self.directory_vpc],
                region=self.args.aws_region,
            )
            if ok and vpc_data.get("Vpcs"):
                tenancy = vpc_data["Vpcs"][0].get("InstanceTenancy")
                cidr = vpc_data["Vpcs"][0].get("CidrBlock")
                self.add(
                    1,
                    "Directory VPC default tenancy",
                    PASS if tenancy == "default" else FAIL,
                    f"InstanceTenancy={tenancy!r}, CIDR={cidr!r}",
                )
            else:
                self.add(1, "Directory VPC default tenancy", ERROR, err)

    # ------------------------------------------------------------------
    # Gate 02
    # ------------------------------------------------------------------

    def gate02(self) -> None:
        print("\n=== GATE 02: BALBANK-APP01 DOMAIN JOIN ===")

        if not self.account_id:
            self.add(2, "AWS prerequisite", ERROR,
                     "Gate 01 AWS authentication did not succeed.")
            return

        ok, role_data, err = self.aws_json(
            ["iam", "get-role", "--role-name", self.args.role_name]
        )
        if not ok:
            self.add(2, "Balerica EC2 IAM role exists", ERROR, err)
        else:
            self.add(
                2,
                "Balerica EC2 IAM role exists",
                PASS,
                f"Role={self.args.role_name}",
                evidence={"Arn": (role_data.get("Role") or {}).get("Arn")},
            )

        ok, pol_data, err = self.aws_json(
            ["iam", "list-attached-role-policies",
             "--role-name", self.args.role_name]
        )
        if not ok:
            self.add(2, "Required SSM IAM policies", ERROR, err)
        else:
            names = {
                x.get("PolicyName")
                for x in pol_data.get("AttachedPolicies", [])
            }
            required = {
                "AmazonSSMManagedInstanceCore",
                "AmazonSSMDirectoryServiceAccess",
            }
            missing = sorted(required - names)
            self.add(
                2,
                "Required SSM IAM policies",
                PASS if not missing else FAIL,
                "Both required managed policies are attached."
                if not missing
                else f"Missing: {missing}",
                evidence={"AttachedPolicyNames": sorted(x for x in names if x)},
            )

        ok, ec2_data, err = self.aws_json(
            [
                "ec2", "describe-instances",
                "--filters",
                f"Name=tag:Name,Values={self.args.instance_tag}",
                "Name=instance-state-name,Values=pending,running,stopping,stopped",
            ],
            region=self.args.aws_region,
        )
        if not ok:
            self.add(2, "BALBANK-APP01 query", ERROR, err)
            return

        instances = []
        for reservation in ec2_data.get("Reservations", []):
            instances.extend(reservation.get("Instances", []))

        if not instances:
            self.add(
                2,
                "BALBANK-APP01 exists",
                FAIL,
                f"No non-terminated EC2 instance tagged Name={self.args.instance_tag!r}.",
            )
            return

        running = [
            i for i in instances
            if (i.get("State") or {}).get("Name") == "running"
        ]
        self.instance = running[0] if running else instances[0]
        self.instance_id = self.instance.get("InstanceId")
        state = (self.instance.get("State") or {}).get("Name")

        self.add(
            2,
            "BALBANK-APP01 exists",
            PASS,
            f"InstanceId={self.instance_id}, State={state}",
        )
        self.add(
            2,
            "BALBANK-APP01 running",
            PASS if state == "running" else FAIL,
            f"State={state!r}; expected 'running'.",
        )

        instance_vpc = self.instance.get("VpcId")
        if self.directory_vpc:
            self.add(
                2,
                "Instance VPC matches directory VPC",
                PASS if instance_vpc == self.directory_vpc else FAIL,
                f"InstanceVpc={instance_vpc}, DirectoryVpc={self.directory_vpc}",
            )
        else:
            self.add(
                2,
                "Instance VPC matches directory VPC",
                MANUAL,
                f"InstanceVpc={instance_vpc}; directory VPC was unavailable.",
            )

        profile = self.instance.get("IamInstanceProfile") or {}
        profile_arn = profile.get("Arn")
        if not profile_arn:
            self.add(2, "EC2 instance profile attached", FAIL,
                     "IamInstanceProfile is empty.")
        else:
            self.add(2, "EC2 instance profile attached", PASS, profile_arn)
            profile_name = profile_arn.rsplit("/", 1)[-1]
            ok, p_data, err = self.aws_json(
                ["iam", "get-instance-profile",
                 "--instance-profile-name", profile_name]
            )
            if not ok:
                self.add(2, "Instance profile contains expected role", ERROR, err)
            else:
                roles = [
                    r.get("RoleName")
                    for r in (p_data.get("InstanceProfile") or {}).get("Roles", [])
                ]
                self.add(
                    2,
                    "Instance profile contains expected role",
                    PASS if self.args.role_name in roles else FAIL,
                    f"Profile={profile_name}, Roles={roles}",
                )

        if not self.instance_id:
            self.add(2, "SSM managed-node status", ERROR,
                     "Instance ID is unavailable.")
            return

        ok, ssm_data, err = self.aws_json(
            [
                "ssm", "describe-instance-information",
                "--filters", f"Key=InstanceIds,Values={self.instance_id}",
            ],
            region=self.args.aws_region,
        )
        if not ok:
            self.add(2, "SSM managed-node status", ERROR, err)
            return

        info = ssm_data.get("InstanceInformationList", [])
        if not info:
            self.add(2, "SSM managed-node status", FAIL,
                     "Instance is not present in Systems Manager.")
            return

        ping = info[0].get("PingStatus")
        self.add(
            2,
            "SSM managed-node status",
            PASS if ping == "Online" else FAIL,
            f"PingStatus={ping!r}",
            evidence={
                "AgentVersion": info[0].get("AgentVersion"),
                "PlatformName": info[0].get("PlatformName"),
            },
        )

        if self.args.skip_remote_windows:
            self.add(
                2,
                "Windows domain/trust verification",
                MANUAL,
                "--skip-remote-windows was supplied. Verify Domain, "
                "PartOfDomain, secure channel, and nltest manually.",
            )
            return

        if ping != "Online":
            self.add(
                2,
                "Windows domain/trust verification",
                MANUAL,
                "SSM is not Online, so remote read-only Windows verification "
                "cannot be performed.",
            )
            return

        self.remote_windows_checks()

    def remote_windows_checks(self) -> None:
        assert self.instance_id

        ps_commands = [
            "$ErrorActionPreference='Continue'",
            "$cs=Get-CimInstance Win32_ComputerSystem",
            'Write-Output ("DOMAIN=" + $cs.Domain)',
            'Write-Output ("PARTOFDOMAIN=" + $cs.PartOfDomain)',
            'Write-Output ("SECURECHANNEL=" + (Test-ComputerSecureChannel))',
            f'$nl=(nltest /dsgetdc:{self.args.directory_name} 2>&1 | Out-String)',
            'Write-Output "NLTEST_BEGIN"',
            "Write-Output $nl",
            'Write-Output "NLTEST_END"',
        ]
        parameters = json.dumps({"commands": ps_commands})

        ok, send, err = self.aws_json(
            [
                "ssm", "send-command",
                "--instance-ids", self.instance_id,
                "--document-name", "AWS-RunPowerShellScript",
                "--comment", "SEIR Gates 1-5 read-only verification",
                "--parameters", parameters,
            ],
            region=self.args.aws_region,
            timeout=max(self.args.timeout, 30),
        )
        if not ok:
            self.add(
                2,
                "Windows domain/trust verification",
                ERROR,
                f"Unable to run read-only SSM verification: {err}",
            )
            return

        command_id = ((send.get("Command") or {}).get("CommandId"))
        if not command_id:
            self.add(2, "Windows domain/trust verification", ERROR,
                     "SSM SendCommand returned no CommandId.")
            return

        deadline = time.time() + max(30, self.args.remote_timeout)
        invocation = None
        last_err = ""
        while time.time() < deadline:
            ok, inv, err = self.aws_json(
                [
                    "ssm", "get-command-invocation",
                    "--command-id", command_id,
                    "--instance-id", self.instance_id,
                ],
                region=self.args.aws_region,
                timeout=self.args.timeout,
            )
            if ok:
                invocation = inv
                status = inv.get("Status")
                if status in {
                    "Success", "Cancelled", "TimedOut", "Failed",
                    "Cancelling",
                }:
                    break
            else:
                last_err = err
            time.sleep(1.5)

        if not invocation:
            self.add(
                2,
                "Windows domain/trust verification",
                ERROR,
                f"No completed SSM invocation before timeout. {last_err}".strip(),
            )
            return

        status = invocation.get("Status")
        stdout = invocation.get("StandardOutputContent", "") or ""
        stderr = invocation.get("StandardErrorContent", "") or ""

        if status != "Success":
            self.add(
                2,
                "Windows domain/trust verification",
                ERROR,
                f"SSM verification status={status}; stderr={stderr[:500]}",
            )
            return

        kv: Dict[str, str] = {}
        for line in stdout.splitlines():
            if "=" in line and not line.startswith("DC:"):
                key, value = line.split("=", 1)
                if key in {"DOMAIN", "PARTOFDOMAIN", "SECURECHANNEL"}:
                    kv[key] = value.strip()

        domain = kv.get("DOMAIN", "")
        part = kv.get("PARTOFDOMAIN", "")
        secure = kv.get("SECURECHANNEL", "")

        self.add(
            2,
            "Windows domain membership",
            PASS if domain.lower() == self.args.directory_name.lower()
            and part.lower() == "true" else FAIL,
            f"Domain={domain!r}, PartOfDomain={part!r}",
        )
        self.add(
            2,
            "Windows secure channel",
            PASS if secure.lower() == "true" else FAIL,
            f"Test-ComputerSecureChannel={secure!r}",
        )

        nltest_ok = (
            "NLTEST_BEGIN" in stdout
            and "NLTEST_END" in stdout
            and (
                "DC:" in stdout
                or "Domain Controller" in stdout
                or "The command completed successfully" in stdout
            )
        )
        self.add(
            2,
            "Domain controller discovery",
            PASS if nltest_ok else FAIL,
            "nltest located a domain controller."
            if nltest_ok
            else "nltest output did not show successful DC discovery.",
            evidence={"SSMCommandId": command_id},
        )

    # ------------------------------------------------------------------
    # Gate 03
    # ------------------------------------------------------------------

    def gate03(self) -> None:
        print("\n=== GATE 03: AWS IAM IDENTITY CENTER ===")

        ok, data, err = self.aws_json(["organizations", "describe-organization"])
        if not ok:
            self.add(3, "AWS Organizations exists", ERROR, err)
            return

        self.org = data.get("Organization") or {}
        org_id = self.org.get("Id")
        feature_set = self.org.get("FeatureSet")
        self.management_account_id = (
            self.org.get("ManagementAccountId")
            or self.org.get("MasterAccountId")
        )

        self.add(
            3,
            "AWS Organizations exists",
            PASS if org_id else FAIL,
            f"OrganizationId={org_id!r}",
        )
        self.add(
            3,
            "Organizations all features",
            PASS if feature_set == "ALL" else FAIL,
            f"FeatureSet={feature_set!r}; expected 'ALL'.",
        )

        if self.account_id and self.management_account_id:
            if self.account_id == self.management_account_id:
                self.add(
                    3,
                    "Management-account context",
                    PASS,
                    f"Current account is the management account "
                    f"({self.management_account_id}).",
                )
            else:
                self.add(
                    3,
                    "Management-account context",
                    MANUAL,
                    f"Current account {self.account_id} differs from management "
                    f"account {self.management_account_id}. This is valid only "
                    "if IAM Identity Center administration has been delegated.",
                )

        # Newer CLIs support --region-scope ALL_REGIONS. Fall back gracefully.
        ok, data, err = self.aws_json(
            ["sso-admin", "list-instances", "--region-scope", "ALL_REGIONS"],
            region=self.args.sso_region,
        )
        if not ok:
            ok, data, err = self.aws_json(
                ["sso-admin", "list-instances"],
                region=self.args.sso_region,
            )

        if not ok:
            self.add(3, "IAM Identity Center instance query", ERROR, err)
            return

        instances = data.get("Instances", [])
        org_instances = [
            x for x in instances
            if "/ssoins-" in str(x.get("InstanceArn", ""))
        ]
        if not org_instances:
            self.add(
                3,
                "Organization IAM Identity Center instance",
                FAIL,
                "No organization instance (ARN containing /ssoins-) was found.",
            )
            return

        # Prefer the expected primary region, otherwise first org instance.
        matches = [
            x for x in org_instances
            if x.get("PrimaryRegion") == self.args.sso_region
        ]
        self.sso_instance = matches[0] if matches else org_instances[0]
        self.sso_instance_arn = self.sso_instance.get("InstanceArn")
        self.identity_store_id = self.sso_instance.get("IdentityStoreId")

        self.add(
            3,
            "Organization IAM Identity Center instance",
            PASS,
            f"InstanceArn={self.sso_instance_arn}",
        )

        status = self.sso_instance.get("Status")
        self.add(
            3,
            "IAM Identity Center status",
            PASS if status == "ACTIVE" else FAIL,
            f"Status={status!r}; expected 'ACTIVE'.",
        )

        primary = self.sso_instance.get("PrimaryRegion")
        self.add(
            3,
            "IAM Identity Center primary region",
            PASS if primary == self.args.sso_region else FAIL,
            f"PrimaryRegion={primary!r}; expected {self.args.sso_region!r}.",
        )

        owner = self.sso_instance.get("OwnerAccountId")
        if self.management_account_id:
            self.add(
                3,
                "Identity Center owner is management account",
                PASS if owner == self.management_account_id else FAIL,
                f"OwnerAccountId={owner}, "
                f"ManagementAccountId={self.management_account_id}",
            )

        self.add(
            3,
            "Identity Store ID",
            PASS if self.identity_store_id else FAIL,
            f"IdentityStoreId={self.identity_store_id!r}",
        )

        if self.sso_instance_arn:
            ok, ps_data, err = self.aws_json(
                [
                    "sso-admin", "list-permission-sets",
                    "--instance-arn", self.sso_instance_arn,
                ],
                region=self.args.sso_region,
            )
            if ok:
                count = len(ps_data.get("PermissionSets", []))
                self.add(
                    3,
                    "Permission-set API available",
                    PASS,
                    f"Permission-set API succeeded; {count} set(s) currently exist.",
                )
            else:
                self.add(3, "Permission-set API available", ERROR, err)

        self.add(
            3,
            "AWS access portal URL",
            MANUAL,
            "Verify the AWS access portal URL in IAM Identity Center > Dashboard/Settings.",
        )

    # ------------------------------------------------------------------
    # Gate 04
    # ------------------------------------------------------------------

    def gate04(self) -> None:
        print("\n=== GATE 04: ENTRA ENTERPRISE APPLICATION ===")

        if not shutil.which("az"):
            self.add(4, "Azure CLI installed", ERROR,
                     "az executable was not found in PATH.")
            return
        self.add(4, "Azure CLI installed", PASS, shutil.which("az") or "az")

        ok, account, err = self.az_json(["account", "show"])
        if not ok:
            self.add(4, "Azure/Entra authentication", ERROR,
                     f"az account show failed: {err}")
            return

        tenant_id = account.get("tenantId")
        user_name = (account.get("user") or {}).get("name")
        self.add(
            4,
            "Azure/Entra authentication",
            PASS if tenant_id else FAIL,
            f"TenantId={tenant_id!r}, User={user_name!r}",
        )

        ok, sps, err = self.az_json(
            ["ad", "sp", "list", "--display-name", self.args.entra_app_name]
        )
        if not ok:
            self.add(4, "Entra enterprise application query", ERROR, err)
            return

        exact = [
            x for x in sps
            if str(x.get("displayName", "")) == self.args.entra_app_name
        ]
        if not exact:
            self.add(
                4,
                "AWS IAM Identity Center enterprise application",
                FAIL,
                f"No service principal named {self.args.entra_app_name!r} found.",
            )
            return

        if len(exact) > 1:
            self.add(
                4,
                "Duplicate enterprise application names",
                MANUAL,
                f"Found {len(exact)} exact-name service principals. "
                "Identify the intended lab object before making changes.",
                evidence=[{"id": x.get("id"), "appId": x.get("appId")} for x in exact],
            )

        self.entra_sp = exact[0]
        self.entra_sp_id = self.entra_sp.get("id")
        self.entra_app_id = self.entra_sp.get("appId")

        self.add(
            4,
            "AWS IAM Identity Center enterprise application",
            PASS,
            f"ObjectId={self.entra_sp_id}, AppId={self.entra_app_id}",
        )

        if not self.entra_sp_id:
            self.add(4, "Enterprise application Graph details", ERROR,
                     "Service principal object ID is unavailable.")
            return

        select = urllib.parse.quote(
            "displayName,id,appId,accountEnabled,preferredSingleSignOnMode,"
            "appRoleAssignmentRequired,replyUrls,servicePrincipalNames",
            safe=",",
        )
        uri = (
            f"https://graph.microsoft.com/v1.0/servicePrincipals/"
            f"{self.entra_sp_id}?$select={select}"
        )
        ok, sp, err = self.az_rest(uri)
        if not ok:
            self.add(
                4,
                "Enterprise application Graph details",
                MANUAL,
                "Microsoft Graph read failed. Verify the enterprise application "
                f"in the Entra portal. Error: {err}",
            )
            return

        self.entra_sp.update(sp)

        enabled = sp.get("accountEnabled")
        self.add(
            4,
            "Enterprise application enabled",
            PASS if enabled is True else FAIL,
            f"accountEnabled={enabled!r}",
        )

        mode = sp.get("preferredSingleSignOnMode")
        if mode == "saml":
            self.add(4, "Enterprise application SSO mode", PASS,
                     "preferredSingleSignOnMode='saml'.")
        elif mode is None:
            self.add(
                4,
                "Enterprise application SSO mode",
                MANUAL,
                "preferredSingleSignOnMode is null. Microsoft documents that this "
                "can occur for some SAML applications; verify SAML in the portal.",
            )
        else:
            self.add(
                4,
                "Enterprise application SSO mode",
                FAIL,
                f"preferredSingleSignOnMode={mode!r}; expected 'saml'.",
            )

        self.add(
            4,
            "SCIM provisioning not required yet",
            MANUAL,
            "Gate 04/05 should not require SCIM. Verify Provisioning is not "
            "treated as a prerequisite until Gate 06.",
        )

    # ------------------------------------------------------------------
    # Gate 05
    # ------------------------------------------------------------------

    def gate05(self) -> None:
        print("\n=== GATE 05: ENTRA -> AWS SAML FEDERATION ===")

        if not self.entra_sp_id:
            self.add(5, "Gate 04 prerequisite", ERROR,
                     "Entra enterprise application was not verified.")
            return

        sp = self.entra_sp or {}
        mode = sp.get("preferredSingleSignOnMode")
        if mode == "saml":
            self.add(5, "Entra SAML mode", PASS,
                     "Enterprise application reports SAML SSO mode.")
        else:
            self.add(
                5,
                "Entra SAML mode",
                MANUAL if mode is None else FAIL,
                f"preferredSingleSignOnMode={mode!r}. Verify SAML mode in Entra.",
            )

        reply_urls = list(sp.get("replyUrls", []) or [])
        identifiers = list(sp.get("servicePrincipalNames", []) or [])

        if reply_urls:
            self.add(
                5,
                "Entra SAML Reply/ACS URL present",
                PASS,
                f"{len(reply_urls)} reply URL(s) exposed by Graph.",
                evidence={"replyUrls": reply_urls},
            )
        else:
            self.add(
                5,
                "Entra SAML Reply/ACS URL present",
                MANUAL,
                "Graph returned no replyUrls. Verify Basic SAML Configuration "
                "in the Entra portal because gallery-app representation can vary.",
            )

        if identifiers:
            self.add(
                5,
                "Entra SAML identifier present",
                PASS,
                f"{len(identifiers)} service principal identifier(s) present.",
                evidence={"servicePrincipalNames": identifiers},
            )
        else:
            self.add(
                5,
                "Entra SAML identifier present",
                MANUAL,
                "Graph returned no servicePrincipalNames. Verify the SAML "
                "Identifier/Entity ID in Entra Basic SAML Configuration.",
            )

        if not self.args.user_upn:
            self.add(
                5,
                "Matching Entra/AWS test identity",
                MANUAL,
                "No --user-upn supplied. Re-run with the Gate 05 Member test UPN "
                "to verify Entra user, app assignment, and IAM Identity Center username.",
            )
        else:
            self.check_gate05_user(self.args.user_upn)

        self.add(
            5,
            "AWS identity source = External identity provider",
            MANUAL,
            "AWS CLI does not expose a simple read-only current identity-source "
            "type in sso-admin. Verify IAM Identity Center > Settings > "
            "Identity source shows 'External identity provider'.",
        )

        self.add(
            5,
            "Provisioning remains manual before Gate 06",
            MANUAL,
            "Verify AWS shows manual provisioning / SCIM is not yet configured.",
        )

        self.check_entra_signin_logs()

        self.add(
            5,
            "SP-initiated SAML authentication",
            MANUAL,
            "Use a fresh private/incognito browser: open the AWS access portal, "
            "authenticate through Entra, and verify the AWS portal loads. "
            "An empty account list is acceptable at Gate 05.",
        )

    def check_gate05_user(self, upn: str) -> None:
        encoded_upn = urllib.parse.quote(upn, safe="")
        select = urllib.parse.quote(
            "id,userPrincipalName,userType,accountEnabled,displayName",
            safe=",",
        )
        uri = (
            f"https://graph.microsoft.com/v1.0/users/"
            f"{encoded_upn}?$select={select}"
        )
        ok, user, err = self.az_rest(uri)
        if not ok:
            self.add(
                5,
                "Entra test user exists",
                ERROR,
                f"Unable to query Entra user {upn!r}: {err}",
            )
            return

        self.entra_user = user
        actual_upn = user.get("userPrincipalName")
        user_type = user.get("userType")
        enabled = user.get("accountEnabled")

        self.add(
            5,
            "Entra test user exists",
            PASS if str(actual_upn).lower() == upn.lower() else FAIL,
            f"UPN={actual_upn!r}",
        )
        self.add(
            5,
            "Entra test user is Member",
            PASS if user_type == "Member" else FAIL,
            f"UserType={user_type!r}; expected 'Member'.",
        )
        self.add(
            5,
            "Entra test user enabled",
            PASS if enabled is True else FAIL,
            f"accountEnabled={enabled!r}",
        )

        user_id = user.get("id")
        if user_id:
            uri = (
                f"https://graph.microsoft.com/v1.0/servicePrincipals/"
                f"{self.entra_sp_id}/appRoleAssignedTo"
            )
            ok, assignments, err = self.az_rest(uri)
            if ok:
                values = assignments.get("value", []) if isinstance(assignments, dict) else []
                assigned = any(x.get("principalId") == user_id for x in values)
                self.add(
                    5,
                    "Test user directly assigned to Entra enterprise app",
                    PASS if assigned else FAIL,
                    "Direct enterprise-app assignment found."
                    if assigned
                    else "No direct app assignment found for this user. "
                         "If the lab intentionally uses group assignment, verify manually.",
                )
            else:
                self.add(
                    5,
                    "Test user assigned to Entra enterprise app",
                    MANUAL,
                    f"Could not query appRoleAssignedTo: {err}",
                )

        if not self.identity_store_id:
            self.add(
                5,
                "Matching IAM Identity Center username",
                ERROR,
                "Identity Store ID is unavailable from Gate 03.",
            )
            return

        alt = json.dumps({
            "UniqueAttribute": {
                "AttributePath": "userName",
                "AttributeValue": upn,
            }
        })
        ok, uid_data, err = self.aws_json(
            [
                "identitystore", "get-user-id",
                "--identity-store-id", self.identity_store_id,
                "--alternate-identifier", alt,
            ],
            region=self.args.sso_region,
        )
        if not ok:
            self.add(
                5,
                "Matching IAM Identity Center username",
                FAIL,
                f"No Identity Store user matched userName={upn!r}: {err}",
            )
            return

        user_id = uid_data.get("UserId")
        ok, desc, err = self.aws_json(
            [
                "identitystore", "describe-user",
                "--identity-store-id", self.identity_store_id,
                "--user-id", user_id,
            ],
            region=self.args.sso_region,
        )
        if not ok:
            self.add(5, "Matching IAM Identity Center username", ERROR, err)
            return

        aws_username = desc.get("UserName")
        self.add(
            5,
            "Matching IAM Identity Center username",
            PASS if aws_username == upn else FAIL,
            f"Entra UPN={upn!r}, IdentityCenter UserName={aws_username!r}",
            evidence={"UserId": user_id},
        )

    def check_entra_signin_logs(self) -> None:
        if not (self.args.user_upn and self.entra_app_id):
            self.add(
                5,
                "Entra sign-in evidence",
                MANUAL,
                "Provide --user-upn and ensure the enterprise app was discovered "
                "to attempt sign-in log verification.",
            )
            return

        app_id = self.entra_app_id
        upn = self.args.user_upn.replace("'", "''")
        # Graph query parameters are URL encoded to avoid shell interpretation.
        filter_text = f"appId eq '{app_id}' and userPrincipalName eq '{upn}'"
        params = urllib.parse.urlencode({
            "$filter": filter_text,
            "$top": "5",
            "$orderby": "createdDateTime desc",
            "$select": (
                "createdDateTime,userPrincipalName,appDisplayName,appId,"
                "status,conditionalAccessStatus"
            ),
        })
        uri = f"https://graph.microsoft.com/v1.0/auditLogs/signIns?{params}"
        ok, logs, err = self.az_rest(uri, timeout=max(self.args.timeout, 30))
        if not ok:
            self.add(
                5,
                "Entra sign-in evidence",
                MANUAL,
                "Could not read Entra sign-in logs (often requires AuditLog.Read.All "
                f"or suitable directory permissions). Error: {err}",
            )
            return

        values = logs.get("value", []) if isinstance(logs, dict) else []
        if not values:
            self.add(
                5,
                "Entra sign-in evidence",
                MANUAL,
                "No matching sign-in event was returned. Perform the Gate 05 SAML "
                "test, then re-run the checker.",
            )
            return

        latest = values[0]
        status = latest.get("status") or {}
        code = status.get("errorCode")
        failure_reason = status.get("failureReason")
        if code == 0:
            self.add(
                5,
                "Entra sign-in evidence",
                PASS,
                f"Latest AWS IAM Identity Center sign-in succeeded at "
                f"{latest.get('createdDateTime')}.",
                evidence={
                    "createdDateTime": latest.get("createdDateTime"),
                    "appDisplayName": latest.get("appDisplayName"),
                    "conditionalAccessStatus": latest.get("conditionalAccessStatus"),
                },
            )
        else:
            self.add(
                5,
                "Entra sign-in evidence",
                FAIL,
                f"Latest matching sign-in errorCode={code}, "
                f"failureReason={failure_reason!r}.",
            )

    # ------------------------------------------------------------------
    # Report
    # ------------------------------------------------------------------

    def write_report(self) -> Path:
        counts = Counter(x["status"] for x in self.results)
        report = {
            "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "script": "1-5GatesChecker.py",
            "configuration": {
                "aws_region": self.args.aws_region,
                "sso_region": self.args.sso_region,
                "directory_name": self.args.directory_name,
                "directory_edition": self.args.directory_edition,
                "instance_tag": self.args.instance_tag,
                "role_name": self.args.role_name,
                "entra_app_name": self.args.entra_app_name,
                "user_upn": self.args.user_upn,
                "remote_windows_checks": not self.args.skip_remote_windows,
            },
            "summary": {
                PASS: counts.get(PASS, 0),
                FAIL: counts.get(FAIL, 0),
                ERROR: counts.get(ERROR, 0),
                MANUAL: counts.get(MANUAL, 0),
            },
            "results": self.results,
        }

        path = Path(self.args.report).expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return path

    def print_summary(self, report_path: Path) -> int:
        counts = Counter(x["status"] for x in self.results)
        print("\n" + "=" * 72)
        print("GATES 01-05 SUMMARY")
        print("=" * 72)
        for status in (PASS, FAIL, ERROR, MANUAL):
            print(f"{status:<7}: {counts.get(status, 0)}")
        print(f"\nJSON report: {report_path}")

        failing = counts.get(FAIL, 0) + counts.get(ERROR, 0)
        if failing:
            print("\nRESULT: NOT READY - resolve FAIL/ERROR items before proceeding.")
            return 2

        if counts.get(MANUAL, 0):
            print("\nRESULT: AUTOMATED CHECKS PASSED - complete MANUAL evidence checks.")
        else:
            print("\nRESULT: GATES 01-05 PASSED.")
        return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description="Read-only verifier for SEIR Balerica Bank Gates 01-05."
    )
    p.add_argument("--aws-region", default="us-east-1")
    p.add_argument("--sso-region", default="us-east-1")
    p.add_argument("--directory-name", default="corp.balericabank.com")
    p.add_argument("--directory-edition", default="Standard")
    p.add_argument("--instance-tag", default="BALBANK-APP01")
    p.add_argument("--role-name", default="BalericaLegacyBankEC2Role")
    p.add_argument("--entra-app-name", default="AWS IAM Identity Center")
    p.add_argument(
        "--user-upn",
        default=None,
        help="Gate 05 Entra Member test UPN, e.g. chewbacca@balerica-ai.org",
    )
    p.add_argument(
        "--skip-remote-windows",
        action="store_true",
        help="Do not use SSM SendCommand for read-only Windows domain/trust checks.",
    )
    p.add_argument(
        "--timeout",
        type=int,
        default=20,
        help="Per CLI command timeout in seconds (default: 20).",
    )
    p.add_argument(
        "--remote-timeout",
        type=int,
        default=60,
        help="Maximum wait for SSM read-only PowerShell verification (default: 60).",
    )
    p.add_argument(
        "--report",
        default="gates_1_5_report.json",
        help="JSON report path (default: gates_1_5_report.json).",
    )
    return p.parse_args()


def main() -> int:
    args = parse_args()

    print("=" * 72)
    print("SEIR FOUNDATIONS - BALERICA BANK - GATES 01-05 CHECKER")
    print("=" * 72)
    print("Read-only cloud verifier. No resources will be created or deleted.")
    if not args.skip_remote_windows:
        print(
            "Gate 02 will use SSM SendCommand only for read-only PowerShell "
            "domain/trust queries."
        )

    checker = Checker(args)
    checker.gate01()
    checker.gate02()
    checker.gate03()
    checker.gate04()
    checker.gate05()

    report_path = checker.write_report()
    return checker.print_summary(report_path)


if __name__ == "__main__":
    sys.exit(main())
