# Balerica Bank — Entra ID, AWS IAM Identity Center & Managed Microsoft AD

## SEIR-1 — AWS Connectivity: Module 1

This lab builds a complete cross-cloud workforce identity and authorization architecture using:

- Microsoft Entra ID
- AWS IAM Identity Center
- AWS Managed Microsoft AD
- SAML 2.0
- SCIM 2.0
- AWS IAM Identity Center Permission Sets
- AWS resource tags
- Attribute / tag-based authorization
- Microsoft Entra group-driven access lifecycle

The final design demonstrates that a user's AWS access can be granted and revoked entirely from Microsoft Entra ID without modifying the Balerica Bank application, EC2 instances, IAM policy, or Windows Active Directory configuration.

---

# Lab Goal

Build the following end-to-end architecture:

```text
                         MICROSOFT ENTRA ID
                                |
                    +-----------+-----------+
                    |                       |
                    | SAML 2.0              | SCIM 2.0
                    |                       |
                    v                       v
              Authentication        Users / Groups /
                                    Memberships
                    |                       |
                    +-----------+-----------+
                                |
                                v
                     AWS IAM IDENTITY CENTER
                                |
                                v
                     IAM Identity Center Group
                                |
                                v
                         Permission Set
                                |
                                v
                          AWS Account
                                |
                                v
                       Tagged AWS Resources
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

And separately:

```text
BALBANK-APP01
        |
        v
BalericaLegacyBankEC2Role
        |
        v
AWS APIs
```

These are three separate identity planes.

---

# Identity Planes

## Human Workforce Identity

```text
Microsoft Entra ID
```

Answers:

```text
Who is the human?
```

---

## AWS Workforce Authorization

```text
AWS IAM Identity Center
```

Answers:

```text
Which AWS account may the user enter?

Which Permission Set may the user assume?

What AWS actions may the user perform?
```

---

## Windows Computer Identity

```text
AWS Managed Microsoft AD
```

Answers:

```text
Who is BALBANK-APP01 inside the Windows domain?
```

---

## EC2 Workload Identity

```text
BalericaLegacyBankEC2Role
```

Answers:

```text
What may BALBANK-APP01 do through AWS APIs?
```

---

# Core Technologies

| Technology | Purpose |
|---|---|
| Microsoft Entra ID | Workforce identity authority |
| SAML 2.0 | Authentication federation |
| SCIM 2.0 | User/group lifecycle provisioning |
| AWS IAM Identity Center | AWS workforce access broker |
| Permission Sets | AWS authorization |
| AWS Resource Tags | Resource classification and policy scoping |
| AWS Managed Microsoft AD | Windows/Kerberos/LDAP identity |
| EC2 IAM Role | AWS workload identity |
| AWS Systems Manager | EC2 management and verification |

---

# Identity Rule

Students must understand:

```text
SAML
=
AUTHENTICATION
```

```text
SCIM
=
PROVISIONING / LIFECYCLE
```

```text
PERMISSION SET
=
AUTHORIZATION
```

```text
RESOURCE TAG
=
RESOURCE CLASSIFICATION
```

These are not interchangeable concepts.

---

# Lab Progression

The lab is divided into twelve Gates.

Each Gate must be validated before proceeding to the next.

---

# Gate 01 — Build AWS Managed Microsoft AD

Create:

```text
corp.balericabank.com
```

NetBIOS:

```text
BALBANK
```

Directory edition:

```text
Standard
```

Architecture:

```text
AWS Managed Microsoft AD
        |
        v
corp.balericabank.com
```

Students verify:

- Directory exists.
- Directory status is `Active`.
- Two private subnets are used.
- Multiple Availability Zones are used.
- Directory DNS addresses exist.
- VPC configuration is correct.

---

# Gate 02 — Join BALBANK-APP01 to the Windows Domain

Create or configure:

```text
BALBANK-APP01
```

Attach:

```text
BalericaLegacyBankEC2Role
```

Required managed policies include:

```text
AmazonSSMManagedInstanceCore

AmazonSSMDirectoryServiceAccess
```

Join:

```text
BALBANK-APP01
        |
        v
corp.balericabank.com
```

Primary verification:

```powershell
Get-CimInstance Win32_ComputerSystem |
    Select-Object Name,Domain,PartOfDomain

Test-ComputerSecureChannel

nltest /dsgetdc:corp.balericabank.com
```

Expected:

```text
Domain = corp.balericabank.com

PartOfDomain = True

