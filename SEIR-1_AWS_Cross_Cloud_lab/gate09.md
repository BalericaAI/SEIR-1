# Gate 09 — Create the BalericaBank-Operator Permission Set

## SEIR Foundations — Module 1
### Balerica Bank Cross-Cloud IAM

---

# Objective

Gate 07 created the workforce authorization group:

```text
AWS_Balerica_Operators
```

Gate 08 classified the AWS resources:

```text
BALBANK-APP01
Project=BalericaBank
Environment=SEIR
```

and:

```text
NOT-BALERICA-TEST01
Project=OtherProject
Environment=SEIR
```

Gate 09 finally connects:

```text
IDENTITY
+
GROUP
+
AWS PERMISSION SET
+
RESOURCE TAG
```

into a real authorization decision.

At the end of Gate 09:

```text
Microsoft Entra ID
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
BalericaBank-Operator
        |
        v
AWS Account
        |
        v
Project=BalericaBank
```

The Operator will be able to:

```text
SEE EC2 resources
```

and:

```text
START
STOP
REBOOT
```

only EC2 instances where:

```text
Project=BalericaBank

AND

Environment=SEIR
```

The Operator will **not** receive:

```text
AdministratorAccess
```

---

# Gate 09 Mental Model

Gate 05 answered:

```text
WHO ARE YOU?
```

Gate 07 answered:

```text
WHICH WORKFORCE GROUP ARE YOU IN?
```

Gate 08 answered:

```text
WHICH RESOURCES BELONG TO BALERICA BANK?
```

Gate 09 answers:

```text
WHAT MAY THAT GROUP DO
TO THOSE RESOURCES?
```

---

# Final Authorization Chain

```text
Chewbacca
    |
    v
Microsoft Entra
    |
    v
AWS_Balerica_Operators
    |
   SCIM
    |
    v
AWS_Balerica_Operators
IAM Identity Center Group
    |
    v
BalericaBank-Operator
Permission Set
    |
    v
AWS Account
    |
    v
EC2 Authorization
    |
    +-----------------------------+
    |                             |
    v                             v

Project=BalericaBank       Project=OtherProject

       ALLOW                     DENY
```

---

# Critical Concept — Permission Set

An IAM Identity Center:

```text
PERMISSION SET
```

is not the same thing as:

```text
ENTRA GROUP
```

and it is not directly the same thing as:

```text
IAM ROLE
```

The relationship is:

```text
Entra Group
    |
   SCIM
    |
    v
IAM Identity Center Group
    |
    v
Permission Set
    |
    v
Account Assignment
    |
    v
AWS-created IAM Role
```

IAM Identity Center provisions the permission set into the target AWS account as an IAM role used for federated sessions.

---

# Permission Set vs IAM Role vs Entra Group

## Microsoft Entra Group

```text
AWS_Balerica_Operators
```

Answers:

```text
Which people belong to the Operators workforce group?
```

---

## IAM Identity Center Permission Set

```text
BalericaBank-Operator
```

Answers:

```text
What AWS permissions should Operators receive?
```

---

## IAM Role

IAM Identity Center creates and manages a role in the target AWS account.

Conceptually:

```text
AWSReservedSSO_BalericaBank-Operator_...
```

Students should not manually edit this role.

IAM Identity Center owns it.

---

# Prerequisites

Before starting Gate 09:

- Gate 07 must be healthy.
- Gate 08 must be healthy.
- `AWS_Balerica_Operators` exists in IAM Identity Center.
- Chewbacca belongs to `AWS_Balerica_Operators`.
- `BALBANK-APP01` has `Project=BalericaBank`.
- `BALBANK-APP01` has `Environment=SEIR`.
- `NOT-BALERICA-TEST01` has `Project=OtherProject`.
- IAM Identity Center organization instance is active.
- AWS authentication works.

---

# Step 1 — Define the Environment

```bash
AWS_REGION="us-east-1"
SSO_REGION="us-east-1"

PERMISSION_SET_NAME="BalericaBank-Operator"
OPERATOR_GROUP="AWS_Balerica_Operators"
```

