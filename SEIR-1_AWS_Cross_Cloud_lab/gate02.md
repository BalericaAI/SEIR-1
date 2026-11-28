# Gate 02 — Join BALBANK-APP01 to AWS Managed Microsoft AD

## SEIR Foundations — Module 1  
### Balerica Bank Cross-Cloud IAM

---

## Objective

Gate 01 created the Balerica Bank Windows identity foundation:

```text
corp.balericabank.com
```

using:

```text
AWS Managed Microsoft AD
```

Gate 02 introduces the first Windows member server into that directory:

```text
BALBANK-APP01
```

At the end of this gate:

```text
AWS
 |
 v
Balerica Bank VPC
 |
 +-------------------------------+
 |                               |
 v                               v
AWS Managed Microsoft AD      BALBANK-APP01
corp.balericabank.com              |
                                   |
                                   | Domain Join
                                   |
                                   v
                         corp.balericabank.com
```

The EC2 instance will now have:

```text
AWS Identity
+
Windows Domain Identity
```

These are different identities with different purposes.

---

# Gate 02 Mental Model

The EC2 instance uses:

```text
BalericaLegacyBankEC2Role
```

for:

```text
AWS APIs
Systems Manager
Directory Service integration
```

At the same time, Windows will receive a computer identity inside:

```text
corp.balericabank.com
```

used for:

```text
Kerberos
LDAP
Computer trust
Windows domain authentication
```

Remember:

```text
IAM ROLE
!=
AD COMPUTER ACCOUNT
```

One server can participate in multiple identity systems simultaneously.

---

# Gate 02 Architecture

```text
                         AWS ACCOUNT
                             |
                             v
                    BALERICA BANK VPC
                             |
                +------------+------------+
                |                         |
                v                         v

        AWS Managed Microsoft AD      BALBANK-APP01
        corp.balericabank.com             |
                ^                         |
                |                         |
                +------ Domain Join ------+
                                          |
                         +----------------+----------------+
                         |                                 |
                         v                                 v

               BalericaLegacyBankEC2Role          AD Computer Account
                         |                                 |
                         v                                 v

                     AWS APIs                    Kerberos / LDAP /
                                                Windows Domain Trust
```

---

# Prerequisites

Before starting Gate 02, Gate 01 must be complete.

Verify:

```text
AWS Managed Microsoft AD

Directory:
corp.balericabank.com

Status:
Active
```

If the directory is not:

```text
Active
```

stop.

Do not continue to Gate 02.

---

# Step 1 — Define the AWS Region

From the student workstation:

```bash
AWS_REGION="us-east-1"
```

Use the region containing the Balerica Bank environment.

Verify:

```bash
echo "$AWS_REGION"
```

---

# Step 2 — Verify the Managed AD Directory

Run:

```bash
aws ds describe-directories \
    --region "$AWS_REGION" \
    --query "DirectoryDescriptions[?Name=='corp.balericabank.com'].{
        ID:DirectoryId,
        Name:Name,
        Stage:Stage,
        DNS:DnsIpAddrs
    }" \
    --output table
```

Expected:

```text
Name:
corp.balericabank.com

Stage:
Active
```

---

# Step 3 — Store the Directory ID

```bash
DIRECTORY_ID=$(aws ds describe-directories \
    --region "$AWS_REGION" \
    --query "DirectoryDescriptions[?Name=='corp.balericabank.com'].DirectoryId | [0]" \
    --output text)
```

Verify:

```bash
echo "$DIRECTORY_ID"
```

Expected:

```text
d-xxxxxxxxxx
```

---

# Step 4 — Record the Directory DNS Servers

Run:

```bash
aws ds describe-directories \
    --directory-ids "$DIRECTORY_ID" \
    --region "$AWS_REGION" \
    --query "DirectoryDescriptions[0].DnsIpAddrs" \
    --output table
```

Save the DNS addresses:

```bash
DNS1=$(aws ds describe-directories \
    --directory-ids "$DIRECTORY_ID" \
    --region "$AWS_REGION" \
    --query "DirectoryDescriptions[0].DnsIpAddrs[0]" \
    --output text)

DNS2=$(aws ds describe-directories \
    --directory-ids "$DIRECTORY_ID" \
    --region "$AWS_REGION" \
    --query "DirectoryDescriptions[0].DnsIpAddrs[1]" \
    --output text)
```

Verify:

