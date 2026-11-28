# Gate 10 — Positive Test: Entra User Accesses Balerica Bank

## SEIR Foundations — Module 1
### Balerica Bank Cross-Cloud IAM

---

# Objective

Gates 01–09 built the complete access path.

Gate 10 proves that it actually works.

The test user:

```text
chewbacca@balerica-ai.org
```

must successfully travel through:

```text
Microsoft Entra ID
        |
       SAML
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
AWS Account
        |
        v
BALBANK-APP01
```

and perform an action that the Permission Set explicitly allows.

The required result is:

```text
AUTHENTICATION
SUCCESS
```

plus:

```text
AUTHORIZATION
SUCCESS
```

plus:

```text
AUTHORIZED RESOURCE OPERATION
SUCCESS
```

---

# What Gate 10 Proves

Gate 05 proved:

```text
Entra can authenticate the user.
```

Gate 06 proved:

```text
Entra can provision the user.
```

Gate 07 proved:

```text
Entra group membership reaches AWS.
```

Gate 08 proved:

```text
AWS can identify Balerica resources.
```

Gate 09 proved:

```text
The Operators group has a scoped Permission Set.
```

Gate 10 proves:

```text
THE WHOLE SYSTEM ACTUALLY WORKS.
```

---

# End-to-End Flow

```text
Chewbacca
    |
    v
Microsoft Entra ID
    |
    | SAML authentication
    v
AWS IAM Identity Center
    |
    | SCIM-provisioned membership
    v
AWS_Balerica_Operators
    |
    | Account Assignment
    v
BalericaBank-Operator
    |
    | IAM Policy
    v
Project=BalericaBank
Environment=SEIR
    |
    v
BALBANK-APP01
```

---

# Important Distinction

Gate 10 is a:

```text
POSITIVE AUTHORIZATION TEST
```

The user is expected to succeed.

Gate 11 will use:

```text
THE SAME USER
THE SAME LOGIN
THE SAME PERMISSION SET
THE SAME AWS ACCOUNT
```

against:

```text
Project=OtherProject
```

and expect:

```text
ACCESS DENIED
```

Do not combine these tests.

---

# Prerequisites

Before Gate 10:

- Gate 01 must be healthy.
- Gate 02 must be healthy.
- Gate 03 must be healthy.
- Gate 04 must be healthy.
- Gate 05 SAML authentication must work.
- Gate 06 SCIM must work.
- Gate 07 Operators membership must work.
- Gate 08 tags must be correct.
- Gate 09 Permission Set must be provisioned.
- `chewbacca@balerica-ai.org` must belong to `AWS_Balerica_Operators`.
- `BALBANK-APP01` must have `Project=BalericaBank`.
- `BALBANK-APP01` must have `Environment=SEIR`.

---

# Gate 10 Test Identity

The test identity is:

```text
chewbacca@balerica-ai.org
```

Expected Entra group:

```text
AWS_Balerica_Operators
```

Expected AWS Permission Set:

```text
BalericaBank-Operator
```

---

# Part 1 — Verify Entra Membership

Using Azure CLI:

```bash
TEST_UPN="chewbacca@balerica-ai.org"
GROUP_OPERATORS="AWS_Balerica_Operators"
```

Retrieve the user ID:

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

Check Operators membership:

```bash
az ad group member check \
    --group "$GROUP_OPERATORS" \
    --member-id "$TEST_USER_ID"
```

Expected:

```text
true
```

If:

```text
false
```

STOP.

Gate 10 cannot succeed if the user is not in the source-of-truth group.

---

# Part 2 — Verify AWS Identity Store Membership

Set:

```bash
SSO_REGION="us-east-1"
```

Retrieve the Identity Store ID:

```bash
IDENTITY_STORE_ID=$(aws sso-admin list-instances \
    --region "$SSO_REGION" \
    --query "Instances[0].IdentityStoreId" \
    --output text)
```

Retrieve Chewbacca's AWS user ID:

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

# Retrieve Operators Group ID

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

# Verify Membership

```bash
aws identitystore list-group-memberships \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --group-id "$AWS_OPERATORS_GROUP_ID" \
    --region "$SSO_REGION" \
    --query "GroupMemberships[].MemberId.UserId" \
    --output table
```

The output must include:

```text
$AWS_TEST_USER_ID
```

---

# Identity Chain Check

At this point:

```text
ENTRA

Chewbacca
    |
    v
AWS_Balerica_Operators
```

must match:

```text
AWS IDENTITY STORE

Chewbacca
    |
    v
AWS_Balerica_Operators
```

---

# Part 3 — Sign Into the AWS Access Portal

