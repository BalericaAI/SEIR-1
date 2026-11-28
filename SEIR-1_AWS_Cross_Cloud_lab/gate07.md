# Gate 07 — Create the Balerica Entra Access Groups

## SEIR Foundations — Module 1
### Balerica Bank Cross-Cloud IAM

---

# Objective

Gate 05 established:

```text
Microsoft Entra ID
        |
        | SAML
        v
AWS IAM Identity Center
```

Gate 06 established:

```text
Microsoft Entra ID
        |
        | SCIM
        v
Users / Groups / Memberships
        |
        v
AWS IAM Identity Center
```

Gate 07 creates the actual workforce groups that will eventually control Balerica Bank AWS access:

```text
AWS_Balerica_ReadOnly

AWS_Balerica_Operators

AWS_Balerica_Admins
```

The initial test user will be:

```text
chewbacca@balerica-ai.org
```

and will initially belong to:

```text
AWS_Balerica_Operators
```

At the end of Gate 07:

```text
Microsoft Entra ID
        |
        v
AWS_Balerica_Operators
        |
        v
Chewbacca
        |
        | SCIM
        v
AWS IAM Identity Center
        |
        v
AWS_Balerica_Operators
        |
        v
Chewbacca
```

No AWS permissions are assigned yet.

That is intentional.

---

# Gate 07 Mental Model

The model is now:

```text
USER
  |
  v
ENTRA GROUP
  |
  v
IAM IDENTITY CENTER GROUP
  |
  v
PERMISSION SET
  |
  v
AWS ACCOUNT
```

But Gate 07 stops here:

```text
USER
  |
  v
ENTRA GROUP
  |
  | SCIM
  v
IAM IDENTITY CENTER GROUP
```

Permission sets arrive later.

---

# Identity vs Authorization

An Entra group does not automatically grant AWS permissions.

This:

```text
Chewbacca
    |
    v
AWS_Balerica_Operators
```

means:

```text
Chewbacca belongs to the Operators workforce group.
```

It does not yet mean:

```text
Chewbacca may start EC2 instances.
```

or:

```text
Chewbacca may access Balerica Bank resources.
```

That comes when the group receives an AWS IAM Identity Center Permission Set.

---

# Target Groups

Create:

```text
AWS_Balerica_ReadOnly
```

Purpose:

```text
Users who may inspect Balerica Bank resources
without operational modification rights.
```

Create:

```text
AWS_Balerica_Operators
```

Purpose:

```text
Users who may perform approved operational actions
against Balerica Bank resources.
```

Create:

```text
AWS_Balerica_Admins
```

Purpose:

```text
Users who eventually receive elevated Balerica-specific
administrative privileges.
```

Do not interpret:

```text
AWS_Balerica_Admins
```

as:

```text
AdministratorAccess
```

The eventual permission set should still be deliberately scoped.

---

# Architecture Before Gate 07

```text
Microsoft Entra ID
        |
        +------------------+
        |                  |
       SAML               SCIM
        |                  |
        v                  v
Authentication       Identity Lifecycle
                           |
                           v
                 AWS IAM Identity Center

Temporary SCIM Test Group:
AWS_SCIM_Gate06_Test
```

---

# Architecture After Gate 07

```text
                    MICROSOFT ENTRA ID
                           |
              +------------+------------+
              |            |            |
              v            v            v

       AWS_Balerica_   AWS_Balerica_   AWS_Balerica_
          ReadOnly       Operators        Admins
                            |
                            v
                        Chewbacca

              |            |            |
              +------------+------------+
                           |
                          SCIM
                           |
                           v

                 AWS IAM IDENTITY CENTER
                           |
              +------------+------------+
              |            |            |
              v            v            v

       AWS_Balerica_   AWS_Balerica_   AWS_Balerica_
          ReadOnly       Operators        Admins
                            |
                            v
                        Chewbacca
```

---

# Prerequisites

Gate 06 must be healthy.

Verify:

```text
SAML Authentication:
WORKING
```