```bash
echo "$DNS1"
echo "$DNS2"
```

These DNS servers are extremely important.

Active Directory depends heavily on DNS for:

```text
Domain discovery

Kerberos discovery

LDAP discovery

Computer authentication

Domain controller discovery
```

---

# Step 5 — Verify the Directory VPC

Retrieve the VPC ID:

```bash
DIRECTORY_VPC=$(aws ds describe-directories \
    --directory-ids "$DIRECTORY_ID" \
    --region "$AWS_REGION" \
    --query "DirectoryDescriptions[0].VpcSettings.VpcId" \
    --output text)
```

Verify:

```bash
echo "$DIRECTORY_VPC"
```

The Balerica Bank application server should be deployed into this VPC for this lab.

---

# Step 6 — Verify Directory Networking

Run:

```bash
aws ds describe-directories \
    --directory-ids "$DIRECTORY_ID" \
    --region "$AWS_REGION" \
    --query "DirectoryDescriptions[0].VpcSettings.{
        VPC:VpcId,
        Subnets:SubnetIds,
        AZs:AvailabilityZones
    }" \
    --output json
```

Record:

```text
VPC

Subnet IDs

Availability Zones
```

---

# Step 7 — Inspect BalericaLegacyBankEC2Role

The Windows application server will use:

```text
BalericaLegacyBankEC2Role
```

Verify the role exists:

```bash
aws iam get-role \
    --role-name BalericaLegacyBankEC2Role
```

List attached policies:

```bash
aws iam list-attached-role-policies \
    --role-name BalericaLegacyBankEC2Role \
    --output table
```

For seamless domain join we require:

```text
AmazonSSMManagedInstanceCore
```

and:

```text
AmazonSSMDirectoryServiceAccess
```

Other existing Balerica Bank policies may already exist.

Do not remove them.

---

# Step 8 — Add AmazonSSMManagedInstanceCore if Needed

If missing:

```bash
aws iam attach-role-policy \
    --role-name BalericaLegacyBankEC2Role \
    --policy-arn arn:aws:iam::aws:policy/AmazonSSMManagedInstanceCore
```

---

# Step 9 — Add AmazonSSMDirectoryServiceAccess if Needed

If missing:

```bash
aws iam attach-role-policy \
    --role-name BalericaLegacyBankEC2Role \
    --policy-arn arn:aws:iam::aws:policy/AmazonSSMDirectoryServiceAccess
```

---

# Step 10 — Verify the IAM Policies

Run:

```bash
aws iam list-attached-role-policies \
    --role-name BalericaLegacyBankEC2Role \
    --query "AttachedPolicies[].PolicyName" \
    --output table
```

Expected to include:

```text
AmazonSSMManagedInstanceCore

AmazonSSMDirectoryServiceAccess
```

---

# Step 11 — Understand IAM Role vs Instance Profile

Students must understand that an IAM role is not directly attached to EC2 by magic.

The role is delivered through an:

```text
Instance Profile
```

Check:

```bash
aws iam list-instance-profiles-for-role \
    --role-name BalericaLegacyBankEC2Role \
    --output table
```

You should see an instance profile associated with:

```text
BalericaLegacyBankEC2Role
```

---

# Step 12 — Verify Network Design

The application server must be able to communicate privately with:

```text
AWS Managed Microsoft AD
```

for services including:

```text
DNS
Kerberos
LDAP
SMB
RPC
```

Do not expose Active Directory services to:

```text
0.0.0.0/0
```

The domain traffic belongs inside the VPC.

---

# Step 13 — Verify Systems Manager Connectivity Requirements

Seamless domain join depends on:

```text
AWS Systems Manager
```

The Windows instance must be able to reach Systems Manager services.

Typical services include:

```text
ssm
ssmmessages
ec2messages
```

Connectivity may be provided through:

```text
Internet / NAT
```

or later through:

```text
VPC Endpoints
```

For this Gate, verify that the selected subnet allows the instance to reach Systems Manager.

---

# Step 14 — Launch BALBANK-APP01

For the first manual implementation, use the EC2 console.

Navigate:

```text
EC2
 |
 v
Instances
 |
 v
Launch instances
```

Set:

```text
Name:

BALBANK-APP01
```

---

# Step 15 — Select Windows Server

Use:

```text
Windows Server 2025
```

Prefer:

```text
Full / Desktop Experience
```

Do not use:

```text
Server Core
```

