# Gate 12 — Remove Entra Group Access and Prove AWS Revocation

## SEIR Foundations — Module 1
### Balerica Bank Cross-Cloud IAM

---

# Objective

Gate 10 proved:

```text
AUTHORIZED USER
+
AUTHORIZED RESOURCE
=
SUCCESS
```

Gate 11 proved:

```text
AUTHORIZED USER
+
UNAUTHORIZED RESOURCE
=
DENY
```

Gate 12 changes a completely different variable.

We do **not** change:

```text
AWS Resource

Permission Set

IAM Policy

AWS Account Assignment

AWS Managed Microsoft AD

BALBANK-APP01
```

We change only:

```text
ENTRA GROUP MEMBERSHIP
```

Specifically:

```text
chewbacca@balerica-ai.org
```

is removed from:

```text
AWS_Balerica_Operators
```

in Microsoft Entra ID.

The expected result is:

```text
ACCESS ON
    |
    v
REMOVE ENTRA GROUP MEMBERSHIP
    |
    v
SCIM
    |
    v
AWS GROUP MEMBERSHIP REMOVED
    |
    v
NEW AWS SESSION
    |
    v
ACCESS OFF
```

---

# Final Lab Question

Can Microsoft Entra ID remove a user's AWS workforce authorization without anyone modifying the AWS application infrastructure?

Expected answer:

```text
YES
```

---

# Critical Gate 12 Rule

Do **not** remove:

```text
AWS_Balerica_Operators
```

from the AWS account.

Do **not** remove:

```text
BalericaBank-Operator
```

from the group.

Do **not** delete:

```text
BalericaBank-Operator
```

Do **not** edit:

```text
balerica_operator_policy.json
```

Do **not** modify:

```text
BALBANK-APP01
```

The group and Permission Set remain valid.

Only Chewbacca stops belonging to the group.

---

# Architecture Before Gate 12

```text
                       MICROSOFT ENTRA ID
                              |
                              v
                         CHEWBACCA
                              |
                              v
                    AWS_Balerica_Operators
                              |
                             SCIM
                              |
                              v
                    AWS IAM Identity Center
                              |
                              v
                    AWS_Balerica_Operators
                              |
                              v
                    BalericaBank-Operator
                              |
                              v
                         AWS ACCOUNT
                              |
                              v
                  Project=BalericaBank
                              |
                              v
                       BALBANK-APP01

                         ACCESS ON
```

---

# Architecture After Gate 12

```text
                       MICROSOFT ENTRA ID
                              |
                              v
                         CHEWBACCA

                              X

                    AWS_Balerica_Operators
                              |
                             SCIM
                              |
                              v
                    AWS IAM Identity Center
                              |
                              v
                    AWS_Balerica_Operators
                              |
                              v
                    BalericaBank-Operator
                              |
                              v
                         AWS ACCOUNT
```

The infrastructure remains.

The group remains.

The Permission Set remains.

The account assignment remains.

Chewbacca's membership does not.

Result:

```text
CHEWBACCA
NO LONGER RECEIVES
BalericaBank-Operator
```

---

# Important AWS Behavior

Removing a user from a group that grants AWS account access prevents that user from creating new sessions based on that group after the membership change reaches IAM Identity Center.

It does **not** necessarily destroy an already-issued IAM role session immediately.

AWS states that existing AWS account role sessions continue until their configured session duration expires.

Our Gate 09 Permission Set used:

```text
Session Duration:

PT1H
```

Therefore an old Operator role session may remain usable for up to its remaining one-hour lifetime.

That is expected.

---

# Gate 12 Tests New Authorization

The Gate 12 question is not:

```text
Can I somehow kill every existing AWS credential instantly?
```

The Gate 12 question is:

```text
Can Chewbacca obtain a NEW
BalericaBank-Operator session?
```

Expected:

```text
NO
```

---

# Another Important Distinction

After removal from:

```text
AWS_Balerica_Operators
```

Chewbacca may still be able to authenticate through Microsoft Entra and reach IAM Identity Center.

That is not a failure.

The desired result is:

```text
AUTHENTICATION
MAY STILL SUCCEED
```

while:

```text
BalericaBank-Operator
AUTHORIZATION
IS GONE
```