Retrieve the current AWS account:

```bash
AWS_ACCOUNT_ID=$(aws sts get-caller-identity \
    --query Account \
    --output text)
```

Verify:

```bash
echo "$AWS_ACCOUNT_ID"
```

---

# Step 2 — Retrieve IAM Identity Center Instance Information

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

# Step 3 — Retrieve the Operators Group ID

```bash
OPERATORS_GROUP_ID=$(aws identitystore get-group-id \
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
echo "$OPERATORS_GROUP_ID"
```

Do not continue if:

```text
OPERATORS_GROUP_ID
```

is empty.

---

# Step 4 — Verify the Positive Resource

Locate:

```text
BALBANK-APP01
```

```bash
BALBANK_INSTANCE_ID=$(aws ec2 describe-instances \
    --region "$AWS_REGION" \
    --filters \
        "Name=tag:Name,Values=BALBANK-APP01" \
        "Name=instance-state-name,Values=pending,running,stopping,stopped" \
    --query "Reservations[0].Instances[0].InstanceId" \
    --output text)
```

Verify:

```bash
aws ec2 describe-instances \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --region "$AWS_REGION" \
    --query "Reservations[0].Instances[0].{
        InstanceId:InstanceId,
        Name:Tags[?Key=='Name']|[0].Value,
        Project:Tags[?Key=='Project']|[0].Value,
        Environment:Tags[?Key=='Environment']|[0].Value
    }" \
    --output table
```

Expected:

```text
Name
BALBANK-APP01

Project
BalericaBank

Environment
SEIR
```

---

# Step 5 — Verify the Negative Control Resource

```bash
CONTROL_INSTANCE_ID=$(aws ec2 describe-instances \
    --region "$AWS_REGION" \
    --filters \
        "Name=tag:Name,Values=NOT-BALERICA-TEST01" \
        "Name=instance-state-name,Values=pending,running,stopping,stopped" \
    --query "Reservations[0].Instances[0].InstanceId" \
    --output text)
```

Verify:

```bash
aws ec2 describe-instances \
    --instance-ids "$CONTROL_INSTANCE_ID" \
    --region "$AWS_REGION" \
    --query "Reservations[0].Instances[0].{
        InstanceId:InstanceId,
        Name:Tags[?Key=='Name']|[0].Value,
        Project:Tags[?Key=='Project']|[0].Value,
        Environment:Tags[?Key=='Environment']|[0].Value
    }" \
    --output table
```

Expected:

```text
Name
NOT-BALERICA-TEST01

Project
OtherProject

Environment
SEIR
```

---

# Part 1 — Design the Permission Policy

The first `BalericaBank-Operator` policy will have two major sections.

## Section 1

Allow EC2 discovery.

## Section 2

Allow operational EC2 actions only against tagged Balerica Bank instances.

---

# Why Discovery Is Separate

AWS EC2 actions such as:

```text
ec2:DescribeInstances
```

generally require:

```text
Resource="*"
```

They cannot be restricted to an individual EC2 instance ARN in the same manner as actions like:

```text
StartInstances
StopInstances
```

AWS documents this pattern directly: discovery can use `Resource: "*"`, while operational actions can use resource-level permissions and tag conditions.

Therefore the Operator may be able to:

```text
SEE
BALBANK-APP01
```

and:

```text
SEE
NOT-BALERICA-TEST01
```

but only operate:

```text
BALBANK-APP01
```

That is intentional.

---

# Gate 09 Inline Policy

Create:

```text
balerica_operator_policy.json
```

with:

```json
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowEC2Discovery",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeInstances",
        "ec2:DescribeInstanceStatus",
        "ec2:DescribeTags",
        "ec2:DescribeVolumes",
        "ec2:DescribeSecurityGroups",
        "ec2:DescribeSubnets",
        "ec2:DescribeVpcs"
      ],
      "Resource": "*"
    },
    {
      "Sid": "OperateBalericaBankInstances",
      "Effect": "Allow",
      "Action": [
        "ec2:StartInstances",
        "ec2:StopInstances",
        "ec2:RebootInstances"
      ],
      "Resource": "arn:aws:ec2:us-east-1:AWS_ACCOUNT_ID:instance/*",
      "Condition": {
        "StringEquals": {
          "aws:ResourceTag/Project": "BalericaBank",
          "aws:ResourceTag/Environment": "SEIR"
        }
      }
    }
  ]
}
```

Replace:

```text
AWS_ACCOUNT_ID
```

with the actual account ID.

---

# Build the Policy Automatically

Use:

```bash
cat > balerica_operator_policy.json <<EOF
{
  "Version": "2012-10-17",
  "Statement": [
    {
      "Sid": "AllowEC2Discovery",
      "Effect": "Allow",
      "Action": [
        "ec2:DescribeInstances",
        "ec2:DescribeInstanceStatus",
        "ec2:DescribeTags",
        "ec2:DescribeVolumes",
        "ec2:DescribeSecurityGroups",
        "ec2:DescribeSubnets",
        "ec2:DescribeVpcs"
      ],
      "Resource": "*"
    },
    {
      "Sid": "OperateBalericaBankInstances",
      "Effect": "Allow",
      "Action": [
        "ec2:StartInstances",
        "ec2:StopInstances",
        "ec2:RebootInstances"
      ],
      "Resource": "arn:aws:ec2:${AWS_REGION}:${AWS_ACCOUNT_ID}:instance/*",
      "Condition": {
        "StringEquals": {
          "aws:ResourceTag/Project": "BalericaBank",
          "aws:ResourceTag/Environment": "SEIR"
        }
      }
    }
  ]
}
EOF
```

---

# Step 6 — Inspect the Policy

```bash
cat balerica_operator_policy.json
```

Optional:

```bash
python -m json.tool balerica_operator_policy.json
```

Do not upload malformed JSON.

---

# Why No AdministratorAccess?

Because our authorization requirement is:

```text
OPERATE BALERICA BANK
```

not:

```text
OWN THE AWS ACCOUNT
```

AdministratorAccess would destroy the learning objective.

---

# Why No TerminateInstances?

The Operator may:

```text
START
STOP
REBOOT
```

The Operator may not:

```text
TERMINATE
```

Balerica infrastructure.

That is an administrative action.

---

# Why No CreateTags / DeleteTags?

Because:

```text
Project=BalericaBank
```

is part of the authorization boundary.

If Operators could change:

```text
Project
```

then they could potentially transform:

```text
Project=OtherProject
```

into:

```text
Project=BalericaBank
```

and grant themselves operational access.

Therefore the first Operator policy deliberately contains no:

```text
ec2:CreateTags
```

or:

```text
ec2:DeleteTags
```

permission.

Implicit deny protects the authorization tags.

---

# Part 2 — Create the Permission Set

# Step 7 — Open IAM Identity Center

Navigate:

```text
IAM Identity Center
    |
    v
Multi-account permissions
    |
    v
Permission sets
```

Choose:

```text
Create permission set
```

AWS currently supports custom permission sets containing an inline policy and managed policies.

---

# Step 8 — Choose Custom Permission Set

Choose:

```text
Custom permission set
```

Do not choose:

```text
AdministratorAccess
```

---

# Step 9 — Enter Permission Set Details

Name:

```text
BalericaBank-Operator
```

Description:

```text
Operational access to tagged Balerica Bank SEIR resources.
```

Session duration:

```text
1 hour
```

For the initial lab:

```text
PT1H
```

is sufficient.

---

# Step 10 — Add the Inline Policy

Paste the contents of:

```text
balerica_operator_policy.json
```

into:

```text
Inline policy
```

Review carefully.

---

# Step 11 — Create the Permission Set

Choose:

```text
Create
```

Expected:

```text
BalericaBank-Operator
```

