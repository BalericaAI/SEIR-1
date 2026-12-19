# ---------------------------------------------------------------------------
# main.tf — the IAM resources
# ---------------------------------------------------------------------------

# Identity of the principal running this apply (handy for demos: proves which
# account authenticated, and confirms the provider reached Entra).
data "azuread_client_config" "current" {}

# ===========================================================================
# THE IAM PRINCIPAL
# ---------------------------------------------------------------------------
# A single Microsoft Entra user. This is the identity that federates OUT to:
#   * AWS  — via IAM Identity Center (SAML sign-in + SCIM provisioning)
#   * GCP  — via Workforce Identity Federation (OIDC)
# Create the identity ONCE in Entra; both clouds trust Entra to authenticate it.
# ===========================================================================
resource "azuread_user" "test" {
  user_principal_name = var.user_principal_name
  display_name        = var.display_name
  mail_nickname       = var.mail_nickname

  given_name = var.given_name # needed by AWS SCIM 'name' attribute
  surname    = var.surname    # needed by AWS SCIM 'name' attribute

  account_enabled       = var.account_enabled
  password              = var.user_password
  force_password_change = var.force_password_change
}

# ===========================================================================
# OPTIONAL: GROUP ASSIGNMENTS
# ---------------------------------------------------------------------------
# Adds the user to zero or more existing Entra groups. This is how you grant
# access at scale: membership in a synced group drives AWS permission-set
# assignment (via SCIM) and can drive GCP access too. Leave the variable empty
# to skip. Uses for_each so each membership is tracked individually in state.
# ===========================================================================
resource "azuread_group_member" "memberships" {
  for_each = toset(var.group_object_ids)

  group_object_id  = each.value
  member_object_id = azuread_user.test.object_id
}