AWS explicitly distinguishes removal of group-based account access from disabling the user's entire IAM Identity Center identity.

---

# Gate 12 Mental Model

Before:

```text
IDENTITY
+
GROUP
+
PERMISSION SET
=
ACCESS
```

After:

```text
IDENTITY
-
GROUP
=
NO PERMISSION SET ACCESS
```

---

# Prerequisites

Before beginning Gate 12:

- Gate 10 must have passed.
- Gate 11 must have passed.
- Chewbacca must still exist in Entra.
- Chewbacca must still exist in IAM Identity Center.
- Chewbacca must currently belong to `AWS_Balerica_Operators`.
- `AWS_Balerica_Operators` must still be assigned `BalericaBank-Operator`.
- The Permission Set must still be provisioned to the AWS account.
- No direct Chewbacca account assignment should exist.
- BALBANK-APP01 must remain healthy.

---

# Part 1 — Record the ACCESS ON Baseline

Do not revoke anything yet.

First prove:

```text
ACCESS ON
```

---

# Step 1 — Define Variables

```bash
TEST_UPN="chewbacca@balerica-ai.org"

GROUP_OPERATORS="AWS_Balerica_Operators"

AWS_REGION="us-east-1"

SSO_REGION="us-east-1"

OPERATOR_PROFILE="balerica-operator"

PERMISSION_SET_NAME="BalericaBank-Operator"
```

---

# Step 2 — Verify Entra Membership

Retrieve Chewbacca's Entra Object ID:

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

Check membership:

```bash
az ad group member check \
    --group "$GROUP_OPERATORS" \
    --member-id "$TEST_USER_ID"
```

Expected:

```text
true
```

This is the:

```text
ACCESS ON
```

source state.

---

# Step 3 — Retrieve IAM Identity Center Information

```bash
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

# Step 4 — Retrieve Chewbacca's AWS User ID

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

# Step 5 — Retrieve the AWS Operators Group ID

```bash
AWS_OPERATORS_GROUP_ID=$(aws identitystore get-group-id \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --alternate-identifier '{
        "UniqueAttribute":{
            "AttributePath":"displayName",
            "AttributeValue":"AWS_Balerica_Operators"
        }
    }' \
    --region "$SSO_REGION" \
    --query GroupId \
    --output text)
```

Verify:

```bash
echo "$AWS_OPERATORS_GROUP_ID"
```

---

# Step 6 — Verify AWS Membership Before Revocation

```bash
aws identitystore list-group-memberships \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --group-id "$AWS_OPERATORS_GROUP_ID" \
    --region "$SSO_REGION" \
    --query "GroupMemberships[?MemberId.UserId=='${AWS_TEST_USER_ID}'].{
        MembershipId:MembershipId,
        UserId:MemberId.UserId
    }" \
    --output json
```

Expected:

```text
One membership object
```

This is the AWS-side:

```text
ACCESS ON
```

state.

---

# Part 2 — Verify the Permission Architecture Before Revocation

Gate 12 must prove that we did not destroy the authorization architecture.

---

# Step 7 — Locate BalericaBank-Operator

Find the Permission Set ARN.

Example:

```bash
PERMISSION_SET_ARN=""

for PS in $(aws sso-admin list-permission-sets \
    --instance-arn "$INSTANCE_ARN" \
    --region "$SSO_REGION" \
    --query "PermissionSets[]" \
    --output text)
do
    NAME=$(aws sso-admin describe-permission-set \
        --instance-arn "$INSTANCE_ARN" \
        --permission-set-arn "$PS" \
        --region "$SSO_REGION" \
        --query "PermissionSet.Name" \
        --output text)

    if [ "$NAME" = "$PERMISSION_SET_NAME" ]; then
        PERMISSION_SET_ARN="$PS"
        break
    fi
done
```

Verify:

```bash
echo "$PERMISSION_SET_ARN"
```

---

# Step 8 — Verify the Group Account Assignment

```bash
aws sso-admin list-account-assignments \
    --instance-arn "$INSTANCE_ARN" \
    --account-id "$(aws sts get-caller-identity --query Account --output text)" \
    --permission-set-arn "$PERMISSION_SET_ARN" \
    --region "$SSO_REGION" \
    --output table
