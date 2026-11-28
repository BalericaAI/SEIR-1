#!/usr/bin/env python3
"""
Final_All_Gates_Checker.py

SEIR Foundations - Balerica Bank Cross-Cloud IAM
Master verifier for Gates 01-12.

Coverage:
  Gate 01 - AWS Managed Microsoft AD
  Gate 02 - BALBANK-APP01 domain join / IAM / SSM / Windows trust
  Gate 03 - AWS Organizations + IAM Identity Center organization instance
  Gate 04 - Microsoft Entra AWS IAM Identity Center enterprise application
  Gate 05 - SAML readiness, matching identity, sign-in evidence
  Gate 06 - Entra provisioning/SCIM current-state validation
  Gate 07 - Balerica Entra groups + SCIM group memberships
  Gate 08 - Balerica resource tags + negative control resource
  Gate 09 - BalericaBank-Operator permission set + group account assignment
  Gate 10 - Positive authorization with EC2 --dry-run (optional operator profile)
  Gate 11 - Negative authorization with EC2 --dry-run (optional operator profile)
  Gate 12 - Entra-driven revocation state (enable with --expect-revoked)

Safety:
  * Python standard library only.
  * Uses AWS CLI and Azure CLI.
  * Does not create, update, tag, start, stop, reboot, or delete cloud resources.
  * Gate 02 optionally uses SSM SendCommand only for read-only PowerShell checks.
  * Gate 10/11 use AWS EC2 --dry-run, which checks authorization without changing state.
  * Never requests or prints the SCIM access token.
  * Writes PASS / FAIL / ERROR / MANUAL results plus a JSON report.

Typical pre-revocation run:

  python Final_All_Gates_Checker.py \
      --user-upn chewbacca@balerica-ai.org \
      --operator-profile balerica-operator

Final Gate 12 sign-off run after Entra Operators membership removal + SCIM sync:

  python Final_All_Gates_Checker.py \
      --user-upn chewbacca@balerica-ai.org \
      --expect-revoked

Exit codes:
  0 = no FAIL or ERROR results
  2 = one or more FAIL or ERROR results
"""

from __future__ import annotations