Use a:

```text
PRIVATE / INCOGNITO BROWSER
```

Open the AWS Access Portal URL.

Authenticate as:

```text
chewbacca@balerica-ai.org
```

Microsoft Entra should perform authentication.

Expected:

```text
LOGIN SUCCESS
```

---

# Step 1 — Verify AWS Account Visibility

The assigned AWS account must appear.

Students should record:

```text
AWS Account Name

AWS Account ID
```

---

# Step 2 — Verify Permission Set Visibility

The account must expose:

```text
BalericaBank-Operator
```

If the account is visible but the Permission Set is not:

```text
STOP
```

Return to Gate 09.

---

# Important Result

At this point we have proven:

```text
AUTHENTICATION
SUCCESS
```

and:

```text
ACCOUNT ASSIGNMENT
SUCCESS
```

but not yet:

```text
RESOURCE AUTHORIZATION
SUCCESS
```

That comes next.

---

# Part 4 — Configure an AWS CLI SSO Profile

Students should configure an AWS CLI profile representing:

```text
BalericaBank-Operator
```

Example profile name:

```text
balerica-operator
```

Use:

```bash
aws configure sso
```

Provide the IAM Identity Center:

```text
Start URL / Issuer URL

SSO Region

AWS Account

BalericaBank-Operator
```

AWS CLI supports IAM Identity Center profiles through `aws configure sso` and requires an SSO login before the profile can retrieve temporary credentials.

---

# Step 3 — Login Through AWS CLI

```bash
OPERATOR_PROFILE="balerica-operator"
```

Run:

```bash
aws sso login \
    --profile "$OPERATOR_PROFILE"
```

Complete Entra authentication in the browser.

Expected:

```text
Successfully logged into Start URL
```

---

# Step 4 — Verify the Federated AWS Identity

```bash
aws sts get-caller-identity \
    --profile "$OPERATOR_PROFILE"
```

Expected ARN conceptually resembles:

```text
arn:aws:sts::ACCOUNT_ID:assumed-role/
AWSReservedSSO_BalericaBank-Operator_...
/USERNAME
```

Students should identify:

```text
AWS Account

Assumed Role

Federated Session
```

---

# Important

The CLI should not be using:

```text
Instructor Administrator Credentials

Static AWS Access Keys

Root Credentials
```

The commands must run using:

```text
BalericaBank-Operator
```

through IAM Identity Center.

---

# Part 5 — Locate BALBANK-APP01 Using Operator Credentials

Set:

```bash
AWS_REGION="us-east-1"
```

Run:

```bash
aws ec2 describe-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --filters \
        "Name=tag:Name,Values=BALBANK-APP01" \
    --query "Reservations[].Instances[].{
        InstanceId:InstanceId,
        Name:Tags[?Key=='Name']|[0].Value,
        State:State.Name,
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

This proves the Permission Set allows discovery.

---

# Store the Instance ID

```bash
BALBANK_INSTANCE_ID=$(aws ec2 describe-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --filters \
        "Name=tag:Name,Values=BALBANK-APP01" \
    --query "Reservations[0].Instances[0].InstanceId" \
    --output text)
```

Verify:

```bash
echo "$BALBANK_INSTANCE_ID"
```

---

# Part 6 — Authorization Preflight

Before changing instance state, perform a safe authorization test.

First determine the current state:

```bash
CURRENT_STATE=$(aws ec2 describe-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --query "Reservations[0].Instances[0].State.Name" \
    --output text)
```

Verify:

```bash
echo "$CURRENT_STATE"
```

---

# If the Instance Is Running

Test:

```bash
aws ec2 stop-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --dry-run
```

AWS uses `--dry-run` to test authorization without performing the action.

If permission exists, AWS returns:

```text
DryRunOperation
```

If permission does not exist:

```text
UnauthorizedOperation
```

---

# Expected Positive Result

For:

```text
BALBANK-APP01
Project=BalericaBank
Environment=SEIR
```

expected:

```text
DryRunOperation
```

This apparently looks like an error.

It is not.

It means:

```text
AWS AUTHORIZATION CHECK
=
SUCCESS
```

---

# If the Instance Is Stopped

Use:

```bash
aws ec2 start-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --dry-run
```

Expected:

```text
DryRunOperation
```

AWS documents dry-run behavior as a permission test: `DryRunOperation` means the caller has the required permission, while `UnauthorizedOperation` means they do not.

---

# Gate 10 Authorization Proof

At this stage:

```text
AUTHENTICATION
SUCCESS

GROUP MEMBERSHIP
SUCCESS

PERMISSION SET
SUCCESS

