# SEIR Foundations — Module 1

# Balerica Bank Cross-Cloud IAM

# Gate 04 — Create the AWS IAM Identity Center Enterprise Application in Microsoft Entra ID

---

# Objective

Gate 03 created:

```text
AWS IAM Identity Center
```

as the AWS workforce access layer.

However, Microsoft Entra ID is not yet connected to it.

Current state:

```text
Microsoft Entra ID
        |
        |
        X
        |
        v
AWS IAM Identity Center
```

Gate 04 prepares the Microsoft side of that relationship.

We will create the Microsoft Entra:

```text
AWS IAM Identity Center
```

Enterprise Application and configure its Single Sign-On method as:

```text
SAML
```

At the end of Gate 04:

```text
Microsoft Entra ID
        |
        v
Enterprise Application
AWS IAM Identity Center
        |
        v
SAML Mode Selected
        |
        X
        |
AWS Federation NOT Complete Yet
```

Actual SAML metadata exchange and federation occur in:

```text
Gate 05
```

SCIM provisioning occurs later in:

```text
Gate 06
```

---

# Gate 04 Mental Model

Microsoft Entra contains two closely related application concepts:

```text
APPLICATION OBJECT
```

and:

```text
SERVICE PRINCIPAL
```

For this lab, the important object is the:

```text
ENTERPRISE APPLICATION
```

which is the tenant-local:

```text
SERVICE PRINCIPAL
```

representing AWS IAM Identity Center inside the Balerica Entra tenant.

Conceptually:

```text
Microsoft Entra Tenant
        |
        v
Enterprise Applications
        |
        v
AWS IAM Identity Center
        |
        v
Service Principal
```

---

# Why an Enterprise Application?

The enterprise application represents:

```text
AWS IAM Identity Center
```

inside Microsoft Entra.

It becomes the location where we later configure:

```text
SAML

Users and Groups

Claims

Provisioning

SCIM
```

The enterprise application is therefore the Microsoft-side control point for AWS workforce federation.

---

# Gate 04 Architecture

At the beginning:

```text
Microsoft Entra ID

        X

AWS IAM Identity Center
```

At the end:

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
Metadata Exchange
NOT COMPLETE
```

---

# Prerequisites

Before starting Gate 04:

Gate 03 must be healthy.

Students should already have:

```text
IAM Identity Center Organization Instance
```

with:

```text
Status = ACTIVE
```

and:

```text
Permission Sets = Enabled
```

The AWS identity source should still be:

```text
Identity Center directory
```

Microsoft Entra has not replaced it yet.

---

# Step 1 — Verify AWS IAM Identity Center

From the workstation:

```bash
SSO_REGION="us-east-1"
```

Retrieve the IAM Identity Center instance:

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

Then:

```bash
aws sso-admin describe-instance \
    --instance-arn "$INSTANCE_ARN" \
    --region "$SSO_REGION" \
    --query "{
        Status:Status,
        PrimaryRegion:PrimaryRegion,
        PermissionSetsEnabled:PermissionSetsEnabled
    }" \
    --output table
```

Expected:

```text
Status
ACTIVE
```

```text
PrimaryRegion
us-east-1
```

```text
PermissionSetsEnabled
True
```

If the instance is not healthy:

```text
STOP
```

Do not troubleshoot Microsoft Entra yet.

---

# Step 2 — Verify the Current AWS Identity Source

In AWS:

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
Identity Center directory
```

Do not change it during Gate 04.

Gate 05 will perform that transition.

---

# Step 3 — Verify Microsoft Entra Tenant Context

Before creating anything, verify that you are operating inside the correct Entra tenant.

Using Azure CLI:

```bash
az account show \
    --query "{
        TenantId:tenantId,
        SubscriptionId:id,
        Subscription:name,
        User:user.name
    }" \
    --output table
```

Record:

```text
Tenant ID
```

---

# Optional — Microsoft Graph Verification

Using Microsoft Graph PowerShell:

```powershell
Connect-MgGraph `
    -Scopes "Application.Read.All","Directory.Read.All"
```

Verify:

```powershell
Get-MgContext
```

Record:

```text
TenantId
Account
Scopes
```

The tenant should be the same tenant containing the Balerica workforce identities.

---

# Gate 04 Authentication Warning

Do not use an authentication flow that is blocked by the tenant.

Use the normal supported interactive browser authentication method available in the environment.

If authentication fails:

```text
DO NOT DISABLE SECURITY DEFAULTS
```

and do not weaken Conditional Access simply to make the lab easier.

Troubleshoot the authentication method instead.

---

# Step 4 — Verify Required Entra Administration Rights

The account creating the enterprise application must have sufficient Entra application administration privileges.

For the class, use an account with an appropriate administrative role such as:

```text
Cloud Application Administrator
```

or another instructor-approved application administration role.

Do not use a Global Administrator account merely because:

```text
"It works."
```

Use the least privilege appropriate for the task.

---

# Step 5 — Open Microsoft Entra Admin Center

Navigate to:

```text
Microsoft Entra Admin Center
```

Then locate:

```text
Entra ID
        |
        v
Enterprise applications
```

Depending on the Microsoft portal layout, the path may also appear conceptually as:

```text
Identity
        |
        v
Applications
        |
        v
Enterprise applications
```

The important destination is:

```text
ENTERPRISE APPLICATIONS
```

not memorizing one exact sidebar arrangement.

---

# Microsoft Portal Drift Rule

If Microsoft's portal navigation differs from the screenshots or this document:

Search the portal for:

```text
Enterprise applications
```

Students should navigate by:

```text
OBJECT / FUNCTION
```

rather than assuming the UI will remain unchanged forever.

---

# Step 6 — Create a New Enterprise Application

Inside:

```text
Enterprise applications
```

choose:

```text
New application
```

This opens the:

```text
Microsoft Entra Gallery
```

---

# Step 7 — Search the Gallery

Search for:

```text
AWS IAM Identity Center
```

Use the current gallery application named:

```text
AWS IAM Identity Center
```

Do not manually create a generic custom SAML application for this lab.

Do not create a normal App Registration first.

Use the supported gallery integration.

---

# Historical Naming Warning

Older tutorials may refer to:

```text
AWS Single Sign-On
```

AWS SSO was renamed:

```text
AWS IAM Identity Center
```

For this lab, use the current gallery entry:

```text
AWS IAM Identity Center
```

---

# Step 8 — Select the Gallery Application

Choose:

```text
AWS IAM Identity Center
```

Review the gallery application.

Then choose:

```text
Create
```

Microsoft Entra will create a tenant-local Enterprise Application.

---

# Step 9 — Allow Entra to Create the Service Principal

After creation, Microsoft should open the new Enterprise Application.

The resulting structure is conceptually:

```text
Microsoft Entra
        |
        v
AWS IAM Identity Center
        |
        v
Service Principal
```

This service principal is now the Microsoft-side representation of AWS IAM Identity Center.

---

# Step 10 — Verify the Enterprise Application Name

The display name should be:

```text
AWS IAM Identity Center
```

For this lab, leave the default name.

Do not rename it to:

```text
AWS

Balerica

AWS SSO

The Cloud Thing

Chewbacca AWS Portal
```

A consistent name makes later troubleshooting much easier.

---

# Step 11 — Record the Enterprise Application Object ID

Open:

```text
AWS IAM Identity Center
        |
        v
Properties / Overview
```

Record the:

```text
Object ID
```

This identifies the tenant-local:

```text
Service Principal
```

Save it as:

```text
ENTRA_SERVICE_PRINCIPAL_OBJECT_ID
```

Do not confuse this with:

```text
Application ID
```

---

# Step 12 — Record the Application ID

Record the:

```text
Application ID
```

also displayed for the Enterprise Application.

The distinction is important:

```text
Application ID

identifies the application definition
```

while:

```text
Object ID