import argparse
import datetime as dt
import fnmatch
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

        # Gates 06-12 state
        self.entra_group_ids: Dict[str, str] = {}
        self.aws_group_ids: Dict[str, str] = {}
        self.test_user_id: Optional[str] = None
        self.aws_test_user_id: Optional[str] = None
        self.balerica_instance_id: Optional[str] = None
        self.control_instance_id: Optional[str] = None
        self.permission_set_arn: Optional[str] = None
        self.operator_assignment_found: bool = False
        self.operator_role_arn: Optional[str] = None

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
                "--comment", "SEIR Balerica Bank Gate 02 read-only verification",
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
    # Shared helpers for Gates 06-12
    # ------------------------------------------------------------------

    def get_entra_group(self, display_name: str) -> Tuple[bool, Optional[Dict[str, Any]], str]:
        ok, groups, err = self.az_json(
            ["ad", "group", "list", "--display-name", display_name]
        )
        if not ok:
            return False, None, err
        exact = [
            g for g in (groups or [])
            if str(g.get("displayName", "")) == display_name
        ]
        if not exact:
            return True, None, ""
        return True, exact[0], ""

    def entra_direct_group_membership(self, group_name: str, member_id: str
                                      ) -> Tuple[Optional[bool], str]:
        ok, data, err = self.az_json(
            ["ad", "group", "member", "check",
             "--group", group_name,
             "--member-id", member_id]
        )
        if not ok:
            return None, err
        if isinstance(data, dict) and "value" in data:
            return bool(data.get("value")), ""
        if isinstance(data, bool):
            return data, ""
        return None, f"Unexpected Azure CLI response: {data!r}"

    def get_aws_user_id(self, username: str) -> Tuple[bool, Optional[str], str]:
        if not self.identity_store_id:
            return False, None, "Identity Store ID is unavailable."
        alt = json.dumps({
            "UniqueAttribute": {
                "AttributePath": "userName",
                "AttributeValue": username,
            }
        })
        ok, data, err = self.aws_json(
            [
                "identitystore", "get-user-id",
                "--identity-store-id", self.identity_store_id,
                "--alternate-identifier", alt,
            ],
            region=self.args.sso_region,
        )
        if not ok:
            return False, None, err
        return True, data.get("UserId"), ""

    def get_aws_group_id(self, display_name: str) -> Tuple[bool, Optional[str], str]:
        if not self.identity_store_id:
            return False, None, "Identity Store ID is unavailable."
        alt = json.dumps({
            "UniqueAttribute": {
                "AttributePath": "displayName",
                "AttributeValue": display_name,
            }
        })
        ok, data, err = self.aws_json(
            [
                "identitystore", "get-group-id",
                "--identity-store-id", self.identity_store_id,
                "--alternate-identifier", alt,
            ],
            region=self.args.sso_region,
        )
        if not ok:
            return False, None, err
        return True, data.get("GroupId"), ""

    def aws_group_contains_user(self, group_id: str, user_id: str
                                ) -> Tuple[Optional[bool], str]:
        if not self.identity_store_id:
            return None, "Identity Store ID is unavailable."
        ok, data, err = self.aws_json(
            [
                "identitystore", "list-group-memberships",
                "--identity-store-id", self.identity_store_id,
                "--group-id", group_id,
            ],
            region=self.args.sso_region,
        )
        if not ok:
            return None, err
        ids = [
            ((m.get("MemberId") or {}).get("UserId"))
            for m in data.get("GroupMemberships", [])
        ]
        return user_id in ids, ""

    def app_assignments(self) -> Tuple[bool, List[Dict[str, Any]], str]:
        if not self.entra_sp_id:
            return False, [], "Enterprise application service principal ID is unavailable."
        uri = (
            f"https://graph.microsoft.com/v1.0/servicePrincipals/"
            f"{self.entra_sp_id}/appRoleAssignedTo?$top=999"
        )
        ok, data, err = self.az_rest(uri)
        if not ok:
            return False, [], err
        return True, list((data or {}).get("value", []) or []), ""

    def lookup_instance(self, tag_name: str) -> Tuple[bool, Optional[Dict[str, Any]], str]:
        ok, data, err = self.aws_json(
            [
                "ec2", "describe-instances",
                "--filters",
                f"Name=tag:Name,Values={tag_name}",
                "Name=instance-state-name,Values=pending,running,stopping,stopped",
            ],
            region=self.args.aws_region,
        )
        if not ok:
            return False, None, err
        items: List[Dict[str, Any]] = []
        for res in data.get("Reservations", []):
            items.extend(res.get("Instances", []))
        if not items:
            return True, None, ""
        return True, items[0], ""

    @staticmethod
    def tags_to_dict(resource: Dict[str, Any]) -> Dict[str, str]:
        return {
            str(t.get("Key")): str(t.get("Value"))
            for t in (resource.get("Tags") or [])
            if t.get("Key") is not None
        }

    @staticmethod
    def _listify(value: Any) -> List[str]:
        if value is None:
            return []
        if isinstance(value, list):
            return [str(x) for x in value]
        return [str(value)]

    @staticmethod
    def _action_allowed_by_pattern(patterns: List[str], target: str) -> bool:
        target_l = target.lower()
        return any(fnmatch.fnmatchcase(target_l, p.lower()) for p in patterns)

    @staticmethod
    def _condition_has_tag(statement: Dict[str, Any], key: str, value: str) -> bool:
        cond = statement.get("Condition") or {}
        for operator, body in cond.items():
            if not isinstance(body, dict):
                continue
            if str(operator).lower() not in {
                "stringequals", "stringequalsifexists", "foranyvalue:stringequals",
                "forallvalues:stringequals"
            }:
                continue
            for k, v in body.items():
                if str(k).lower() == key.lower():
                    vals = v if isinstance(v, list) else [v]
                    return value in [str(x) for x in vals]
        return False

    def _dry_run_ec2(self, profile: str, instance_id: str,
                     operation: str = "start-instances") -> Tuple[Optional[bool], str]:
        cmd = [
            "aws", "ec2", operation,
            "--instance-ids", instance_id,
            "--dry-run",
            "--region", self.args.aws_region,
            "--profile", profile,
            "--no-cli-pager",
        ]
        rc, out, err = self.command(cmd, timeout=max(self.args.timeout, 30))
        msg = f"{out}\n{err}".strip()
        if "DryRunOperation" in msg:
            return True, msg
        if "UnauthorizedOperation" in msg or "AccessDenied" in msg:
            return False, msg
        return None, msg or f"Unexpected exit code {rc}"

    # ------------------------------------------------------------------
    # Gate 06
    # ------------------------------------------------------------------

    def gate06(self) -> None:
        print("\n=== GATE 06: ENTRA -> AWS SCIM PROVISIONING ===")

        if not self.entra_sp_id:
            self.add(6, "Gate 04 prerequisite", ERROR,
                     "Entra enterprise application was not verified.")
            return
        if not self.identity_store_id:
            self.add(6, "Gate 03 prerequisite", ERROR,
                     "IAM Identity Center Identity Store ID is unavailable.")
            return

        uri = (
            f"https://graph.microsoft.com/v1.0/servicePrincipals/"
            f"{self.entra_sp_id}/synchronization/jobs"
        )
        ok, jobs_data, err = self.az_rest(uri, timeout=max(self.args.timeout, 30))
        if not ok:
            self.add(
                6,
                "Entra provisioning job",
                MANUAL,
                "Could not read Microsoft Graph synchronization jobs. This usually "
                "requires Synchronization.Read.All or equivalent permissions. "
                f"Verify Provisioning is configured and running in Entra. Error: {err}",
            )
        else:
            jobs = list((jobs_data or {}).get("value", []) or [])
            if not jobs:
                self.add(6, "Entra provisioning job", FAIL,
                         "No synchronization/provisioning job exists for the AWS enterprise app.")
            else:
                active = []
                evidence = []
                for j in jobs:
                    status_code = str(((j.get("status") or {}).get("code") or ""))
                    schedule_state = str(((j.get("schedule") or {}).get("state") or ""))
                    evidence.append({
                        "id": j.get("id"),
                        "templateId": j.get("templateId"),
                        "statusCode": status_code,
                        "scheduleState": schedule_state,
                    })
                    if status_code.lower() == "active" or schedule_state.lower() == "active":
                        active.append(j)
                self.add(
                    6,
                    "Entra provisioning job",
                    PASS if active else FAIL,
                    f"Found {len(jobs)} provisioning job(s); active={len(active)}.",
                    evidence=evidence,
                )

        # Current-state proof of SCIM: the production Balerica groups should exist
        # in the AWS Identity Store after Gate 07. If Gate 07 has not run yet,
        # this remains MANUAL rather than falsely failing Gate 06.
        production_groups = [
            "AWS_Balerica_ReadOnly",
            "AWS_Balerica_Operators",
            "AWS_Balerica_Admins",
        ]
        found = 0
        external_id_evidence = []
        for group_name in production_groups:
            ok_g, gid, _ = self.get_aws_group_id(group_name)
            if ok_g and gid:
                found += 1
                ok_d, detail, derr = self.aws_json(
                    [
                        "identitystore", "describe-group",
                        "--identity-store-id", self.identity_store_id,
                        "--group-id", gid,
                    ],
                    region=self.args.sso_region,
                )
                if ok_d:
                    external_id_evidence.append({
                        "DisplayName": detail.get("DisplayName"),
                        "GroupId": detail.get("GroupId"),
                        "ExternalIds": detail.get("ExternalIds"),
                    })
        if found:
            self.add(
                6,
                "SCIM-provisioned AWS identity objects",
                PASS,
                f"Found {found} expected Balerica group(s) in the IAM Identity Center identity store.",
                evidence=external_id_evidence,
            )
        else:
            self.add(
                6,
                "SCIM-provisioned AWS identity objects",
                MANUAL,
                "No production Balerica groups exist yet. If Gate 07 has not been run, "
                "verify Gate 06 with the temporary SCIM test user/group and Provision on Demand.",
            )

        self.add(
            6,
            "SCIM endpoint/token handling",
            MANUAL,
            "Verify AWS automatic provisioning is enabled and the SCIM token is stored "
            "securely. The checker intentionally never requests or prints the token.",
        )

    # ------------------------------------------------------------------
    # Gate 07
    # ------------------------------------------------------------------

    def gate07(self) -> None:
        print("\n=== GATE 07: BALERICA ENTRA ACCESS GROUPS ===")

        if not self.args.user_upn:
            self.add(7, "Test user", MANUAL,
                     "Provide --user-upn to verify Operators membership and Gate 12 revocation.")
            return

        # Resolve the Entra test user.
        encoded = urllib.parse.quote(self.args.user_upn, safe="")
        select = urllib.parse.quote("id,userPrincipalName,userType,accountEnabled,displayName", safe=",")
        uri = f"https://graph.microsoft.com/v1.0/users/{encoded}?$select={select}"
        ok, user, err = self.az_rest(uri)
        if not ok:
            self.add(7, "Entra test user", ERROR, err)
            return
        self.test_user_id = user.get("id")
        self.add(
            7,
            "Entra test user",
            PASS if self.test_user_id else FAIL,
            f"UPN={user.get('userPrincipalName')!r}, ObjectId={self.test_user_id!r}",
        )

        group_names = [
            self.args.readonly_group,
            self.args.operator_group,
            self.args.admin_group,
        ]

        for name in group_names:
            ok_g, group, gerr = self.get_entra_group(name)
            if not ok_g:
                self.add(7, f"Entra group {name}", ERROR, gerr)
                continue
            if not group:
                self.add(7, f"Entra group {name}", FAIL, "Group not found in Entra.")
                continue
            gid = group.get("id")
            if gid:
                self.entra_group_ids[name] = gid
            self.add(7, f"Entra group {name}", PASS,
                     f"ObjectId={gid}")

        # Enterprise application group assignments.
        ok_a, assignments, aerr = self.app_assignments()
        if not ok_a:
            self.add(7, "Enterprise app group assignments", MANUAL,
                     f"Could not read appRoleAssignedTo: {aerr}")
        else:
            assigned_ids = {x.get("principalId") for x in assignments}
            for name in group_names:
                gid = self.entra_group_ids.get(name)
                if gid:
                    self.add(
                        7,
                        f"{name} assigned to enterprise app",
                        PASS if gid in assigned_ids else FAIL,
                        "Group assignment found." if gid in assigned_ids else "Group assignment missing.",
                    )

            if self.test_user_id:
                direct = self.test_user_id in assigned_ids
                self.add(
                    7,
                    "Gate 05 direct user assignment removed",
                    FAIL if direct else PASS,
                    "Direct user assignment still exists; use group-based application assignment."
                    if direct else "No direct enterprise-app assignment found for the test user.",
                )

        # AWS-side groups.
        for name in group_names:
            ok_g, gid, gerr = self.get_aws_group_id(name)
            if not ok_g or not gid:
                self.add(7, f"AWS Identity Store group {name}", FAIL,
                         gerr or "Group not found in IAM Identity Center.")
                continue
            self.aws_group_ids[name] = gid
            self.add(7, f"AWS Identity Store group {name}", PASS,
                     f"GroupId={gid}")

        ok_u, aws_uid, uerr = self.get_aws_user_id(self.args.user_upn)
        if not ok_u or not aws_uid:
            self.add(7, "AWS test user", FAIL,
                     uerr or "Matching IAM Identity Center user not found.")
            return
        self.aws_test_user_id = aws_uid
        self.add(7, "AWS test user", PASS, f"UserId={aws_uid}")

        expected_operator_membership = not self.args.expect_revoked

        # Entra direct membership checks.
        if self.test_user_id:
            for name, expected in [
                (self.args.readonly_group, False),
                (self.args.operator_group, expected_operator_membership),
                (self.args.admin_group, False),
            ]:
                state, merr = self.entra_direct_group_membership(name, self.test_user_id)
                if state is None:
                    self.add(7, f"Entra membership {name}", MANUAL, merr)
                else:
                    self.add(
                        7,
                        f"Entra membership {name}",
                        PASS if state == expected else FAIL,
                        f"member={state}, expected={expected}",
                    )

        # AWS membership checks.
        for name, expected in [
            (self.args.readonly_group, False),
            (self.args.operator_group, expected_operator_membership),
            (self.args.admin_group, False),
        ]:
            gid = self.aws_group_ids.get(name)
            if not gid:
                continue
            state, merr = self.aws_group_contains_user(gid, aws_uid)
            if state is None:
                self.add(7, f"AWS membership {name}", ERROR, merr)
            else:
                self.add(
                    7,
                    f"AWS membership {name}",
                    PASS if state == expected else FAIL,
                    f"member={state}, expected={expected}",
                )

    # ------------------------------------------------------------------
    # Gate 08
    # ------------------------------------------------------------------

    def gate08(self) -> None:
        print("\n=== GATE 08: TAG THE BALERICA BANK AWS ESTATE ===")

        ok, inst, err = self.lookup_instance(self.args.instance_tag)
        if not ok:
            self.add(8, "Balerica instance lookup", ERROR, err)
            return
        if not inst:
            self.add(8, "Balerica instance exists", FAIL,
                     f"No instance tagged Name={self.args.instance_tag!r} found.")
            return
        self.balerica_instance_id = inst.get("InstanceId")
        tags = self.tags_to_dict(inst)
        self.add(8, "Balerica instance exists", PASS,
                 f"InstanceId={self.balerica_instance_id}")

        required = {
            "Project": self.args.project_tag,
            "Environment": self.args.environment_tag,
            "Application": self.args.application_tag,
        }
        for key, expected in required.items():
            actual = tags.get(key)
            self.add(
                8,
                f"BALBANK-APP01 tag {key}",
                PASS if actual == expected else FAIL,
                f"actual={actual!r}, expected={expected!r}",
            )

        # Attached EBS volumes should carry the canonical Balerica tags.
        volume_ids = [
            ((x.get("Ebs") or {}).get("VolumeId"))
            for x in (inst.get("BlockDeviceMappings") or [])
            if (x.get("Ebs") or {}).get("VolumeId")
        ]
        if not volume_ids:
            self.add(8, "Balerica EBS volume tags", MANUAL,
                     "No EBS volume IDs were found on the instance.")
        else:
            ok_v, data_v, verr = self.aws_json(
                ["ec2", "describe-volumes", "--volume-ids", *volume_ids],
                region=self.args.aws_region,
            )
            if not ok_v:
                self.add(8, "Balerica EBS volume tags", ERROR, verr)
            else:
                bad = []
                for vol in data_v.get("Volumes", []):
                    vtags = self.tags_to_dict(vol)
                    missing = {
                        k: {"actual": vtags.get(k), "expected": v}
                        for k, v in required.items()
                        if vtags.get(k) != v
                    }
                    if missing:
                        bad.append({"VolumeId": vol.get("VolumeId"), "mismatches": missing})
                self.add(
                    8,
                    "Balerica EBS volume tags",
                    PASS if not bad else FAIL,
                    "All attached EBS volumes carry the canonical Balerica tags."
                    if not bad else f"{len(bad)} volume(s) have missing/mismatched tags.",
                    evidence=bad or {"VolumeIds": volume_ids},
                )

        ok_c, control, cerr = self.lookup_instance(self.args.control_instance_tag)
        if not ok_c:
            self.add(8, "Control instance lookup", ERROR, cerr)
            return
        if not control:
            self.add(8, "Control resource exists", FAIL,
                     f"No instance tagged Name={self.args.control_instance_tag!r} found.")
            return
        self.control_instance_id = control.get("InstanceId")
        ctags = self.tags_to_dict(control)
        self.add(8, "Control resource exists", PASS,
                 f"InstanceId={self.control_instance_id}")
        control_expected = {
            "Project": self.args.control_project_tag,
            "Environment": self.args.environment_tag,
            "Application": self.args.control_application_tag,
        }
        for key, expected in control_expected.items():
            actual = ctags.get(key)
            self.add(
                8,
                f"Control resource tag {key}",
                PASS if actual == expected else FAIL,
                f"actual={actual!r}, expected={expected!r}",
            )

        self.add(
            8,
            "Positive/negative project boundary",
            PASS if tags.get("Project") != ctags.get("Project") else FAIL,
            f"Balerica Project={tags.get('Project')!r}; Control Project={ctags.get('Project')!r}",
        )
        self.add(
            8,
            "Shared-resource ownership review",
            MANUAL,
            "Verify shared VPC/subnet/security-group resources were not falsely tagged as "
            "Project=BalericaBank. This ownership judgment cannot be inferred safely from APIs alone.",
        )

    # ------------------------------------------------------------------
    # Gate 09
    # ------------------------------------------------------------------

    def gate09(self) -> None:
        print("\n=== GATE 09: BALERICABANK-OPERATOR PERMISSION SET ===")

        if not (self.sso_instance_arn and self.identity_store_id and self.account_id):
            self.add(9, "IAM Identity Center prerequisite", ERROR,
                     "Gate 03 state is incomplete.")
            return

        ok, data, err = self.aws_json(
            ["sso-admin", "list-permission-sets", "--instance-arn", self.sso_instance_arn],
            region=self.args.sso_region,
        )
        if not ok:
            self.add(9, "Permission-set query", ERROR, err)
            return

        found = None
        for arn in data.get("PermissionSets", []):
            ok_d, desc, derr = self.aws_json(
                [
                    "sso-admin", "describe-permission-set",
                    "--instance-arn", self.sso_instance_arn,
                    "--permission-set-arn", arn,
                ],
                region=self.args.sso_region,
            )
            if ok_d and ((desc.get("PermissionSet") or {}).get("Name") == self.args.permission_set_name):
                found = desc.get("PermissionSet") or {}
                break
        if not found:
            self.add(9, "BalericaBank-Operator permission set", FAIL,
                     f"Permission set {self.args.permission_set_name!r} was not found.")
            return

        self.permission_set_arn = found.get("PermissionSetArn")
        self.add(9, "BalericaBank-Operator permission set", PASS,
                 f"PermissionSetArn={self.permission_set_arn}")

        duration = found.get("SessionDuration")
        self.add(
            9,
            "Permission-set session duration",
            PASS if duration == self.args.permission_set_duration else FAIL,
            f"SessionDuration={duration!r}, expected={self.args.permission_set_duration!r}",
        )

        ok_p, inline_data, perr = self.aws_json(
            [
                "sso-admin", "get-inline-policy-for-permission-set",
                "--instance-arn", self.sso_instance_arn,
                "--permission-set-arn", self.permission_set_arn,
            ],
            region=self.args.sso_region,
        )
        policy: Optional[Dict[str, Any]] = None
        if not ok_p:
            self.add(9, "Inline policy", ERROR, perr)
        else:
            raw = inline_data.get("InlinePolicy")
            try:
                policy = raw if isinstance(raw, dict) else json.loads(raw or "{}")
                self.add(9, "Inline policy", PASS,
                         "Inline policy retrieved and parsed successfully.")
            except Exception as exc:
                self.add(9, "Inline policy", ERROR,
                         f"Could not parse inline policy: {exc}")

        if policy:
            statements = policy.get("Statement", [])
            if isinstance(statements, dict):
                statements = [statements]
            allow_statements = [
                s for s in statements
                if str(s.get("Effect", "")).lower() == "allow"
            ]

            required_describe = [
                "ec2:DescribeInstances",
                "ec2:DescribeInstanceStatus",
                "ec2:DescribeTags",
            ]
            for action in required_describe:
                granted = any(
                    self._action_allowed_by_pattern(self._listify(s.get("Action")), action)
                    for s in allow_statements
                )
                self.add(9, f"Policy allows {action}", PASS if granted else FAIL,
                         "Allowed." if granted else "Required discovery action is not allowed.")

            for action in [
                "ec2:StartInstances",
                "ec2:StopInstances",
                "ec2:RebootInstances",
            ]:
                matching = []
                for s in allow_statements:
                    actions = self._listify(s.get("Action"))
                    if not self._action_allowed_by_pattern(actions, action):
                        continue
                    has_project = self._condition_has_tag(
                        s, "aws:ResourceTag/Project", self.args.project_tag
                    )
                    has_env = self._condition_has_tag(
                        s, "aws:ResourceTag/Environment", self.args.environment_tag
                    )
                    resources = self._listify(s.get("Resource"))
                    scoped_resource = bool(resources) and not (
                        len(resources) == 1 and resources[0] == "*"
                    )
                    if has_project and has_env and scoped_resource:
                        matching.append(s)
                self.add(
                    9,
                    f"Tag-scoped {action}",
                    PASS if matching else FAIL,
                    "Allowed only through a resource-scoped statement with both "
                    "Project=BalericaBank and Environment=SEIR conditions."
                    if matching else "No correctly tag-scoped Allow statement found.",
                )

            prohibited = [
                "ec2:TerminateInstances",
                "ec2:CreateTags",
                "ec2:DeleteTags",
                "iam:CreateRole",
                "sso-admin:CreatePermissionSet",
                "organizations:CreateAccount",
            ]
            for action in prohibited:
                granted = any(
                    self._action_allowed_by_pattern(self._listify(s.get("Action")), action)
                    for s in allow_statements
                )
                self.add(
                    9,
                    f"Policy does not allow {action}",
                    FAIL if granted else PASS,
                    "An Allow statement covers this prohibited action."
                    if granted else "No Allow statement covers this prohibited action.",
                )

        ok_m, managed, merr = self.aws_json(
            [
                "sso-admin", "list-managed-policies-in-permission-set",
                "--instance-arn", self.sso_instance_arn,
                "--permission-set-arn", self.permission_set_arn,
            ],
            region=self.args.sso_region,
        )
        if not ok_m:
            self.add(9, "Managed-policy attachments", ERROR, merr)
        else:
            attached = managed.get("AttachedManagedPolicies", [])
            admin = [x for x in attached if x.get("Name") == "AdministratorAccess"]
            self.add(
                9,
                "AdministratorAccess not attached",
                FAIL if admin else PASS,
                "AdministratorAccess is attached." if admin else "AdministratorAccess is not attached.",
                evidence=attached,
            )

        operator_gid = self.aws_group_ids.get(self.args.operator_group)
        if not operator_gid:
            ok_g, operator_gid, gerr = self.get_aws_group_id(self.args.operator_group)
            if not ok_g or not operator_gid:
                self.add(9, "Operators group for account assignment", ERROR,
                         gerr or "Operators group not found.")
                return
            self.aws_group_ids[self.args.operator_group] = operator_gid

        ok_a, assignments, aerr = self.aws_json(
            [
                "sso-admin", "list-account-assignments",
                "--instance-arn", self.sso_instance_arn,
                "--account-id", self.account_id,
                "--permission-set-arn", self.permission_set_arn,
            ],
            region=self.args.sso_region,
        )
        if not ok_a:
            self.add(9, "Operators account assignment", ERROR, aerr)
        else:
            matches = [
                x for x in assignments.get("AccountAssignments", [])
                if x.get("PrincipalType") == "GROUP"
                and x.get("PrincipalId") == operator_gid
            ]
            self.operator_assignment_found = bool(matches)
            self.add(
                9,
                "Operators account assignment",
                PASS if matches else FAIL,
                "AWS_Balerica_Operators is assigned to BalericaBank-Operator in the target account."
                if matches else "Expected group-based account assignment was not found.",
                evidence=matches,
            )

        ok_pr, provisioned, prerr = self.aws_json(
            [
                "sso-admin", "list-permission-sets-provisioned-to-account",
                "--instance-arn", self.sso_instance_arn,
                "--account-id", self.account_id,
            ],
            region=self.args.sso_region,
        )
        if not ok_pr:
            self.add(9, "Permission set provisioned to account", ERROR, prerr)
        else:
            arns = set(provisioned.get("PermissionSets", []))
            self.add(
                9,
                "Permission set provisioned to account",
                PASS if self.permission_set_arn in arns else FAIL,
                "Permission set is provisioned to the target account."
                if self.permission_set_arn in arns else "Permission set is not provisioned to the target account.",
            )

        ok_r, roles, rerr = self.aws_json(["iam", "list-roles"])
        if not ok_r:
            self.add(9, "AWSReservedSSO role", ERROR, rerr)
        else:
            prefix = "AWSReservedSSO_BalericaBank-Operator_"
            matching_roles = [
                x for x in roles.get("Roles", [])
                if str(x.get("RoleName", "")).startswith(prefix)
            ]
            if matching_roles:
                self.operator_role_arn = matching_roles[0].get("Arn")
            self.add(
                9,
                "AWSReservedSSO role",
                PASS if matching_roles else FAIL,
                f"Found {len(matching_roles)} role(s) matching {prefix}*."
                if matching_roles else "Provisioned AWSReservedSSO role was not found.",
                evidence=[{"RoleName": x.get("RoleName"), "Arn": x.get("Arn")} for x in matching_roles],
            )

    # ------------------------------------------------------------------
    # Gate 10
    # ------------------------------------------------------------------

    def gate10(self) -> None:
        print("\n=== GATE 10: POSITIVE END-TO-END AUTHORIZATION TEST ===")

        if not self.args.operator_profile:
            self.add(
                10,
                "Federated Operator CLI session",
                MANUAL,
                "Provide --operator-profile after configuring an AWS CLI SSO profile for "
                "BalericaBank-Operator. The checker will then use safe EC2 --dry-run calls.",
            )
            return

        cmd = [
            "aws", "sts", "get-caller-identity",
            "--profile", self.args.operator_profile,
            "--output", "json",
            "--no-cli-pager",
        ]
        ok, ident, err = self.json_command(cmd, timeout=max(self.args.timeout, 30))
        if not ok:
            self.add(10, "Federated Operator CLI session", ERROR,
                     f"Profile {self.args.operator_profile!r} is not usable: {err}")
            return
        arn = str((ident or {}).get("Arn", ""))
        expected_fragment = "assumed-role/AWSReservedSSO_BalericaBank-Operator_"
        self.add(
            10,
            "Federated Operator CLI session",
            PASS if expected_fragment in arn else FAIL,
            f"Caller ARN={arn}",
        )

        if not self.balerica_instance_id:
            ok_i, inst, ierr = self.lookup_instance(self.args.instance_tag)
            if ok_i and inst:
                self.balerica_instance_id = inst.get("InstanceId")
        if not self.balerica_instance_id:
            self.add(10, "Positive Balerica authorization", ERROR,
                     "BALBANK-APP01 instance ID is unavailable.")
            return

        allowed, msg = self._dry_run_ec2(
            self.args.operator_profile,
            self.balerica_instance_id,
            operation="start-instances",
        )
        if allowed is True:
            self.add(
                10,
                "Positive Balerica authorization",
                PASS,
                "EC2 StartInstances --dry-run returned DryRunOperation for BALBANK-APP01. "
                "Permission is authorized and no instance state was changed.",
            )
        elif allowed is False:
            self.add(10, "Positive Balerica authorization", FAIL,
                     "Operator profile is denied on BALBANK-APP01. " + msg[-500:])
        else:
            self.add(10, "Positive Balerica authorization", ERROR,
                     "Unexpected dry-run result: " + msg[-500:])

        self.add(
            10,
            "Entra browser SAML evidence",
            MANUAL,
            "Retain the Gate 10 screenshot proving the same user authenticated through "
            "Entra and saw BalericaBank-Operator in the AWS access portal.",
        )

    # ------------------------------------------------------------------
    # Gate 11
    # ------------------------------------------------------------------

    def gate11(self) -> None:
        print("\n=== GATE 11: NEGATIVE NON-BALERICA AUTHORIZATION TEST ===")

        if not self.args.operator_profile:
            self.add(
                11,
                "Negative authorization dry-run",
                MANUAL,
                "Provide --operator-profile to test the same federated Operator session "
                "against NOT-BALERICA-TEST01 without changing instance state.",
            )
            return

        if not self.control_instance_id:
            ok_i, inst, ierr = self.lookup_instance(self.args.control_instance_tag)
            if ok_i and inst:
                self.control_instance_id = inst.get("InstanceId")
        if not self.control_instance_id:
            self.add(11, "Negative authorization dry-run", ERROR,
                     "Control instance ID is unavailable.")
            return

        allowed, msg = self._dry_run_ec2(
            self.args.operator_profile,
            self.control_instance_id,
            operation="start-instances",
        )
        if allowed is False:
            self.add(
                11,
                "Negative authorization dry-run",
                PASS,
                "EC2 StartInstances --dry-run returned UnauthorizedOperation/AccessDenied "
                "for NOT-BALERICA-TEST01, as required.",
            )
        elif allowed is True:
            self.add(
                11,
                "Negative authorization dry-run",
                FAIL,
                "The Operator is authorized to StartInstances on the non-Balerica control "
                "resource. The tag boundary is broken.",
            )
        else:
            self.add(11, "Negative authorization dry-run", ERROR,
                     "Unexpected dry-run result: " + msg[-500:])

    # ------------------------------------------------------------------
    # Gate 12
    # ------------------------------------------------------------------

    def gate12(self) -> None:
        print("\n=== GATE 12: ENTRA REVOCATION / ACCESS OFF ===")

        if not self.args.expect_revoked:
            self.add(
                12,
                "Final revocation state",
                MANUAL,
                "Run again with --expect-revoked after removing the test user from "
                "AWS_Balerica_Operators in Entra and completing SCIM synchronization.",
            )
            return

        if not self.args.user_upn:
            self.add(12, "Final revocation state", ERROR,
                     "--user-upn is required with --expect-revoked.")
            return

        # Resolve IDs if earlier gates did not populate them.
        if not self.test_user_id:
            encoded = urllib.parse.quote(self.args.user_upn, safe="")
            uri = f"https://graph.microsoft.com/v1.0/users/{encoded}?$select=id,userPrincipalName"
            ok, user, err = self.az_rest(uri)
            if ok:
                self.test_user_id = (user or {}).get("id")
        if not self.aws_test_user_id:
            ok_u, uid, _ = self.get_aws_user_id(self.args.user_upn)
            if ok_u:
                self.aws_test_user_id = uid

        if self.test_user_id:
            state, err = self.entra_direct_group_membership(
                self.args.operator_group, self.test_user_id
            )
            if state is None:
                self.add(12, "Entra Operators membership removed", MANUAL, err)
            else:
                self.add(
                    12,
                    "Entra Operators membership removed",
                    PASS if state is False else FAIL,
                    f"member={state}; expected=False",
                )
        else:
            self.add(12, "Entra Operators membership removed", ERROR,
                     "Could not resolve the Entra test-user object ID.")

        operator_gid = self.aws_group_ids.get(self.args.operator_group)
        if not operator_gid:
            ok_g, operator_gid, _ = self.get_aws_group_id(self.args.operator_group)
        if operator_gid and self.aws_test_user_id:
            state, err = self.aws_group_contains_user(operator_gid, self.aws_test_user_id)
            if state is None:
                self.add(12, "AWS Operators membership removed", ERROR, err)
            else:
                self.add(
                    12,
                    "AWS Operators membership removed",
                    PASS if state is False else FAIL,
                    f"member={state}; expected=False after SCIM synchronization.",
                )
        else:
            self.add(12, "AWS Operators membership removed", ERROR,
                     "Could not resolve the AWS user/group IDs required for revocation proof.")

        # The infrastructure and group assignment should remain unchanged.
        self.add(
            12,
            "Permission-set infrastructure preserved",
            PASS if self.permission_set_arn and self.operator_assignment_found else MANUAL,
            "BalericaBank-Operator and its group-based account assignment remain in place; "
            "only the user's group membership changed."
            if self.permission_set_arn and self.operator_assignment_found else
            "Verify BalericaBank-Operator and the group account assignment still exist.",
        )

        self.add(
            12,
            "Fresh-session access-off proof",
            MANUAL,
            "Existing AWS sessions can remain valid until expiration. Use a fresh/private "
            "browser or newly authenticated SSO session and prove BalericaBank-Operator is "
            "no longer obtainable by the removed user.",
        )

    # ------------------------------------------------------------------
    # Report
    # ------------------------------------------------------------------

    def write_report(self) -> Path:
        counts = Counter(x["status"] for x in self.results)
        per_gate: Dict[str, Dict[str, int]] = {}
        for gate in range(1, 13):
            gc = Counter(x["status"] for x in self.results if x["gate"] == gate)
            per_gate[f"Gate{gate:02d}"] = {
                PASS: gc.get(PASS, 0),
                FAIL: gc.get(FAIL, 0),
                ERROR: gc.get(ERROR, 0),
                MANUAL: gc.get(MANUAL, 0),
            }

        report = {
            "generated_at_utc": dt.datetime.now(dt.timezone.utc).isoformat(),
            "script": "Final_All_Gates_Checker.py",
            "configuration": {
                "aws_region": self.args.aws_region,
                "sso_region": self.args.sso_region,
                "directory_name": self.args.directory_name,
                "directory_edition": self.args.directory_edition,
                "instance_tag": self.args.instance_tag,
                "control_instance_tag": self.args.control_instance_tag,
                "role_name": self.args.role_name,
                "entra_app_name": self.args.entra_app_name,
                "user_upn": self.args.user_upn,
                "operator_profile": self.args.operator_profile,
                "expect_revoked": self.args.expect_revoked,
                "permission_set_name": self.args.permission_set_name,
                "project_tag": self.args.project_tag,
                "environment_tag": self.args.environment_tag,
                "application_tag": self.args.application_tag,
                "remote_windows_checks": not self.args.skip_remote_windows,
            },
            "summary": {
                PASS: counts.get(PASS, 0),
                FAIL: counts.get(FAIL, 0),
                ERROR: counts.get(ERROR, 0),
                MANUAL: counts.get(MANUAL, 0),
            },
            "per_gate": per_gate,
            "results": self.results,
        }

        path = Path(self.args.report).expanduser().resolve()
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(json.dumps(report, indent=2), encoding="utf-8")
        return path

    def print_summary(self, report_path: Path) -> int:
        counts = Counter(x["status"] for x in self.results)
        print("\n" + "=" * 76)
        print("FINAL BALERICA BANK GATES 01-12 SUMMARY")
        print("=" * 76)
        for gate in range(1, 13):
            gc = Counter(x["status"] for x in self.results if x["gate"] == gate)
            print(
                f"Gate {gate:02d}: "
                f"PASS={gc.get(PASS,0):02d}  "
                f"FAIL={gc.get(FAIL,0):02d}  "
                f"ERROR={gc.get(ERROR,0):02d}  "
                f"MANUAL={gc.get(MANUAL,0):02d}"
            )
        print("-" * 76)
        for status in (PASS, FAIL, ERROR, MANUAL):
            print(f"{status:<7}: {counts.get(status, 0)}")
        print(f"\nJSON report: {report_path}")

        failing = counts.get(FAIL, 0) + counts.get(ERROR, 0)
        if failing:
            print("\nRESULT: NOT READY - resolve FAIL/ERROR items before sign-off.")
            return 2

        if counts.get(MANUAL, 0):
            print("\nRESULT: AUTOMATED CHECKS PASSED - complete remaining MANUAL evidence checks.")
        else:
            print("\nRESULT: ALL 12 GATES PASSED.")
        return 0


