# SEIR Foundations — Module 1

# Balerica Bank Cross-Cloud IAM

# Gate 05 — Complete Microsoft Entra ID → AWS IAM Identity Center SAML Federation

---

# Objective

Gate 03 established:

```text
AWS IAM Identity Center
```

Gate 04 created:

```text
Microsoft Entra ID
        |
        v
AWS IAM Identity Center
Enterprise Application
        |
        v
SAML Selected
```

But the two systems do not trust each other yet.

Gate 05 completes:

```text
Microsoft Entra ID
        |
        | SAML 2.0
        v
AWS IAM Identity Center
```

At the end of this Gate, a Microsoft Entra user will authenticate through Entra and arrive successfully at the AWS access portal.

---

# What Gate 05 Proves

Gate 05 proves:

```text
AUTHENTICATION
```

not yet:

```text
Balerica authorization
```

A successful student should be able to demonstrate:

```text
Entra User
   |
   v
Microsoft Authentication
   |
   v
Signed SAML Assertion
   |
   v
AWS IAM Identity Center
   |
   v
AWS Access Portal
```

The portal may contain no AWS account assignments yet.

That is acceptable.

Later gates will implement:

```text
GROUP
  |
  v
PERMISSION SET
  |
  v
BALERICA RESOURCES
```

---

# Mental Model

Microsoft Entra ID is the:

```text
IDENTITY PROVIDER
IdP
```

AWS IAM Identity Center is the:

```text
SERVICE PROVIDER
SP
```

Therefore:

```text
Entra
  |
  | authenticates user
  |
  | issues assertion
  v
AWS
```

---

# SAML vs SCIM

This distinction is mandatory.

## SAML

```text
WHO ARE YOU?
```

Provides:

```text
Authentication
```

---

## SCIM

```text
WHICH USERS AND GROUPS EXIST?
```

Provides:

```text
Provisioning
Lifecycle
Group synchronization
```

Therefore:

```text
SAML != SCIM
```

Gate 05:

```text
SAML
```

Gate 06:

```text
SCIM
```

---

# Architecture Before Gate 05

```text
Microsoft Entra ID
        |
        v
AWS IAM Identity Center
Enterprise Application
        |
        v
SAML Selected
        |
        X
        |
     NO TRUST


AWS IAM Identity Center
        |
        v
Identity Center Directory
```

---

# Architecture After Gate 05

```text
                    MICROSOFT ENTRA ID
                           |
                           |
                      Authentication
                           |
                           v
                    SAML Assertion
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

The Windows domain is not part of the SAML path.

---

# Prerequisites

Before Gate 05:

- Gate 03 must be complete.
- Gate 04 must be complete.
- IAM Identity Center must be `ACTIVE`.
- Organization instance must exist.
- Entra Enterprise Application must exist.
- Enterprise Application SSO method must be `SAML`.
- AWS identity source should still be `Identity Center directory`.
- A Microsoft Entra **Member** test user must exist.

For the instructional example:

```text
chewbacca@balerica-ai.org
```

Substitute the instructor-approved Member test UPN if different.

Do not use a Guest user for the initial lab.

---

# Part 1 — Prepare a Matching Test Identity

## Step 1 — Define the Test User

Example:

```bash
TEST_UPN="chewbacca@balerica-ai.org"
```

The important invariant is:

```text
Entra UPN
=
SAML NameID
=
IAM Identity Center Username
```

Exact matching matters.

---

# Step 2 — Verify the Entra User

Using Microsoft Graph PowerShell:

```powershell
Connect-MgGraph -Scopes "User.Read.All"

Get-MgUser `
    -UserId "chewbacca@balerica-ai.org" |
    Select-Object `
        DisplayName,
        UserPrincipalName,
        UserType,
        AccountEnabled,
        Id
```

Expected:

```text
UserPrincipalName:
chewbacca@balerica-ai.org

UserType:
Member

AccountEnabled:
True
```

Stop if the account is:

```text
Disabled
```

or unexpectedly:

```text
Guest
```

---

# Step 3 — Assign the Test User to the Entra Enterprise Application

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
Users and groups
```