```

Expected principal:

```text
GROUP

AWS_Balerica_Operators Group ID
```

Record this evidence.

We will verify it again after revocation.

---

# Step 9 — Verify No Direct Chewbacca Assignment Exists

Run:

```bash
AWS_ACCOUNT_ID=$(aws sts get-caller-identity \
    --query Account \
    --output text)
```

Then:

```bash
aws sso-admin list-account-assignments \
    --instance-arn "$INSTANCE_ARN" \
    --account-id "$AWS_ACCOUNT_ID" \
    --permission-set-arn "$PERMISSION_SET_ARN" \
    --region "$SSO_REGION" \
    --query "AccountAssignments[?PrincipalType=='USER' && PrincipalId=='${AWS_TEST_USER_ID}']" \
    --output json
```

Expected:

```text
[]
```

If Chewbacca has a direct assignment:

```text
STOP
```

Gate 12 will not be a clean group-driven revocation test.

---

# Why This Matters

The desired architecture is:

```text
Chewbacca
    |
    v
Operators Group
    |
    v
Permission Set
```

not:

```text
Chewbacca
    |
    +------ Operators Group
    |
    +------ Direct Permission Assignment
```

---

# Part 3 — Capture a Fresh ACCESS ON Proof

Before removing membership, use the Operator profile:

```bash
aws sts get-caller-identity \
    --profile "$OPERATOR_PROFILE"
```

Expected:

```text
AWSReservedSSO_BalericaBank-Operator_...
```

This becomes the final:

```text
ACCESS ON
```

evidence.

---

# Part 4 — Remove Chewbacca from Operators in Entra

Now change the one permitted variable.

Run:

```bash
az ad group member remove \
    --group "$GROUP_OPERATORS" \
    --member-id "$TEST_USER_ID"
```

No AWS command performs the revocation.

The change originates in:

```text
MICROSOFT ENTRA ID
```

---

# Step 10 — Verify Entra Membership Is Gone

```bash
az ad group member check \
    --group "$GROUP_OPERATORS" \
    --member-id "$TEST_USER_ID"
```

Expected:

```text
false
```

This proves the identity-source change succeeded.

---

# Source-of-Truth State

We now have:

```text
ENTRA

Chewbacca
    X
    |
AWS_Balerica_Operators
```

But AWS may not yet reflect it.

That is why SCIM exists.

---

# Part 5 — Trigger / Verify SCIM Synchronization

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
```

The goal is to propagate the group-membership delta.

---

# Classroom Option — Provision on Demand

Where the current Entra interface permits it, use:

```text
Provision on demand
```

against:

```text
AWS_Balerica_Operators
```

to process the group update.

Microsoft's on-demand provisioning supports group updates for small groups, currently up to five members per request.

For this lab, that is sufficient.

---

# Important

Do not:

```text
Re-add Chewbacca
```

just to make Provision on Demand easier.

The object state we are testing is:

```text
MEMBERSHIP REMOVED
```

---

# If Provision on Demand Does Not Surface the Removal

Use the normal automatic provisioning cycle.

Monitor:

```text
Provisioning Logs
```

until the group membership update is processed.

Do not compensate by manually deleting the AWS membership.

AWS recommends that SCIM-managed users, groups, and memberships be changed from the external identity provider rather than directly in IAM Identity Center.

---

# Part 6 — Verify AWS Membership Is Gone

After provisioning completes:

```bash
aws identitystore list-group-memberships \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --group-id "$AWS_OPERATORS_GROUP_ID" \
    --region "$SSO_REGION" \
    --query "GroupMemberships[?MemberId.UserId=='${AWS_TEST_USER_ID}'].{
        MembershipId:MembershipId,
        UserId:MemberId.UserId
    }" \
    --output json
```

Expected:

```json
[]
```

This is the critical Gate 12 SCIM proof.

---

# Important — Do Not Require User Deletion

Chewbacca's user object may still exist in IAM Identity Center.

That is acceptable.

Gate 12 is proving:

```text
GROUP MEMBERSHIP REVOCATION
```

not:

```text
USER DELETION
```