def parse_args() -> argparse.Namespace:
    p = argparse.ArgumentParser(
        description=(
            "Read-only master verifier for SEIR Balerica Bank Gates 01-12. "
            "Gate 10/11 can use safe EC2 --dry-run authorization tests."
        )
    )
    p.add_argument("--aws-region", default="us-east-1")
    p.add_argument("--sso-region", default="us-east-1")
    p.add_argument("--directory-name", default="corp.balericabank.com")
    p.add_argument("--directory-edition", default="Standard")
    p.add_argument("--instance-tag", default="BALBANK-APP01")
    p.add_argument("--control-instance-tag", default="NOT-BALERICA-TEST01")
    p.add_argument("--role-name", default="BalericaLegacyBankEC2Role")
    p.add_argument("--entra-app-name", default="AWS IAM Identity Center")
    p.add_argument("--readonly-group", default="AWS_Balerica_ReadOnly")
    p.add_argument("--operator-group", default="AWS_Balerica_Operators")
    p.add_argument("--admin-group", default="AWS_Balerica_Admins")
    p.add_argument("--permission-set-name", default="BalericaBank-Operator")
    p.add_argument("--permission-set-duration", default="PT1H")
    p.add_argument("--project-tag", default="BalericaBank")
    p.add_argument("--environment-tag", default="SEIR")
    p.add_argument("--application-tag", default="BalericaLegacyBank")
    p.add_argument("--control-project-tag", default="OtherProject")
    p.add_argument("--control-application-tag", default="ControlResource")
    p.add_argument(
        "--user-upn",
        default=None,
        help="Test Entra Member UPN, e.g. chewbacca@balerica-ai.org",
    )
    p.add_argument(
        "--operator-profile",
        default=None,
        help=(
            "AWS CLI SSO profile authenticated as BalericaBank-Operator. When supplied, "
            "Gates 10/11 use EC2 --dry-run to prove allow/deny without changing state."
        ),
    )
    p.add_argument(
        "--expect-revoked",
        action="store_true",
        help=(
            "Final Gate 12 mode: expect the test user to be removed from "
            "AWS_Balerica_Operators in both Entra and IAM Identity Center."
        ),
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
        default="balerica_all_gates_report.json",
        help="JSON report path (default: balerica_all_gates_report.json).",
    )
    return p.parse_args()


def main() -> int:
    args = parse_args()

    print("=" * 76)
    print("SEIR FOUNDATIONS - BALERICA BANK - FINAL ALL GATES CHECKER")
    print("=" * 76)
    print("Primary design: read-only cloud verification.")
    print("Gate 02 uses SSM only for read-only PowerShell queries unless skipped.")
    print("Gate 10/11 use EC2 --dry-run only when --operator-profile is supplied.")
    print("Gate 12 expects ACCESS-OFF only when --expect-revoked is supplied.")

    checker = Checker(args)
    checker.gate01()
    checker.gate02()
    checker.gate03()
    checker.gate04()
    checker.gate05()
    checker.gate06()
    checker.gate07()
    checker.gate08()
    checker.gate09()
    checker.gate10()
    checker.gate11()
    checker.gate12()

    report_path = checker.write_report()
    return checker.print_summary(report_path)


if __name__ == "__main__":
    sys.exit(main())