```text
SCIM Provisioning:
WORKING
```

```text
Provisioning Scope:
Assigned users and groups
```

```text
AWS Identity Source:
External Identity Provider
```

```text
SCIM Test User:
Provisioned
```

```text
SCIM Test Group:
Provisioned
```

Do not proceed if Gate 06 synchronization is broken.

---

# Step 1 — Verify Entra Context

Run:

```bash
az account show \
    --query "{
        TenantId:tenantId,
        User:user.name
    }" \
    --output table
```

Verify that you are working inside the intended Balerica Entra tenant.

---

# Step 2 — Define the Groups

```bash
GROUP_READONLY="AWS_Balerica_ReadOnly"

GROUP_OPERATORS="AWS_Balerica_Operators"

GROUP_ADMINS="AWS_Balerica_Admins"
```

Test user:

```bash
TEST_UPN="chewbacca@balerica-ai.org"
```

---

# Step 3 — Verify the Test User

```bash
az ad user show \
    --id "$TEST_UPN" \
    --query "{
        DisplayName:displayName,
        UPN:userPrincipalName,
        ObjectId:id
    }" \
    --output table
```

Expected:

```text
UPN:

chewbacca@balerica-ai.org
```

Store the user Object ID:

```bash
TEST_USER_ID=$(az ad user show \
    --id "$TEST_UPN" \
    --query id \
    --output tsv)
```

Verify:

```bash
echo "$TEST_USER_ID"
```

---

# Step 4 — Check Whether the Groups Already Exist

Before creating anything:

```bash
az ad group list \
    --display-name "$GROUP_READONLY" \
    --query "[].{
        Name:displayName,
        ObjectId:id
    }" \
    --output table
```

Repeat:

```bash
az ad group list \
    --display-name "$GROUP_OPERATORS" \
    --query "[].{
        Name:displayName,
        ObjectId:id
    }" \
    --output table
```

and:

```bash
az ad group list \
    --display-name "$GROUP_ADMINS" \
    --query "[].{
        Name:displayName,
        ObjectId:id
    }" \
    --output table
```

Do not create duplicates.

---

# Step 5 — Create AWS_Balerica_ReadOnly

If it does not already exist:

```bash
az ad group create \
    --display-name "$GROUP_READONLY" \
    --mail-nickname "AWS_Balerica_ReadOnly"
```

---

# Step 6 — Create AWS_Balerica_Operators

```bash
az ad group create \
    --display-name "$GROUP_OPERATORS" \
    --mail-nickname "AWS_Balerica_Operators"
```

---

# Step 7 — Create AWS_Balerica_Admins

```bash
az ad group create \
    --display-name "$GROUP_ADMINS" \
    --mail-nickname "AWS_Balerica_Admins"
```

---

# Step 8 — Verify All Three Groups

```bash
az ad group list \
    --query "[?starts_with(displayName, 'AWS_Balerica_')].{
        Name:displayName,
        ObjectId:id
    }" \
    --output table
```

Expected:

```text
AWS_Balerica_ReadOnly

AWS_Balerica_Operators

AWS_Balerica_Admins
```

Record all three Entra Object IDs.

---

# Step 9 — Store the Group Object IDs

```bash
READONLY_GROUP_ID=$(az ad group show \
    --group "$GROUP_READONLY" \
    --query id \
    --output tsv)

OPERATORS_GROUP_ID=$(az ad group show \
    --group "$GROUP_OPERATORS" \
    --query id \
    --output tsv)

ADMINS_GROUP_ID=$(az ad group show \
    --group "$GROUP_ADMINS" \
    --query id \
    --output tsv)
```

Verify:

```bash
echo "ReadOnly:  $READONLY_GROUP_ID"
echo "Operators: $OPERATORS_GROUP_ID"
echo "Admins:    $ADMINS_GROUP_ID"
```

---

# Step 10 — Add Chewbacca to Operators

Add:

```text
chewbacca@balerica-ai.org
```

to:

```text
AWS_Balerica_Operators
```