for the initial instructional version of this lab.

---

# Step 16 — Select an Instance Type

Example:

```text
t3.medium
```

or another suitable Windows-compatible instance type.

The purpose of Gate 02 is identity integration, not performance testing.

---

# Step 17 — Select the Balerica Bank VPC

Under:

```text
Network settings
```

select the VPC matching:

```bash
echo "$DIRECTORY_VPC"
```

The EC2 instance and Managed AD must have working network connectivity.

---

# Step 18 — Select the Application Subnet

Choose a subnet inside the Balerica Bank VPC.

The application server does not need to be placed in one of the exact two directory subnets.

It does require:

```text
Network reachability
```

to the directory.

A production design would normally place the application server in a:

```text
Private subnet
```

and manage it through:

```text
Systems Manager

VPN

Direct Connect

or another private management path
```

---

# Step 19 — Configure the Security Group

Use the Balerica Bank application security group.

For administration, prefer:

```text
Systems Manager
```

If RDP is temporarily required for the classroom:

```text
TCP 3389
```

must be restricted to:

```text
Student Public IP /32
```

Never:

```text
0.0.0.0/0
```

---

# Step 20 — Configure the Domain Join

Expand:

```text
Advanced details
```

Locate:

```text
Domain join directory
```

Select:

```text
corp.balericabank.com
```

This tells AWS that the Windows EC2 instance should seamlessly join the AWS Managed Microsoft AD directory.

---

# Step 21 — Select the IAM Instance Profile

Under:

```text
IAM instance profile
```

select the instance profile associated with:

```text
BalericaLegacyBankEC2Role
```

The role must include:

```text
AmazonSSMManagedInstanceCore

AmazonSSMDirectoryServiceAccess
```

---

# Step 22 — Review the Identity Design

Before launching, students should understand:

```text
BALBANK-APP01
      |
      +-------------------------+
      |                         |
      v                         v

AWS Identity              Windows Identity

BalericaLegacyBank        AD Computer Account
EC2Role
      |                         |
      v                         v

AWS APIs              corp.balericabank.com
```

One computer.

Two identities.

Two different security planes.

---

# Step 23 — Launch the Instance

Choose:

```text
Launch instance
```

The instance should:

```text
Boot Windows

Start SSM Agent

Contact Systems Manager

Contact Directory Service

Join corp.balericabank.com

Create a computer trust

Restart if required
```

---

# Important Naming Warning

The EC2 tag:

```text
Name = BALBANK-APP01
```

does not automatically guarantee that the Windows hostname is also:

```text
BALBANK-APP01
```

These are different:

```text
EC2 Name Tag
```

versus:

```text
Windows Computer Name
```

Always verify the actual Windows hostname.

---

# Step 24 — Retrieve the Instance ID

From the workstation:

```bash
INSTANCE_ID=$(aws ec2 describe-instances \
    --region "$AWS_REGION" \
    --filters \
        "Name=tag:Name,Values=BALBANK-APP01" \
        "Name=instance-state-name,Values=running" \
    --query "Reservations[0].Instances[0].InstanceId" \
    --output text)
```

Verify:

```bash
echo "$INSTANCE_ID"
```

Expected:

```text
i-xxxxxxxxxxxxxxxxx
```

---

# Step 25 — Verify the Instance Profile

Run:

```bash
aws ec2 describe-instances \
    --instance-ids "$INSTANCE_ID" \
    --region "$AWS_REGION" \
    --query "Reservations[0].Instances[0].IamInstanceProfile.Arn" \
    --output text
```

Verify that the intended Balerica instance profile is attached.

---

# Step 26 — Verify Systems Manager

Run:

```bash
aws ssm describe-instance-information \
    --region "$AWS_REGION" \
    --filters \
        "Key=InstanceIds,Values=$INSTANCE_ID" \
    --query "InstanceInformationList[0].{
        InstanceId:InstanceId,
        PingStatus:PingStatus,
        Platform:PlatformName,
        Version:PlatformVersion,
        AgentVersion:AgentVersion
    }" \
    --output table
```

Expected:

```text
PingStatus:

Online
```

If:

```text
PingStatus != Online
```

stop.

Do not troubleshoot Active Directory yet.

The failure is still likely in:

```text
IAM

SSM Agent

Network

Systems Manager connectivity
```

---

# Step 27 — Connect to BALBANK-APP01

Use either:

```text
AWS Systems Manager
```

or the controlled RDP method used for the class.

Open:

```text
PowerShell
```

as Administrator.

---

# Step 28 — Verify the Windows Hostname

Run:

```powershell
hostname
```

Also:

```powershell
$env:COMPUTERNAME
```

Record the actual Windows hostname.

---

# Step 29 — Verify SSM Agent Locally

```powershell
Get-Service AmazonSSMAgent
```

Expected:

```text
Running
```

---

# Step 30 — Verify Windows Domain Membership

Run:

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

and:

```text
PartOfDomain:

True
```

This is one of the primary Gate 02 verification commands.

---

# Step 31 — Simple Domain Check

Run:

```powershell
(Get-CimInstance Win32_ComputerSystem).Domain
```

Expected:

```text
corp.balericabank.com
```

---

# Step 32 — Verify the Secure Channel

Run:

```powershell
Test-ComputerSecureChannel -Verbose
```

Expected:

```text
True
```

This verifies the machine's trust relationship with Active Directory.

A machine can appear domain joined while still having a broken secure channel.

This command directly tests the trust relationship.

---

# Step 33 — Discover a Domain Controller

Run:

```powershell
nltest /dsgetdc:corp.balericabank.com
```

Expected output should contain information such as:

```text
DC

Address

Domain

Forest

Site
```

This proves Windows can locate a domain controller.

---

# Step 34 — Verify Domain DNS

Run:

```powershell
Resolve-DnsName corp.balericabank.com
```

Then:

```powershell
Resolve-DnsName `
    -Type SRV `
    _ldap._tcp.dc._msdcs.corp.balericabank.com
```

Expected:

```text
LDAP SRV records
```

Active Directory relies heavily on DNS SRV records to locate domain services.

---

# Step 35 — Verify Kerberos Discovery

Run:

```powershell
Resolve-DnsName `
    -Type SRV `
    _kerberos._tcp.corp.balericabank.com
```

Expected:

```text
Kerberos service records
```

---

# Step 36 — Inspect DNS Servers

Run:

```powershell
Get-DnsClientServerAddress `
    -AddressFamily IPv4
```

Review the DNS servers being used by the Windows instance.

The system must be able to resolve:

```text
corp.balericabank.com
```

and the AD SRV records.

---

# Step 37 — Test Directory DNS Connectivity

Using the IP addresses recorded earlier:

```powershell
Test-NetConnection `
    YOUR_DIRECTORY_DNS_1 `
    -Port 53
```

Then:

```powershell
Test-NetConnection `
    YOUR_DIRECTORY_DNS_2 `
    -Port 53
```

Expected:

```text
TcpTestSucceeded : True
```

---

# Step 38 — Test Kerberos

```powershell
Test-NetConnection `
    YOUR_DIRECTORY_DNS_1 `
    -Port 88
```

Expected:

```text
TcpTestSucceeded : True
```

---

# Step 39 — Test LDAP

```powershell
Test-NetConnection `
    YOUR_DIRECTORY_DNS_1 `
    -Port 389
```

Expected:

```text
TcpTestSucceeded : True
```

---

# Step 40 — Test SMB

```powershell
Test-NetConnection `
    YOUR_DIRECTORY_DNS_1 `
    -Port 445
```

Expected:

```text
TcpTestSucceeded : True
```

These tests help separate:

```text
Network failure
```

from:

```text
Active Directory failure
```

---

# Step 41 — Verify the Current User Identity

Run:

```powershell
whoami
```

You may still be logged in with the local EC2 administrator account.

That does not mean the domain join failed.

Remember:

```text
Computer domain membership
```

and:

```text
Current user login identity
```

are separate concepts.

---

# Step 42 — Understand What the Domain Join Created

Before Gate 02:

```text
corp.balericabank.com
```

did not contain a computer identity for this application server.

After the join, Active Directory contains a computer account.

Conceptually:

```text
corp.balericabank.com
       |
       v
Computers
       |
       v
WINDOWS-HOSTNAME$
```

The trailing:

```text
$
```

represents a computer security principal.

---

# Step 43 — Understand Computer Authentication

The Windows server maintains a machine trust relationship with the domain.

Conceptually:

```text
Windows Server
      |
      | Machine credentials
      v
Active Directory
      |
      v