Choose:

```text
Add user/group
```

Assign:

```text
chewbacca@balerica-ai.org
```

This grants the test user permission to use the Entra Enterprise Application.

This is **not** AWS resource authorization.

---

# Important Distinction

This:

```text
User assigned to Entra Enterprise App
```

means:

```text
User may use the SAML application
```

It does not mean:

```text
User may administer EC2
```

or:

```text
User may operate Balerica Bank
```

That comes later.

---

# Part 2 — Create the Temporary Matching IAM Identity Center User

SAML does not create the corresponding AWS identity.

Until Gate 06 enables SCIM, we need one manually provisioned test user.

---

# Step 4 — Retrieve the Identity Store ID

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

# Step 5 — Check Whether the User Already Exists

```bash
aws identitystore list-users \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --filters "AttributePath=UserName,AttributeValue=$TEST_UPN" \
    --region "$SSO_REGION" \
    --query "Users[].{
        UserName:UserName,
        UserId:UserId,
        DisplayName:DisplayName
    }" \
    --output table
```

If the user already exists:

```text
DO NOT CREATE A DUPLICATE
```

---

# Step 6 — Create the Matching User if Needed

Console method:

```text
IAM Identity Center
        |
        v
Users
        |
        v
Add user
```

Use:

```text
Username:
chewbacca@balerica-ai.org

Email:
chewbacca@balerica-ai.org

First Name:
Chewbacca

Last Name:
Balerica

Display Name:
Chewbacca
```

The critical field is:

```text
Username
```

It must exactly match the Entra identity that will appear as the SAML `NameID`.

---

# Optional CLI Creation

Example:

```bash
aws identitystore create-user \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --user-name "$TEST_UPN" \
    --name '{
        "Formatted":"Chewbacca",
        "GivenName":"Chewbacca",
        "FamilyName":"Balerica"
    }' \
    --display-name "Chewbacca" \
    --emails "[{
        \"Value\":\"$TEST_UPN\",
        \"Type\":\"work\",
        \"Primary\":true
    }]" \
    --region "$SSO_REGION"
```

Record the resulting:

```text
UserId
```

---

# No AWS Account Permission Yet

Do not assign:

```text
AdministratorAccess
```

Do not create:

```text
BalericaBank-Operator
```

Do not assign:

```text
AWS_Balerica_Operators
```

yet.

Gate 05 is an authentication test.

We deliberately want to separate:

```text
LOGIN SUCCESS
```

from:

```text
RESOURCE AUTHORIZATION
```

---

# Part 3 — Begin the AWS External Identity Provider Wizard

This is the important part.

Open AWS IAM Identity Center.

Navigate:

```text
IAM Identity Center
        |
        v
Settings
        |
        v
Identity source
        |
        v
Actions
        |
        v
Change identity source
```

Choose:

```text
External identity provider
```

Then:

```text
Next
```

---

# Step 7 — DO NOT COMPLETE THE WIZARD YET

Leave the AWS browser tab open.

We need information from AWS first.

Conceptually:

```text
AWS
 |
 | SP metadata
 v
Entra

Entra
 |
 | IdP metadata
 v
AWS
```

This is a two-way metadata exchange.

---

# Step 8 — Download AWS Service Provider Metadata

On the AWS:

```text
Configure external identity provider
```

page locate:

```text
Service provider metadata
```

Download the IAM Identity Center:

```text
SAML metadata file
```

Save it locally.

Example filename:

```text
aws-iam-identity-center-sp-metadata.xml
```

Do not edit it.

---

# Step 9 — Copy the AWS Access Portal Sign-In URL

On the same AWS page, copy:

```text
AWS access portal sign-in URL
```

Save it temporarily.

We will use it in Entra as the:

```text
Sign on URL
```

---

# Do Not Close the AWS Tab

Leave the:

```text
Configure external identity provider
```

wizard open.

We must return to it.

---

# Part 4 — Import AWS Metadata Into Microsoft Entra