AWS explicitly supports group-driven authorization where adding or removing users from a group dynamically grants or removes access to assigned accounts and applications.

---

# Verify the User Object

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

The user may still be present.

That does not restore Operator access.

---

# Part 7 — Prove the AWS Architecture Did Not Change

This is essential.

The revocation must come from Entra membership.

---

# Step 11 — Verify Operators Group Still Exists

```bash
aws identitystore describe-group \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --group-id "$AWS_OPERATORS_GROUP_ID" \
    --region "$SSO_REGION" \
    --query "{
        DisplayName:DisplayName,
        GroupId:GroupId
    }" \
    --output table
```

Expected:

```text
AWS_Balerica_Operators
```

---

# Step 12 — Verify Permission Set Still Exists

```bash
aws sso-admin describe-permission-set \
    --instance-arn "$INSTANCE_ARN" \
    --permission-set-arn "$PERMISSION_SET_ARN" \
    --region "$SSO_REGION" \
    --query "PermissionSet.{
        Name:Name,
        SessionDuration:SessionDuration,
        PermissionSetArn:PermissionSetArn
    }" \
    --output table
```

Expected:

```text
Name:
BalericaBank-Operator
```

---

# Step 13 — Verify Group Account Assignment Still Exists

```bash
aws sso-admin list-account-assignments \
    --instance-arn "$INSTANCE_ARN" \
    --account-id "$AWS_ACCOUNT_ID" \
    --permission-set-arn "$PERMISSION_SET_ARN" \
    --region "$SSO_REGION" \
    --query "AccountAssignments[?PrincipalType=='GROUP' && PrincipalId=='${AWS_OPERATORS_GROUP_ID}']" \
    --output table
```

Expected:

```text
GROUP ASSIGNMENT STILL PRESENT
```

This is important.

We are not removing access from:

```text
AWS_Balerica_Operators
```

We are removing Chewbacca from that group.

---

# Final Authorization Relationship

Before:

```text
Chewbacca
    |
    v
AWS_Balerica_Operators
    |
    v
BalericaBank-Operator
```

After:

```text
Chewbacca

    X

AWS_Balerica_Operators
    |
    v
BalericaBank-Operator
```

---

# Part 8 — End the Old Local SSO Session

Gate 12 must use a fresh session.

Run:

```bash
aws sso logout
```

AWS CLI documents that this removes cached IAM Identity Center access tokens and cached temporary credentials for SSO profiles on the machine.

---

# Important

`aws sso logout` affects locally cached SSO sessions.

It does not retroactively invalidate IAM role credentials that may already exist elsewhere.

Existing AWS role sessions can remain valid until their configured session duration expires.

Therefore:

```text
DO NOT TEST GATE 12
WITH AN OLD SHELL
USING OLD ROLE CREDENTIALS
```

---

# Recommended Classroom Procedure

Use:

```text
NEW TERMINAL
+
FRESH BROWSER
+
FRESH SSO LOGIN
```

after the membership update.

---

# Part 9 — Test Fresh Browser Access

Open a new private/incognito browser.

Authenticate as:

```text
chewbacca@balerica-ai.org
```

Expected:

```text
Entra Authentication
MAY SUCCEED
```

The AWS Access Portal may still load.

But:

```text
BalericaBank-Operator
```

must no longer be available through the Operators group.

---

# Expected Browser Result

Before Gate 12:

```text
AWS Account
    |
    v
BalericaBank-Operator
```

After Gate 12:

```text
AWS Account / Role Assignment
from AWS_Balerica_Operators

NOT AVAILABLE
```

Depending on what other assignments the user has, the portal may:

```text
show no AWS accounts
```

or:

```text
show other unrelated assignments
```

That is fine.

The required result is:

```text
BalericaBank-Operator
IS GONE
```

---

# Part 10 — Test a Fresh AWS CLI Session

Run:

```bash
aws sso login \
    --profile "$OPERATOR_PROFILE"
```

Authentication to IAM Identity Center itself may succeed.

That alone does not prove the Operator role is still available.

---

# Attempt to Obtain AWS Credentials

Run:

```bash
aws sts get-caller-identity \
    --profile "$OPERATOR_PROFILE"
```

