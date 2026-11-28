# Gate 06 — Enable Microsoft Entra ID → AWS IAM Identity Center SCIM Provisioning

## SEIR Foundations — Module 1
### Balerica Bank Cross-Cloud IAM

---

# Objective

Gate 05 established:

```text
Microsoft Entra ID
        |
        | SAML 2.0
        v
AWS IAM Identity Center
```

SAML solved:

```text
AUTHENTICATION
```

It did **not** solve:

```text
USER PROVISIONING

GROUP PROVISIONING

GROUP MEMBERSHIP SYNCHRONIZATION

DEPROVISIONING
```

Gate 06 introduces:

```text
SCIM 2.0
```

so Microsoft Entra ID becomes the authoritative lifecycle source for AWS workforce identities.

At the end of Gate 06:

```text
Microsoft Entra ID
        |
        +----------------------+
        |                      |
      SAML                   SCIM
        |                      |
        v                      v
 Authentication       Users / Groups /
                      Memberships
        |                      |
        +----------+-----------+
                   |
                   v
        AWS IAM Identity Center
```

AWS supports SCIM 2.0 provisioning of users, groups, memberships, updates, and deprovisioning from Microsoft Entra ID.

---

# Gate 06 Mental Model

Students must understand:

```text
SAML
=
WHO ARE YOU?
```

```text
SCIM
=
WHO EXISTS?
```

and later:

```text
PERMISSION SETS
=
WHAT MAY YOU DO?
```

Therefore:

```text
SAML
!=
SCIM
!=
AWS AUTHORIZATION
```

---

# Architecture Before Gate 06

```text
Microsoft Entra ID
        |
        | SAML
        v
AWS IAM Identity Center
        |
        v
AWS Access Portal


Provisioning:
MANUAL
```

Gate 05 required a manually matching IAM Identity Center user because SAML itself does not create users.

---

# Architecture After Gate 06

```text
                    MICROSOFT ENTRA ID
                           |
             +-------------+-------------+
             |                           |
             v                           v
          SAML 2.0                    SCIM 2.0
             |                           |
             v                           v
      Authentication               Provisioning
                                         |
                              +----------+----------+
                              |          |          |
                              v          v          v
                            Users      Groups    Memberships
                              |
                              v
                    AWS IAM IDENTITY CENTER
```

Microsoft Entra is now the authoritative workforce identity system.

---

# Important Gate 05 Transition

Gate 05 manually created:

```text
chewbacca@balerica-ai.org
```

inside IAM Identity Center so SAML authentication could be tested before SCIM existed.

Do **not** immediately delete that identity.

Before automatic provisioning begins, verify that Entra and IAM Identity Center use matching unique values.

Required relationships:

```text
Entra UPN
        =
SCIM userName
        =
IAM Identity Center Username
        =
SAML NameID
```

AWS specifically requires the SAML `NameID` to match the IAM Identity Center username used for the provisioned identity.

If duplicate errors appear later:

```text
DO NOT START DELETING USERS RANDOMLY
```

Investigate matching attributes first.

---

# Gate 06 Test Strategy

We will keep:

```text
chewbacca@balerica-ai.org
```

for continuity.

But we will create a second identity purely to prove SCIM.

Example:

```text
scimtest@balerica-ai.org
```

and a temporary Entra security group:

```text
AWS_SCIM_Gate06_Test
```

This provides clean evidence that SCIM can:

```text
CREATE USER

CREATE GROUP

CREATE MEMBERSHIP
```

without relying on an identity that already existed manually.

---

# Prerequisites

Before beginning Gate 06:

- Gate 05 SAML federation works.
- AWS identity source is `External identity provider`.
- AWS Access Portal redirects to Microsoft Entra.
- Entra SAML authentication succeeds.
- IAM Identity Center organization instance is `ACTIVE`.
- AWS IAM Identity Center Enterprise Application exists in Entra.

---

# Step 1 — Verify IAM Identity Center

```bash
SSO_REGION="us-east-1"

INSTANCE_ARN=$(aws sso-admin list-instances \
    --region "$SSO_REGION" \
    --query "Instances[0].InstanceArn" \
    --output text)

IDENTITY_STORE_ID=$(aws sso-admin list-instances \
    --region "$SSO_REGION" \
    --query "Instances[0].IdentityStoreId" \
    --output text)
```