using:

```bash
az ad group member add \
    --group "$GROUP_OPERATORS" \
    --member-id "$TEST_USER_ID"
```

---

# Step 11 — Verify Operators Membership

```bash
az ad group member list \
    --group "$GROUP_OPERATORS" \
    --query "[].{
        DisplayName:displayName,
        UPN:userPrincipalName,
        ObjectId:id
    }" \
    --output table
```

Expected:

```text
Chewbacca

chewbacca@balerica-ai.org
```

---

# Direct Membership Requirement

The initial architecture should be:

```text
Chewbacca
    |
    v
AWS_Balerica_Operators
```

not:

```text
Chewbacca
    |
    v
SomeOtherGroup
    |
    v
AWS_Balerica_Operators
```

Use direct membership.

IAM Identity Center does not support nested groups, and Microsoft Entra provisioning does not recursively expand ordinary nested group memberships for this integration.

---

# Step 12 — Verify Chewbacca Is Not Accidentally Admin

Run:

```bash
az ad group member check \
    --group "$GROUP_ADMINS" \
    --member-id "$TEST_USER_ID"
```

Expected conceptually:

```text
false
```

Then:

```bash
az ad group member check \
    --group "$GROUP_READONLY" \
    --member-id "$TEST_USER_ID"
```

For the initial Gate 07 state, expected:

```text
false
```

Finally:

```bash
az ad group member check \
    --group "$GROUP_OPERATORS" \
    --member-id "$TEST_USER_ID"
```

Expected:

```text
true
```

---

# Gate 07 Initial Membership State

```text
Chewbacca

AWS_Balerica_ReadOnly
NO

AWS_Balerica_Operators
YES

AWS_Balerica_Admins
NO
```

This creates an unambiguous test identity.

---

# Part 2 — Assign the Groups to the AWS Enterprise Application

Provisioning is configured as:

```text
Sync only assigned users and groups
```

Therefore the Balerica groups must be assigned to the:

```text
AWS IAM Identity Center
```

Enterprise Application.

---

# Step 13 — Open the Enterprise Application

Navigate:

```text
Microsoft Entra
    |
    v
Enterprise applications
    |
    v
AWS IAM Identity Center
    |
    v
Users and groups
```

---

# Step 14 — Add AWS_Balerica_ReadOnly

Choose:

```text
Add user/group
```

Select:

```text
AWS_Balerica_ReadOnly
```

Assign it to the application.

---

# Step 15 — Add AWS_Balerica_Operators

Assign:

```text
AWS_Balerica_Operators
```

to the Enterprise Application.

---

# Step 16 — Add AWS_Balerica_Admins

Assign:

```text
AWS_Balerica_Admins
```

to the Enterprise Application.

---

# Enterprise Application Scope

The application should now include:

```text
AWS_Balerica_ReadOnly

AWS_Balerica_Operators

AWS_Balerica_Admins
```

Chewbacca is indirectly in scope through:

```text
AWS_Balerica_Operators
```

---

# Important Distinction

This:

```text
GROUP ASSIGNED TO ENTERPRISE APPLICATION
```

means:

```text
Group is in scope for application access / provisioning
```

It does **not** mean:

```text
Group has AWS permissions
```

Permission sets do not exist for these groups yet.

---

# Part 3 — Transition Away from Gate 05 Direct User Assignment

Gate 05 temporarily assigned Chewbacca directly to the Enterprise Application so SAML could be tested before the group model existed.

We now want:

```text
Chewbacca
    |
    v
AWS_Balerica_Operators
    |
    v
AWS IAM Identity Center Enterprise Application
```

rather than:

```text
Chewbacca
    |
    +------ Direct Assignment
    |
    +------ Operators Group
```

---

# Step 17 — First Verify Group Assignment

Before removing anything, verify:

```text
AWS_Balerica_Operators
```

is assigned to:

```text
AWS IAM Identity Center
```

and:

```text
Chewbacca
```

is a direct member of that group.

Only then continue.

