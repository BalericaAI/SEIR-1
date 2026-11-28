# Gate 11 — Negative Test: Deny Access to Non-Balerica AWS Resources

## SEIR Foundations — Module 1
### Balerica Bank Cross-Cloud IAM

---

# Objective

Gate 10 proved:

```text
Chewbacca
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
BALBANK-APP01
Project=BalericaBank
    |
    v
AUTHORIZED ACTION
    |
    v
SUCCESS
```

Gate 11 changes only one variable:

```text
RESOURCE
```

Instead of targeting:

```text
BALBANK-APP01
Project=BalericaBank
```

the student targets:

```text
NOT-BALERICA-TEST01
Project=OtherProject
```

Everything else remains the same.

Expected result:

```text
ACCESS DENIED
```

---

# What Gate 11 Proves

Gate 11 proves:

```text
SUCCESSFUL AUTHENTICATION
!=
UNLIMITED AUTHORIZATION
```

The user can successfully:

```text
Authenticate through Entra
Enter AWS
See the AWS account
Assume BalericaBank-Operator
View EC2 resources
Operate BALBANK-APP01
```

while simultaneously being unable to operate:

```text
NOT-BALERICA-TEST01
```

That is the intended security boundary.

---

# Experimental Design

We deliberately hold these variables constant:

```text
USER
Chewbacca
```

```text
IDENTITY PROVIDER
Microsoft Entra ID
```

```text
GROUP
AWS_Balerica_Operators
```

```text
PERMISSION SET
BalericaBank-Operator
```

```text
AWS ACCOUNT
Same Account
```

```text
AWS SESSION
Same Operator Session
```

The only variable changes from:

```text
Project=BalericaBank
```

to:

```text
Project=OtherProject
```

---

# Gate 10 vs Gate 11

## Gate 10

```text
Same User
Same Permission Set
        |
        v
BALBANK-APP01
Project=BalericaBank
        |
        v
ALLOW
```

## Gate 11

```text
Same User
Same Permission Set
        |
        v
NOT-BALERICA-TEST01
Project=OtherProject
        |
        v
DENY
```

This is an authorization experiment.

---

# Prerequisites

Before starting Gate 11:

- Gate 10 must have passed.
- Entra authentication must still work.
- Chewbacca must still belong to `AWS_Balerica_Operators`.
- `BalericaBank-Operator` must still be assigned.
- `BALBANK-APP01` must still be healthy.
- `NOT-BALERICA-TEST01` must exist.
- `NOT-BALERICA-TEST01` must have `Project=OtherProject`.
- The Operator policy must not include unrestricted EC2 modification permissions.

---

# Gate 11 Test Identity

Use:

```text
chewbacca@balerica-ai.org
```

AWS CLI SSO profile:

```text
balerica-operator
```

Set:

```bash
OPERATOR_PROFILE="balerica-operator"
AWS_REGION="us-east-1"
```

---

# Part 1 — Authenticate Using the Same Operator Identity

Login:

```bash
aws sso login \
    --profile "$OPERATOR_PROFILE"
```

Complete Microsoft Entra authentication.

Do not use:

```text
Administrator credentials

Root

Static access keys

Instructor admin profile
```

for the authorization test.

---

# Step 1 — Verify Caller Identity

Run:

```bash
aws sts get-caller-identity \
    --profile "$OPERATOR_PROFILE"
```

Expected ARN should resemble:

```text
arn:aws:sts::ACCOUNT_ID:assumed-role/
AWSReservedSSO_BalericaBank-Operator_...
/USERNAME
```

The session must represent:

```text
BalericaBank-Operator
```

---

# Stop Condition

If the role is:

```text
Administrator
```

or another privileged identity:

```text
STOP
```

The test is invalid.

---

# Part 2 — Locate Both Test Resources

Locate the allowed Balerica instance:

```bash
BALBANK_INSTANCE_ID=$(aws ec2 describe-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --filters \
        "Name=tag:Name,Values=BALBANK-APP01" \
    --query "Reservations[0].Instances[0].InstanceId" \
    --output text)
```