Expected:

```text
FAILURE TO OBTAIN
BalericaBank-Operator
AWS CREDENTIALS
```

The exact error text can vary depending on:

```text
AWS CLI version

SSO cache state

Portal state

Role credential retrieval path
```

Therefore do not require one exact error string.

The required fact is:

```text
A NEW
BalericaBank-Operator
ROLE SESSION
CANNOT BE CREATED
```

---

# Critical Teaching Point

This may happen:

```text
aws sso login
SUCCESS
```

followed by:

```text
aws sts get-caller-identity
FAILS FOR BalericaBank-Operator
```

That is an excellent Gate 12 result.

Why?

Because:

```text
IDENTITY AUTHENTICATION
STILL WORKS
```

while:

```text
AWS AUTHORIZATION
HAS BEEN REVOKED
```

---

# Authentication vs Authorization — Final Proof

```text
ENTRA LOGIN

SUCCESS
```

does not imply:

```text
AWS ROLE

AVAILABLE
```

That distinction has now been proven in both directions.

---

# Part 11 — Verify BALBANK-APP01 Was Not Changed

Using the instructor/admin verification identity:

```bash
BALBANK_INSTANCE_ID=$(aws ec2 describe-instances \
    --region "$AWS_REGION" \
    --filters \
        "Name=tag:Name,Values=BALBANK-APP01" \
    --query "Reservations[0].Instances[0].InstanceId" \
    --output text)
```

Then:

```bash
aws ec2 describe-instances \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --region "$AWS_REGION" \
    --query "Reservations[0].Instances[0].{
        InstanceId:InstanceId,
        State:State.Name,
        Project:Tags[?Key=='Project']|[0].Value,
        Environment:Tags[?Key=='Environment']|[0].Value,
        Application:Tags[?Key=='Application']|[0].Value
    }" \
    --output table
```

Expected:

```text
Project:
BalericaBank

Environment:
SEIR

Application:
BalericaLegacyBank
```

Nothing about Gate 12 should alter those values.

---

# Part 12 — Verify AWS Managed AD Health

The Windows identity plane must remain untouched.

Inside BALBANK-APP01:

```powershell
Get-CimInstance Win32_ComputerSystem |
    Select-Object `
        Name,
        Domain,
        PartOfDomain
```

Expected:

```text
Name:
BALBANK-APP01

Domain:
corp.balericabank.com

PartOfDomain:
True
```

Then:

```powershell
Test-ComputerSecureChannel
```

Expected:

```text
True
```

---

# Why This Matters

Gate 12 removed:

```text
HUMAN AWS AUTHORIZATION
```

It did not remove:

```text
WINDOWS COMPUTER IDENTITY
```

BALBANK-APP01 remains:

```text
BALBANK-APP01$
```

inside:

```text
corp.balericabank.com
```

regardless of whether Chewbacca may enter the AWS account.

---

# Part 13 — Verify the EC2 Workload Role

Gate 12 also does not alter:

```text
BalericaLegacyBankEC2Role
```

The EC2 workload continues to use its own AWS workload identity.

The conceptual separation is:

```text
Chewbacca
=
Human Workforce Identity
```

versus:

```text
BalericaLegacyBankEC2Role
=
EC2 Workload Identity
```

Removing one does not remove the other.

---

# Gate 12 Control Matrix

| Component | Before | After |
|---|---|---|
| Entra Chewbacca user | Exists | Exists |
| Entra Operators membership | YES | NO |
| IAM Identity Center user | Exists | May still exist |
| IAM Identity Center Operators membership | YES | NO |
| Operators group | Exists | Exists |
| BalericaBank-Operator | Exists | Exists |
| Group account assignment | Exists | Exists |
| BALBANK-APP01 | Healthy | Healthy |
| Resource tags | Present | Present |
| Managed Microsoft AD | Healthy | Healthy |
| EC2 workload role | Present | Present |
| New Chewbacca Operator session | YES | NO |

This table is the entire Gate 12 lesson.

---

# What Changed?

Exactly one authorization input:

```text
Chewbacca
        |
        X
        |
AWS_Balerica_Operators
```

---

# What Did Not Change?

```text
AWS_Balerica_Operators

