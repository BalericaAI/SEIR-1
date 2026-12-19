# Terraform: Entra IAM — Cross-Cloud Test User

A **deployable, teaching-oriented** Terraform module that creates the single Microsoft
Entra ID user (`test@balerica-ai.org`) which federates into **both AWS and GCP**. It shows a
class how to deploy an **IAM template in Azure (Entra)** from a clean slate — including the
authentication step, since there is no pre-existing Terraform state or cloud session to reuse.

```
                 azuread_user  (this module)
                       │  one identity in Entra
        ┌──────────────┴───────────────┐
   AWS (SAML + SCIM)              GCP (OIDC / WIF)
   IAM Identity Center           Workforce Identity Federation
```

## Files

| File | Purpose |
|---|---|
| `versions.tf` | Terraform + `azuread` provider version pins; backend note |
| `providers.tf` | Entra provider + where auth comes from |
| `variables.tf` | Inputs (UPN, names, password, optional groups) |
| `main.tf` | `azuread_user` (the IAM principal) + optional group memberships |
| `outputs.tf` | Object ID, UPN, who deployed |
| `terraform.tfvars.example` | Copy to `terraform.tfvars` and edit |
| `.gitignore` | Keeps state + secrets out of git |

---

## 1. Authenticate (required — greenfield, no prior Azure TF)

Pick ONE. For a classroom demo, **Azure CLI** is simplest.

### A) Azure CLI (recommended for the demo)
```bash
az login --tenant 3971b318-cc27-494d-bba0-79f09e74a8ab
# If the account has no Azure subscription, add:  --allow-no-subscriptions
```
Terraform's `azuread` provider automatically uses this CLI session.

### B) Service principal (recommended for CI/automation)
```bash
export ARM_TENANT_ID="3971b318-cc27-494d-bba0-79f09e74a8ab"
export ARM_CLIENT_ID="<app-registration-client-id>"
export ARM_CLIENT_SECRET="<client-secret>"
```

### C) GitHub Actions / OIDC
Use `ARM_CLIENT_ID` + `ARM_USE_OIDC=true` with a federated credential — no stored secret.

### Permissions the deploying principal needs
Creating users requires a directory role of **User Administrator** (or Graph
`User.ReadWrite.All`). Adding group members additionally needs **Groups Administrator**
(or `GroupMember.ReadWrite.All`). Global Administrator covers both but is overkill.

---

## 2. Set the password (never in code)
```bash
# macOS/Linux
export TF_VAR_user_password='<strong-password-meeting-entra-policy>'
# PowerShell
$env:TF_VAR_user_password='<strong-password-meeting-entra-policy>'
```

## 3. Deploy
```bash
cp terraform.tfvars.example terraform.tfvars    # then edit if needed
terraform init
terraform plan        # review: should show 1 user (+ any group memberships) to add
terraform apply
```
Outputs include the user's object ID and UPN.

## 4. Clean up
```bash
terraform destroy
```

---

## Teaching notes / gotchas

- **Verified domain:** the UPN domain (`balerica-ai.org`) must be *verified* in the tenant,
  or Entra rejects the user. Swap `user_principal_name` to a domain your tenant owns.
- **Secrets never in code:** the password comes from `TF_VAR_user_password`; state is
  git-ignored because `terraform.tfstate` can contain it. For real use, use a remote backend
  with encryption + access control.
- **Idempotency vs. an already-existing user:** `test@balerica-ai.org` was first created by
  hand in the lab. If it already exists, `apply` errors (the UPN is taken). Either:
  - point `user_principal_name` at a fresh UPN for the class (cleanest for a demo), **or**
  - adopt the existing object into state:
    ```bash
    terraform import azuread_user.test <existing-user-object-id>
    ```
- **given_name / surname are not cosmetic here:** AWS IAM Identity Center's SCIM connector
  rejects a user with no name object, so the module sets them. This is the kind of
  cross-system dependency worth calling out to the class.

---

## Extension (optional): assign to the AWS enterprise app in the same template

The core module stops at the Entra principal. To *also* put the user in AWS SSO scope from
Terraform, add an app role assignment to the existing **AWS IAM Identity Center** enterprise
application. Shown here as a snippet (uncomment into `main.tf`) rather than live code, because
the app-role ID is environment-specific:

```hcl
data "azuread_service_principal" "aws_sso" {
  display_name = "AWS IAM Identity Center"
}

resource "azuread_app_role_assignment" "test_aws" {
  # "default access" role is all-zeros when the app defines no specific roles;
  # otherwise pick an ID from data.azuread_service_principal.aws_sso.app_role_ids
  app_role_id         = "00000000-0000-0000-0000-000000000000"
  principal_object_id = azuread_user.test.object_id
  resource_object_id  = data.azuread_service_principal.aws_sso.object_id
}
```

The **GCP** side (Workforce Identity Federation) needs no per-user Entra assignment — the GCP
IAM binding grants access by the user's UPN attribute, so creating the user (this module) is
enough on the Entra side for GCP.