Verify:

```bash
echo "$INSTANCE_ARN"
echo "$IDENTITY_STORE_ID"
```

---

# Step 2 — Verify Gate 05 User

Example:

```bash
TEST_UPN="chewbacca@balerica-ai.org"
```

Retrieve:

```bash
aws identitystore get-user-id \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --alternate-identifier "{
        \"UniqueAttribute\":{
            \"AttributePath\":\"userName\",
            \"AttributeValue\":\"$TEST_UPN\"
        }
    }" \
    --region "$SSO_REGION"
```

The user should exist.

Do not modify it yet.

---

# Step 3 — Prepare the Fresh SCIM Test User

For this Gate use:

```text
scimtest@balerica-ai.org
```

The user must contain:

```text
First Name

Last Name

Display Name

User Principal Name
```

These attributes are particularly important because Microsoft currently documents `firstName`, `lastName`, `displayName`, and `userName` as required for successful provisioning into IAM Identity Center.

Example:

```text
First Name:
SCIM

Last Name:
Test

Display Name:
SCIM Test

UPN:
scimtest@balerica-ai.org
```

---

# Step 4 — Verify the SCIM Test User in Entra

Using Azure CLI:

```bash
SCIM_TEST_UPN="scimtest@balerica-ai.org"

az ad user show \
    --id "$SCIM_TEST_UPN" \
    --query "{
        DisplayName:displayName,
        UPN:userPrincipalName,
        ObjectId:id
    }" \
    --output table
```

Verify:

```text
UPN:
scimtest@balerica-ai.org
```

Record the Entra:

```text
Object ID
```

---

# Step 5 — Create the Temporary SCIM Test Group

Create:

```text
AWS_SCIM_Gate06_Test
```

This should be an Entra security group.

Example CLI:

```bash
SCIM_TEST_GROUP="AWS_SCIM_Gate06_Test"

az ad group create \
    --display-name "$SCIM_TEST_GROUP" \
    --mail-nickname "AWS_SCIM_Gate06_Test"
```

---

# Step 6 — Add the SCIM Test User to the Group

Get the user object ID:

```bash
SCIM_TEST_USER_ID=$(az ad user show \
    --id "$SCIM_TEST_UPN" \
    --query id \
    --output tsv)
```

Add membership:

```bash
az ad group member add \
    --group "$SCIM_TEST_GROUP" \
    --member-id "$SCIM_TEST_USER_ID"
```

Verify:

```bash
az ad group member list \
    --group "$SCIM_TEST_GROUP" \
    --query "[].{
        DisplayName:displayName,
        UPN:userPrincipalName,
        ObjectId:id
    }" \
    --output table
```

Expected:

```text
SCIM Test
scimtest@balerica-ai.org
```

---

# Nested Group Warning

For this lab:

```text
USER
  |
  v
GROUP
```

must be direct.

Do not use:

```text
USER
  |
  v
CHILD GROUP
  |
  v
PARENT GROUP
```

Microsoft Entra provisioning does not recursively provision users through nested group relationships for this integration, and IAM Identity Center itself does not support nested groups.

---

# Part 1 — Enable SCIM in AWS

# Step 7 — Open IAM Identity Center Settings

Navigate:

```text
AWS Console
    |
    v
IAM Identity Center
    |
    v
Settings
```

Locate:

```text
Automatic provisioning
```

At the beginning of Gate 06, the provisioning method should still effectively be:

```text
Manual
```

---

# Step 8 — Enable Automatic Provisioning

Choose:

```text
Enable
```

AWS immediately generates:

```text
SCIM endpoint
```

and:

```text
Access token
```

AWS currently displays these values when automatic provisioning is enabled.

---

# CRITICAL TOKEN WARNING

The SCIM access token is a secret.

Do not place it in:

```text
GitHub

Jira

Slack

README files

Screenshots

Student submissions

Source code

Shell history
```

---

# Step 9 — Copy the SCIM Endpoint

It will resemble:

```text
https://scim.REGION.amazonaws.com/IDENTIFIER/scim/v2
```

or AWS may provide a dual-stack form.