Secure Channel = True
```

---

# Gate 03 — Enable AWS IAM Identity Center

Create an:

```text
ORGANIZATION INSTANCE
```

of AWS IAM Identity Center.

Do not use an Account Instance.

Architecture:

```text
AWS Organizations
        |
        v
IAM Identity Center
        |
        v
Organization Instance
```

Students verify:

- AWS Organizations exists.
- Organizations uses all features.
- Correct management account is identified.
- IAM Identity Center instance is active.
- Primary region is correct.
- Identity Store ID is recorded.
- AWS Access Portal exists.

At this stage the identity source remains:

```text
Identity Center directory
```

---

# Gate 04 — Create the Entra Enterprise Application

Create the Microsoft Entra gallery application:

```text
AWS IAM Identity Center
```

Configure:

```text
Single Sign-On Method = SAML
```

Architecture:

```text
Microsoft Entra ID
        |
        v
AWS IAM Identity Center
Enterprise Application
```

Record:

- Entra Tenant ID
- Application ID
- Enterprise Application Object ID

Do not complete federation yet.

---

# Gate 05 — Complete SAML Federation

Establish:

```text
Microsoft Entra ID
        |
        | SAML 2.0
        v
AWS IAM Identity Center
```

Exchange:

```text
AWS Service Provider Metadata
```

and:

```text
Microsoft Entra Identity Provider Metadata
```

AWS identity source changes from:

```text
Identity Center directory
```

to:

```text
External identity provider
```

Students verify:

```text
Entra authentication
        |
        v
AWS Access Portal
```

works successfully.

---

# Gate 06 — Enable SCIM Provisioning

Enable:

```text
SCIM 2.0
```

between:

```text
Microsoft Entra ID
```

and:

```text
AWS IAM Identity Center
```

Architecture:

```text
Entra
  |
  | SCIM
  v
IAM Identity Center

Users
Groups
Memberships
```

Students configure:

```text
SCIM Endpoint

Secret Token
```

in the Entra Enterprise Application.

Use:

```text
Sync only assigned users and groups
```

for initial provisioning scope.

---

# Gate 06 Test Objects

Create:

```text
scimtest@balerica-ai.org
```

and:

```text
AWS_SCIM_Gate06_Test
```

Verify:

```text
Entra User
        |
        v
Entra Group
        |
       SCIM
        |
        v
AWS User
        |
        v
AWS Group
```

---

# Gate 07 — Create Balerica Workforce Groups

Create:

```text
AWS_Balerica_ReadOnly

AWS_Balerica_Operators

AWS_Balerica_Admins
```

Initial test state:

```text
chewbacca@balerica-ai.org
        |
        v
AWS_Balerica_Operators
```

Expected:

```text
ReadOnly
NO

Operators
YES

Admins
NO
```

Assign all three groups to the AWS IAM Identity Center Enterprise Application.

Verify SCIM synchronizes:

```text
Entra Group
        |
        v
IAM Identity Center Group
```

---

# Gate 08 — Tag the Balerica Bank AWS Estate

Canonical Balerica resource tags:

```text
Project=BalericaBank

Environment=SEIR

Application=BalericaLegacyBank
```

Example:

```text
BALBANK-APP01

Project=BalericaBank
Environment=SEIR
Application=BalericaLegacyBank
```

Create or identify an unrelated control resource:

```text
NOT-BALERICA-TEST01
```

with:

```text
Project=OtherProject

Environment=SEIR

Application=ControlResource
```

This creates the positive and negative authorization targets.

---

# Gate 09 — Create the BalericaBank-Operator Permission Set

Create:

```text
BalericaBank-Operator
```

Assign:

```text
AWS_Balerica_Operators
        |
        v
BalericaBank-Operator
        |
        v
Target AWS Account
```

Initial operational permissions include:

```text
EC2 Describe

EC2 Start

EC2 Stop

EC2 Reboot
```

Operational actions are constrained by:

```text
Project=BalericaBank

AND

Environment=SEIR
```

Do not grant:

```text
AdministratorAccess

ec2:TerminateInstances

ec2:CreateTags

ec2:DeleteTags
```

---

# Why Operators Cannot Modify Project Tags

The following tag becomes part of the authorization boundary:

```text
Project=BalericaBank
```

If an Operator could change:

```text
Project=OtherProject
```

to:

```text
Project=BalericaBank
```

the Operator could potentially move a resource across the authorization boundary.

Therefore authorization tags must be protected.

---

# Gate 10 — Positive Authorization Test

Test user:

```text
chewbacca@balerica-ai.org
```

Expected path:

```text
Chewbacca
    |
    v