---

# Step 18 — Remove the Direct Enterprise Application Assignment

In:

```text
Enterprise Applications
    |
    v
AWS IAM Identity Center
    |
    v
Users and groups
```

locate the direct assignment:

```text
Chewbacca
```

Remove only the direct assignment.

Do **not** remove:

```text
AWS_Balerica_Operators
```

---

# Final Entra Assignment Path

Expected:

```text
Chewbacca
    |
    v
AWS_Balerica_Operators
    |
    v
AWS IAM Identity Center
Enterprise Application
```

This is the enterprise model we want.

---

# Step 19 — Verify SAML Still Works

Open a fresh private/incognito browser.

Open the AWS Access Portal.

Authenticate using:

```text
chewbacca@balerica-ai.org
```

Expected:

```text
SAML Authentication:

SUCCESS
```

The AWS portal may still contain no useful Balerica AWS authorization.

That is expected.

---

# Important Lesson

Removing:

```text
DIRECT USER APP ASSIGNMENT
```

should not break access because:

```text
GROUP-BASED APP ASSIGNMENT
```

now supplies that relationship.

---

# Part 4 — Synchronize the Balerica Groups

We want all three groups created in AWS IAM Identity Center.

Use:

```text
Provision on demand
```

for classroom validation.

---

# Step 20 — Provision AWS_Balerica_ReadOnly

Navigate:

```text
Enterprise Application
    |
    v
Provisioning
    |
    v
Provision on demand
```

Search for:

```text
AWS_Balerica_ReadOnly
```

Provision it.

Expected:

```text
SUCCESS
```

---

# Step 21 — Provision AWS_Balerica_Operators

Provision:

```text
AWS_Balerica_Operators
```

Expected:

```text
Group created / updated
```

and membership should include:

```text
chewbacca@balerica-ai.org
```

---

# Step 22 — Provision AWS_Balerica_Admins

Provision:

```text
AWS_Balerica_Admins
```

Expected:

```text
SUCCESS
```

---

# Empty Groups Are Valid

At this stage:

```text
AWS_Balerica_ReadOnly
```

may contain zero users.

```text
AWS_Balerica_Admins
```

may contain zero users.

That is acceptable.

Gate 07 is proving that the group objects exist and synchronize correctly.

---

# Part 5 — Verify the Groups from AWS

# Step 23 — Retrieve the Identity Store ID

```bash
SSO_REGION="us-east-1"

IDENTITY_STORE_ID=$(aws sso-admin list-instances \
    --region "$SSO_REGION" \
    --query "Instances[0].IdentityStoreId" \
    --output text)
```

Verify:

```bash
echo "$IDENTITY_STORE_ID"
```

---

# Step 24 — Retrieve AWS_Balerica_ReadOnly Group ID

Use the current Identity Store `GetGroupId` operation rather than relying on deprecated display-name filtering through `list-groups`.

```bash
AWS_READONLY_GROUP_ID=$(aws identitystore get-group-id \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --alternate-identifier "{
        \"UniqueAttribute\":{
            \"AttributePath\":\"displayName\",
            \"AttributeValue\":\"AWS_Balerica_ReadOnly\"
        }
    }" \
    --region "$SSO_REGION" \
    --query GroupId \
    --output text)
```

Verify:

```bash
echo "$AWS_READONLY_GROUP_ID"
```

---

# Step 25 — Retrieve AWS_Balerica_Operators Group ID

```bash
AWS_OPERATORS_GROUP_ID=$(aws identitystore get-group-id \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --alternate-identifier "{
        \"UniqueAttribute\":{
            \"AttributePath\":\"displayName\",
            \"AttributeValue\":\"AWS_Balerica_Operators\"
        }
    }" \
    --region "$SSO_REGION" \
    --query GroupId \
    --output text)
```

Verify:

```bash
echo "$AWS_OPERATORS_GROUP_ID"
```

---

# Step 26 — Retrieve AWS_Balerica_Admins Group ID