Return to:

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
Single sign-on
        |
        v
SAML
```

---

# Step 10 — Upload AWS Metadata

Inside:

```text
Basic SAML Configuration
```

choose:

```text
Upload metadata file
```

Select:

```text
aws-iam-identity-center-sp-metadata.xml
```

Microsoft Entra should populate values including:

```text
Identifier
```

and:

```text
Reply URL
```

Do not replace these with values copied from another lab.

---

# Identifier

The Identifier represents the AWS IAM Identity Center:

```text
Entity ID / Issuer
```

Conceptually:

```text
Who is the SAML Service Provider?
```

Answer:

```text
This IAM Identity Center instance
```

---

# Reply URL

The Reply URL is the:

```text
Assertion Consumer Service
ACS
```

endpoint.

This answers:

```text
Where should Entra send the completed SAML assertion?
```

---

# Step 11 — Configure the Sign-On URL

Under:

```text
Basic SAML Configuration
```

locate:

```text
Sign on URL
```

Paste the:

```text
AWS access portal sign-in URL
```

copied from AWS.

Save the configuration.

---

# Do Not Hand-Type AWS Endpoint Patterns

If metadata upload succeeds, use the values provided by AWS.

Do not manually invent:

```text
Entity ID
ACS URL
Sign-On URL
```

from documentation examples.

The actual instance values are authoritative.

---

# Part 5 — Verify the NameID Claim

Open:

```text
Attributes & Claims
```

Locate:

```text
Unique User Identifier
Name ID
```

For our Member-user test, configure or verify:

```text
Source:
user.userprincipalname
```

with the NameID format:

```text
Email address
```

The resulting assertion should identify:

```text
chewbacca@balerica-ai.org
```

---

# Critical SAML Invariant

AWS will compare:

```text
SAML Subject NameID
```

against:

```text
IAM Identity Center Username
```

Therefore:

```text
chewbacca@balerica-ai.org
```

must equal:

```text
chewbacca@balerica-ai.org
```

Not approximately.

Not just the same email domain.

Not display name.

Not object ID.

Exact username match.

---

# Bad Examples

These will not match:

```text
chewbacca
```

versus:

```text
chewbacca@balerica-ai.org
```

or:

```text
Chewbacca@balerica-ai.org
```

versus an unexpectedly transformed identity.

Keep the initial test simple.

---

# Guest User Warning

Entra Guest users can have UPNs resembling:

```text
someone_example.com#EXT#@tenant.onmicrosoft.com
```

That complicates the simple UPN-to-NameID mapping.

Do not use Guest identities during the initial SAML validation.

Use:

```text
UserType = Member
```

---

# Part 6 — Download Microsoft Entra IdP Metadata

On the Entra:

```text
Set up Single Sign-On with SAML
```

page locate:

```text
SAML Certificates
```

Find:

```text
Federation Metadata XML
```

Choose:

```text
Download
```

Save the file.

Example:

```text
entra-aws-iam-identity-center-idp-metadata.xml
```

This metadata contains information AWS needs to trust Entra, including the signing certificate and IdP SAML endpoints.

---

# Metadata Direction

We now have:

```text
AWS SP Metadata
        |
        v
Entra
```

and:

```text
Entra IdP Metadata
        |
        v
AWS
```

---

# Part 7 — Return to AWS

Return to the AWS IAM Identity Center browser tab that was left open.

You should still be at:

```text
Configure external identity provider
```

---

# Step 12 — Upload Entra Metadata

Locate:

```text
Identity provider metadata
```

Under:

```text
IdP SAML metadata
```

choose:

```text
Choose file
```

Upload:

```text
entra-aws-iam-identity-center-idp-metadata.xml
```

---

# Step 13 — Review

Choose:

```text
Next
```

AWS will display the identity-source change confirmation.

Read the warning.

---

# Step 14 — Confirm the Identity Source Change

AWS requires explicit acknowledgement.

Enter:

```text
ACCEPT
```

Then choose:

```text
Change identity source
```

---

# Critical Moment

Before:

```text
Identity Source
=
Identity Center directory
```

After:

```text
Identity Source
=
External identity provider
```

The external identity provider is now:

```text
Microsoft Entra ID
```

---

# Step 15 — Verify the AWS Identity Source

Navigate:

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
External identity provider
```

