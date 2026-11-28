# Gate 03 — Enable AWS IAM Identity Center

## SEIR Foundations — Module 1  
### Balerica Bank Cross-Cloud IAM

---

# Objective

Gate 01 created the Windows directory:

```text
AWS Managed Microsoft AD
        |
        v
corp.balericabank.com
```

Gate 02 joined the Balerica Bank application server:

```text
BALBANK-APP01
        |
        v
corp.balericabank.com
```

Gate 03 introduces a completely different identity component:

```text
AWS IAM Identity Center
```

IAM Identity Center will eventually become the AWS workforce access layer between:

```text
Microsoft Entra ID
```

and:

```text
AWS Accounts
AWS Permission Sets
Balerica Bank Resources
```

At the end of Gate 03:

```text
Microsoft Entra ID
        |
        |
        X
        |
        v

AWS IAM Identity Center
        |
        +-- Organization Instance
        |
        +-- Identity Store
        |
        +-- AWS Access Portal
        |
        +-- Permission Sets Enabled
```

The following are **not** configured yet:

```text
SAML
SCIM
Entra Federation
Balerica Permission Sets
Balerica Access Groups
```

Those occur in later gates.

---

# Gate 03 Mental Model

Students now have three separate identity concepts.

## EC2 Workload Identity

```text
BalericaLegacyBankEC2Role
```

Answers:

```text
What may BALBANK-APP01 do through AWS APIs?
```

---

## Windows Computer Identity

```text
BALBANK-APP01$
        |
        v
corp.balericabank.com
```

Answers:

```text
Who is this Windows computer inside Active Directory?
```

---

## Workforce Access Layer

```text
AWS IAM Identity Center
```

Will eventually answer:

```text
Which human users may enter AWS?

Which AWS accounts may they access?

Which permission sets may they receive?
```

These three identity systems perform different jobs.

---

# Final Architecture Direction

Eventually:

```text
                    MICROSOFT ENTRA ID
                           |
                           |
                        SAML 2.0
                           |
                           v
                 AWS IAM IDENTITY CENTER
                           |
                     Permission Sets
                           |
                           v
                       AWS ACCOUNT
                           |
                           v
                   Balerica Resources
```

Separately:

```text
                AWS MANAGED MICROSOFT AD
                           |
                           v
                     BALBANK-APP01
                           |
                    Kerberos / LDAP
```

Do not combine these two paths.

---

# Critical Architecture Decision

For this lab we require an:

```text
ORGANIZATION INSTANCE
```

of AWS IAM Identity Center.

Do **not** create an:

```text
ACCOUNT INSTANCE
```

for this project.

---

# Why Organization Instance?

An organization instance supports the capabilities needed later in the lab:

```text
AWS account access

Permission sets

Multi-account permissions

AWS access portal

External identity provider integration

Centralized workforce access
```

Our target architecture is:

```text
AWS Organizations
        |
        v
Organization Instance
        |
        v
AWS IAM Identity Center
```

---

# Step 1 — Verify AWS Authentication

From the student workstation:

```bash
aws sts get-caller-identity
```

Expected conceptually:

```json
{
    "UserId": "...",
    "Account": "123456789012",
    "Arn": "..."
}
```

Store the AWS account ID:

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

# Step 2 — Define the IAM Identity Center Region

For this lab:

```bash
SSO_REGION="us-east-1"
```

Verify:

```bash
echo "$SSO_REGION"
```

This will be the primary IAM Identity Center region.

---

# Region Warning

Choose this region deliberately.

Do not enable IAM Identity Center in whichever region happens to be selected in the AWS Console.

For this lab use:

```text
us-east-1
```

unless otherwise instructed.

---

# Step 3 — Verify AWS Organizations

Run:

```bash
aws organizations describe-organization
```

For cleaner output:

```bash
aws organizations describe-organization \
    --query "Organization.{
        OrganizationId:Id,
        ManagementAccount:MasterAccountId,
        FeatureSet:FeatureSet
    }" \
    --output table
```

Record:

```text
Organization ID

Management Account ID

Feature Set
```

---

# Step 4 — Verify Organizations Uses All Features

Run:

```bash
aws organizations describe-organization \
    --query "Organization.FeatureSet" \
    --output text
```

Expected:

```text
ALL
```

For this architecture, the organization should be operating with all features enabled.

---