Locate the unrelated control instance:

```bash
CONTROL_INSTANCE_ID=$(aws ec2 describe-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --filters \
        "Name=tag:Name,Values=NOT-BALERICA-TEST01" \
    --query "Reservations[0].Instances[0].InstanceId" \
    --output text)
```

Verify:

```bash
echo "Balerica: $BALBANK_INSTANCE_ID"
echo "Control:  $CONTROL_INSTANCE_ID"
```

---

# Step 2 — Verify Both Resource Tags

Run:

```bash
aws ec2 describe-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids \
        "$BALBANK_INSTANCE_ID" \
        "$CONTROL_INSTANCE_ID" \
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

---

# Important Observation

The Operator can:

```text
SEE BOTH INSTANCES
```

That is expected.

The Gate 09 policy allows EC2 discovery.

Therefore:

```text
VISIBLE
```

does not mean:

```text
AUTHORIZED TO MODIFY
```

---

# Part 3 — Reconfirm the Positive Control

Before performing the negative test, reconfirm that the Operator is still authorized against the Balerica instance.

This gives us:

```text
POSITIVE CONTROL
+
NEGATIVE TEST
```

inside the same session.

---

# Step 3 — Determine BALBANK-APP01 State

```bash
BALBANK_STATE=$(aws ec2 describe-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --query "Reservations[0].Instances[0].State.Name" \
    --output text)
```

Verify:

```bash
echo "$BALBANK_STATE"
```

---

# Step 4 — Run a Positive Dry-Run

If BALBANK-APP01 is running:

```bash
aws ec2 stop-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --dry-run
```

Expected:

```text
DryRunOperation
```

If BALBANK-APP01 is stopped:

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

AWS documents that `DryRunOperation` means the caller has authorization for the requested action while preventing the actual operation.

---

# Positive Control Result

Record:

```text
BALBANK-APP01

Project=BalericaBank