RESOURCE DISCOVERY
SUCCESS

TAG-BASED AUTHORIZATION
SUCCESS
```

But M1-25 requires one real permitted operation.

Therefore we perform a controlled state change.

---

# Part 7 — Controlled Real Operation

## Lab Safety Rule

Only continue if:

```text
BALBANK-APP01
```

is a lab instance and stopping it is approved.

Do not perform this procedure against:

```text
Production

Shared critical infrastructure

A server with unsaved volatile state
```

Stopping an EC2 instance does not preserve RAM contents. For EBS-backed instances, the persistent EBS volumes remain available for the subsequent start operation.

---

# Preferred Test — STOP → START

The preferred Gate 10 proof is:

```text
RUNNING
   |
   v
STOP
   |
   v
STOPPED
   |
   v
START
   |
   v
RUNNING
```

This tests both:

```text
ec2:StopInstances
```

and:

```text
ec2:StartInstances
```

---

# Step 5 — Stop BALBANK-APP01

If currently running:

```bash
aws ec2 stop-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$BALBANK_INSTANCE_ID"
```

Expected response includes transition:

```text
running
->
stopping
```

---

# Step 6 — Wait for Stopped State

```bash
aws ec2 wait instance-stopped \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$BALBANK_INSTANCE_ID"
```

Verify:

```bash
aws ec2 describe-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --query "Reservations[0].Instances[0].State.Name" \
    --output text
```

Expected:

```text
stopped
```

---

# Positive Authorization Proof #1

We have now proven:

```text
Chewbacca
        |
        v
BalericaBank-Operator
        |
        v
ec2:StopInstances
        |
        v
BALBANK-APP01
        |
        v
SUCCESS
```

---

# Step 7 — Start BALBANK-APP01

```bash
aws ec2 start-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$BALBANK_INSTANCE_ID"
```

Expected transition:

```text
stopped
->
pending
```

---

# Step 8 — Wait for Running State

```bash
aws ec2 wait instance-running \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$BALBANK_INSTANCE_ID"
```

Verify:

```bash
aws ec2 describe-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --query "Reservations[0].Instances[0].State.Name" \
    --output text
```

Expected:

```text
running
```

---

# Positive Authorization Proof #2

We have now proven:

```text
Chewbacca
        |
        v
BalericaBank-Operator
        |
        v
ec2:StartInstances
        |
        v
BALBANK-APP01
        |
        v
SUCCESS
```

---

# Important EC2 Behavior

A stop/start cycle may move the instance to another underlying host.

The private IPv4 address remains associated with the instance.

A normal public IPv4 address may change unless the architecture uses an Elastic IP or another persistent arrangement.

This lab should therefore depend on:

```text
Private addressing

DNS

AWS Managed AD
```

rather than a hard-coded ephemeral public IP.

---

# Part 8 — Wait for Systems Manager

After the instance returns to `running`, verify SSM health.

Using an instructor/admin verification profile if necessary:

```bash
aws ssm describe-instance-information \
    --region "$AWS_REGION" \
    --filters \
        "Key=InstanceIds,Values=$BALBANK_INSTANCE_ID" \
    --query "InstanceInformationList[0].{
        InstanceId:InstanceId,
        PingStatus:PingStatus,
        AgentVersion:AgentVersion
    }" \
    --output table
```

Expected:

```text
PingStatus
Online
```

Do not continue final validation until Systems Manager has recovered.

---

# Part 9 — Verify Windows Domain Health

Inside:

```text
BALBANK-APP01
```

run:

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

Then:

```powershell
nltest /dsgetdc:corp.balericabank.com
```

Expected:

```text
Domain Controller located successfully
```

---

# Why Verify Gate 02 Again?

Gate 10 has deliberately changed the EC2 power state.

We therefore need to prove:

```text
AWS AUTHORIZATION TEST
```

did not break:

```text
WINDOWS DOMAIN IDENTITY
```

The architecture should return to:

```text
BALBANK-APP01
        |
        v
corp.balericabank.com
```

healthy.

---

# Part 10 — Verify the Tags Survived

Run:

```bash
aws ec2 describe-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --query "Reservations[0].Instances[0].{
        Name:Tags[?Key=='Name']|[0].Value,
        Project:Tags[?Key=='Project']|[0].Value,
        Environment:Tags[?Key=='Environment']|[0].Value,
        Application:Tags[?Key=='Application']|[0].Value,
        State:State.Name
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

Application
BalericaLegacyBank

State
running
```

---

# Positive End-to-End Proof

The complete chain has now been demonstrated:

```text
chewbacca@balerica-ai.org
        |
        v