# If AWS Organizations Does Not Exist

If:

```bash
aws organizations describe-organization
```

reports that the account is not part of an organization, stop and verify that this is the intended SEIR lab environment.

Conceptually:

```text
Standalone AWS Account
        |
        v
AWS Organization
        |
        v
Management Account
        |
        v
AWS IAM Identity Center
```

Do not casually create an AWS Organization inside an employer or production account.

Use only the designated class environment.

---

# Step 5 — Verify the Management Account

Retrieve the current AWS account:

```bash
CURRENT_ACCOUNT=$(aws sts get-caller-identity \
    --query Account \
    --output text)
```

Retrieve the Organizations management account:

```bash
MANAGEMENT_ACCOUNT=$(aws organizations describe-organization \
    --query "Organization.MasterAccountId" \
    --output text)
```

Compare:

```bash
echo "Current Account:    $CURRENT_ACCOUNT"
echo "Management Account: $MANAGEMENT_ACCOUNT"
```

For this lab, IAM Identity Center should be created from the intended AWS Organizations management account.

---

# Step 6 — Check for an Existing IAM Identity Center Instance

Before enabling anything:

```bash
aws sso-admin list-instances \
    --region "$SSO_REGION" \
    --output json
```

If no instance exists:

```json
{
    "Instances": []
}
```

If an instance already exists:

```json
{
    "Instances": [
        {
            "InstanceArn": "...",
            "IdentityStoreId": "...",
            "OwnerAccountId": "..."
        }
    ]
}
```

Do not create a duplicate instance.

Use the existing organization instance if it belongs to the intended class environment.

---

# Step 7 — Open AWS IAM Identity Center

In the AWS Console:

```text
AWS Console
    |
    v
IAM Identity Center
```

Confirm the console region is:

```text
us-east-1
```

---

# Step 8 — Enable IAM Identity Center

Choose:

```text
Enable
```

When presented with instance choices, select:

```text
Organization Instance
```

Do not select:

```text
Account Instance
```

---

# Step 9 — Select the Instance Region Model

For this lab use:

```text
Single-Region Instance
```

Primary Region:

```text
us-east-1
```

This keeps the instructional architecture simple.

A multi-region design may be evaluated later in a more advanced enterprise-resilience lab.

---

# Step 10 — Encryption Configuration

For the initial implementation use:

```text
AWS owned encryption key
```

A customer-managed KMS key is not required for this Gate.

The goal here is identity architecture, not KMS lifecycle management.

---

# Step 11 — Enable Permission Sets

Verify:

```text
Permission Sets = Enabled
```

Permission sets will later provide AWS authorization such as:

```text
BalericaBank-Operator
```

Eventually:

```text
Entra Group
     |
     v
IAM Identity Center Group
     |
     v
Permission Set
     |
     v
AWS Account
```

Do not create the Balerica permission set yet.

---

# Step 12 — Review Before Enabling

Verify:

```text
Instance Type:

Organization
```

```text
Primary Region:

us-east-1
```

```text
Region Configuration:

Single Region
```

```text
Permission Sets:

Enabled
```

Then choose:

```text
Enable
```

---

# Step 13 — Verify the IAM Identity Center Instance Exists

From the workstation:

```bash
aws sso-admin list-instances \
    --region "$SSO_REGION" \
    --output table
```

The instance should now appear.

---

# Step 14 — Capture the Instance ARN

```bash
INSTANCE_ARN=$(aws sso-admin list-instances \
    --region "$SSO_REGION" \
    --query "Instances[0].InstanceArn" \
    --output text)
```

Verify:

```bash
echo "$INSTANCE_ARN"
```

Expected conceptually:

```text
arn:aws:sso:::instance/ssoins-xxxxxxxxxxxxxxxx
```

---

# Step 15 — Capture the Identity Store ID

```bash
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

# Important Identity Store Warning

The:

```text
Identity Store ID
```

is not the same thing as the:

```text
AWS Managed Microsoft AD Directory ID
```

Both may appear similar.

Label them carefully.

For example:

```text
Managed AD Directory ID:
d-xxxxxxxxxx
```

versus:

```text
IAM Identity Center Identity Store ID:
d-xxxxxxxxxx
```

They refer to completely different systems.

---

# Step 16 — Describe the IAM Identity Center Instance

Run:

```bash
aws sso-admin describe-instance \
    --instance-arn "$INSTANCE_ARN" \
    --region "$SSO_REGION"