identifies this tenant's service principal object
```

For Microsoft Graph operations against the Enterprise Application itself, the:

```text
Object ID
```

is often the more important identifier.

---

# Step 13 — Record the Entra Tenant ID

Record:

```text
Tenant ID
```

The Gate 04 identity record should now include:

```text
Tenant ID

Enterprise Application Name

Application ID

Service Principal Object ID
```

---

# Step 14 — Verify the Service Principal with Microsoft Graph

Using Microsoft Graph PowerShell:

```powershell
$AwsSp = Get-MgServicePrincipal `
    -Filter "displayName eq 'AWS IAM Identity Center'"
```

Display:

```powershell
$AwsSp |
    Select-Object `
        DisplayName,
        Id,
        AppId,
        AccountEnabled,
        ServicePrincipalType
```

Expected conceptually:

```text
DisplayName
AWS IAM Identity Center

Id
xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx

AppId
xxxxxxxx-xxxx-xxxx-xxxx-xxxxxxxxxxxx

AccountEnabled
True
```

---

# If Multiple Results Appear

Do not blindly use:

```powershell
$AwsSp[0]
```

Inspect:

```powershell
$AwsSp |
    Select-Object `
        DisplayName,
        Id,
        AppId,
        CreatedDateTime
```

Determine which service principal belongs to the lab.

Do not delete objects simply because two similarly named applications exist.

Preserve evidence first.

---

# Optional — Verify with Azure CLI

Students may also inspect the service principal using:

```bash
az ad sp list \
    --display-name "AWS IAM Identity Center" \
    --query "[].{
        DisplayName:displayName,
        ObjectId:id,
        AppId:appId,
        Enabled:accountEnabled
    }" \
    --output table
```

Expected:

```text
AWS IAM Identity Center
```

with an object ID and application ID.

---

# Step 15 — Open Single Sign-On

Inside the Enterprise Application:

```text
AWS IAM Identity Center
        |
        v
Single sign-on
```

You should reach:

```text
Select a single sign-on method
```

---

# Step 16 — Select SAML

Choose:

```text
SAML
```

The application should now display a page similar to:

```text
Set up Single Sign-On with SAML
```

Sections typically include concepts such as:

```text
Basic SAML Configuration

Attributes & Claims

SAML Certificates

Application Setup
```

Portal wording may change.

The important state is:

```text
SAML is the selected SSO method
```

---

# STOP BEFORE BASIC SAML CONFIGURATION

Do not invent values for:

```text
Identifier / Entity ID

Reply URL / ACS URL

Sign-on URL
```

Do not copy values from:

```text
Random tutorials

Old screenshots

Another student's AWS account

Stack Overflow

A blog from 2021
```

These values must come from the actual Balerica:

```text
AWS IAM Identity Center
```

instance.

Gate 05 performs that exchange.

---

# Why Are We Stopping Here?

SAML requires two systems to trust each other.

Microsoft Entra needs information about:

```text
AWS IAM Identity Center
```

and AWS needs information about:

```text
Microsoft Entra
```

Conceptually:

```text
AWS IAM Identity Center
        |
        | Service Provider Metadata
        v
Microsoft Entra
```

and:

```text
Microsoft Entra
        |
        | Identity Provider Metadata
        v
AWS IAM Identity Center
```

Gate 04 creates the application.

Gate 05 exchanges the metadata.

---

# Step 17 — Inspect Basic SAML Configuration

Open:

```text
Basic SAML Configuration
```

but do not save guessed values.

Students should identify the fields:

```text
Identifier (Entity ID)

Reply URL
(Assertion Consumer Service URL)

Sign-on URL
```

Leave them unconfigured until Gate 05 provides the correct AWS values.

---

# Step 18 — Inspect Attributes & Claims

Open:

```text
Attributes & Claims
```

Do not modify claims yet.

Students should understand that SAML assertions eventually contain attributes describing the authenticated user.

One particularly important SAML value will be:

```text
NameID
```