Microsoft Entra ID
        |
       SAML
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
Project=BalericaBank
Environment=SEIR
        |
        v
BALBANK-APP01
        |
        v
STOP / START
        |
        v
SUCCESS
```

---

# Part 11 — Verify the Caller Is Still the Operator

After the test:

```bash
aws sts get-caller-identity \
    --profile "$OPERATOR_PROFILE"
```

The session must still represent:

```text
BalericaBank-Operator
```

This is important.

The student must not accidentally switch back to:

```text
Administrator
```

during the test and then claim success.

---

# Gate 10 Evidence Rule

The actual operational command must be executed with:

```text
--profile balerica-operator
```

or the student's equivalent IAM Identity Center Operator profile.

Admin credentials may be used only for:

```text
independent verification
```

not for the positive action itself.

---

# Optional — Run the Master Checker

Before the state-changing test:

```bash
python Final_All_Gates_Checker.py \
    --user-upn chewbacca@balerica-ai.org \
    --operator-profile balerica-operator
```

The checker can perform authorization dry-runs without changing EC2 state.

---

# Why Dry-Run Is Valuable

A dry-run separates:

```text
CAN AWS AUTHORIZE THIS ACTION?
```

from:

```text
SHOULD I ACTUALLY CHANGE THE SERVER RIGHT NOW?
```

That is useful both in this class and in real operations.

---

# Screenshot Evidence

Students must capture the following.

## Screenshot 1 — Entra Operators Membership

Show:

```text
chewbacca@balerica-ai.org
```

inside:

```text
AWS_Balerica_Operators
```

---

## Screenshot 2 — AWS Access Portal

Show:

```text
AWS Account

BalericaBank-Operator
```

available to the test user.

---

## Screenshot 3 — Federated CLI Identity

Capture:

```bash
aws sts get-caller-identity \
    --profile "$OPERATOR_PROFILE"
```

Show the:

```text
AWSReservedSSO_BalericaBank-Operator_...
```

assumed role.

---

## Screenshot 4 — BALBANK-APP01 Discovery

Show:

```text
BALBANK-APP01

Project=BalericaBank

Environment=SEIR
```

using the Operator profile.

---

## Screenshot 5 — Dry-Run Authorization

Capture the expected:

```text
DryRunOperation
```

against:

```text
BALBANK-APP01
```

---

## Screenshot 6 — Successful Stop

Show the transition:

```text
running
->
stopping
->
stopped
```

performed using:

```text
BalericaBank-Operator
```

---

## Screenshot 7 — Successful Start

Show:

```text
stopped
->
pending
->
running
```

performed using:

```text
BalericaBank-Operator
```

---

## Screenshot 8 — Post-Test SSM Health

Show:

```text
PingStatus=Online
```

---

## Screenshot 9 — Windows Domain Health

Show:

```text
Domain=corp.balericabank.com

PartOfDomain=True

Test-ComputerSecureChannel=True
```

---

# Student Deliverables

Students submit:

```text
Entra Test User

Entra Operators Group

AWS Identity Store User ID

AWS Identity Store Operators Group ID

AWS Account ID

BalericaBank-Operator Role ARN

BALBANK-APP01 Instance ID

BALBANK-APP01 Project Tag

BALBANK-APP01 Environment Tag

Dry-Run Authorization Result

Stop Operation Result

Start Operation Result

Post-Test EC2 State

Post-Test SSM State

Post-Test Domain State

Screenshot Evidence
```

---

# Do Not Submit

```text
Passwords

AWS Access Keys

Session Tokens

SCIM Tokens

SAML Tokens

Browser Cookies

Private Keys
```

---

# Gate 10 Success Criteria

Gate 10 is complete when:

- [ ] Chewbacca remains in `AWS_Balerica_Operators` in Entra.
- [ ] Chewbacca appears in the AWS Operators group.
- [ ] Entra authentication succeeds.
- [ ] AWS account is visible.
- [ ] `BalericaBank-Operator` is visible.
- [ ] AWS CLI SSO profile is configured.
- [ ] AWS CLI SSO login succeeds.
- [ ] `sts get-caller-identity` shows the Operator assumed role.
- [ ] Operator can run EC2 discovery commands.
- [ ] Operator sees `BALBANK-APP01`.
- [ ] `BALBANK-APP01` has `Project=BalericaBank`.
- [ ] `BALBANK-APP01` has `Environment=SEIR`.
- [ ] EC2 authorization dry-run returns `DryRunOperation`.
- [ ] Operator successfully stops `BALBANK-APP01`.
- [ ] Instance reaches `stopped`.
- [ ] Operator successfully starts `BALBANK-APP01`.
- [ ] Instance returns to `running`.
- [ ] SSM returns to `Online`.
- [ ] Windows domain membership remains healthy.
- [ ] Windows secure channel remains healthy.
- [ ] Balerica authorization tags remain intact.
- [ ] Student can explain authentication vs authorization.

---

# Stop Conditions

Stop if:

```text
Chewbacca
NOT IN
AWS_Balerica_Operators
```

Stop if:

```text
BalericaBank-Operator
```

does not appear in the Access Portal.

Stop if:

```text
aws sts get-caller-identity
```

shows:

```text
Administrator
```

instead of the Operator role.

Stop if:

```text
BALBANK-APP01