```

For cleaner output:

```bash
aws sso-admin describe-instance \
    --instance-arn "$INSTANCE_ARN" \
    --region "$SSO_REGION" \
    --query "{
        InstanceArn:InstanceArn,
        IdentityStoreId:IdentityStoreId,
        OwnerAccountId:OwnerAccountId,
        Status:Status,
        PrimaryRegion:PrimaryRegion,
        PermissionSetsEnabled:PermissionSetsEnabled
    }" \
    --output table
```

Expected:

```text
Status:

ACTIVE
```

Expected:

```text
PrimaryRegion:

us-east-1
```

Expected:

```text
PermissionSetsEnabled:

True
```

---

# Step 17 — Save IAM Identity Center Variables

For later gates:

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

Display:

```bash
echo "IAM Identity Center Instance:"
echo "$INSTANCE_ARN"

echo

echo "Identity Store:"
echo "$IDENTITY_STORE_ID"
```

These values will be reused later.

---

# Step 18 — Verify the Owner Account

Run:

```bash
aws sso-admin describe-instance \
    --instance-arn "$INSTANCE_ARN" \
    --region "$SSO_REGION" \
    --query "OwnerAccountId" \
    --output text
```

Compare with:

```bash
aws sts get-caller-identity \
    --query Account \
    --output text
```

The organization instance should belong to the intended management account.

---

# Step 19 — Inspect the Current Identity Source

In the AWS Console:

```text
IAM Identity Center
    |
    v
Settings
    |
    v
Identity Source
```

Immediately after enablement, expect:

```text
Identity Center directory
```

as the current source.

This is temporary.

---

# Do Not Create Workforce Users Here

Do not create:

```text
Chewbacca
```

Do not create:

```text
AWS_Balerica_Operators
```

Do not create:

```text
AWS_Balerica_Admins
```

inside the default IAM Identity Center directory.

Our target workforce identity source is:

```text
Microsoft Entra ID
```

The default Identity Center directory is only the initial configuration.

---

# Step 20 — Do Not Select AWS Managed Microsoft AD as the Workforce Source

Students may see the option to connect IAM Identity Center to:

```text
AWS Managed Microsoft AD
```

Do not select it.

Our target architecture is:

```text
Microsoft Entra ID
        |
        | SAML
        v
AWS IAM Identity Center
```

not:

```text
AWS Managed Microsoft AD
        |
        v
AWS IAM Identity Center
```

---

# Identity Responsibilities

## AWS Managed Microsoft AD

Provides:

```text
Windows domain identity

Kerberos

LDAP

Computer accounts

Service accounts

Group Policy
```

---

## Microsoft Entra ID

Will provide:

```text
Human workforce identity

MFA

SAML authentication

SCIM lifecycle management
```

---

## AWS IAM Identity Center

Provides:

```text
AWS account access

AWS access portal

Permission sets

Federation brokerage

Workforce authorization
```

---

# Step 21 — Locate the AWS Access Portal

Navigate:

```text
IAM Identity Center
    |
    v
Dashboard
```

Locate:

```text
AWS access portal URL
```

It may look conceptually like:

```text
https://d-xxxxxxxxxx.awsapps.com/start
```

Record the URL.

---

# Do Not Customize the Portal URL Yet

Keep the default URL.

Do not change it to something like:

```text
https://balerica.awsapps.com/start
```

during this lab.

Portal customization is unnecessary for the learning objectives.

---

# Step 22 — Understand the Current Portal State

At this stage:

```text
AWS Access Portal

EXISTS
```

but:

```text
Microsoft Entra Federation

DOES NOT EXIST YET
```

Therefore students are not expected to perform an Entra SSO login during Gate 03.

That comes later.

---

# Step 23 — Record the Issuer URL

In:

```text
IAM Identity Center
    |
    v
Settings
```

locate and record:

```text
Issuer URL
```

Do not confuse:

```text
AWS Access Portal URL
```

with:

```text
Issuer URL
```

They serve different purposes.

---

# Step 24 — Verify the Instance From CLI

Run:

```bash
aws sso-admin list-instances \
    --region "$SSO_REGION" \
    --query "Instances[].{
        InstanceArn:InstanceArn,
        IdentityStoreId:IdentityStoreId,
        OwnerAccountId:OwnerAccountId,
        Status:Status,
        PrimaryRegion:PrimaryRegion
    }" \
    --output table
