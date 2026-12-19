# Runbook — Deploy the Entra Test User with Terraform

**Audience:** students who have never used Terraform against Azure / Microsoft Entra before.
Every command you need is in this file, in order, with the output you should expect.

**End state:** one Microsoft Entra user exists in **your** tenant, created entirely by
Terraform, and you can prove it in both the CLI and the portal. You will also destroy it
cleanly at the end.

> **Using Claude Code?** Read the *Using Claude Code* section of `README.md` first.
> The defaults in this module are the **instructor's** tenant values — you must substitute
> your own. This runbook shows you how to find yours at every step.

---

## Phase 0 — Install the tools

You need two command-line tools. Check whether you already have them:

```bash
az version          # Azure CLI
terraform version   # Terraform
```

If either command is not found:

| Tool | Install |
|---|---|
| Azure CLI | https://learn.microsoft.com/cli/azure/install-azure-cli (macOS: `brew install azure-cli`) |
| Terraform | https://developer.hashicorp.com/terraform/install (macOS: `brew install terraform`) |

Any Terraform **1.5 or newer** works (`versions.tf` enforces this).

**Checkpoint 0:** both commands print a version number.

---

## Phase 1 — Sign in to your tenant

Terraform itself has no credentials. The `azuread` provider borrows your **Azure CLI
session**, so you sign in once with `az login` and Terraform rides along.

### 1.1 Find your tenant ID

If you don't know it: portal → **Microsoft Entra ID → Overview → Tenant ID**, or just
sign in first and read it from the CLI (step 1.3).

### 1.2 Sign in

```bash
az login --tenant <YOUR-TENANT-ID>
```

A browser window opens; authenticate as a user with rights to create users
(**User Administrator** role or higher — see README "Permissions").

If Azure says you have no subscriptions, that is fine — Entra does not need one:

```bash
az login --tenant <YOUR-TENANT-ID> --allow-no-subscriptions
```

### 1.3 Confirm you are in the RIGHT tenant

```bash
az account show --query "{tenantId: tenantId, user: user.name}" --output table
```

**Checkpoint 1:** the `tenantId` shown is **yours** (not the instructor's
`3971b318-cc27-494d-bba0-79f09e74a8ab`), and the user is you.

---

## Phase 2 — Choose YOUR values

The module's defaults point at the instructor's tenant. Deploying them into your tenant
will fail (the domain `balerica-ai.org` is not verified there). Decide your own values now:

| Variable | Instructor's example | Yours |
|---|---|---|
| `tenant_id` | `3971b318-cc27-494d-bba0-79f09e74a8ab` | from Checkpoint 1 |
| `user_principal_name` | `test@balerica-ai.org` | `<name>@<your-verified-domain>` |
| `display_name` | `Cross-Cloud Test (SEIR)` | anything you like |
| `mail_nickname` | `test` | local part of your UPN |
| `group_object_ids` | `["60f7875e-…"]` | groups in **your** tenant, or leave empty |

**The easy domain trick:** every tenant has a default `*.onmicrosoft.com` domain that is
always verified. Find yours and use it for the UPN:

```bash
az rest --method GET --uri "https://graph.microsoft.com/v1.0/domains" \
  --query "value[?isVerified].id" --output table
```

Example result: `yourlab.onmicrosoft.com` → your UPN can be
`tfdemo@yourlab.onmicrosoft.com`.

If you want to test group membership too, list groups in your tenant and copy an
**object ID** (or skip groups entirely — the variable defaults to an empty list):

```bash
az ad group list --query "[].{name: displayName, objectId: id}" --output table
```

**Checkpoint 2:** you have written down a tenant ID, a UPN on a verified domain, and
(optionally) group object IDs — all from **your** tenant.

---

## Phase 3 — Configure the deployment

### 3.1 Create your tfvars file

```bash
cd SEIR-1_AWS_Cross_Cloud_lab/terraform-entra-test-user
cp terraform.tfvars.example terraform.tfvars
```

Edit `terraform.tfvars` and replace every value with yours from Phase 2. This file is
git-ignored, so your values stay local.

### 3.2 Set the password — environment variable, never a file

Terraform reads any environment variable named `TF_VAR_<variable>` as that variable's
value. This keeps the password out of every file:

```bash
# macOS / Linux
export TF_VAR_user_password='<strong-password>'

# Windows PowerShell
$env:TF_VAR_user_password='<strong-password>'
```