BalericaBank-Operator

AWS Account Assignment

IAM Policy

BALBANK-APP01

Resource Tags

Managed AD

EC2 IAM Role
```

---

# Part 14 — Run the Final Master Checker

After SCIM has removed Chewbacca's AWS Operators membership:

```bash
python Final_All_Gates_Checker.py \
    --user-upn chewbacca@balerica-ai.org \
    --expect-revoked
```

The final checker should expect:

```text
Entra Operators Membership
ABSENT
```

and:

```text
AWS Operators Membership
ABSENT
```

while expecting the surrounding infrastructure to remain healthy.

---

# Final Checker Interpretation

Gate 12 should not be considered successful merely because:

```text
aws sts get-caller-identity
```

fails under an expired profile.

The checker must also prove:

```text
Entra membership removed

AND

AWS membership removed

AND

Permission Set still exists

AND

Group assignment still exists

AND

Infrastructure remains healthy
```

That distinguishes:

```text
ACCESS REVOKED BY DESIGN
```

from:

```text
MY CREDENTIALS JUST EXPIRED
```

---

# Part 15 — Provisioning Log Evidence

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

Locate the event associated with:

```text
AWS_Balerica_Operators
```

and the removal/update affecting:

```text
chewbacca@balerica-ai.org
```

Capture:

```text
Timestamp

Source Object

Target Object

Action

Status
```

Expected:

```text
SUCCESS
```

---

# SCIM Is the Bridge

The desired audit trail is:

```text
Entra Membership Change
        |
        v
Provisioning Event
        |
        v
SCIM
        |
        v
IAM Identity Center Membership Change
```

No AWS administrator manually edits the membership.

---

# Screenshot Evidence

Students must capture the following.

## Screenshot 1 — ACCESS ON

Before removal:

```text
Chewbacca
in
AWS_Balerica_Operators
```

---

## Screenshot 2 — Gate 10 Role Access

Before removal:

```text
BalericaBank-Operator
```

available to Chewbacca.

---

## Screenshot 3 — Entra Membership Removed

Show:

```text
Chewbacca

NOT A MEMBER OF

AWS_Balerica_Operators
```

---

## Screenshot 4 — SCIM Provisioning Log

Show the successful membership update.

---

## Screenshot 5 — AWS Operators Membership

Show that:

```text
AWS_Balerica_Operators
```

no longer contains Chewbacca.

---

## Screenshot 6 — Operators Group Still Exists

Show:

```text
AWS_Balerica_Operators
```

still present in IAM Identity Center.

---

## Screenshot 7 — Permission Set Still Exists

Show:

```text
BalericaBank-Operator
```

still configured.

---

## Screenshot 8 — Account Assignment Still Exists

Show:

```text
AWS_Balerica_Operators
        |
        v
BalericaBank-Operator
        |
        v
AWS Account
```

still assigned.

---

## Screenshot 9 — Fresh Portal Session

Show that Chewbacca cannot obtain:

```text
BalericaBank-Operator
```

from a new session.

---

## Screenshot 10 — Fresh CLI Result

Show that:

```bash
aws sts get-caller-identity \
    --profile balerica-operator
```

can no longer obtain fresh Operator role credentials after a new SSO login attempt.

---

## Screenshot 11 — BALBANK-APP01 Health

Show:

```text
BALBANK-APP01

Project=BalericaBank

Environment=SEIR

Application=BalericaLegacyBank
```

unchanged.

---

## Screenshot 12 — Windows Domain Health

Show:

```text
corp.balericabank.com

PartOfDomain=True

SecureChannel=True
```

---

# Student Deliverables

Students submit:

```text
Entra Test User

Entra User Object ID

Entra Operators Group Object ID

IAM Identity Center User ID

IAM Identity Center Operators Group ID

Permission Set ARN

AWS Account ID

ACCESS ON Evidence

Entra Membership Removal Evidence

SCIM Provisioning Evidence

AWS Membership Removal Evidence

Fresh Browser ACCESS OFF Evidence

Fresh CLI ACCESS OFF Evidence

Unchanged Account Assignment Evidence

Unchanged Permission Set Evidence

BALBANK-APP01 Health Evidence