Record it temporarily as:

```text
SCIM_ENDPOINT
```

This endpoint itself is not the secret.

---

# Step 10 — Copy the SCIM Access Token

Choose:

```text
Show token
```

Copy the token.

AWS warns that this is the only opportunity to retrieve the generated token value from this dialog.

Store it temporarily in an approved secure location.

Do not screenshot it.

---

# SCIM Token Lifetime

AWS SCIM access tokens currently have a validity period of:

```text
1 year
```

AWS begins expiration reminders when a token has 90 days or less remaining.

Production environments therefore require:

```text
TOKEN ROTATION
```

not:

```text
CREATE IT ONCE
AND FORGET IT UNTIL 2037
```

---

# Token Rotation Architecture

IAM Identity Center supports up to two SCIM access tokens simultaneously, allowing a new token to be tested before the previous token is removed.

Conceptually:

```text
OLD TOKEN
   |
   +---- Working

NEW TOKEN
   |
   +---- Test
            |
            v
        Confirm
            |
            v
      Remove Old Token
```

We are not rotating tokens during Gate 06.

Students should understand that rotation exists.

---

# Step 11 — Confirm AWS Provisioning Method

After enabling automatic provisioning, return to:

```text
IAM Identity Center
    |
    v
Settings
    |
    v
Identity source
```

Expected:

```text
Provisioning method:

SCIM
```

AWS's current Microsoft Entra integration documentation explicitly shows this transition from manual provisioning to SCIM.

---

# Part 2 — Configure Microsoft Entra Provisioning

# Step 12 — Open the Enterprise Application

Navigate:

```text
Microsoft Entra
    |
    v
Enterprise applications
    |
    v
AWS IAM Identity Center
```

---

# Microsoft Portal Drift Rule

Microsoft may currently display the application as:

```text
AWS IAM Identity Center
```

or:

```text
AWS IAM Identity Center
(successor to AWS single sign-on)
```

Do not create another enterprise application because the display name changed.

Verify the:

```text
Object ID
```

and:

```text
Application ID
```

if necessary.

---

# Step 13 — Open Provisioning

Navigate:

```text
AWS IAM Identity Center
    |
    v
Provisioning
```

Current Microsoft documentation uses:

```text
+ New configuration
```

for this workflow.

Older or alternate portal views may instead first display:

```text
Provisioning Mode
Automatic
```

The architecture is the same.

---

# Step 14 — Configure the Tenant URL

For:

```text
Tenant URL
```

paste:

```text
AWS SCIM Endpoint
```

copied from IAM Identity Center.

---

# Step 15 — Configure the Secret Token

For:

```text
Secret Token
```

paste:

```text
AWS SCIM Access Token
```

Do not paste:

```text
AWS Access Key

Azure Client Secret

SAML Certificate

IAM Role ARN

Directory Password
```

The SCIM bearer token is the correct credential.

---

# Step 16 — Test Connection

Choose:

```text
Test Connection
```

Expected:

```text
Success
```

Microsoft's current AWS provisioning tutorial explicitly uses the AWS SCIM endpoint as the Tenant URL and the AWS token as the Secret Token.

---

# If Test Connection Fails

Do not immediately generate another token.

Check:

```text
Correct AWS Identity Center instance?

Correct SCIM endpoint?

Token copied completely?

Token expired?

Whitespace introduced?

Correct Entra enterprise application?
```

Then test again.

---

# Step 17 — Create the Provisioning Configuration

After successful connection:

```text
Create
```

The provisioning configuration now exists.

---

# Step 18 — Configure Provisioning Notifications

Navigate to:

```text
Provisioning
    |
    v
Properties
```

Microsoft currently recommends enabling:

```text
Notification Email
```

and:

```text
Prevent accidental deletion
```

for this integration.

For the classroom, use an instructor-approved notification address.

---

# Why Accidental Deletion Protection Matters

SCIM has the power to perform:

```text
CREATE

UPDATE

DISABLE

DELETE / DEPROVISION
```

Therefore a bad scope change can become:

```text
"Why did 800 students disappear?"
```

rather quickly.

Provisioning is automation.

Automation is useful precisely because it can make mistakes at machine speed.

---

# Part 3 — Review Attribute Mappings