now appears under Permission Sets.

---

# Part 3 — CLI Creation Alternative

The class may perform the same configuration using AWS CLI.

---

# Step 12 — Check for Existing Permission Set

```bash
aws sso-admin list-permission-sets \
    --instance-arn "$INSTANCE_ARN" \
    --region "$SSO_REGION" \
    --output table
```

If:

```text
BalericaBank-Operator
```

already exists:

```text
DO NOT CREATE A DUPLICATE
```

---

# Step 13 — Create Permission Set with CLI

```bash
CREATE_RESULT=$(aws sso-admin create-permission-set \
    --instance-arn "$INSTANCE_ARN" \
    --name "$PERMISSION_SET_NAME" \
    --description "Operational access to tagged Balerica Bank SEIR resources" \
    --session-duration "PT1H" \
    --region "$SSO_REGION")
```

Retrieve:

```bash
PERMISSION_SET_ARN=$(echo "$CREATE_RESULT" | \
    python -c 'import sys,json; print(json.load(sys.stdin)["PermissionSet"]["PermissionSetArn"])')
```

Verify:

```bash
echo "$PERMISSION_SET_ARN"
```

AWS's current `create-permission-set` operation supports the name, description, session duration, and IAM Identity Center instance ARN.

---

# Existing Permission Set Lookup

If the permission set already exists, retrieve the ARN:

```bash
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

# Step 14 — Attach the Inline Policy

```bash
aws sso-admin put-inline-policy-to-permission-set \
    --instance-arn "$INSTANCE_ARN" \
    --permission-set-arn "$PERMISSION_SET_ARN" \
    --inline-policy file://balerica_operator_policy.json \
    --region "$SSO_REGION"
```

AWS requires the permission set to be reprovisioned if its inline policy is changed after account assignments already exist.

---

# Step 15 — Verify Permission Set

```bash
aws sso-admin describe-permission-set \
    --instance-arn "$INSTANCE_ARN" \
    --permission-set-arn "$PERMISSION_SET_ARN" \
    --region "$SSO_REGION" \
    --output table
```

Expected:

```text
Name:

BalericaBank-Operator
```

---

# Step 16 — Verify Inline Policy

```bash
aws sso-admin get-inline-policy-for-permission-set \
    --instance-arn "$INSTANCE_ARN" \
    --permission-set-arn "$PERMISSION_SET_ARN" \
    --region "$SSO_REGION" \
    --query InlinePolicy \
    --output text
```

Verify it contains:

```text
ec2:StartInstances

ec2:StopInstances

ec2:RebootInstances
```

and:

```text
Project=BalericaBank
```

---

# Part 4 — Assign Operators to the AWS Account

Creating a permission set does not grant anyone access.

We need:

```text
GROUP
+
PERMISSION SET
+
AWS ACCOUNT
```

---

# Assignment Architecture

```text
AWS_Balerica_Operators
        |
        v
BalericaBank-Operator
        |
        v
AWS_ACCOUNT_ID
```

---

# Step 17 — Console Assignment

Navigate:

```text
IAM Identity Center
    |
    v
AWS accounts
```

Select the target Balerica AWS account.

Choose:

```text
Assign users or groups
```

Select:

```text
Groups
```

Choose:

```text
AWS_Balerica_Operators
```

Then select:

```text
BalericaBank-Operator
```

Complete the assignment.

---

# Step 18 — CLI Account Assignment

```bash
ASSIGNMENT_RESULT=$(aws sso-admin create-account-assignment \
    --instance-arn "$INSTANCE_ARN" \
    --target-id "$AWS_ACCOUNT_ID" \
    --target-type AWS_ACCOUNT \
    --permission-set-arn "$PERMISSION_SET_ARN" \
    --principal-type GROUP \
    --principal-id "$OPERATORS_GROUP_ID" \
    --region "$SSO_REGION")