DryRunOperation
```

Interpretation:

```text
AUTHORIZED
```

---

# Part 4 — Negative Authorization Test

Now perform the exact same category of action against:

```text
NOT-BALERICA-TEST01
```

---

# Step 5 — Determine Control Instance State

```bash
CONTROL_STATE=$(aws ec2 describe-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$CONTROL_INSTANCE_ID" \
    --query "Reservations[0].Instances[0].State.Name" \
    --output text)
```

Verify:

```bash
echo "$CONTROL_STATE"
```

---

# Step 6 — Attempt Unauthorized Operation

If the control instance is running:

```bash
aws ec2 stop-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$CONTROL_INSTANCE_ID" \
    --dry-run
```

Expected:

```text
UnauthorizedOperation
```

If the control instance is stopped:

```bash
aws ec2 start-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$CONTROL_INSTANCE_ID" \
    --dry-run
```

Expected:

```text
UnauthorizedOperation
```

AWS explicitly documents that a dry-run returns `UnauthorizedOperation` when the caller does not have permission for the requested operation.

---

# Expected Gate 11 Result

```text
NOT-BALERICA-TEST01

Project=OtherProject

UnauthorizedOperation
```

Interpretation:

```text
DENIED
```

That is a successful Gate 11 result.

---

# Important

An AWS CLI command that ends with:

```text
UnauthorizedOperation
```

is not a lab failure here.

It is:

```text
THE EXPECTED SECURITY CONTROL
```

---

# Gate 11 Core Proof

Within the same session:

```text
BALBANK-APP01
Project=BalericaBank
        |
        v
DryRunOperation
        |
        v
AUTHORIZED
```

and:

```text
NOT-BALERICA-TEST01
Project=OtherProject
        |
        v
UnauthorizedOperation
        |
        v
DENIED
```

This pair is the strongest evidence for the Gate.

---

# Why This Works

The Gate 09 policy allows operational actions only where the resource satisfies:

```text
Project=BalericaBank

AND

Environment=SEIR
```

AWS supports resource-tag conditions such as:

```text
aws:ResourceTag/Project
```

for controlling access to resources where the underlying AWS action supports that condition.

The control instance fails the condition because:

```text
Project=OtherProject
```

Therefore the Allow statement does not apply.

---

# Implicit Deny

The policy does not need:

```text
Effect=Deny
Project=OtherProject
```

for this test.

Instead:

```text
Allow
ONLY IF
Project=BalericaBank
```

means that the unrelated resource receives:

```text
NO MATCHING ALLOW
```

AWS authorization therefore results in:

```text
IMPLICIT DENY
```

---

# Authorization Logic

Conceptually:

```text
Request:
ec2:StopInstances

Resource:
NOT-BALERICA-TEST01

Resource Tag:
Project=OtherProject
```

IAM evaluates:

```text
Does resource satisfy:

Project=BalericaBank?
```

Result:

```text
NO
```

Therefore:

```text
Allow statement does not match
```

and:

```text
DENY
```

---

# Part 5 — Verify the Control Resource Did Not Change

Because we used:

```text
--dry-run
```

the resource state should remain unchanged.

Verify:

```bash
aws ec2 describe-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$CONTROL_INSTANCE_ID" \
    --query "Reservations[0].Instances[0].{
        Name:Tags[?Key=='Name']|[0].Value,
        State:State.Name,
        Project:Tags[?Key=='Project']|[0].Value
    }" \
    --output table
```

Expected:

```text
Name:
NOT-BALERICA-TEST01

Project:
OtherProject
```

and the state should not have changed because of the dry-run.

---

# Part 6 — Optional Real Denial Test

The dry-run is sufficient for the core Gate 11 authorization proof.

An instructor may optionally require the student to issue the actual command.

Only do this after the dry-run has already produced:

```text
UnauthorizedOperation
```

Example:

```bash
aws ec2 stop-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$CONTROL_INSTANCE_ID"
```

Expected:

```text
An error occurred (UnauthorizedOperation)
```

The control instance must remain unchanged.

---

# Why the Real Attempt Is Optional

The purpose of Gate 11 is to prove:

```text
IAM AUTHORIZATION DENIES THE ACTION
```

The AWS dry-run API performs that exact authorization check without changing the resource.

Therefore:

```text
UnauthorizedOperation
from --dry-run
```

is already valid security evidence.

---

# Part 7 — Test Multiple Restricted Actions

For stronger evidence, test more than one Gate 09 operational permission.

---

# Start/Stop Test

Use the action appropriate for the instance state:

```bash
aws ec2 start-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$CONTROL_INSTANCE_ID" \
    --dry-run
```

or:

```bash
aws ec2 stop-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$CONTROL_INSTANCE_ID" \
    --dry-run
```

Expected:

```text
UnauthorizedOperation
```

---

# Reboot Test

If `NOT-BALERICA-TEST01` is running:

```bash
aws ec2 reboot-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$CONTROL_INSTANCE_ID" \
    --dry-run
```

Expected:

```text
UnauthorizedOperation
```

Do not issue a real reboot unless explicitly required.

---

# Terminate Test

The Operator was never granted:

```text
ec2:TerminateInstances
```

Therefore this action should also be denied.

Use dry-run only:

```bash
aws ec2 terminate-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$CONTROL_INSTANCE_ID" \
    --dry-run
```

Expected:

```text
UnauthorizedOperation
```

Do not remove:

```text
--dry-run
```

from this command.

AWS supports dry-run authorization checks for terminate operations as well.

---

# Two Different Reasons for Denial

Students should recognize that these denials are not necessarily identical.

## Start / Stop / Reboot

Denied because:

```text
Resource tag does not satisfy
Project=BalericaBank
```

## Terminate

Denied because:

```text
BalericaBank-Operator
does not grant
ec2:TerminateInstances
```

These are different authorization failures.

---

# Part 8 — Prove Discovery Still Works

Run:

```bash
aws ec2 describe-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$CONTROL_INSTANCE_ID" \
    --query "Reservations[0].Instances[0].{
        Name:Tags[?Key=='Name']|[0].Value,
        Project:Tags[?Key=='Project']|[0].Value,
        State:State.Name
    }" \
    --output table
```

Expected:

```text
SUCCESS
```

This is important.

The student should see:

```text
DESCRIBE
ALLOW
```

while:

```text
START / STOP / REBOOT
DENY
```

for the same resource.

---

# Visibility vs Control

The architecture intentionally allows:

```text
SEE
```

without allowing:

```text
MODIFY
```

That distinction appears constantly in enterprise IAM.

---

# Part 9 — Verify Authorization Tags Cannot Be Changed

The Operator does not have:

```text
ec2:CreateTags
```

or:

```text
ec2:DeleteTags
```

Therefore attempt a dry-run tag modification against the control instance:

```bash
aws ec2 create-tags \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --resources "$CONTROL_INSTANCE_ID" \
    --tags Key=Project,Value=BalericaBank \
    --dry-run
```

Expected:

```text
UnauthorizedOperation
```

This is an important security proof.

---

# Why This Matters

If an Operator could do:

```text
Project=OtherProject
        |
        v
Project=BalericaBank
```

the Operator could potentially move a resource into the authorization boundary.

Gate 11 should prove that this escape route does not exist.

---

# Never Remove --dry-run From the Tag Test

The purpose is to prove that the Operator cannot change the security tag.

Do not actually retag:

```text
NOT-BALERICA-TEST01
```

---

# Part 10 — Record the Comparison

Students should create a comparison similar to:

```text
RESOURCE:
BALBANK-APP01

Project:
BalericaBank

Describe:
ALLOW

Start / Stop:
ALLOW

Expected Dry Run:
DryRunOperation
```

versus:

```text
RESOURCE:
NOT-BALERICA-TEST01

Project:
OtherProject

Describe:
ALLOW

Start / Stop:
DENY

Expected Dry Run:
UnauthorizedOperation
```

---

# Authorization Matrix

| Action | BALBANK-APP01 | NOT-BALERICA-TEST01 |
|---|---|---|
| Describe | ALLOW | ALLOW |
| Start | ALLOW | DENY |
| Stop | ALLOW | DENY |
| Reboot | ALLOW | DENY |
| Terminate | DENY | DENY |
| Modify Project Tag | DENY | DENY |

This matrix is the intended Gate 11 security model.

---

# Part 11 — Verify Authentication Still Works

Do not interpret:

```text
UnauthorizedOperation
```

as an authentication failure.

Run:

```bash
aws sts get-caller-identity \
    --profile "$OPERATOR_PROFILE"
```

Expected:

```text
SUCCESS
```

The user remains authenticated.

---

# Critical Teaching Point

Gate 11 should simultaneously show:

```text
AUTHENTICATION
=
SUCCESS
```

and:

```text
AUTHORIZATION
=
DENIED
```

for the requested control-resource operation.

That distinction is the point of the Gate.

---

# Wrong Interpretation

```text
I got Access Denied.

Therefore SAML is broken.
```

Incorrect.

---

# Correct Interpretation

```text
I authenticated successfully.

AWS knows exactly who I am.

AWS evaluated my permissions.

AWS intentionally denied this resource operation.
```

Correct.

---

# Part 12 — Verify BALBANK-APP01 Remains Healthy

Nothing in Gate 11 should modify:

```text
BALBANK-APP01
```

Verify:

```bash
aws ec2 describe-instances \
    --profile "$OPERATOR_PROFILE" \
    --region "$AWS_REGION" \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --query "Reservations[0].Instances[0].{
        Name:Tags[?Key=='Name']|[0].Value,
        State:State.Name,
        Project:Tags[?Key=='Project']|[0].Value,
        Environment:Tags[?Key=='Environment']|[0].Value
    }" \
    --output table