# Step 19 — Open User Attribute Mapping

Navigate:

```text
Provisioning
    |
    v
Attribute Mapping
    |
    v
Users
```

Do not blindly change the default connector mappings.

First inspect them.

---

# Required IAM Identity Center User Attributes

At minimum, ensure the resulting SCIM user receives usable values for:

```text
userName

displayName

name.givenName

name.familyName
```

The test user must not have blank required identity values.

---

# Step 20 — Verify Username Mapping

For our architecture:

```text
Entra userPrincipalName
        |
        v
SCIM userName
```

should result in:

```text
scimtest@balerica-ai.org
```

This preserves the same identifier used by SAML.

Our invariant remains:

```text
SAML NameID
=
SCIM userName
=
IAM Identity Center Username
```

---

# Step 21 — Verify externalId

AWS recommends mapping:

```text
SCIM externalId
```

to an identifier that is:

```text
Unique

Always present

Stable

Unlikely to change
```

An immutable Entra object identifier is an appropriate example when supported by the connector mapping.

This prevents a user's AWS identity from being unnecessarily replaced merely because:

```text
Name changed

Email changed

UPN changed
```

---

# Step 22 — Verify Email Mapping

IAM Identity Center requires primary email values to be unique.

Avoid mapping multiple Entra attributes into multiple SCIM email values.

AWS currently does not support provisioning multi-valued email or phone-number attributes through this SCIM integration.

For the test account use one clear work email.

---

# Step 23 — Review Group Attribute Mapping

Navigate:

```text
Attribute Mapping
    |
    v
Groups
```

Current Microsoft documentation exposes target group attributes including:

```text
displayName

externalId

members
```

with `displayName` usable for filtering/matching.

Do not customize these mappings without a reason.

---

# Part 4 — Restrict the Provisioning Scope

# Step 24 — Choose Assigned Users and Groups

For this lab configure provisioning scope as:

```text
Sync only assigned users and groups
```

Do **not** use:

```text
Sync all users and groups
```

for the first implementation.

Microsoft specifically recommends starting with a small assigned scope before broader deployment.

---

# Why?

Our desired initial blast radius is:

```text
SCIM Test User

+

SCIM Test Group
```

not:

```text
ENTIRE ENTRA TENANT
```

---

# Step 25 — Assign the Test Group to the Enterprise Application

Navigate:

```text
Enterprise Applications
    |
    v
AWS IAM Identity Center
    |
    v
Users and groups
```

Add:

```text
AWS_SCIM_Gate06_Test
```

The group must contain:

```text
scimtest@balerica-ai.org
```

as a direct member.

---

# Step 26 — Verify the Application Assignment

The scope should now conceptually be:

```text
AWS IAM Identity Center Enterprise Application
              |
              v
    AWS_SCIM_Gate06_Test
              |
              v
    scimtest@balerica-ai.org
```

---

# Part 5 — Provision On Demand

We do not want to stare at the screen waiting for the normal synchronization cycle during class.

Use:

```text
Provision on demand
```

Microsoft supports this specifically for fast testing and troubleshooting.

---

# Step 27 — Provision the Test User

Navigate:

```text
Provisioning
    |
    v
Provision on demand
```

Search for:

```text
scimtest@balerica-ai.org
```

Select the user.

Choose:

```text
Provision
```

---

# Expected Result

Microsoft should show the provisioning stages and eventually:

```text
Success
```

The operation may display:

```text
Evaluate scope

Match user

Create user

Update attributes
```

depending on the current Entra UI.

---

# Step 28 — Inspect the Provisioning Result

Review the result carefully.

Look for:

```text
Source object

Target object

Matched attributes

Provisioning action

Status
```

Do not simply accept:

```text
green checkmark
```

without understanding what happened.

---

# Step 29 — Provision the Test Group

Use:

```text
Provision on demand
```

for:

```text
AWS_SCIM_Gate06_Test
```

Microsoft's on-demand group provisioning currently handles up to five members per group request, which is sufficient for this one-user Gate 06 group.

Expected:

```text
Group created

Membership created
```

---

# Part 6 — Verify From AWS

# Step 30 — Verify the SCIM User Exists

```bash
SCIM_TEST_UPN="scimtest@balerica-ai.org"
```