```

Retrieve the request ID:

```bash
ASSIGNMENT_REQUEST_ID=$(echo "$ASSIGNMENT_RESULT" | \
    python -c 'import sys,json; print(json.load(sys.stdin)["AccountAssignmentCreationStatus"]["RequestId"])')
```

Verify:

```bash
echo "$ASSIGNMENT_REQUEST_ID"
```

Account assignment is asynchronous. AWS recommends checking the creation request status after the assignment call.

---

# Step 19 — Check Assignment Status

```bash
aws sso-admin describe-account-assignment-creation-status \
    --instance-arn "$INSTANCE_ARN" \
    --account-assignment-creation-request-id "$ASSIGNMENT_REQUEST_ID" \
    --region "$SSO_REGION" \
    --query "AccountAssignmentCreationStatus.{
        Status:Status,
        FailureReason:FailureReason,
        TargetId:TargetId,
        PrincipalType:PrincipalType,
        PrincipalId:PrincipalId
    }" \
    --output table
```

Expected:

```text
Status:

SUCCEEDED
```

Do not proceed if:

```text
FAILED
```

---

# Account Assignment Automatically Provisions the Permission Set

For a new assignment, AWS automatically provisions the permission set into the target account.

Conceptually:

```text
Permission Set
      |
      v
Target AWS Account
      |
      v
AWSReservedSSO_...
IAM Role
```

AWS documents that a successful `CreateAccountAssignment` provisions the corresponding permission set into the target account.

---

# Step 20 — Verify Account Assignment

```bash
aws sso-admin list-account-assignments \
    --instance-arn "$INSTANCE_ARN" \
    --account-id "$AWS_ACCOUNT_ID" \
    --permission-set-arn "$PERMISSION_SET_ARN" \
    --region "$SSO_REGION" \
    --query "AccountAssignments[].{
        PrincipalType:PrincipalType,
        PrincipalId:PrincipalId,
        AccountId:AccountId
    }" \
    --output table
```

Expected:

```text
PrincipalType:

GROUP
```

and:

```text
PrincipalId:

$OPERATORS_GROUP_ID
```

---

# Step 21 — Verify the Group

```bash
aws identitystore describe-group \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --group-id "$OPERATORS_GROUP_ID" \
    --region "$SSO_REGION" \
    --query "{
        DisplayName:DisplayName,
        GroupId:GroupId
    }" \
    --output table
```

Expected:

```text
DisplayName:

AWS_Balerica_Operators
```

---

# Part 5 — Verify the Provisioned AWS Role

In the target AWS account:

```bash
aws iam list-roles \
    --query "Roles[?starts_with(RoleName, 'AWSReservedSSO_BalericaBank-Operator')].{
        RoleName:RoleName,
        Arn:Arn
    }" \
    --output table
```

Expected conceptually:

```text
AWSReservedSSO_BalericaBank-Operator_...
```

---

# Do Not Edit This Role Directly

The role is owned by:

```text
AWS IAM Identity Center
```

Do not manually attach policies to:

```text
AWSReservedSSO_BalericaBank-Operator_...
```

because the permission-set configuration is the source of truth.

Make changes in:

```text
IAM Identity Center
```

then reprovision.

---

# Part 6 — Reprovision After Policy Changes

Suppose the instructor later modifies:

```text
balerica_operator_policy.json
```

Run:

```bash
aws sso-admin put-inline-policy-to-permission-set \
    --instance-arn "$INSTANCE_ARN" \
    --permission-set-arn "$PERMISSION_SET_ARN" \
    --inline-policy file://balerica_operator_policy.json \
    --region "$SSO_REGION"
```

Then:

```bash
aws sso-admin provision-permission-set \
    --instance-arn "$INSTANCE_ARN" \
    --permission-set-arn "$PERMISSION_SET_ARN" \
    --target-type AWS_ACCOUNT \
    --target-id "$AWS_ACCOUNT_ID" \
    --region "$SSO_REGION"