Managed AD Health Evidence
```

---

# Do Not Submit

```text
Passwords

SCIM Access Token

AWS Access Keys

AWS Session Tokens

Browser Cookies

Private Keys

SAML Assertions
```

---

# Gate 12 Success Criteria

Gate 12 is complete when:

- [ ] Gate 10 positive access was previously proven.
- [ ] Gate 11 negative resource authorization was previously proven.
- [ ] Chewbacca initially belonged to `AWS_Balerica_Operators`.
- [ ] Chewbacca had `BalericaBank-Operator` access before revocation.
- [ ] No direct Chewbacca account assignment exists.
- [ ] Chewbacca is removed from `AWS_Balerica_Operators` in Entra.
- [ ] Entra membership check returns false.
- [ ] The change is propagated through SCIM.
- [ ] Provisioning logs show the membership update.
- [ ] Chewbacca is no longer in the AWS Operators group.
- [ ] `AWS_Balerica_Operators` still exists.
- [ ] `BalericaBank-Operator` still exists.
- [ ] Operators group account assignment still exists.
- [ ] IAM policy remains unchanged.
- [ ] BALBANK-APP01 remains unchanged.
- [ ] Balerica resource tags remain unchanged.
- [ ] AWS Managed Microsoft AD remains healthy.
- [ ] BALBANK-APP01 remains domain joined.
- [ ] EC2 workload IAM role remains intact.
- [ ] A fresh browser session cannot obtain `BalericaBank-Operator`.
- [ ] A fresh CLI session cannot obtain new Operator role credentials.
- [ ] Student understands that an old role session may remain valid until expiration.
- [ ] Student can explain authentication vs authorization vs session lifetime.
- [ ] Student can prove `ACCESS ON -> ENTRA CHANGE -> ACCESS OFF`.

---

# Stop Conditions

Stop if the student removes:

```text
BalericaBank-Operator
```

Stop if the student deletes:

```text
AWS_Balerica_Operators
```

Stop if the student removes the Operators group's AWS account assignment.

Stop if the student edits the Permission Set.

Stop if the student edits the IAM policy.

Stop if the student modifies BALBANK-APP01.

Stop if the student manually removes the AWS group membership through Identity Store APIs.

The revocation must originate in:

```text
MICROSOFT ENTRA ID
```

---

# Critical Failure

If Entra shows:

```text
Chewbacca
NOT IN
AWS_Balerica_Operators
```

but AWS still shows:

```text
Chewbacca
IN
AWS_Balerica_Operators
```

then:

```text
SCIM SYNCHRONIZATION
HAS NOT COMPLETED
```

Do not proceed to the fresh-session test.

---

# Troubleshooting Order

Use:

```text
Entra membership removed?
        |
        v
Provisioning running?
        |
        v
Provisioning log successful?
        |
        v
AWS Operators membership removed?
        |
        v
Direct user assignment absent?
        |
        v
Other granting groups absent?
        |
        v
Old SSO cache removed?
        |
        v
Fresh browser/session used?
        |
        v
BalericaBank-Operator unavailable?
```

---

# Common Failure 1 — Access Still Appears Immediately

Possible cause:

```text
OLD SESSION
```

Existing IAM role sessions can continue until their configured session duration expires.

Use:

```bash
aws sso logout
```

and test from a fresh session.

---

# Common Failure 2 — Portal Login Still Works

That may be expected.

Remember:

```text
PORTAL AUTHENTICATION
!=
OPERATOR AUTHORIZATION
```

The Gate 12 test is whether:

```text
BalericaBank-Operator
```

is still obtainable.

---

# Common Failure 3 — Membership Is Still Present in AWS

Check:

```text
Entra Provisioning Logs

Provisioning Status

SCIM Token Health

Operators Group Assignment

Provisioning Scope
```

Do not repair it by deleting the AWS membership manually.

---

# Common Failure 4 — User Still Has Operator Access

Check for:

```text
Direct account assignment
```

and:

```text
Membership in another AWS group
that receives BalericaBank-Operator
```

Gate 12 requires the Operators group to be the relevant granting path.

---

# Common Failure 5 — Someone Removed the Group Assignment

That invalidates the test.

The proof must be:

```text
GROUP STILL AUTHORIZED