Project != BalericaBank
```

Stop if the dry-run returns:

```text
UnauthorizedOperation
```

Do not attempt a real operation.

Return to Gate 08 or Gate 09.

Stop if the server is not approved for a state-change test.

---

# Troubleshooting Order

Use:

```text
Entra user healthy?
        |
        v
Operators membership healthy?
        |
        v
SCIM membership healthy?
        |
        v
Account assignment healthy?
        |
        v
Permission Set visible?
        |
        v
CLI SSO login healthy?
        |
        v
Correct Operator role?
        |
        v
BALBANK tags correct?
        |
        v
Dry-run authorized?
        |
        v
Real operation
```

---

# Common Failure 1 — Access Portal Login Works but Account Is Missing

Check:

```text
AWS_Balerica_Operators
        |
        v
BalericaBank-Operator
        |
        v
AWS Account Assignment
```

This is authorization, not SAML authentication.

---

# Common Failure 2 — Account Appears but Permission Set Is Missing

Check Gate 09:

```text
Account Assignment

Permission Set Provisioning
```

---

# Common Failure 3 — CLI Login Uses Wrong Role

Run:

```bash
aws sts get-caller-identity \
    --profile "$OPERATOR_PROFILE"
```

before every authorization test.

Never assume the shell is using the expected identity.

---

# Common Failure 4 — Dry-Run Returns UnauthorizedOperation

Check:

```text
Project=BalericaBank
```

and:

```text
Environment=SEIR
```

Then check:

```text
BalericaBank-Operator Inline Policy
```

Then ensure the latest Permission Set policy was:

```text
PROVISIONED
```

to the AWS account.

---

# Common Failure 5 — Stop Works but Start Fails

Check whether:

```text
ec2:StartInstances
```

exists in the Permission Set.

Also verify the Balerica tags still exist on the EC2 instance.

---

# Common Failure 6 — Instance Starts but SSM Is Offline

Do not blame SAML.

Check:

```text
EC2 boot

Network path

SSM Agent

Instance IAM Role

AmazonSSMManagedInstanceCore

DNS
```

This is now a workload/management-plane issue.

---

# Common Failure 7 — Windows Secure Channel Fails After Restart

Return to Gate 02 troubleshooting:

```text
Managed AD DNS

Directory connectivity

Computer account

Time synchronization

Kerberos

Secure channel
```

The workforce identity system did not create this Windows failure.

---

# What Gate 10 Proves

Gate 10 proves all of the following simultaneously:

```text
ENTRA AUTHENTICATION
WORKS
```

```text
SCIM IDENTITY LIFECYCLE
WORKS
```

```text
GROUP MEMBERSHIP
WORKS
```

```text
IAM IDENTITY CENTER
WORKS
```

```text
PERMISSION SET
WORKS
```

```text
ACCOUNT ASSIGNMENT
WORKS
```

```text
TAG-BASED AUTHORIZATION
WORKS
```

```text
BALERICA RESOURCE OPERATION
WORKS
```

---

# Final Gate 10 Architecture

```text
                     CHEWBACCA
                         |
                         v
                MICROSOFT ENTRA ID
                         |
                        SAML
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
                 IAM POLICY ENGINE
                         |
                         v
              Project=BalericaBank
              Environment=SEIR
                         |
                         v
                   BALBANK-APP01
                         |
                         v
                  STOP / START
                         |
                         v
                     SUCCESS
```

---

# Next Gate — Gate 11

Gate 11 changes only one important variable:

```text
RESOURCE
```

Instead of:

```text
BALBANK-APP01

Project=BalericaBank
```

the student targets:

```text
NOT-BALERICA-TEST01

Project=OtherProject
```

Everything else remains the same:

```text
Same User

Same Entra Authentication

Same Group

Same Permission Set

Same AWS Account
```

Expected:

```text
UnauthorizedOperation
```

and:

```text
ACCESS DENIED
```

That is the proof that successful authentication does not imply unrestricted authorization.