Run:

```bash
SCIM_USER_ID=$(aws identitystore get-user-id \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --alternate-identifier "{
        \"UniqueAttribute\":{
            \"AttributePath\":\"userName\",
            \"AttributeValue\":\"$SCIM_TEST_UPN\"
        }
    }" \
    --region "$SSO_REGION" \
    --query UserId \
    --output text)
```

Verify:

```bash
echo "$SCIM_USER_ID"
```

Expected:

```text
xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx
```

---

# Step 31 — Describe the SCIM User

```bash
aws identitystore describe-user \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --user-id "$SCIM_USER_ID" \
    --region "$SSO_REGION" \
    --output json
```

Verify:

```text
UserName

DisplayName

Name

Emails
```

Expected username:

```text
scimtest@balerica-ai.org
```

---

# Step 32 — Verify the SCIM Group Exists

```bash
SCIM_TEST_GROUP="AWS_SCIM_Gate06_Test"
```

Retrieve:

```bash
SCIM_GROUP_ID=$(aws identitystore get-group-id \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --alternate-identifier "{
        \"UniqueAttribute\":{
            \"AttributePath\":\"displayName\",
            \"AttributeValue\":\"$SCIM_TEST_GROUP\"
        }
    }" \
    --region "$SSO_REGION" \
    --query GroupId \
    --output text)
```

Verify:

```bash
echo "$SCIM_GROUP_ID"
```

---

# Step 33 — Describe the Group

```bash
aws identitystore describe-group \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --group-id "$SCIM_GROUP_ID" \
    --region "$SSO_REGION" \
    --output json
```

Expected:

```text
DisplayName:

AWS_SCIM_Gate06_Test
```

---

# Step 34 — Verify Group Membership

Run:

```bash
aws identitystore list-group-memberships \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --group-id "$SCIM_GROUP_ID" \
    --region "$SSO_REGION" \
    --query "GroupMemberships[].{
        MembershipId:MembershipId,
        UserId:MemberId.UserId
    }" \
    --output table
```

Verify that:

```text
$SCIM_USER_ID
```

appears as a member.

---

# Gate 06 Core Proof

Students must be able to show:

```text
MICROSOFT ENTRA
```

contains:

```text
AWS_SCIM_Gate06_Test
        |
        v
scimtest@balerica-ai.org
```

and AWS contains:

```text
AWS IAM IDENTITY CENTER
        |
        v
AWS_SCIM_Gate06_Test
        |
        v
scimtest@balerica-ai.org
```

That is the central Gate 06 proof.

---

# Part 7 — Start Automatic Provisioning

Once on-demand provisioning succeeds:

```text
Provisioning
    |
    v
Start Provisioning
```

This enables the normal Microsoft Entra provisioning cycle.

Microsoft currently documents the normal incremental cycle at roughly:

```text
40 minutes
```

for this integration, so classroom validation should use on-demand provisioning first.

---

# Do Not Wait 40 Minutes During Class

The correct classroom workflow is:

```text
Configure SCIM
       |
       v
Test Connection
       |
       v
Provision On Demand
       |
       v
Verify AWS
       |
       v
Start Provisioning
```

Not:

```text
Click Start
   |
   v
Everyone stare at Zoom
for 40 minutes
```

---

# Part 8 — Provisioning Logs

Navigate:

```text
Enterprise Application
        |
        v
Provisioning
        |
        v
Provisioning logs
```

Students should identify:

```text
User

Action

Status

Timestamp

Source

Target
```

Microsoft recommends using provisioning logs and provisioning status to monitor this integration.

---

# Gate 06 Troubleshooting Model

Use:

```text
ENTRA OBJECT
      |
      v
APPLICATION ASSIGNMENT
      |
      v
PROVISIONING SCOPE
      |
      v
ATTRIBUTE MAPPING
      |
      v
SCIM CONNECTION
      |
      v
AWS IDENTITY STORE
```

---

# Common Failure 1 — Test Connection Fails

Check:

```text
SCIM endpoint

Access token

Whitespace

Correct AWS Identity Center instance

Token expiration
```

Do not modify SAML.

SAML and SCIM are separate paths.

---