```bash
AWS_ADMINS_GROUP_ID=$(aws identitystore get-group-id \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --alternate-identifier "{
        \"UniqueAttribute\":{
            \"AttributePath\":\"displayName\",
            \"AttributeValue\":\"AWS_Balerica_Admins\"
        }
    }" \
    --region "$SSO_REGION" \
    --query GroupId \
    --output text)
```

Verify:

```bash
echo "$AWS_ADMINS_GROUP_ID"
```

---

# Step 27 — Describe All Three AWS Groups

```bash
aws identitystore describe-group \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --group-id "$AWS_READONLY_GROUP_ID" \
    --region "$SSO_REGION"
```

Then:

```bash
aws identitystore describe-group \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --group-id "$AWS_OPERATORS_GROUP_ID" \
    --region "$SSO_REGION"
```

Then:

```bash
aws identitystore describe-group \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --group-id "$AWS_ADMINS_GROUP_ID" \
    --region "$SSO_REGION"
```

Expected display names:

```text
AWS_Balerica_ReadOnly

AWS_Balerica_Operators

AWS_Balerica_Admins
```

---

# Part 6 — Verify Chewbacca in the AWS Identity Store

# Step 28 — Retrieve the AWS User ID

```bash
TEST_UPN="chewbacca@balerica-ai.org"
```

Run:

```bash
AWS_TEST_USER_ID=$(aws identitystore get-user-id \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --alternate-identifier "{
        \"UniqueAttribute\":{
            \"AttributePath\":\"userName\",
            \"AttributeValue\":\"$TEST_UPN\"
        }
    }" \
    --region "$SSO_REGION" \
    --query UserId \
    --output text)
```

Verify:

```bash
echo "$AWS_TEST_USER_ID"
```

---

# Step 29 — Describe the User

```bash
aws identitystore describe-user \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --user-id "$AWS_TEST_USER_ID" \
    --region "$SSO_REGION" \
    --query "{
        UserName:UserName,
        DisplayName:DisplayName,
        UserId:UserId
    }" \
    --output table
```

Expected:

```text
UserName:

chewbacca@balerica-ai.org
```

---

# Step 30 — List Operators Memberships

```bash
aws identitystore list-group-memberships \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --group-id "$AWS_OPERATORS_GROUP_ID" \
    --region "$SSO_REGION" \
    --query "GroupMemberships[].{
        MembershipId:MembershipId,
        UserId:MemberId.UserId
    }" \
    --output table
```

The output must contain:

```text
$AWS_TEST_USER_ID
```

---

# Step 31 — Verify the User Is Not an Admin

Run:

```bash
aws identitystore list-group-memberships \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --group-id "$AWS_ADMINS_GROUP_ID" \
    --region "$SSO_REGION" \
    --query "GroupMemberships[].MemberId.UserId" \
    --output table
```

The Chewbacca AWS User ID should not appear.

---

# Step 32 — Verify the User Is Not ReadOnly

```bash
aws identitystore list-group-memberships \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --group-id "$AWS_READONLY_GROUP_ID" \
    --region "$SSO_REGION" \
    --query "GroupMemberships[].MemberId.UserId" \
    --output table
```

The Chewbacca AWS User ID should not appear.

---

# Expected AWS Membership State

```text
chewbacca@balerica-ai.org

AWS_Balerica_ReadOnly
NO

AWS_Balerica_Operators
YES

AWS_Balerica_Admins
NO
```

The AWS state should match Entra.

---

# Gate 07 Core Proof

Entra:

```text
Chewbacca
    |
    v
AWS_Balerica_Operators
```

AWS:

```text
Chewbacca
    |
    v
AWS_Balerica_Operators
```

Therefore:

```text
ENTRA GROUP MEMBERSHIP
        |
        | SCIM
        v
AWS IAM IDENTITY CENTER GROUP MEMBERSHIP
```

has been proven.

---

# Part 7 — Provisioning Logs

Navigate:

```text
Microsoft Entra
    |
    v
Enterprise Applications
    |
    v
AWS IAM Identity Center
    |
    v
Provisioning
    |
    v
Provisioning logs
```

Locate events for:

```text
AWS_Balerica_ReadOnly

AWS_Balerica_Operators

AWS_Balerica_Admins

chewbacca@balerica-ai.org
```

Expected actions may include:

```text
Create Group

Update Group

Add Member

Update User
```

---

# Source-of-Truth Rule

From this point forward:

```text
MICROSOFT ENTRA ID
=
WORKFORCE IDENTITY SOURCE OF TRUTH
```

Therefore:

```text
Need to add someone to Operators?
```

Do:

```text
ENTRA
```

not:

```text
AWS IAM Identity Center
```

---

# Correct Workflow

```text
Entra User
    |
    v
Entra Group Membership
    |
    v
SCIM
    |
    v
IAM Identity Center Group Membership
```

---

# Incorrect Workflow

```text
Entra User
    |
    X
    |
Someone manually edits AWS membership
```

That creates identity drift.

---

# Important AWS Rule

Do not directly edit SCIM-managed group membership inside IAM Identity Center.

Changes belong in:

```text
Microsoft Entra ID
```

because:

```text
Entra
=
Source
```

and:

```text
IAM Identity Center
=
Provisioned Target
```

---

# Nested Groups

Do not build:

```text
AWS_Balerica_All
    |
    +-- AWS_Balerica_ReadOnly
    |
    +-- AWS_Balerica_Operators
    |
    +-- AWS_Balerica_Admins
```

and expect recursive membership synchronization.

Use direct group membership for this architecture.

---

# Why?

The Microsoft Entra provisioning service does not recursively unpack normal nested group membership for IAM Identity Center.

IAM Identity Center itself also does not support nested groups.

Use:

```text
USER -> GROUP
```

not:

```text
USER -> GROUP -> GROUP
```

---

# Part 8 — Optional Gate 06 Cleanup

Gate 06 created:

```text
AWS_SCIM_Gate06_Test
```

After all Gate 06 evidence has been collected, the instructor may remove that temporary group from the AWS IAM Identity Center Enterprise Application assignment.

Do not delete evidence before validation.

The production-style groups are now:

```text
AWS_Balerica_ReadOnly

AWS_Balerica_Operators

AWS_Balerica_Admins
```

---

# Do Not Delete the SCIM Test Objects Blindly

Remember:

```text
SCIM-managed objects
```

should be managed from:

```text
Entra
```

not manually deleted from AWS.

---

# Part 9 — Test an Entra Membership Change

This is optional but strongly recommended.

We want to prove:

```text
ENTRA CHANGE
        |
        v
AWS CHANGE
```

---

# Step 33 — Temporarily Remove Chewbacca from Operators

```bash
az ad group member remove \
    --group "$GROUP_OPERATORS" \
    --member-id "$TEST_USER_ID"
```

Verify:

```bash
az ad group member check \
    --group "$GROUP_OPERATORS" \
    --member-id "$TEST_USER_ID"
```

Expected:

```text
false
```

---

# Step 34 — Trigger Provisioning

Use:

```text
Provision on demand
```

or the approved synchronization method.

Then inspect AWS group membership.

Expected:

```text
Chewbacca
NOT IN
AWS_Balerica_Operators
```

---

# Step 35 — Restore Chewbacca to Operators

```bash
az ad group member add \
    --group "$GROUP_OPERATORS" \
    --member-id "$TEST_USER_ID"
```

Verify:

```bash
az ad group member check \
    --group "$GROUP_OPERATORS" \
    --member-id "$TEST_USER_ID"
```

Expected:

```text
true
```

Trigger provisioning again.

---

# Final State Must Be Restored

Gate 07 should finish with:

```text
Chewbacca
        |
        v
AWS_Balerica_Operators
```

in both:

```text
Microsoft Entra
```

and:

```text
AWS IAM Identity Center
```

---

# Important Difference From Gate 12

Gate 07 may briefly remove membership to prove SCIM synchronization.