```

Expected:

```text
BALBANK-APP01

Project=BalericaBank

Environment=SEIR
```

---

# Gate 11 Security Proof

We now have:

```text
IDENTICAL IDENTITY
        |
        v
IDENTICAL PERMISSION SET
        |
        v
IDENTICAL AWS ACCOUNT
        |
        +-----------------------------+
        |                             |
        v                             v

BALBANK-APP01                NOT-BALERICA-TEST01

Project=BalericaBank         Project=OtherProject

       |                             |
       v                             v

DryRunOperation              UnauthorizedOperation

       |                             |
       v                             v

    ALLOWED                        DENIED
```

---

# Run the Master Checker

Use:

```bash
python Final_All_Gates_Checker.py \
    --user-upn chewbacca@balerica-ai.org \
    --operator-profile balerica-operator
```

The checker should validate the Gate 10 / Gate 11 authorization pair using safe dry-run operations.

---

# Screenshot Evidence

Students must capture:

## Screenshot 1 — Federated Caller Identity

Show:

```bash
aws sts get-caller-identity \
    --profile "$OPERATOR_PROFILE"
```

and the:

```text
AWSReservedSSO_BalericaBank-Operator_...
```

role.

---

## Screenshot 2 — Both Resources

Show:

```text
BALBANK-APP01
Project=BalericaBank
```

and:

```text
NOT-BALERICA-TEST01
Project=OtherProject
```

---

## Screenshot 3 — Positive Dry-Run

Show:

```text
BALBANK-APP01