Provisioning may still show:

```text
Manual
```

That is correct.

SCIM is not enabled until Gate 06.

---

# Gate 05 State

At this moment:

```text
Authentication:

SAML
```

but:

```text
Provisioning:

Manual
```

This is intentional.

---

# Part 8 — Test SAML Authentication

Use a fresh:

```text
Private / Incognito Browser
```

This avoids accidentally testing with an administrator's existing Microsoft session.

---

# Step 16 — Start from the AWS Access Portal

Open the:

```text
AWS Access Portal URL
```

recorded in Gate 03.

Expected:

```text
AWS redirects browser to Microsoft Entra
```

---

# Step 17 — Authenticate with the Test User

Sign in using:

```text
chewbacca@balerica-ai.org
```

Complete whatever Entra authentication controls are normally required.

Examples may include:

```text
Password

MFA

Conditional Access
```

Do not disable security controls simply to make SAML work.

---

# Expected Authentication Flow

```text
AWS Access Portal
       |
       v
SAML AuthnRequest
       |
       v
Microsoft Entra ID
       |
       v
User Authentication
       |
       v
Signed SAML Response
       |
       v
AWS IAM Identity Center
       |
       v
AWS Access Portal
```

---

# Step 18 — Successful Portal Authentication

Success means the browser reaches the AWS access portal as the test user.

The portal may currently show:

```text
No AWS accounts
```

or no useful account assignments.

That is acceptable for Gate 05.

---

# Why an Empty Portal Can Be Correct

Gate 05 tests:

```text
AUTHENTICATION
```

We have not yet implemented the final:

```text
Balerica permission sets
```

Therefore:

```text
Successful login
+
No AWS resource assignments
```

can be the correct result.

Do not mistake:

```text
No authorized AWS accounts
```

for:

```text
SAML authentication failed
```

---

# Authentication vs Authorization

## Authentication

```text
Did Entra prove who you are?
```

Gate 05:

```text
YES
```

---

## Authorization

```text
What may you do after authentication?
```

Later gates answer this.

---

# Step 19 — Optional IdP-Initiated Test

The test user may also sign into Microsoft's:

```text
My Apps
```

experience and select:

```text
AWS IAM Identity Center
```

Expected:

```text
Entra
   |
   v
AWS IAM Identity Center
   |
   v
AWS Access Portal
```

This proves the IdP-initiated path.

For the lab, the AWS Access Portal / SP-initiated path should be the primary validation.

---

# Part 9 — Verify Microsoft Sign-In Evidence

In Microsoft Entra:

```text
Enterprise Applications
        |
        v
AWS IAM Identity Center
        |
        v
Sign-in logs
```

Locate the test user's authentication.

Record:

```text
User

Application

Status

Timestamp

Authentication requirement
```

Expected:

```text
Status = Success
```

---

# Part 10 — Verify the Matching AWS User

From the workstation:

```bash
aws identitystore list-users \
    --identity-store-id "$IDENTITY_STORE_ID" \
    --filters "AttributePath=UserName,AttributeValue=$TEST_UPN" \
    --region "$SSO_REGION" \
    --query "Users[].{
        UserName:UserName,
        UserId:UserId,
        DisplayName:DisplayName
    }" \
    --output table
```

Expected:

```text
UserName:

chewbacca@balerica-ai.org
```

---

# Step 20 — Verify Gate 02 Still Works

Nothing in Gate 05 should affect:

```text
BALBANK-APP01
```

Inside the Windows server:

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

SAML federation did not replace AWS Managed Microsoft AD.

---

# Current Identity Architecture

We now have:

```text
                HUMAN USER
                    |
                    v
            MICROSOFT ENTRA ID
                    |
                    | SAML
                    v
          AWS IAM IDENTITY CENTER
                    |
                    v
           AWS ACCESS PORTAL
```

Separately:

```text
BALBANK-APP01
      |
      v
AWS Managed Microsoft AD
      |
      v
corp.balericabank.com
```

And separately again:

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

# Three Identity Planes

## Human Workforce Identity

```text
Microsoft Entra ID
```

---

## Windows Identity

```text
AWS Managed Microsoft AD
```

---

## AWS Workload Identity

```text
EC2 IAM Role
```

These are related architecturally but remain distinct security systems.

---

# Gate 05 Screenshot Evidence

Students must capture the following.

## Screenshot 1 — AWS External Identity Provider Wizard

Show:

```text
Service Provider Metadata
```

and:

```text
AWS Access Portal Sign-In URL
```

Do not expose sensitive session data.

---

## Screenshot 2 — Entra Basic SAML Configuration

Show:

```text
Identifier

Reply URL

Sign on URL
```

with the AWS-provided values populated.

---

## Screenshot 3 — Attributes & Claims

Show:

```text
Unique User Identifier
Name ID
```

mapped appropriately for the test user.

---

## Screenshot 4 — SAML Signing Certificate

Show that:

```text
Federation Metadata XML
```

is available.

---

## Screenshot 5 — AWS Identity Source

Show:

```text
Identity Source:

External identity provider
```

---

## Screenshot 6 — Successful AWS Portal Authentication

Show the test user successfully authenticated into:

```text
AWS Access Portal
```

An empty account list is acceptable if no AWS permissions have yet been assigned.

---

## Screenshot 7 — Entra Sign-In Log

Show:

```text
Application:
AWS IAM Identity Center

Status:
Success
```

---

# Student Deliverables

Students submit:

```text
Entra Tenant ID

Entra Enterprise Application Name

Entra Enterprise Application Object ID

AWS IAM Identity Center Instance ARN

IAM Identity Store ID

Test User UPN

IAM Identity Center Test Username

Current AWS Identity Source

Provisioning Method

SAML Test Result

Screenshot Evidence
```

---

# Do Not Submit

```text
Passwords

Authentication Cookies

Session Tokens

AWS Access Keys

SCIM Tokens

Private Keys
```

The SAML metadata itself normally contains public federation information and certificates, but students do not need to submit metadata files unless specifically instructed.

---

# Gate 05 Success Criteria

Gate 05 is complete when:

- [ ] Gate 04 Enterprise Application exists.
- [ ] Test Entra user exists and is enabled.
- [ ] Test user is a Member identity.
- [ ] Test user is assigned to the Entra Enterprise Application.
- [ ] Matching IAM Identity Center test user exists.
- [ ] IAM Identity Center Username exactly matches the intended SAML NameID.
- [ ] AWS Service Provider metadata was obtained from the actual IAM Identity Center instance.
- [ ] AWS metadata was uploaded to Entra.
- [ ] Identifier was populated from AWS metadata.
- [ ] Reply URL / ACS was populated from AWS metadata.
- [ ] AWS access portal sign-in URL was configured.
- [ ] NameID mapping is verified.
- [ ] Entra Federation Metadata XML was downloaded.
- [ ] Entra metadata was uploaded to AWS.
- [ ] AWS identity source changed to `External identity provider`.
- [ ] Provisioning remains manual.
- [ ] Test user authenticates through Entra.
- [ ] Test user reaches the AWS access portal.
- [ ] Entra sign-in log reports success.
- [ ] No Balerica authorization conclusion is inferred merely from login success.
- [ ] BALBANK-APP01 remains domain joined.
- [ ] Students can explain SAML authentication vs AWS authorization.

---

# Stop Conditions

Stop if:

```text
AWS metadata was guessed
```

rather than downloaded from the actual instance.

Stop if:

```text
Entra metadata came from another tenant
```

Stop if:

```text
SAML NameID
!=
IAM Identity Center Username
```

Stop if the student changed:

```text
AWS Managed Microsoft AD
```

