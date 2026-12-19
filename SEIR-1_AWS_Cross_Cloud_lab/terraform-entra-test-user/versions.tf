# ---------------------------------------------------------------------------
# versions.tf — pin Terraform + provider versions
# ---------------------------------------------------------------------------
# The azuread provider manages Microsoft Entra ID (formerly Azure AD) objects:
# users, groups, applications, service principals, app role assignments, etc.
# It talks to Microsoft Graph — it does NOT require an Azure subscription.
terraform {
  required_version = ">= 1.5.0"

  required_providers {
    azuread = {
      source  = "hashicorp/azuread"
      version = "~> 3.0"
    }
  }

  # For a classroom demo we use local state (a terraform.tfstate file in this
  # folder). For real/shared use, configure a remote backend instead, e.g.:
  #
  #   backend "azurerm" {
  #     resource_group_name  = "tfstate-rg"
  #     storage_account_name = "tfstatebalerica"
  #     container_name       = "tfstate"
  #     key                  = "entra-test-user.tfstate"
  #   }
}