USER NO LONGER IN GROUP
```

not:

```text
GROUP AUTHORIZATION DELETED
```

---

# Common Failure 6 — User Object Still Exists

That is not a failure.

The lab removed:

```text
AUTHORIZATION MEMBERSHIP
```

not necessarily:

```text
IDENTITY OBJECT
```

---

# Common Failure 7 — Old CLI Command Still Works

The shell may still have valid temporary IAM role credentials.

Check:

```bash
env | grep '^AWS_'
```

Look for:

```text
AWS_ACCESS_KEY_ID

AWS_SECRET_ACCESS_KEY

AWS_SESSION_TOKEN

AWS_PROFILE
```

Do not confuse existing temporary credentials with the ability to obtain a new role session.

---

# Session Lifecycle Lesson

A system can simultaneously contain:

```text
IDENTITY MEMBERSHIP
REVOKED
```

and:

```text
OLD TEMPORARY ROLE CREDENTIAL
NOT YET EXPIRED
```

That is not contradictory.

It is credential/session lifecycle.

---

# Optional Emergency Revocation Discussion

AWS IAM Identity Center administrators can view and end active IAM Identity Center sessions.

However, ending an Identity Center session does not terminate already-issued IAM role sessions in AWS accounts.

Therefore Gate 12 intentionally tests:

```text
NEW ACCESS
```

rather than claiming that every previously issued credential disappears instantly.

---

# Final Security Model

```text
                    MICROSOFT ENTRA ID
                           |
                           v
                       CHEWBACCA
                           |
                           X
                           |
                 AWS_Balerica_Operators
                           |
                          SCIM
                           |
                           v
                 AWS IAM IDENTITY CENTER
                           |
                           v
                 AWS_Balerica_Operators
                           |
                           v
                 BalericaBank-Operator
                           |
                           v
                      AWS ACCOUNT
                           |
                           v
                     BALBANK-APP01
```

The authorization path still exists.

Chewbacca is simply no longer connected to it.

---

# The Entire 12-Gate Story

```text
GATE 01
Managed Microsoft AD
        |
        v
GATE 02
Windows EC2 Domain Join
        |
        v
GATE 03
IAM Identity Center
        |
        v
GATE 04
Entra Enterprise Application
        |
        v
GATE 05
SAML Authentication
        |
        v
GATE 06
SCIM Provisioning
        |
        v
GATE 07
Entra Workforce Groups
        |
        v
GATE 08
AWS Resource Classification
        |
        v
GATE 09
Permission Set Authorization
        |
        v
GATE 10
Positive Authorization Proof
        |
        v
GATE 11
Negative Authorization Proof
        |
        v
GATE 12
Identity-Driven Revocation
```

---

# Final Lab Proof

The complete lab demonstrates:

```text
ACCESS ON
```

because:

```text
Chewbacca
        |
        v
AWS_Balerica_Operators
        |
        v
BalericaBank-Operator
        |
        v
Balerica Resources
```

Then:

```text
REMOVE ONE ENTRA MEMBERSHIP
```

and obtain:

```text
ACCESS OFF
```

without changing:

```text
AWS Infrastructure

IAM Policy

Permission Set

Resource Tags

Managed AD

Windows Domain

Application
```

That is the final architecture.

---

# Final Result

```text
MICROSOFT ENTRA ID
controls
WHO BELONGS TO THE WORKFORCE ACCESS GROUP
```

```text
SCIM
transports
THE IDENTITY LIFECYCLE CHANGE
```

```text
AWS IAM IDENTITY CENTER
maps
GROUP MEMBERSHIP TO AWS ACCOUNT ACCESS
```

```text
PERMISSION SETS
define
WHAT THE GROUP MAY DO
```

```text
RESOURCE TAGS
define
WHERE THAT AUTHORIZATION APPLIES
```

and finally:

```text
REMOVE USER FROM ENTRA GROUP
        |
        v
NEW AWS AUTHORIZATION DISAPPEARS
```

No AWS server needed to be rebuilt.

No policy needed to be rewritten.

No Windows domain needed to be changed.

No Balerica Bank application needed to be touched.

The identity control plane did its job.