Gate 12 will deliberately remove access as an authorization lifecycle demonstration.

Do not confuse:

```text
Testing synchronization
```

with:

```text
Final access revocation
```

---

# Screenshot Evidence

Students must capture:

## Screenshot 1 — Entra Groups

Show:

```text
AWS_Balerica_ReadOnly

AWS_Balerica_Operators

AWS_Balerica_Admins
```

---

## Screenshot 2 — Operators Membership

Show:

```text
AWS_Balerica_Operators
```

containing:

```text
chewbacca@balerica-ai.org
```

---

## Screenshot 3 — Enterprise Application Assignments

Show all three groups assigned to:

```text
AWS IAM Identity Center
```

---

## Screenshot 4 — Direct User Assignment Removed

Show that Chewbacca is represented through:

```text
AWS_Balerica_Operators
```

rather than relying on the old direct Gate 05 assignment.

---

## Screenshot 5 — Provisioning Success

Show successful provisioning for:

```text
AWS_Balerica_ReadOnly

AWS_Balerica_Operators

AWS_Balerica_Admins
```

---

## Screenshot 6 — AWS IAM Identity Center Groups

Show:

```text
AWS_Balerica_ReadOnly

AWS_Balerica_Operators

AWS_Balerica_Admins
```

inside the AWS identity store.

---

## Screenshot 7 — AWS Operators Membership

Show:

```text
AWS_Balerica_Operators
```

containing the AWS identity corresponding to:

```text
chewbacca@balerica-ai.org
```

---

## Screenshot 8 — AWS CLI Verification

Capture:

```bash
aws identitystore list-group-memberships \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --group-id "$AWS_OPERATORS_GROUP_ID" \
    --region "$SSO_REGION" \
    --query "GroupMemberships[].{
        MembershipId:MembershipId,
        UserId:MemberId.UserId
    }" \
    --output table
```

---

# Student Deliverables

Students submit:

```text
Entra Tenant ID

AWS IAM Identity Center Identity Store ID

AWS_Balerica_ReadOnly Entra Object ID

AWS_Balerica_Operators Entra Object ID

AWS_Balerica_Admins Entra Object ID

AWS_Balerica_ReadOnly AWS Group ID

AWS_Balerica_Operators AWS Group ID

AWS_Balerica_Admins AWS Group ID

Chewbacca Entra Object ID

Chewbacca AWS User ID

Operators Membership Verification

Provisioning Log Evidence

Screenshot Evidence
```

---

# Do Not Submit

```text
SCIM Tokens

Passwords

Access Keys

Session Tokens

Authentication Cookies

Private Keys
```

---

# Gate 07 Success Criteria

Gate 07 is complete when:

- [ ] Gate 06 SCIM remains healthy.
- [ ] `AWS_Balerica_ReadOnly` exists in Entra.
- [ ] `AWS_Balerica_Operators` exists in Entra.
- [ ] `AWS_Balerica_Admins` exists in Entra.
- [ ] Group Object IDs are recorded.
- [ ] Chewbacca is a direct member of `AWS_Balerica_Operators`.
- [ ] Chewbacca is not a member of `AWS_Balerica_Admins`.
- [ ] Chewbacca is not initially a member of `AWS_Balerica_ReadOnly`.
- [ ] All three groups are assigned to the AWS IAM Identity Center Enterprise Application.
- [ ] Gate 05 direct user assignment has been removed after group-based assignment is proven.
- [ ] SAML authentication still succeeds through group assignment.
- [ ] SCIM creates `AWS_Balerica_ReadOnly` in AWS.
- [ ] SCIM creates `AWS_Balerica_Operators` in AWS.
- [ ] SCIM creates `AWS_Balerica_Admins` in AWS.
- [ ] Chewbacca appears in the AWS Operators group.
- [ ] Chewbacca does not appear in the AWS Admins group.
- [ ] Chewbacca does not appear in the AWS ReadOnly group.
- [ ] Provisioning logs show successful synchronization.
- [ ] Students understand that group existence does not yet equal AWS authorization.
- [ ] Students understand that Entra is the source of truth.
- [ ] Students understand direct membership vs nested membership.