# Common Failure 2 — User Is Out of Scope

Check:

```text
Enterprise application assignment
```

and:

```text
Provisioning Scope
=
Sync only assigned users and groups
```

---

# Common Failure 3 — Missing Required Attributes

Check the Entra user:

```text
Given Name

Surname

Display Name

UPN
```

Microsoft currently documents failures when the AWS user lacks required first name, last name, display name, or username values.

---

# Common Failure 4 — Duplicate User

Possible causes:

```text
Existing manual Gate 05 user

Duplicate username

Duplicate primary email

Bad matching attribute

Duplicate externalId
```

AWS requires username, primary email, and external ID values used for provisioning to remain unique.

Do not immediately delete the existing AWS identity.

Compare attributes first.

---

# Common Failure 5 — Group Exists but User Is Missing

Check:

```text
Is the user a DIRECT member?
```

Do not rely on nested groups.

---

# Common Failure 6 — Entra Says Success but AWS Looks Wrong

Use:

```bash
aws identitystore describe-user
```

```bash
aws identitystore describe-group
```

```bash
aws identitystore list-group-memberships
```

Then inspect:

```text
Entra Provisioning Logs
```

AWS also records SCIM API activity in CloudTrail, which is useful when the Entra provisioning UI does not expose enough detail.

---

# Common Failure 7 — Somebody Edited AWS Directly

Once SCIM becomes authoritative:

```text
MICROSOFT ENTRA
=
SOURCE OF TRUTH
```

Avoid manually changing:

```text
SCIM-managed users

SCIM-managed groups

SCIM-managed memberships
```

inside IAM Identity Center.

AWS warns that direct Identity Store mutations alongside SCIM can create drift because SCIM synchronization is delta-based and may not automatically undo out-of-band changes.

---

# Source-of-Truth Rule

After Gate 06:

```text
Need a new AWS workforce user?
        |
        v
CREATE IN ENTRA
```

```text
Need to modify workforce group membership?
        |
        v
CHANGE ENTRA GROUP
```

Not:

```text
Go manually edit AWS
```

---

# SAML + SCIM Alignment Check

For each user:

```text
Entra userPrincipalName
        |
        +-------------------+
        |                   |
        v                   v
  SAML NameID          SCIM userName
        |                   |
        +---------+---------+
                  |
                  v
      IAM Identity Center Username
```

If these diverge:

```text
Authentication may fail
```

even while:

```text
Provisioning succeeds
```

or vice versa.

---

# Screenshot Evidence

Students must capture:

## Screenshot 1 — AWS Automatic Provisioning

Show:

```text
Provisioning Method:

SCIM
```

Do **not** show the access token.

---

## Screenshot 2 — Entra Provisioning Connection

Show:

```text
AWS IAM Identity Center

Provisioning Configuration

Connection Successful
```

Do not expose the Secret Token.

---

## Screenshot 3 — Provisioning Scope

Show:

```text
Sync only assigned users and groups
```

---

## Screenshot 4 — User Mapping

Show the relevant mappings including:

```text
userName
```

and required identity attributes.

---

## Screenshot 5 — Group Mapping

Show:

```text
displayName

members
```

and applicable mappings.

---

## Screenshot 6 — Entra Test Group

Show:

```text
AWS_SCIM_Gate06_Test
```

containing:

```text
scimtest@balerica-ai.org
```

---

## Screenshot 7 — Provision on Demand

Show successful provisioning of:

```text
scimtest@balerica-ai.org
```

---

## Screenshot 8 — AWS Identity Store

Show:

```text
scimtest@balerica-ai.org
```

inside IAM Identity Center.

---

## Screenshot 9 — AWS Group

Show:

```text
AWS_SCIM_Gate06_Test
```

and the synchronized membership.

---

## Screenshot 10 — Provisioning Logs

Show successful:

```text
Create / Update User

Create / Update Group

Membership synchronization
```

---

# Student Deliverables

Students submit:

```text
IAM Identity Store ID

Provisioning Method

SCIM Test UPN

Entra Test User Object ID

SCIM Test Group Name

Entra Test Group Object ID

AWS SCIM User ID

AWS SCIM Group ID

Group Membership Verification

Provision-on-Demand Result

Provisioning Log Evidence
```