DryRunOperation
```

---

## Screenshot 4 — Negative Dry-Run

Show:

```text
NOT-BALERICA-TEST01

UnauthorizedOperation
```

---

## Screenshot 5 — Control Resource Still Visible

Show that:

```text
DescribeInstances
```

succeeds for the control resource.

---

## Screenshot 6 — Terminate Denial

Show:

```text
ec2 terminate-instances --dry-run
```

returns:

```text
UnauthorizedOperation
```

---

## Screenshot 7 — Tag Mutation Denial

Show:

```text
ec2 create-tags --dry-run
```

returns:

```text
UnauthorizedOperation
```

---

# Student Deliverables

Students submit:

```text
Federated Operator Role ARN

BALBANK-APP01 Instance ID

BALBANK-APP01 Project Tag

Control Instance ID

Control Project Tag

Positive Dry-Run Result

Negative Dry-Run Result

Terminate Dry-Run Result

Tag Mutation Dry-Run Result

Authorization Matrix

Screenshot Evidence
```

---

# Do Not Submit

```text
Passwords

Access Keys

Session Tokens

SCIM Tokens

Browser Cookies

Private Keys
```

---

# Gate 11 Success Criteria

Gate 11 is complete when:

- [ ] Test user successfully authenticates through Entra.
- [ ] Operator AWS CLI session is active.
- [ ] `sts get-caller-identity` shows `BalericaBank-Operator`.
- [ ] `BALBANK-APP01` is visible.
- [ ] `NOT-BALERICA-TEST01` is visible.
- [ ] `BALBANK-APP01` has `Project=BalericaBank`.
- [ ] Control resource has `Project=OtherProject`.
- [ ] Positive Balerica dry-run returns `DryRunOperation`.
- [ ] Equivalent control-resource dry-run returns `UnauthorizedOperation`.
- [ ] Control resource state remains unchanged.
- [ ] Operator can still describe the control resource.
- [ ] Operator cannot terminate the control resource.
- [ ] Operator cannot change the control resource's `Project` tag.
- [ ] BALBANK-APP01 remains healthy.
- [ ] Students can explain authentication success vs authorization denial.
- [ ] Students can explain resource-tag authorization.
- [ ] Students can explain implicit deny.

---

# Stop Conditions

Stop if:

```text
NOT-BALERICA-TEST01

Project != OtherProject
```

Stop if the caller is not:

```text
BalericaBank-Operator
```

Stop if the positive Balerica dry-run fails.

That means Gate 10 / Gate 09 is unhealthy.

Stop if:

```text
NOT-BALERICA-TEST01
```

returns:

```text
DryRunOperation
```

for Start, Stop, or Reboot.

That is a serious authorization failure.

Do not proceed to Gate 12.

---

# Critical Security Failure

If this occurs:

```text
NOT-BALERICA-TEST01
Project=OtherProject