Microsoft Entra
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
```

Expected:

```text
AUTHENTICATION
SUCCESS
```

and:

```text
AUTHORIZED OPERATION
SUCCESS
```

Students prove they can perform an approved action against:

```text
BALBANK-APP01
```

---

# Gate 11 — Negative Authorization Test

Using the same:

```text
User

Group

Permission Set

AWS Account
```

attempt the equivalent operation against:

```text
NOT-BALERICA-TEST01
```

Expected:

```text
ACCESS DENIED
```

Architecture:

```text
Same User
Same Authentication
Same Permission Set
        |
        +-------------------------+
        |                         |
        v                         v

Project=BalericaBank       Project=OtherProject

       ALLOW                     DENY
```

This proves:

```text
AUTHENTICATION SUCCESS
```

does not mean:

```text
UNLIMITED AUTHORIZATION
```

---

# Gate 12 — Remove Entra Access and Prove Revocation

Remove:

```text
chewbacca@balerica-ai.org
```

from:

```text
AWS_Balerica_Operators
```

in Microsoft Entra.

Do not modify:

```text
Permission Set

IAM Policy

AWS Account

BALBANK-APP01

AWS Managed Microsoft AD

Balerica application
```

Trigger SCIM synchronization.

Expected:

```text
Entra Group Membership
REMOVED
        |
        v
SCIM
        |
        v
IAM Identity Center Membership
REMOVED
```

Then use a fresh browser/session.

Expected:

```text
BalericaBank-Operator
NO LONGER AVAILABLE
```

This proves:

```text
ACCESS ON
        |
        v
ENTRA CHANGE
        |
        v
ACCESS OFF
```

without modifying AWS infrastructure.

---

# Important Session Note

Existing AWS sessions can remain valid until expiration.

Therefore Gate 12 must be tested using:

```text
Fresh browser

Fresh AWS session

Fresh CLI SSO session
```

Do not use an existing cached session as the revocation test.

---

# Recommended Lab Files

Suggested repository structure:

```text
balerica-bank/
|
+-- readme.md
|
+-- gate01.md
+-- gate02.md
+-- gate03.md
+-- gate04.md
+-- gate05.md
+-- gate06.md
+-- gate07.md
+-- gate08.md
+-- gate09.md
+-- gate10.md
+-- gate11.md
+-- gate12.md
|
+-- 1-5GatesChecker.py
+-- Final_All_Gates_Checker.py
|
+-- policies/
|   |
|   +-- balerica_operator_policy.json
|
+-- evidence/
    |
    +-- gate01/
    +-- gate02/
    +-- gate03/
    +-- gate04/
    +-- gate05/
    +-- gate06/
    +-- gate07/
    +-- gate08/
    +-- gate09/
    +-- gate10/
    +-- gate11/
    +-- gate12/
```

---

# Student Evidence Requirements

Students should provide screenshots or CLI output demonstrating completion of each Gate.

Screenshots should show:

```text
Relevant configuration

Resource names

Successful verification

Expected errors / denials where applicable
```

Do not submit screenshots containing:

```text
Passwords

SCIM Tokens

AWS Access Keys

Session Tokens

Browser Cookies

Private Keys
```

---

# Gate Validation Checker

A master checker is provided:

```text
Final_All_Gates_Checker.py
```

The checker validates the architecture using:

```text
PASS

FAIL

ERROR

MANUAL
```

---

# Normal Validation

Before Gate 12 revocation:

```bash
python Final_All_Gates_Checker.py \
    --user-upn chewbacca@balerica-ai.org \
    --operator-profile balerica-operator
```

The Operator profile should be an AWS CLI SSO profile representing:

```text
BalericaBank-Operator
```

---

# Safe Authorization Testing

The checker uses EC2:

```text
--dry-run
```

for Gate 10 and Gate 11 authorization tests.

This allows AWS to determine whether an operation would be authorized without actually changing instance state.

Expected positive test:

```text
BALBANK-APP01
        |
        v
DryRunOperation
        |
        v
AUTHORIZED
```

Expected negative test:

```text
NOT-BALERICA-TEST01
        |
        v
UnauthorizedOperation
        |
        v
DENIED
```

---

# Final Revocation Validation

After completing Gate 12:

```bash
python Final_All_Gates_Checker.py \
    --user-upn chewbacca@balerica-ai.org \
    --expect-revoked
```

Expected:

```text
Chewbacca absent from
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

