# ---------------------------------------------------------------------------
# outputs.tf
# ---------------------------------------------------------------------------

output "user_object_id" {
  description = "Entra object ID of the created user (use this for AWS SCIM / GCP WIF bindings)."
  value       = azuread_user.test.object_id
}

output "user_principal_name" {
  description = "The UPN — same login used for AWS SAML NameID and GCP OIDC subject matching."
  value       = azuread_user.test.user_principal_name
}

output "group_memberships" {
  description = "Group object IDs the user was added to (empty if none)."
  value       = keys(azuread_group_member.memberships)
}

output "deployed_by_object_id" {
  description = "Object ID of the principal that ran this apply (who authenticated)."
  value       = data.azuread_client_config.current.object_id
}