```

Changes to an already assigned permission set are not propagated to account roles until the permission set is reprovisioned.

---

# Part 7 — Why We Are Not Adding SSM Yet

M1-24 identifies:

```text
SSM access where appropriate
```

as a possible Operator capability.

Session Manager can absolutely be restricted using instance tags. AWS documents `ssm:StartSession` policies conditioned on managed-node tags.

However, Session Manager also introduces permissions involving:

```text
EC2 instance resource

SSM session document

Session resource

StartSession

ResumeSession

TerminateSession
```

That creates several additional moving parts.

For the initial authorization proof, Gate 09 uses:

```text
Describe

Start

Stop

Reboot
```

only.

Once Gates 10 and 11 prove the tag boundary, SSM can be added as:

```text
Gate 09 Extension
```

without obscuring the core lesson.

---

# Part 8 — Verify What the Policy Does Not Allow

The Operator does not receive:

```text
ec2:TerminateInstances
```

The Operator does not receive:

```text
ec2:CreateTags
```

The Operator does not receive:

```text
ec2:DeleteTags
```

The Operator does not receive:

```text
iam:*
```

The Operator does not receive:

```text
organizations:*
```

The Operator does not receive:

```text
sso-admin:*
```

The Operator does not receive:

```text
AdministratorAccess
```

---

# Why Tag Modification Is Excluded

Without tag-modification permissions:

```text
NOT-BALERICA-TEST01
Project=OtherProject
```

cannot be transformed by an Operator into:

```text
Project=BalericaBank
```

Therefore the resource cannot simply be moved across the authorization boundary by the same principal whose access is being constrained.

---

# Part 9 — Understand Implicit Deny

There is no explicit statement saying:

```text
DENY
Project=OtherProject
```

The denial occurs because the Allow statement applies only when:

```text
Project=BalericaBank

AND

Environment=SEIR
```

AWS policy evaluation then produces:

```text
No applicable Allow
        |
        v
Implicit Deny
```

This is enough for the Gate 11 negative test.

---

# Positive Resource

```text
BALBANK-APP01
```

has:

```text
Project=BalericaBank
Environment=SEIR
```

Therefore:

```text
StartInstances
StopInstances
RebootInstances

ALLOW
```

---

# Negative Resource

```text
NOT-BALERICA-TEST01
```

has:

```text
Project=OtherProject
Environment=SEIR
```

Therefore:

```text
StartInstances
StopInstances
RebootInstances

NO MATCHING ALLOW
```

result:

```text
ACCESS DENIED
```

---

# Part 10 — Verify Permission Set From Console

Navigate:

```text
IAM Identity Center
    |
    v
Permission sets
    |
    v
BalericaBank-Operator
```

Verify:

```text
Session duration:

1 hour
```

Verify inline policy.

Verify:

```text
Provisioned accounts:

Target AWS Account
```

---

# Part 11 — Portal Visibility Test

Open a fresh private/incognito browser.

Use the AWS Access Portal.

Authenticate as:

```text
chewbacca@balerica-ai.org
```

Expected:

```text
AWS Account
```

now appears.

The available role / permission set should appear as:

```text
BalericaBank-Operator
```

This is different from Gate 05, where successful authentication could legitimately produce an empty portal.

---

# Do Not Perform the Full Positive Test Yet

Gate 09 verifies the assignment exists.

Gate 10 performs the actual:

```text
START / STOP / REBOOT
```

positive authorization test.

Do not blur the gates.

---

# Current State After Gate 09

```text
Authentication:

WORKING
```

```text
SCIM:

WORKING
```

```text
Group Membership:

WORKING
```

```text
Resource Classification:

WORKING
```

```text
Permission Set:

CREATED
```

```text
Account Assignment:

CREATED
```

```text
Positive Authorization Test:

NEXT GATE
```

---

# Screenshot Evidence

Students must provide:

## Screenshot 1 — Permission Set

Show:

```text
BalericaBank-Operator
```

inside IAM Identity Center.

---

## Screenshot 2 — Inline Policy

Show the statements containing:

```text
ec2:Describe*
```

and:

```text
ec2:StartInstances
ec2:StopInstances
ec2:RebootInstances
```

with:

```text
Project=BalericaBank
Environment=SEIR
```

---

## Screenshot 3 — Operators Group Assignment

Show:

```text
AWS_Balerica_Operators
```

assigned to:

```text
BalericaBank-Operator
```

for the target AWS account.

---

## Screenshot 4 — Provisioned Account

Show:

```text
BalericaBank-Operator
```

provisioned to the intended AWS account.

---

## Screenshot 5 — AWS CLI Permission Set

Capture:

```bash
aws sso-admin describe-permission-set \
    --instance-arn "$INSTANCE_ARN" \
    --permission-set-arn "$PERMISSION_SET_ARN" \
    --region "$SSO_REGION" \
    --output table
```

---

## Screenshot 6 — Account Assignment

Capture:

```bash
aws sso-admin list-account-assignments \
    --instance-arn "$INSTANCE_ARN" \
    --account-id "$AWS_ACCOUNT_ID" \
    --permission-set-arn "$PERMISSION_SET_ARN" \
    --region "$SSO_REGION" \
    --output table
```

---

## Screenshot 7 — AWSReservedSSO Role

Show the IAM role resembling:

```text
AWSReservedSSO_BalericaBank-Operator_...
```

Do not edit it.

---

## Screenshot 8 — AWS Access Portal

Authenticate as the test user and show:

```text
AWS Account

BalericaBank-Operator
```

available.

---

# Student Deliverables

Students submit:

```text
IAM Identity Center Instance ARN

Identity Store ID

AWS_Balerica_Operators Group ID

BalericaBank-Operator Permission Set ARN

AWS Account ID

Account Assignment Status

Provisioned Permission Set Evidence

AWSReservedSSO Role Name

Inline Policy

Screenshot Evidence
```

---

# Do Not Submit

```text
Passwords

Access Keys

Session Tokens

SCIM Tokens

SAML Metadata Secrets

Browser Cookies
```

---

# Gate 09 Success Criteria

Gate 09 is complete when:

- [ ] Gate 07 remains healthy.
- [ ] Gate 08 tags remain correct.
- [ ] `AWS_Balerica_Operators` exists in IAM Identity Center.
- [ ] `BalericaBank-Operator` permission set exists.
- [ ] Permission set session duration is defined.
- [ ] EC2 discovery permissions exist.
- [ ] EC2 Start permission exists.
- [ ] EC2 Stop permission exists.
- [ ] EC2 Reboot permission exists.
- [ ] Operational permissions require `Project=BalericaBank`.
- [ ] Operational permissions require `Environment=SEIR`.
- [ ] `TerminateInstances` is not granted.
- [ ] `CreateTags` is not granted.
- [ ] `DeleteTags` is not granted.
- [ ] AdministratorAccess is not attached.
- [ ] Operators group is assigned to the permission set.
- [ ] Permission set is assigned to the target AWS account.
- [ ] Account assignment status is `SUCCEEDED`.
- [ ] Permission set is provisioned.
- [ ] `AWSReservedSSO_BalericaBank-Operator_*` role exists.
- [ ] Test user sees `BalericaBank-Operator` in the AWS Access Portal.
- [ ] Students can explain Entra Group vs Permission Set vs IAM Role.
- [ ] Students understand why Describe visibility is different from modification authorization.
- [ ] Students understand implicit deny.

---

# Stop Conditions

Stop if:

```text
AdministratorAccess
```

is attached.

Stop if:

```text
ec2:StartInstances
```

or:

```text
ec2:StopInstances
```

uses:

```text
Resource="*"
```

without a Balerica resource-tag condition.

Stop if Operators can modify:

```text
Project
```

tags.

Stop if account assignment status is:

```text
FAILED
```

Stop if:

```text
AWS_Balerica_Operators
```

was not the assigned principal.

Stop if the Permission Set was assigned directly to Chewbacca instead of the group.

Do not proceed to Gate 10 until the group-based assignment is healthy.

---

# Troubleshooting Order

Use:

```text
Permission Set exists?
        |
        v