trying to troubleshoot SAML.

Stop if the student starts modifying:

```text
EC2 security groups

Windows DNS

Kerberos

Domain join
```

because an Entra SAML login fails.

Those systems are unrelated to this authentication path.

---

# Troubleshooting Order

Use this sequence:

```text
Correct Entra user?
        |
        v
User enabled?
        |
        v
Member user?
        |
        v
Assigned to Enterprise App?
        |
        v
Matching IAM Identity Center user?
        |
        v
Username = NameID?
        |
        v
Correct AWS SP metadata?
        |
        v
Correct Identifier?
        |
        v
Correct ACS / Reply URL?
        |
        v
Correct Sign-On URL?
        |
        v
Correct Entra IdP metadata?
        |
        v
AWS Identity Source = External IdP?
        |
        v
Entra authentication succeeds?
        |
        v
AWS portal redirect succeeds?
```

---

# Common Failure 1 — Entra Login Works but AWS Rejects User

Likely causes:

```text
NameID mismatch

IAM Identity Center user missing

Wrong IAM Identity Center username
```

Check:

```text
Entra UPN
```

versus:

```text
AWS Username
```

---

# Common Failure 2 — User Cannot Launch the Entra Application

Check:

```text
Enterprise Application assignment
```

The test user must be assigned if the application requires user assignment.

---

# Common Failure 3 — Redirect Goes to Wrong AWS Endpoint

Check:

```text
Sign on URL
```

against the AWS access portal sign-in URL copied from the IAM Identity Center wizard.

Do not guess.

---

# Common Failure 4 — AWS Rejects the SAML Response

Check:

```text
Entra Federation Metadata

Signing Certificate

Entity ID

ACS URL
```

Make sure the metadata belongs to:

```text
THIS ENTRA TENANT
```

and:

```text
THIS IAM IDENTITY CENTER INSTANCE
```

---

# Common Failure 5 — AWS Portal Loads but Shows Nothing

This may be:

```text
CORRECT
```

The user authenticated.

The user simply has no account authorization yet.

Remember:

```text
EMPTY PORTAL
!=
FAILED SAML
```

---

# Common Failure 6 — Microsoft Moved the Button

Search the Entra portal for the object you need:

```text
Enterprise applications

Single sign-on

Attributes & Claims

SAML Certificates

Sign-in logs
```

Do not depend entirely on one portal breadcrumb.

---

# Evidence Before Repair

Use:

```text
SYMPTOM
   |
   v
ENTRA SIGN-IN LOG
   |
   v
NAMEID
   |
   v
AWS USERNAME
   |
   v
SP METADATA
   |
   v
IDP METADATA
   |
   v
IDENTITY SOURCE
   |
   v
DIAGNOSIS
```

Not:

```text
SAML FAILED
   |
   v
DELETE EVERYTHING
```

---

# Final Gate 05 Architecture

```text
                    MICROSOFT ENTRA ID
                           |
                    User Authentication
                           |
                           v
                     SAML ASSERTION
                           |
                           v
                 AWS IAM IDENTITY CENTER
                           |
                           v
                    AWS ACCESS PORTAL


                    Authentication = YES

                    Authorization = LATER
```

Separately:

```text
AWS MANAGED MICROSOFT AD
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
AWS API ACCESS
```

---

# What Gate 05 Proves

The student should be able to explain:

```text
ENTRA
=
Who authenticated the human?
```

```text
SAML
=
How was that authentication assertion delivered?
```

```text
IAM IDENTITY CENTER
=
Which AWS workforce access system consumed it?
```

and:

```text
PERMISSION SET
=
Not involved yet.
```

That last point matters.

---

# Next Gate

Gate 06 replaces:

```text
Manual User Provisioning
```

with:

```text
Microsoft Entra
        |
        | SCIM 2.0
        v
AWS IAM Identity Center
        |
        +-- Users
        |
        +-- Groups
        |
        +-- Memberships
```

Then Entra becomes not only the authentication authority but also the lifecycle source for AWS workforce identities.