The password must meet Entra complexity policy: 8+ characters with a mix of upper,
lower, digit, and symbol is a safe baseline.

**Checkpoint 3:** `terraform.tfvars` holds your values, contains **no password**, and the
environment variable is set (`echo $TF_VAR_user_password` prints it).

---

## Phase 4 — `terraform init`

```bash
terraform init
```

This downloads the `azuread` provider into a local `.terraform/` folder and writes
`.terraform.lock.hcl` (a record of the exact provider version — safe to commit).
Nothing touches your tenant yet.

Expected final line:

```
Terraform has been successfully initialized!
```

**Checkpoint 4:** init succeeded. If it cannot reach `registry.terraform.io`, fix your
network/proxy and re-run — init is safe to repeat.

---

## Phase 5 — `terraform plan` (read before you apply!)

```bash
terraform plan
```

The plan is Terraform's diff: what it **would** create, change, or destroy. Read it.
You should see your UPN and display name, the password hidden, and this summary:

```
Plan: 1 to add, 0 to change, 0 to destroy.
```

(2 or more "to add" if you listed group memberships — one per group.)

**Checkpoint 5:** the plan shows only additions, the UPN is **yours**, and nothing is
being changed or destroyed.

---

## Phase 6 — `terraform apply`

```bash
terraform apply
```

Terraform shows the plan again and asks for confirmation. Type `yes`.

Expected ending:

```
Apply complete! Resources: 1 added, 0 changed, 0 destroyed.

Outputs:

deployed_by_object_id = "…"
group_memberships     = []
user_object_id        = "…"
user_principal_name   = "tfdemo@yourlab.onmicrosoft.com"
```

**Checkpoint 6:** `Apply complete!` and the outputs show your user's object ID.

---

## Phase 7 — Verify the user really exists

CLI:

```bash
az ad user show --id <your-UPN> \
  --query "{upn: userPrincipalName, displayName: displayName, enabled: accountEnabled}" \
  --output table
```

Portal: **Microsoft Entra ID → Users** → search for your display name.

Optional: sign in as the new user in a **private/incognito** window at
https://login.microsoftonline.com to prove the credential works end to end.

**Checkpoint 7:** the user is visible in CLI and portal.

---

## Phase 8 — Clean up

```bash
terraform destroy
```

Type `yes` when prompted. Expected ending:

```
Destroy complete! Resources: 1 destroyed.
```

Verify it is gone:

```bash
az ad user show --id <your-UPN>
# Expected: ERROR: Resource '<your-UPN>' does not exist ...
```

This symmetry — the same code that created the identity removes it completely — is the
core reason infrastructure-as-code matters for IAM.

---

## Troubleshooting

| Error contains… | Cause | Fix |
|---|---|---|
| `Unable to find a default tenant` / browser loops | CLI session missing or stale | Re-run Phase 1 (`az login --tenant …`) |
| `No subscriptions found` | Tenant has no Azure subscription (fine for Entra) | Add `--allow-no-subscriptions` to `az login` |
| `Authorization_RequestDenied` / `Insufficient privileges` | Your account cannot create users/group members | Sign in as a **User Administrator** (plus **Groups Administrator** for memberships) |
| `domain … is not verified` or invalid UPN | UPN domain not verified in your tenant | Use your `*.onmicrosoft.com` domain (Phase 2 trick) |
| `userPrincipalName already exists` / `ObjectConflict` | A user with that UPN already exists | Pick a new UPN, or adopt it: `terraform import azuread_user.test <object-id>` |
| `password … does not comply` | Entra password complexity policy | Set a longer/stronger `TF_VAR_user_password`, re-run apply |
| `No value for required variable "user_password"` | Environment variable not set in this shell | Re-run Phase 3.2 (env vars don't survive a new terminal) |
| `Provider produced inconsistent result` or stuck state | State out of sync after an interrupted run | `terraform plan` to re-check; worst case `terraform destroy` and start over |

---

## What must never reach git

The `.gitignore` in this folder protects you, but know **why**:

- `terraform.tfstate` — contains every attribute of the user **including the password in
  plaintext**. Never commit, never screenshot, never paste into chat.
- `terraform.tfvars` — your real values.
- Your password — lives only in the `TF_VAR_user_password` environment variable.

Safe to commit: the `.tf` files, `terraform.tfvars.example`, `.terraform.lock.hcl`, and
this runbook.