```

Expected conceptually:

```text
InstanceArn       arn:aws:sso:::instance/ssoins-...
IdentityStoreId   ...
OwnerAccountId    123456789012
Status            ACTIVE
PrimaryRegion     us-east-1
```

---

# Step 25 — Final IAM Identity Center Verification

Run:

```bash
aws sso-admin describe-instance \
    --instance-arn "$INSTANCE_ARN" \
    --region "$SSO_REGION" \
    --query "{
        Status:Status,
        OwnerAccount:OwnerAccountId,
        PrimaryRegion:PrimaryRegion,
        PermissionSetsEnabled:PermissionSetsEnabled,
        IdentityStore:IdentityStoreId,
        InstanceArn:InstanceArn
    }" \
    --output json
```

Expected conceptually:

```json
{
    "Status": "ACTIVE",
    "OwnerAccount": "123456789012",
    "PrimaryRegion": "us-east-1",
    "PermissionSetsEnabled": true,
    "IdentityStore": "...",
    "InstanceArn": "arn:aws:sso:::instance/ssoins-..."
}
```

---

# Step 26 — Verify Gate 02 Still Works

Gate 03 should not modify:

```text
BALBANK-APP01
```

or:

```text
corp.balericabank.com
```

Inside `BALBANK-APP01`:

```powershell
Get-CimInstance Win32_ComputerSystem |
    Select-Object `
        Name,
        Domain,
        PartOfDomain
```

Expected:

```text
Domain:

corp.balericabank.com
```

Expected:

```text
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

This proves IAM Identity Center did not alter the Windows domain architecture.

---

# Architecture After Gate 03

```text
                   AWS ACCOUNT
                       |
          +------------+------------+
          |                         |
          v                         v

AWS IAM Identity Center      AWS Managed Microsoft AD
          |                  corp.balericabank.com
          |                         |
          |                         v
 Workforce Access             BALBANK-APP01
          |                         |
          |                    Kerberos / LDAP
          |
          X
          |
    Entra not connected yet
```

---

# Students Must Understand

IAM Identity Center did not:

```text
Join BALBANK-APP01 to Active Directory
```

IAM Identity Center did not:

```text
Replace AWS Managed Microsoft AD
```

IAM Identity Center did not:

```text
Replace BalericaLegacyBankEC2Role
```

IAM Identity Center did not:

```text
Create Entra federation
```

It established the foundation for:

```text
Human workforce access to AWS
```

---

# Screenshot Evidence

Students must provide the following evidence.

## Screenshot 1 — IAM Identity Center Dashboard

Show:

```text
AWS IAM Identity Center

Enabled
```

---

## Screenshot 2 — Instance Type

Show that the instance is:

```text
Organization Instance
```

and not:

```text
Account Instance
```

---

## Screenshot 3 — Settings

Show:

```text
Primary Region:

us-east-1
```

and:

```text
Identity Source:

Identity Center directory
```

---

## Screenshot 4 — AWS Access Portal

Show:

```text
AWS Access Portal URL
```

Do not customize it.

---

## Screenshot 5 — CLI Verification

Run:

```bash
aws sso-admin describe-instance \
    --instance-arn "$INSTANCE_ARN" \
    --region "$SSO_REGION" \
    --query "{
        Status:Status,
        OwnerAccount:OwnerAccountId,
        PrimaryRegion:PrimaryRegion,
        PermissionSetsEnabled:PermissionSetsEnabled,
        IdentityStore:IdentityStoreId
    }" \
    --output table
```

Capture the output.

---

# Student Deliverables

Students submit:

```text
AWS Organization ID

AWS Management Account ID

IAM Identity Center Instance Type

IAM Identity Center Instance ARN

Identity Store ID

Primary Region

Instance Status

Permission Sets Enabled Status

AWS Access Portal URL

Issuer URL

Current Identity Source
```

Do not submit:

```text
Passwords

Access Keys

Session Tokens

SCIM Tokens