---

# Students Do NOT Submit

```text
SCIM Access Token

Passwords

Authentication Cookies

Azure Tokens

AWS Access Keys

Session Tokens
```

---

# Gate 06 Success Criteria

Gate 06 is complete when:

- [ ] Gate 05 SAML authentication still succeeds.
- [ ] AWS identity source remains `External identity provider`.
- [ ] AWS automatic provisioning is enabled.
- [ ] Provisioning method is `SCIM`.
- [ ] SCIM endpoint was captured.
- [ ] SCIM token was captured securely.
- [ ] Token was not committed or screenshotted.
- [ ] Entra provisioning configuration exists.
- [ ] `Test Connection` succeeds.
- [ ] Provisioning notifications are configured.
- [ ] Accidental deletion protection is enabled.
- [ ] User attribute mappings were reviewed.
- [ ] Group attribute mappings were reviewed.
- [ ] Username mapping aligns with the SAML NameID strategy.
- [ ] Provisioning scope is limited to assigned users and groups.
- [ ] Fresh SCIM test user exists in Entra.
- [ ] Fresh SCIM test group exists in Entra.
- [ ] Test user is a direct group member.
- [ ] Test group is assigned to the Enterprise Application.
- [ ] On-demand user provisioning succeeds.
- [ ] On-demand group provisioning succeeds.
- [ ] User appears in AWS IAM Identity Center.
- [ ] Group appears in AWS IAM Identity Center.
- [ ] Group membership appears in AWS IAM Identity Center.
- [ ] Provisioning logs show successful synchronization.
- [ ] Automatic provisioning has been started.
- [ ] Students can explain SAML vs SCIM.
- [ ] Students understand Entra is now the workforce identity source of truth.

---

# Stop Conditions

Stop if:

```text
Test Connection != Success
```

Stop if:

```text
SCIM token was exposed
```

If exposed:

```text
ROTATE TOKEN
```

before continuing.

Stop if:

```text
userName
!=
intended SAML NameID
```

Stop if the student configured:

```text
Sync all users and groups
```

without explicit instructor approval.

Stop if:

```text
Provision On Demand
```

fails.

Do not proceed to Gate 07 until:

```text
USER
+
GROUP
+
MEMBERSHIP
```

are all visible in IAM Identity Center.

---

# Final Gate 06 Architecture

```text
                       MICROSOFT ENTRA ID
                              |
               +--------------+--------------+
               |                             |
               v                             v
            SAML 2.0                      SCIM 2.0
               |                             |
               v                             v
        Authentication                 Provisioning
                                             |
                       +---------------------+--------------------+
                       |                     |                    |
                       v                     v                    v
                     Users                 Groups             Memberships
                       |                     |                    |
                       +---------------------+--------------------+
                                             |
                                             v
                                  AWS IAM IDENTITY CENTER
                                             |
                                             v
                                     AWS Access Portal
```

Separately:

```text
AWS Managed Microsoft AD
        |
        v
corp.balericabank.com
        |
        v
BALBANK-APP01
```

Separately:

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

# What Gate 06 Proves

Gate 05 proved:

```text
Entra can authenticate a human into AWS.
```

Gate 06 proves:

```text
Entra can create and maintain
the workforce identity objects
that AWS uses.
```

We now have:

```text
ENTRA
=
IDENTITY AUTHORITY
```

```text
SAML
=
AUTHENTICATION TRANSPORT
```

```text
SCIM
=
IDENTITY LIFECYCLE TRANSPORT
```

```text
IAM IDENTITY CENTER
=
AWS WORKFORCE ACCESS BROKER
```

The only major thing still missing is:

```text
AUTHORIZATION
```

---

# Next Gate — Gate 07

Gate 07 replaces the temporary:

```text
AWS_SCIM_Gate06_Test
```

concept with our actual Balerica workforce groups:

```text
AWS_Balerica_ReadOnly

AWS_Balerica_Operators

AWS_Balerica_Admins
```

The architecture begins becoming:

```text
Entra User
      |
      v
Entra Group
      |
      | SCIM
      v
IAM Identity Center Group
      |
      v
Permission Set
      |
      v
AWS Account
```

That is where identity finally starts turning into authorization.