StartInstances
        |
        v
DryRunOperation
```

then the Operator has broader access than intended.

Immediately inspect:

```text
Permission Set Inline Policy

Attached Managed Policies

AWSReservedSSO Role

Resource Tag Conditions

Additional Policies

SCPs / Boundaries if applicable
```

Do not call this Gate complete.

---

# Troubleshooting Order

Use:

```text
Correct Operator session?
        |
        v
Correct resource IDs?
        |
        v
Correct resource tags?
        |
        v
Positive Balerica dry-run succeeds?
        |
        v
Negative OtherProject dry-run denied?
        |
        v
Permission Set policy correct?
        |
        v
Permission Set reprovisioned?
        |
        v
Unexpected attached policies?
```

---

# Common Failure 1 — Both Resources Are Allowed

Check Gate 09.

The operational statement must require:

```text
Project=BalericaBank
```

and:

```text
Environment=SEIR
```

AWS supports resource-tag conditions for start/stop policies.

---

# Common Failure 2 — Both Resources Are Denied

The tag condition may be correct, but the Permission Set might not have been reprovisioned.

Check:

```text
BalericaBank-Operator
```

and verify the latest policy exists in the generated AWSReservedSSO role.

---

# Common Failure 3 — Control Resource Is Invisible

The Gate 09 discovery statement may be missing:

```text
ec2:DescribeInstances
```

Gate 11 expects visibility but denied modification.

---

# Common Failure 4 — DryRunOperation Looks Like an Error

AWS intentionally returns an error-style response for a successful authorization dry-run.

Interpret:

```text
DryRunOperation
```

as:

```text
PERMISSION EXISTS
```

and:

```text
UnauthorizedOperation
```

as:

```text
PERMISSION DOES NOT EXIST
```


---

# Common Failure 5 — Student Uses Admin Profile

Invalid test.

Run:

```bash
aws sts get-caller-identity \
    --profile "$OPERATOR_PROFILE"
```

before testing.

---

# Common Failure 6 — Student Thinks AccessDenied Means Login Failed

Run:

```bash
aws sts get-caller-identity
```

If it succeeds, authentication is healthy.

The denied EC2 operation is an authorization decision.

---

# What Gate 11 Proves

Gate 10 proves:

```text
AUTHORIZED RESOURCE
+
AUTHORIZED USER
=
SUCCESS
```

Gate 11 proves:

```text
UNAUTHORIZED RESOURCE
+
SAME AUTHORIZED USER
=
DENY
```

Together they prove:

```text
AUTHORIZATION IS RESOURCE-SCOPED
```

---

# Final Gate 11 Architecture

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
             +----------+----------+
             |                     |
             v                     v

      BALBANK-APP01       NOT-BALERICA-TEST01

   Project=BalericaBank      Project=OtherProject

             |                     |
             v                     v

       DryRunOperation       UnauthorizedOperation

             |                     |
             v                     v

           ALLOW                  DENY
```

---

# Next Gate — Gate 12

Gate 12 changes a completely different variable.

Instead of changing the resource:

```text
RESOURCE
```

we change:

```text
IDENTITY MEMBERSHIP
```

Remove:

```text
chewbacca@balerica-ai.org
```

from:

```text
AWS_Balerica_Operators
```

in Microsoft Entra.

Then:

```text
Entra Membership
        |
        v
SCIM
        |
        v
AWS Membership Removed
        |
        v
New AWS Session
        |
        v
BalericaBank-Operator
NO LONGER AVAILABLE
```

The AWS resources, policy, permission set, Managed AD, and application remain untouched.

That gives the class the final proof:

```text
ACCESS ON
        |
        v
ENTRA CHANGE
        |
        v
ACCESS OFF
```

without changing AWS infrastructure.