Later, the value sent by Entra must correspond correctly to the user identity known by IAM Identity Center.

Do not redesign the claims during Gate 04.

---

# Step 19 — Inspect SAML Certificates

Locate:

```text
SAML Certificates
```

Microsoft Entra uses a signing certificate so AWS can validate SAML assertions issued by Entra.

Conceptually:

```text
Microsoft Entra
        |
        | Signed SAML Assertion
        v
AWS IAM Identity Center
        |
        v
Validate Signature
```

Do not manually replace certificates during Gate 04.

---

# Step 20 — Locate Federation Metadata

In the SAML configuration area, identify where Microsoft provides the application's SAML federation metadata.

Do not upload it to AWS yet.

Gate 05 will use the correct metadata at the correct stage of the AWS identity-source transition.

---

# Step 21 — Inspect Users and Groups

Navigate to:

```text
AWS IAM Identity Center
        |
        v
Users and groups
```

Do not assign Balerica workforce groups yet.

Specifically, do not create or assign:

```text
AWS_Balerica_ReadOnly

AWS_Balerica_Operators

AWS_Balerica_Admins
```

during this Gate.

Those are introduced later.

---

# Why No Users Yet?

We want a clean lifecycle:

```text
Gate 04
Create Enterprise Application

Gate 05
Establish SAML Trust

Gate 06
Establish SCIM Provisioning

Gate 07
Create / Assign Balerica Access Groups
```

Do not skip ahead.

---

# Step 22 — Inspect Provisioning

Navigate to:

```text
AWS IAM Identity Center
        |
        v
Provisioning
```

Do not configure it.

This section will eventually provide the Microsoft side of:

```text
SCIM
```

but SCIM belongs to:

```text
Gate 06
```

At this point:

```text
Provisioning

NOT CONFIGURED
```

is correct.

---

# SAML vs SCIM

Students must understand this before leaving Gate 04.

## SAML

Answers:

```text
How does this human authenticate?
```

Conceptually:

```text
Entra
  |
  | SAML
  v
AWS
```

---

## SCIM

Answers:

```text
Which users and groups exist in AWS IAM Identity Center?
```

Conceptually:

```text
Entra
  |
  | SCIM
  v
AWS Identity Store
```

Therefore:

```text
SAML != SCIM
```

One authenticates.

One provisions identity data.

---

# Step 23 — Verify Enterprise Application Properties

Inside:

```text
Properties
```

verify that the Enterprise Application is enabled for users to sign in.

Do not alter advanced settings without a lab requirement.

Record the application state.

---

# Step 24 — Assignment Requirement

Do not weaken the Enterprise Application merely to make testing easier.

If user assignment is required, that is acceptable.

Later we will deliberately control who is assigned to the AWS application through:

```text
Entra Users / Groups
```

Eventually:

```text
AWS_Balerica_Operators
```

will become part of that lifecycle.

---

# Step 25 — Verify with Graph Again

Run:

```powershell
$AwsSp = Get-MgServicePrincipal `
    -Filter "displayName eq 'AWS IAM Identity Center'"

$AwsSp |
    Format-List `
        DisplayName,
        Id,
        AppId,
        AccountEnabled,
        PreferredSingleSignOnMode
```

Expected conceptually:

```text
DisplayName
AWS IAM Identity Center

AccountEnabled
True
```

After SAML selection, the preferred SSO state should reflect the SAML configuration supported by the tenant/application.

---

# Microsoft Drift Check

If:

```text
PreferredSingleSignOnMode
```

does not display exactly as expected:

```text
DO NOT PANIC
```

First verify the Entra portal itself shows:

```text
Single sign-on method = SAML
```

Microsoft Graph representation and portal behavior can change independently.

Use multiple pieces of evidence.

---

# Step 26 — Verify AWS Has Not Been Changed