SAML credentials
```

---

# Gate 03 Success Criteria

Gate 03 is complete when:

- [ ] AWS authentication works.
- [ ] Correct AWS account is identified.
- [ ] AWS Organizations exists.
- [ ] Organization uses all features.
- [ ] Intended management account is identified.
- [ ] IAM Identity Center organization instance exists.
- [ ] An account instance was not used.
- [ ] Primary region is recorded.
- [ ] Instance status is `ACTIVE`.
- [ ] Instance ARN is recorded.
- [ ] Identity Store ID is recorded.
- [ ] Permission sets are enabled.
- [ ] AWS access portal URL exists.
- [ ] Issuer URL is recorded.
- [ ] Current identity source is identified.
- [ ] No Balerica workforce identities were created locally.
- [ ] AWS Managed Microsoft AD was not selected as the workforce identity source.
- [ ] BALBANK-APP01 remains domain joined.
- [ ] Students can explain IAM Identity Center vs AWS Managed Microsoft AD.

---

# Stop Conditions

Stop if:

```text
IAM Identity Center Status != ACTIVE
```

Stop if:

```text
Wrong AWS Account
```

Stop if:

```text
Account Instance
```

was created instead of:

```text
Organization Instance
```

Stop if the student cannot explain the difference between:

```text
AWS IAM Identity Center
```

and:

```text
AWS Managed Microsoft AD
```

Do not continue to SAML or SCIM until this Gate is healthy.

---

# Troubleshooting Order

Use:

```text
Correct AWS account?
       |
       v
AWS Organizations exists?
       |
       v
Correct management account?
       |
       v
FeatureSet = ALL?
       |
       v
Correct region?
       |
       v
Existing Identity Center instance?
       |
       v
Organization instance?
       |
       v
Status = ACTIVE?
       |
       v
Permission Sets Enabled?
       |
       v
AWS Access Portal exists?
```

Do not troubleshoot:

```text
SAML
```

or:

```text
SCIM
```

during Gate 03.

They do not exist yet.

---

# Useful Troubleshooting Commands

## Current AWS Identity

```bash
aws sts get-caller-identity
```

---

## AWS Organization

```bash
aws organizations describe-organization
```

---

## Identity Center Instances

```bash
aws sso-admin list-instances \
    --region "$SSO_REGION"
```

---

## Instance ARN

```bash
aws sso-admin list-instances \
    --region "$SSO_REGION" \
    --query "Instances[0].InstanceArn" \
    --output text
```

---

## Identity Store ID

```bash
aws sso-admin list-instances \
    --region "$SSO_REGION" \
    --query "Instances[0].IdentityStoreId" \
    --output text
```

---

## Instance Details

```bash
aws sso-admin describe-instance \
    --instance-arn "$INSTANCE_ARN" \
    --region "$SSO_REGION"
```

---

# What Gate 03 Proves

Gate 02 answered:

```text
Who is BALBANK-APP01 inside Windows?
```

Gate 03 begins answering:

```text
How will human users enter AWS?
```

We now have:

```text
WORKLOAD IDENTITY

BalericaLegacyBankEC2Role
```

```text
WINDOWS IDENTITY

BALBANK-APP01$
corp.balericabank.com
```

```text
WORKFORCE ACCESS BROKER

AWS IAM Identity Center
```

Three separate concepts.

---

# What Does Not Exist Yet

After Gate 03:

```text
Entra -> AWS SAML
```

does not exist.

```text
Entra -> AWS SCIM
```

does not exist.

```text
AWS_Balerica_Operators
```

has not been integrated yet.

```text
BalericaBank-Operator
```

has not been created yet.

This is intentional.

---

# Final Gate 03 Architecture

```text
                          MICROSOFT ENTRA ID
                                 |
                                 |
                                 X
                                 |
                          NOT CONNECTED
                                 |
                                 v

                    AWS IAM IDENTITY CENTER
                                 |
                    +------------+------------+
                    |                         |
                    v                         v

              Identity Store           AWS Access Portal
                    |
                    |
              Permission Sets
                 Enabled


Separately:


                    AWS MANAGED MICROSOFT AD
                             |
                             v
                    corp.balericabank.com
                             |
                             v
                       BALBANK-APP01
```

---

# Next Gate

Gate 04 introduces:

```text
Microsoft Entra Enterprise Application
```

for:

```text
AWS IAM Identity Center
```

The next architecture transition becomes:

```text
Microsoft Entra ID
        |
        |
      SAML
        |
        v
AWS IAM Identity Center
```

Gate 04 prepares the Entra side.

Gate 05 completes the SAML federation.