while infrastructure remains healthy.

---

# Checker Report

The checker produces:

```text
balerica_all_gates_report.json
```

This report contains:

```text
Gate-by-Gate Results

PASS Count

FAIL Count

ERROR Count

MANUAL Count

Validation Evidence
```

---

# MANUAL Does Not Mean Failure

Some architecture states cannot be safely or reliably verified through a read-only API.

In those cases the checker reports:

```text
MANUAL
```

rather than manufacturing a false:

```text
PASS
```

Students must complete the listed manual validation.

---

# Troubleshooting Philosophy

Use:

```text
OBSERVE
    |
    v
COLLECT EVIDENCE
    |
    v
IDENTIFY LAYER
    |
    v
VERIFY
    |
    v
REPAIR
```

Do not use:

```text
Something broke
    |
    v
Delete everything
    |
    v
Start over
```

---

# Troubleshooting by Layer

## Windows Domain Problem

Check:

```text
AWS Managed Microsoft AD

DNS

SSM

Domain Join

Kerberos

Secure Channel
```

---

## SAML Problem

Check:

```text
Entra Enterprise Application

SAML Metadata

NameID

ACS URL

Entity ID

Entra Sign-In Logs
```

Do not troubleshoot Windows AD.

---

## SCIM Problem

Check:

```text
SCIM Endpoint

SCIM Token

Provisioning Scope

Attribute Mapping

Application Assignment

Provisioning Logs
```

Do not troubleshoot SAML unless authentication itself is failing.

---

## AWS Group Problem

Check:

```text
Entra Membership

Direct Membership

Enterprise Application Assignment

SCIM Provisioning

Identity Store Group
```

---

## Authorization Problem

Check:

```text
Permission Set

Account Assignment

Permission Set Provisioning

AWS Resource Tags

IAM Condition

AWS Session
```

---

# Final Identity Model

At the completion of the lab:

```text
                      MICROSOFT ENTRA ID
                             |
                      Human Identity
                             |
             +---------------+---------------+
             |                               |
            SAML                            SCIM
             |                               |
             v                               v
       Authentication                   Provisioning
                                             |
                                 Users / Groups / Memberships
             |                               |
             +---------------+---------------+
                             |
                             v
                  AWS IAM IDENTITY CENTER
                             |
                             v
                     Permission Sets
                             |
                             v
                        AWS Account
                             |
                             v
                       IAM Policy
                             |
                             v
                       Resource Tags
                             |
              +--------------+--------------+
              |                             |
              v                             v

      Project=BalericaBank          Project=OtherProject

             ALLOW                         DENY
```

Meanwhile:

```text
AWS Managed Microsoft AD
        |
        v
corp.balericabank.com
        |
        v
BALBANK-APP01
```

continues to provide Windows domain identity independently.

---

# Final Learning Outcomes

After completing the lab, students should be able to explain and demonstrate:

- Microsoft Entra as an external AWS workforce identity provider.
- SAML-based authentication.
- SCIM-based user and group lifecycle management.
- IAM Identity Center organization instances.
- Enterprise Applications and service principals.
- Identity Center groups.
- Permission Sets.
- Account assignments.
- IAM Identity Center generated roles.
- Tag-based AWS authorization.
- Positive authorization testing.
- Negative authorization testing.
- Authentication vs authorization.
- Group-driven access.
- Centralized access revocation.
- Windows domain identity vs cloud workforce identity.
- EC2 workload identity vs human workforce identity.
- Why identity lifecycle belongs in the identity provider.
- Why AWS infrastructure does not need to change when workforce access changes.

---

# Final Result

The completed architecture proves:

```text
Microsoft Entra controls
WHO HAS ACCESS
```

while:

```text
AWS IAM Identity Center controls
HOW THAT IDENTITY ENTERS AWS
```

and:

```text
AWS IAM controls
WHAT THAT IDENTITY MAY DO
```

while:

```text
AWS Resource Tags determine
WHICH RESOURCES THE POLICY APPLIES TO
```

and:

```text
AWS Managed Microsoft AD controls
WINDOWS DOMAIN IDENTITY
```

The final demonstration is:

```text
ACCESS ON
    |
    v
Remove Entra Group Membership
    |
    v
SCIM Synchronization
    |
    v
ACCESS OFF
```

without changing:

```text
BALBANK-APP01

AWS Managed Microsoft AD

IAM Permission Set

AWS Resource Tags

Balerica Application
```

That is the core architecture this lab is designed to teach.