Computer Account
```

The computer does not authenticate to Active Directory using:

```text
BalericaLegacyBankEC2Role
```

The IAM role has nothing to do with Kerberos computer authentication.

---

# Step 44 — Compare the Two Identities

## AWS Identity

```text
BALBANK-APP01
      |
      v
BalericaLegacyBankEC2Role
      |
      v
AWS API Authorization
```

## Windows Identity

```text
BALBANK-APP01
      |
      v
AD Computer Account
      |
      v
corp.balericabank.com
      |
      v
Kerberos / LDAP / Domain Trust
```

Students must be able to explain this distinction.

---

# Optional — Join an Existing Instance Using Systems Manager

If `BALBANK-APP01` already exists rather than being launched fresh, AWS Systems Manager can perform the domain join.

Use:

```text
AWS-JoinDirectoryServiceDomain
```

Conceptually:

```powershell
$Parameters = @{
    directoryId = "d-xxxxxxxxxx"

    directoryName = "corp.balericabank.com"

    dnsIpAddresses = @(
        "10.20.10.10",
        "10.20.20.10"
    )
}

Send-SSMCommand `
    -InstanceId "i-xxxxxxxxxxxxxxxxx" `
    -DocumentName "AWS-JoinDirectoryServiceDomain" `
    -Parameter $Parameters
```

This makes an excellent second-round automation exercise.

---

# Step 45 — Verify From AWS

From the workstation:

```bash
aws ssm describe-instance-information \
    --region "$AWS_REGION" \
    --filters \
        "Key=InstanceIds,Values=$INSTANCE_ID" \
    --output table
```

Expected:

```text
Online
```

---

# Step 46 — Final Windows Verification Block

Run inside `BALBANK-APP01`:

```powershell
Write-Host "=== COMPUTER ==="

hostname


Write-Host "`n=== DOMAIN ==="

Get-CimInstance Win32_ComputerSystem |
    Select-Object `
        Name,
        Domain,
        PartOfDomain


Write-Host "`n=== SECURE CHANNEL ==="

Test-ComputerSecureChannel -Verbose


Write-Host "`n=== DOMAIN CONTROLLER ==="

nltest /dsgetdc:corp.balericabank.com


Write-Host "`n=== LDAP DNS ==="

Resolve-DnsName `
    -Type SRV `
    _ldap._tcp.dc._msdcs.corp.balericabank.com


Write-Host "`n=== KERBEROS DNS ==="

Resolve-DnsName `
    -Type SRV `
    _kerberos._tcp.corp.balericabank.com
```

This block is recommended for screenshot evidence.

---

# Expected Final State

```text
Windows Server:

Running
```

```text
SSM:

Online
```

```text
Domain:

corp.balericabank.com
```

```text
PartOfDomain:

True
```

```text
Secure Channel:

True
```

```text
Domain Controller:

Discovered
```

```text
LDAP SRV:

Resolved
```

```text
Kerberos SRV:

Resolved
```

---

# Screenshot Evidence

Students must provide evidence for Gate 02.

## Screenshot 1 — EC2

Show:

```text
BALBANK-APP01

Windows Server

Balerica VPC

BalericaLegacyBankEC2Role
```

---

## Screenshot 2 — Systems Manager

Show:

```text
BALBANK-APP01

PingStatus = Online
```

---

## Screenshot 3 — Domain Membership

Run:

```powershell
Get-CimInstance Win32_ComputerSystem |
    Select Name,Domain,PartOfDomain
```

Show:

```text
corp.balericabank.com

True
```

---

## Screenshot 4 — Secure Channel

Run:

```powershell
Test-ComputerSecureChannel -Verbose
```

Show:

```text
True
```

---

## Screenshot 5 — Domain Controller Discovery

Run:

```powershell
nltest /dsgetdc:corp.balericabank.com
```

Show the discovered domain controller.

---

# Student Deliverables

Students submit:

```text
EC2 Instance ID

EC2 Name Tag

Windows Hostname

IAM Instance Profile

AWS Managed AD Directory ID

Domain Name

PartOfDomain Result

Secure Channel Result

Discovered Domain Controller

Screenshot Evidence
```

Do not submit:

```text
Local Administrator Password

Directory Administrator Password

AWS Credentials

Access Keys