Return to AWS:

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
Identity Center directory
```

Gate 04 should **not** have changed the AWS identity source.

This is very important.

---

# Step 27 — Verify BALBANK-APP01 Was Not Affected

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
Domain
corp.balericabank.com

PartOfDomain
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

Creating an Entra Enterprise Application should have no effect on the Windows domain.

---

# Gate 04 Final State

Microsoft side:

```text
Microsoft Entra
        |
        v
Enterprise Application
        |
        v
AWS IAM Identity Center
        |
        v
SAML Selected
```

AWS side:

```text
AWS IAM Identity Center
        |
        v
Identity Source
        |
        v
Identity Center Directory
```

Relationship:

```text
Entra
   |
   X
   |
AWS

NOT FEDERATED YET
```

That is the correct Gate 04 state.

---

# Screenshot Evidence

Students must provide the following evidence.

## Screenshot 1 — Enterprise Application

Show:

```text
Enterprise Applications

AWS IAM Identity Center
```

---

## Screenshot 2 — Enterprise Application Overview

Show:

```text
Application Name

Application ID

Object ID
```

Do not expose secrets.

---

## Screenshot 3 — Single Sign-On

Show:

```text
Single sign-on

SAML
```

as the selected SSO method.

---

## Screenshot 4 — SAML Configuration Page

Show the page containing:

```text
Basic SAML Configuration

Attributes & Claims

SAML Certificates
```

Actual values do not need to be configured yet.

---

## Screenshot 5 — Microsoft Graph Verification

Run:

```powershell
Get-MgServicePrincipal `
    -Filter "displayName eq 'AWS IAM Identity Center'" |
    Select-Object `
        DisplayName,
        Id,
        AppId,
        AccountEnabled
```

Capture the output.

---

## Screenshot 6 — AWS Identity Source

Show:

```text
AWS IAM Identity Center
        |
        v
Identity Source

Identity Center directory
```

This proves Gate 04 did not prematurely change AWS federation.

---

# Student Deliverables

Students submit:

```text
Entra Tenant ID

Enterprise Application Name

Application ID

Service Principal Object ID

Enterprise Application Enabled State

Configured SSO Method

Current AWS IAM Identity Center Identity Source

Screenshot Evidence
```

Do not submit:

```text
Passwords

Access Tokens

Client Secrets

SCIM Bearer Tokens

Private Keys

Session Cookies
```

---

# Gate 04 Success Criteria

Gate 04 is complete when:

- [ ] Gate 03 IAM Identity Center remains healthy.
- [ ] Correct Entra tenant is verified.
- [ ] Correct Entra administrative context is verified.
- [ ] `AWS IAM Identity Center` was found in the Microsoft Entra Gallery.
- [ ] Gallery application was used rather than an unnecessary custom application.
- [ ] Enterprise Application exists.
- [ ] Service Principal Object ID is recorded.
- [ ] Application ID is recorded.
- [ ] Tenant ID is recorded.
- [ ] Enterprise Application is enabled.
- [ ] Single Sign-On method is set to `SAML`.
- [ ] Basic SAML Configuration page is accessible.
- [ ] Attributes & Claims page is accessible.
- [ ] SAML certificate information is visible.
- [ ] Provisioning section is visible but not configured.
- [ ] No SCIM token has been created.
- [ ] No Balerica workforce groups have been assigned yet.
- [ ] AWS identity source remains `Identity Center directory`.
- [ ] `BALBANK-APP01` remains joined to `corp.balericabank.com`.
- [ ] Students can explain Enterprise Application vs App Registration.
- [ ] Students can explain SAML vs SCIM.

---

# Stop Conditions

Stop if the student created:

```text
A generic custom SAML application
```

instead of:

```text
AWS IAM Identity Center
```

from the gallery.

Stop if the student changed the AWS identity source during Gate 04.

Stop if the student entered guessed:

```text
Entity ID

Reply URL

ACS URL
```

values.

Stop if the student generated or exposed:

```text
SCIM token
```

during this Gate.

Stop if the student cannot explain:

```text
SAML
```

versus:

```text
SCIM
```

---

# Troubleshooting Order

If the gallery application cannot be created:

```text
Correct Entra tenant?
        |
        v