Inline policy correct?
        |
        v
Operators Group ID correct?
        |
        v
Target AWS account correct?
        |
        v
Account assignment created?
        |
        v
Assignment status SUCCEEDED?
        |
        v
Permission set provisioned?
        |
        v
AWSReservedSSO role exists?
        |
        v
Portal shows BalericaBank-Operator?
```

---

# Common Failure 1 — Permission Set Exists but Portal Shows Nothing

Check:

```text
Account Assignment
```

A Permission Set by itself does not give a principal access.

---

# Common Failure 2 — Group Assignment Exists but Portal Still Empty

Check:

```text
Chewbacca
    |
    v
AWS_Balerica_Operators
```

in IAM Identity Center.

Then check SCIM synchronization.

---

# Common Failure 3 — Policy Updated but Behavior Did Not Change

If a Permission Set already has an account assignment, changing its policy does not automatically push the updated IAM policy into every account role.

Run:

```bash
aws sso-admin provision-permission-set \
    --instance-arn "$INSTANCE_ARN" \
    --permission-set-arn "$PERMISSION_SET_ARN" \
    --target-type AWS_ACCOUNT \
    --target-id "$AWS_ACCOUNT_ID" \
    --region "$SSO_REGION"
```

AWS explicitly requires reprovisioning after updates to an assigned permission set.

---

# Common Failure 4 — Student Can See NOT-BALERICA-TEST01

That is:

```text
EXPECTED
```

The policy permits:

```text
DescribeInstances
```

across the account.

The important question is not:

```text
Can you see it?
```

The important question is:

```text
Can you operate it?
```

Gate 11 proves the answer is:

```text
NO
```

---

# Common Failure 5 — Balerica Instance Operation Denied

Check:

```text
Project=BalericaBank
```

and:

```text
Environment=SEIR
```

exactly.

Remember:

```text
BalericaBank
```

is not the same value as:

```text
balericabank
```

---

# Common Failure 6 — Student Changes IAM Role Directly

Do not.

The source of truth is:

```text
IAM Identity Center Permission Set
```

not:

```text
AWSReservedSSO Role
```

Modify the Permission Set and reprovision it.

---

# Final Gate 09 Architecture

```text
                     MICROSOFT ENTRA ID
                            |
                            v
                  AWS_Balerica_Operators
                            |
                           SCIM
                            |
                            v
                  AWS IAM IDENTITY CENTER
                            |
                            v
                 BalericaBank-Operator
                            |
                            v
                     AWS ACCOUNT
                            |
             +--------------+--------------+
             |                             |
             v                             v

        EC2 Discovery               EC2 Operations
        Resource=*                  Start / Stop / Reboot
                                         |
                                         v
                                  Tag Conditions
                                         |
                           +-------------+-------------+
                           |                           |
                           v                           v

                 Project=BalericaBank         Project=OtherProject
                 Environment=SEIR             Environment=SEIR

                        ALLOW                       DENY
```

---

# What Gate 09 Proves

Gate 07 gave us:

```text
GROUP
```

Gate 08 gave us:

```text
RESOURCE CLASSIFICATION
```

Gate 09 gives us:

```text
AUTHORIZATION POLICY
```

We finally have:

```text
WHO
+
WHAT
+
WHICH RESOURCE
```

represented separately.

---

# Next Gate — Gate 10

Gate 10 performs the positive proof:

```text
Chewbacca
    |
    v
Entra Login
    |
    v
AWS_Balerica_Operators
    |
    v
BalericaBank-Operator
    |
    v
BALBANK-APP01
Project=BalericaBank
    |
    v
START / STOP / REBOOT
    |
    v
SUCCESS
```

Gate 11 then performs exactly the same operation against:

```text
NOT-BALERICA-TEST01
Project=OtherProject
```

and expects:

```text
ACCESS DENIED
```

That pair of tests is where the entire architecture becomes visible.