---

# Stop Conditions

Stop if:

```text
Entra Operators membership
!=
AWS Operators membership
```

Stop if:

```text
Chewbacca appears in AWS_Balerica_Admins
```

without intentional assignment.

Stop if one or more Balerica groups fail to provision.

Stop if students manually edit the SCIM-managed AWS group memberships to make the screenshots work.

Stop if:

```text
SAML stops working
```

after removing the old direct Enterprise Application assignment.

Fix group assignment before continuing.

---

# Troubleshooting Order

Use:

```text
Does Entra group exist?
        |
        v
Is user a DIRECT group member?
        |
        v
Is group assigned to Enterprise App?
        |
        v
Is group inside provisioning scope?
        |
        v
Did provisioning run?
        |
        v
Did AWS group get created?
        |
        v
Did AWS membership get created?
        |
        v
Does SAML still work?
```

---

# Common Failure 1 — Group Never Appears in AWS

Check:

```text
Enterprise Application assignment
```

then:

```text
Provisioning scope
```

then:

```text
Provisioning logs
```

---

# Common Failure 2 — Group Appears but Chewbacca Does Not

Check whether Chewbacca is a:

```text
DIRECT MEMBER
```

of:

```text
AWS_Balerica_Operators
```

Do not depend on nested groups.

---

# Common Failure 3 — Chewbacca Cannot Open AWS Application

Check:

```text
AWS_Balerica_Operators
```

is assigned to the Enterprise Application.

Do not immediately recreate the direct Gate 05 user assignment.

The purpose of Gate 07 is to prove group-based application assignment.

---

# Common Failure 4 — AWS Shows Two Similar Groups

Do not delete first.

Compare:

```text
Display Name

External ID

Provisioning Logs

Entra Object ID
```

Determine which object is SCIM-managed.

---

# Common Failure 5 — Membership Was Changed Directly in AWS

Correct the membership in:

```text
Microsoft Entra
```

then run provisioning again.

Do not make AWS the new source of truth.

---

# Current Identity Architecture

```text
                        MICROSOFT ENTRA ID
                               |
                               v
                         HUMAN USERS
                               |
                               v
                         ENTRA GROUPS
                               |
                +--------------+--------------+
                |                             |
               SAML                          SCIM
                |                             |
                v                             v
        Authentication                Identity Lifecycle
                |                             |
                +--------------+--------------+
                               |
                               v
                    AWS IAM IDENTITY CENTER
                               |
                               v
                       AWS GROUP OBJECTS
```

Still separately:

```text
AWS Managed Microsoft AD
        |
        v
corp.balericabank.com
        |
        v
BALBANK-APP01
```

and:

```text
BALBANK-APP01
        |
        v
BalericaLegacyBankEC2Role
        |
        v
AWS APIs
```

---

# What Gate 07 Proves

Gate 05:

```text
Entra can authenticate humans into AWS.
```

Gate 06:

```text
Entra can provision workforce identities into AWS.
```

Gate 07:

```text
Entra group membership can become
IAM Identity Center group membership.
```

The architecture now supports:

```text
USER
  |
  v
GROUP
  |
  v
AWS GROUP
```

The next missing piece is:

```text
WHAT MAY THAT GROUP DO?
```

---

# Next Gate — Gate 08

Gate 08 prepares the Balerica Bank resources for scoped authorization.

We will tag the estate:

```text
Project=BalericaBank

Environment=SEIR

Application=BalericaLegacyBank
```

and create an unrelated control resource such as:

```text
Project=OtherProject
```

Then Gate 09 can finally connect:

```text
AWS_Balerica_Operators
        |
        v
BalericaBank-Operator
Permission Set
        |
        v
Tagged Balerica Resources
```

Gate 07 establishes the groups.

Gate 08 identifies the resources.

Gate 09 connects them with authorization.