Correct administrator account?
        |
        v
Sufficient application role?
        |
        v
Enterprise Applications available?
        |
        v
Gallery search functioning?
        |
        v
AWS IAM Identity Center found?
        |
        v
Enterprise Application created?
        |
        v
Service Principal exists?
        |
        v
SAML option available?
```

Do not troubleshoot AWS SAML assertions yet.

There are no SAML assertions yet.

---

# Troubleshooting Commands

## Azure Context

```bash
az account show
```

---

## Microsoft Graph Context

```powershell
Get-MgContext
```

---

## Locate Enterprise Application

```powershell
Get-MgServicePrincipal `
    -Filter "displayName eq 'AWS IAM Identity Center'"
```

---

## Display Important Fields

```powershell
Get-MgServicePrincipal `
    -Filter "displayName eq 'AWS IAM Identity Center'" |
    Select-Object `
        DisplayName,
        Id,
        AppId,
        AccountEnabled,
        ServicePrincipalType
```

---

## Azure CLI Service Principal Check

```bash
az ad sp list \
    --display-name "AWS IAM Identity Center" \
    --output table
```

---

# The Microsoft Portal Changed Again

If the lab documentation says:

```text
Identity
  >
Applications
  >
Enterprise Applications
```

but Microsoft now displays:

```text
Entra ID
  >
Enterprise apps
```

this is not an architecture failure.

The target object remains:

```text
Enterprise Application
```

Students should search for the object rather than conclude:

```text
"The lab is broken."
```

Portal navigation is presentation.

The service principal is architecture.

---

# Evidence Before Repair

If something looks wrong:

```text
Observe
   |
   v
Collect Evidence
   |
   v
Verify Tenant
   |
   v
Verify Service Principal
   |
   v
Verify SSO Mode
   |
   v
Diagnose
```

Not:

```text
Delete Enterprise App
        |
        v
Create Another One
        |
        v
Create Another One
        |
        v
Why Are There Five AWS Apps?
```

---

# What Gate 04 Proves

Gate 03 established:

```text
AWS WORKFORCE ACCESS BROKER

AWS IAM Identity Center
```

Gate 04 establishes:

```text
MICROSOFT REPRESENTATION OF AWS

AWS IAM Identity Center
Enterprise Application
```

We now have both sides:

```text
Microsoft Entra ID

AWS IAM Identity Center
```

but trust has not yet been established.

---

# Architecture After Gate 04

```text
                         MICROSOFT ENTRA ID
                                |
                                v
                     Enterprise Application
                     AWS IAM Identity Center
                                |
                           SAML Selected
                                |
                                X
                                |
                        NO TRUST YET
                                |
                                v
                     AWS IAM IDENTITY CENTER
                                |
                         Identity Center
                            Directory


Separately:


                     AWS Managed Microsoft AD
                                |
                                v
                     corp.balericabank.com
                                |
                                v
                         BALBANK-APP01
```

---

# Identity Planes So Far

## Workload Identity

```text
BalericaLegacyBankEC2Role
```

---

## Windows Identity

```text
BALBANK-APP01$

corp.balericabank.com
```

---

## Workforce Access Broker

```text
AWS IAM Identity Center
```

---

## Workforce Identity Authority

```text
Microsoft Entra ID
```

---

# Next Gate

Gate 05 will complete:

```text
Microsoft Entra ID
        |
        | SAML 2.0
        v
AWS IAM Identity Center
```

The two systems will exchange:

```text
AWS Service Provider Metadata
```

and:

```text
Microsoft Entra Identity Provider Metadata
```

We will configure:

```text
Entity ID

Assertion Consumer Service URL

Sign-In URL

SAML Signing Certificate

NameID
```

and finally change AWS IAM Identity Center from:

```text
Identity Center directory
```

to:

```text
External Identity Provider
```

Gate 05 is where the federation actually becomes real.