Session Tokens
```

---

# Gate 02 Success Criteria

Gate 02 is complete when:

- [ ] AWS Managed Microsoft AD remains `Active`.
- [ ] `BALBANK-APP01` exists.
- [ ] Windows Server is running.
- [ ] `BalericaLegacyBankEC2Role` is attached through an instance profile.
- [ ] `AmazonSSMManagedInstanceCore` is attached.
- [ ] `AmazonSSMDirectoryServiceAccess` is attached.
- [ ] Systems Manager reports the instance as `Online`.
- [ ] The instance resolves `corp.balericabank.com`.
- [ ] LDAP SRV records resolve.
- [ ] Kerberos SRV records resolve.
- [ ] Windows reports `PartOfDomain = True`.
- [ ] Windows reports `Domain = corp.balericabank.com`.
- [ ] `Test-ComputerSecureChannel` returns `True`.
- [ ] `nltest` discovers a domain controller.
- [ ] Students understand IAM role identity vs AD computer identity.

---

# Stop Condition

Run:

```powershell
(Get-CimInstance Win32_ComputerSystem).PartOfDomain
```

If the result is:

```text
False
```

stop.

Do not proceed to:

```text
AWS IAM Identity Center

Microsoft Entra

SAML

SCIM

Permission Sets
```

until Gate 02 is healthy.

---

# Troubleshooting Order

Use this sequence:

```text
Windows running?
       |
       v
SSM Online?
       |
       v
Correct IAM role attached?
       |
       v
Required SSM policies attached?
       |
       v
Correct VPC?
       |
       v
Can DNS resolve AD?
       |
       v
Can DNS / Kerberos / LDAP reach directory?
       |
       v
Did domain join execute?
       |
       v
PartOfDomain = True?
       |
       v
Secure Channel = True?
```

Do not begin troubleshooting by:

```text
Deleting the directory

Deleting the EC2 instance

Changing every security group

Resetting every password
```

Determine which layer failed first.

---

# Troubleshooting Commands

## Windows State

```powershell
Get-ComputerInfo
```

---

## Network

```powershell
Get-NetIPConfiguration
```

---

## DNS

```powershell
Get-DnsClientServerAddress
```

```powershell
Resolve-DnsName corp.balericabank.com
```

---

## Active Directory Discovery

```powershell
nltest /dsgetdc:corp.balericabank.com
```

---

## Domain Membership

```powershell
Get-CimInstance Win32_ComputerSystem |
    Select Name,Domain,PartOfDomain
```

---

## Trust Relationship

```powershell
Test-ComputerSecureChannel -Verbose
```

---

## SSM Agent

```powershell
Get-Service AmazonSSMAgent
```

---

## DNS Port

```powershell
Test-NetConnection YOUR_DIRECTORY_DNS_1 -Port 53
```

---

## Kerberos

```powershell
Test-NetConnection YOUR_DIRECTORY_DNS_1 -Port 88
```

---

## LDAP

```powershell
Test-NetConnection YOUR_DIRECTORY_DNS_1 -Port 389
```

---

## SMB

```powershell
Test-NetConnection YOUR_DIRECTORY_DNS_1 -Port 445
```

---

# Final Gate 02 Architecture

```text
                    AWS
                     |
                     v
             Balerica Bank VPC
                     |
        +------------+------------+
        |                         |
        v                         v
AWS Managed Microsoft AD      BALBANK-APP01
corp.balericabank.com             |
        ^                         |
        |                         |
        +------ Domain Join ------+
                                  |
                                  |
                    +-------------+-------------+
                    |                           |
                    v                           v

        BalericaLegacyBankEC2Role       AD Computer Account
                    |                           |
                    v                           v

                AWS APIs               Kerberos / LDAP /
                                       Windows Domain Trust
```

---

# What Gate 02 Proves

AWS IAM answers:

```text
What may this EC2 workload do in AWS?
```

Active Directory answers:

```text
Who is this Windows computer in the domain?
```

Those are not the same question.

Gate 02 demonstrates that one workload can simultaneously have:

```text
Cloud workload identity

and

Windows domain identity
```

That distinction becomes even more important in Gate 03 when we introduce:

```text
AWS IAM Identity Center
```

and later:

```text
Microsoft Entra ID
```

for human workforce access.

---

# Next Gate

Gate 03 introduces:

```text
AWS IAM Identity Center
```

The identity model will then expand from:

```text
EC2 IAM Identity

+
Windows AD Identity
```

to eventually include:

```text
Microsoft Entra Human Identity
```

The Balerica Bank environment will then begin to resemble a true enterprise IAM architecture.
