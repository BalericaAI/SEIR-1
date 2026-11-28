# Gate 08 — Tag the Balerica Bank AWS Estate

## SEIR Foundations — Module 1
### Balerica Bank Cross-Cloud IAM

---

# Objective

Gates 01–07 established:

```text
Microsoft Entra ID
        |
        v
Users
        |
        v
Groups
        |
       SCIM
        |
        v
AWS IAM Identity Center
```

We now have:

```text
AWS_Balerica_ReadOnly

AWS_Balerica_Operators

AWS_Balerica_Admins
```

But AWS still needs a reliable way to determine:

```text
Which AWS resources belong to Balerica Bank?
```

Gate 08 solves that problem using:

```text
AWS RESOURCE TAGS
```

The canonical Balerica Bank tags will be:

```text
Project=BalericaBank

Environment=SEIR

Application=BalericaLegacyBank
```

At least one unrelated control resource must deliberately use:

```text
Project=OtherProject
```

This prepares Gate 09 to create authorization rules such as:

```text
Allow EC2 Start / Stop
ONLY WHEN
Project=BalericaBank
```

AWS documents tag-based access control using condition keys such as:

```text
aws:ResourceTag/Project
```

and EC2 also supports service-specific resource-tag condition keys.

---

# Gate 08 Mental Model

We already know:

```text
WHO IS THE HUMAN?
        |
        v
Microsoft Entra ID
```

and:

```text
WHICH GROUP?
        |
        v
AWS_Balerica_Operators
```

Gate 08 answers:

```text
WHICH RESOURCE?
        |
        v
Project=BalericaBank
```

Then Gate 09 can connect them:

```text
AWS_Balerica_Operators
        |
        v
Permission Set
        |
        v
Project=BalericaBank
```

---

# Target Architecture

```text
                MICROSOFT ENTRA ID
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
                  Gate 09
                Permission Set
                       |
                       v
              AWS RESOURCE TAGS
                       |
          +------------+------------+
          |                         |
          v                         v

Project=BalericaBank         Project=OtherProject
        |                            |
     ALLOWED                       DENIED
```

---

# Why Tags Matter

Without tags, authorization often becomes:

```text
Allow EC2 access to
instance i-0123456789abcdef0
```

That works, but it is brittle.

When another Balerica server is created:

```text
i-0fedcba9876543210
```

someone must modify the IAM policy.

Instead:

```text
Project=BalericaBank
```

allows the authorization model to describe the resource class.

Conceptually:

```text
RESOURCE
    |
    v
Project=BalericaBank
    |
    v
Balerica authorization applies
```

---

# Important Limitation

Tags are not magical universal authorization controls.

A tag can identify a resource, but an AWS service/API action must support resource-level or tag-condition authorization for IAM to enforce access using that tag.

For example, AWS documents EC2 `StartInstances` and `StopInstances` as actions that can be restricted using resource tags. Many EC2 `Describe*` actions, however, do not support resource-level permissions and therefore normally require:

```text
Resource="*"
```

in a separate read-only statement.

Therefore:

```text
TAGGING
!=
AUTOMATIC SECURITY
```

Tags become security controls only when an IAM policy explicitly uses them.

---

# Canonical Balerica Tags

For this lab:

```bash
TAG_PROJECT="BalericaBank"

TAG_ENVIRONMENT="SEIR"

TAG_APPLICATION="BalericaLegacyBank"
```

The canonical keys are:

```text
Project

Environment

Application
```

Use these exact spellings throughout the class.

---

# Why Consistent Capitalization?

AWS tag key matching can become confusing because IAM condition-key names are case-insensitive while tag values are case-sensitive.

Therefore do not alternate between:

```text
project

Project

PROJECT
```

or:

```text
BalericaBank

balericabank

BALERICABANK
```

Use one standard.

For this project:

```text
Project=BalericaBank
```

---

# Authorization Tag

The most important Gate 08 tag is:

```text
Project
```

Gate 09 will use:

```text
Project=BalericaBank
```

as an authorization boundary.

The other tags provide:

```text
Environment=SEIR
```

and:

```text
Application=BalericaLegacyBank
```

for classification, auditing, cost allocation, discovery, and future policy refinement.

---

# Critical Security Rule

Because:

```text
Project=BalericaBank
```

will become an authorization tag, Balerica Operators must **not** be able to freely modify this tag.

Otherwise:

```text
Operator
   |
   v
Find OtherProject Instance
   |
   v
Retag Project=BalericaBank
   |
   v
Gain Access
```

That would destroy the authorization boundary.

Therefore Gate 09 must either:

```text
NOT grant CreateTags / DeleteTags
```

or tightly restrict which tag keys operators may modify.

For the initial lab:

```text
Operators cannot modify authorization tags.
```

This is deliberate.

---

# Prerequisites

Before Gate 08:

- Gate 07 is healthy.
- Balerica Entra groups exist.
- SCIM is working.
- `AWS_Balerica_Operators` exists inside IAM Identity Center.
- `BALBANK-APP01` exists.
- `BALBANK-APP01` is domain joined.
- AWS CLI authentication works.

---

# Step 1 — Verify AWS Authentication

```bash
aws sts get-caller-identity
```

Store:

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

# Step 2 — Define the Region

```bash
AWS_REGION="us-east-1"
```

Verify:

```bash
echo "$AWS_REGION"
```

---

# Step 3 — Define the Canonical Tags

```bash
TAG_PROJECT="BalericaBank"
TAG_ENVIRONMENT="SEIR"
TAG_APPLICATION="BalericaLegacyBank"
```

Control project:

```bash
CONTROL_PROJECT="OtherProject"
```

---

# Step 4 — Locate BALBANK-APP01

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
echo "$BALBANK_INSTANCE_ID"
```

Expected:

```text
i-xxxxxxxxxxxxxxxxx
```

---

# Step 5 — Inspect Existing Tags First

Before changing anything:

```bash
aws ec2 describe-tags \
    --region "$AWS_REGION" \
    --filters \
        "Name=resource-id,Values=$BALBANK_INSTANCE_ID" \
    --query "Tags[].{
        Key:Key,
        Value:Value
    }" \
    --output table
```

Do not remove existing tags.

Gate 08 adds or standardizes the required Balerica tags.

---

# Step 6 — Tag BALBANK-APP01

```bash
aws ec2 create-tags \
    --region "$AWS_REGION" \
    --resources "$BALBANK_INSTANCE_ID" \
    --tags \
        Key=Project,Value="$TAG_PROJECT" \
        Key=Environment,Value="$TAG_ENVIRONMENT" \
        Key=Application,Value="$TAG_APPLICATION"
```

AWS EC2 `create-tags` adds or overwrites only the specified keys; other existing tags remain intact.

---

# Step 7 — Verify BALBANK-APP01 Tags

```bash
aws ec2 describe-tags \
    --region "$AWS_REGION" \
    --filters \
        "Name=resource-id,Values=$BALBANK_INSTANCE_ID" \
    --query "Tags[?Key=='Project' || Key=='Environment' || Key=='Application'].{
        Key:Key,
        Value:Value
    }" \
    --output table
```

Expected:

```text
Application    BalericaLegacyBank
Environment    SEIR
Project        BalericaBank
```

---

# Gate 08 Primary Resource State

```text
BALBANK-APP01

Project=BalericaBank
Environment=SEIR
Application=BalericaLegacyBank
```

---

# Part 2 — Tag the Attached EBS Volumes

`BALBANK-APP01` may have one or more EBS volumes.

Retrieve them:

```bash
BALBANK_VOLUME_IDS=$(aws ec2 describe-instances \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --region "$AWS_REGION" \
    --query "Reservations[0].Instances[0].BlockDeviceMappings[].Ebs.VolumeId" \
    --output text)
```

Verify:

```bash
echo "$BALBANK_VOLUME_IDS"
```

---

# Step 8 — Tag the EBS Volumes

If one or more volume IDs are returned:

```bash
aws ec2 create-tags \
    --region "$AWS_REGION" \
    --resources $BALBANK_VOLUME_IDS \
    --tags \
        Key=Project,Value="$TAG_PROJECT" \
        Key=Environment,Value="$TAG_ENVIRONMENT" \
        Key=Application,Value="$TAG_APPLICATION"
```

---

# Step 9 — Verify EBS Tags

```bash
aws ec2 describe-volumes \
    --volume-ids $BALBANK_VOLUME_IDS \
    --region "$AWS_REGION" \
    --query "Volumes[].{
        VolumeId:VolumeId,
        Tags:Tags
    }" \
    --output json
```

---

# Why Tag Volumes?

The EC2 instance and its storage are separate AWS resources.

Conceptually:

```text
BALBANK-APP01
      |
      v
EBS Volume
```

If the instance belongs to Balerica Bank, its application storage generally belongs to the same workload.

---

# Part 3 — Tag Balerica Network Resources

Retrieve the instance VPC:

```bash
BALBANK_VPC_ID=$(aws ec2 describe-instances \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --region "$AWS_REGION" \
    --query "Reservations[0].Instances[0].VpcId" \
    --output text)
```

Retrieve the instance subnet:

```bash
BALBANK_SUBNET_ID=$(aws ec2 describe-instances \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --region "$AWS_REGION" \
    --query "Reservations[0].Instances[0].SubnetId" \
    --output text)
```

Retrieve security groups:

```bash
BALBANK_SG_IDS=$(aws ec2 describe-instances \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --region "$AWS_REGION" \
    --query "Reservations[0].Instances[0].SecurityGroups[].GroupId" \
    --output text)
```

Verify:

```bash
echo "VPC:       $BALBANK_VPC_ID"
echo "Subnet:    $BALBANK_SUBNET_ID"
echo "SGs:       $BALBANK_SG_IDS"
```

---

# Shared Resource Warning

Do not automatically tag shared infrastructure as:

```text
Project=BalericaBank
```

if the resource also supports unrelated workloads.

Examples:

```text
Shared VPC

Shared subnet

Shared security group

Shared NAT gateway
```

The `Project` tag should describe ownership accurately.

If the VPC is dedicated entirely to Balerica Bank, tag it.

If it is shared:

```text
DO NOT MISLABEL IT
```

---

# Step 10 — Tag Dedicated VPC If Applicable

If the VPC exists solely for Balerica Bank:

```bash
aws ec2 create-tags \
    --region "$AWS_REGION" \
    --resources "$BALBANK_VPC_ID" \
    --tags \
        Key=Project,Value="$TAG_PROJECT" \
        Key=Environment,Value="$TAG_ENVIRONMENT" \
        Key=Application,Value="$TAG_APPLICATION"
```

If shared:

```text
SKIP
```

and document:

```text
SharedResource=True
```

in the student evidence.

---

# Step 11 — Tag Dedicated Application Subnet If Applicable

```bash
aws ec2 create-tags \
    --region "$AWS_REGION" \
    --resources "$BALBANK_SUBNET_ID" \
    --tags \
        Key=Project,Value="$TAG_PROJECT" \
        Key=Environment,Value="$TAG_ENVIRONMENT" \
        Key=Application,Value="$TAG_APPLICATION"
```

Only do this if the subnet is actually dedicated to Balerica Bank.

---

# Step 12 — Tag Dedicated Security Groups

If the security groups belong exclusively to the Balerica application:

```bash
aws ec2 create-tags \
    --region "$AWS_REGION" \
    --resources $BALBANK_SG_IDS \
    --tags \
        Key=Project,Value="$TAG_PROJECT" \
        Key=Environment,Value="$TAG_ENVIRONMENT" \
        Key=Application,Value="$TAG_APPLICATION"
```

Do not tag a shared security group as Balerica-owned merely because BALBANK-APP01 currently uses it.

---

# Part 4 — Inventory Additional Balerica Resources

The internal Gate 08 scope includes applicable resources such as:

```text
BALBANK-APP01

Database resources

S3 buckets

Lambda functions

Secrets

Supporting infrastructure
```

Not every environment will currently contain all of these resources.

Therefore first inventory.

---

# Step 13 — Search Existing Tagged Resources

Use the Resource Groups Tagging API:

```bash
aws resourcegroupstaggingapi get-resources \
    --region "$AWS_REGION" \
    --tag-filters \
        Key=Project,Values="$TAG_PROJECT" \
    --output table
```

AWS's Resource Groups Tagging API can return resources by tag and resource type across supported services.

---

# Step 14 — Inventory Candidate S3 Buckets

```bash
aws s3api list-buckets \
    --query "Buckets[].Name" \
    --output table
```

Identify only Balerica Bank buckets.

Do not tag:

```text
random student bucket

personal bucket

shared logging bucket
```

as Balerica.

---

# Step 15 — Tag a Balerica S3 Bucket

For each confirmed Balerica bucket, preserve existing tags and add:

```text
Project=BalericaBank

Environment=SEIR

Application=BalericaLegacyBank
```

Because S3 bucket tag replacement semantics differ from EC2's additive `create-tags`, inspect existing bucket tags before changing them.

Example inspection:

```bash
aws s3api get-bucket-tagging \
    --bucket YOUR_BALERICA_BUCKET
```

Use care when updating bucket tags so existing tags are not unintentionally discarded.

---

# Step 16 — Inventory Lambda Functions

```bash
aws lambda list-functions \
    --region "$AWS_REGION" \
    --query "Functions[].{
        Name:FunctionName,
        ARN:FunctionArn
    }" \
    --output table
```

For an identified Balerica function:

```bash
aws lambda tag-resource \
    --region "$AWS_REGION" \
    --resource FUNCTION_ARN \
    --tags \
        Project="$TAG_PROJECT",Environment="$TAG_ENVIRONMENT",Application="$TAG_APPLICATION"
```

---

# Step 17 — Inventory Secrets Manager Secrets

```bash
aws secretsmanager list-secrets \
    --region "$AWS_REGION" \
    --query "SecretList[].{
        Name:Name,
        ARN:ARN
    }" \
    --output table
```

For confirmed Balerica secrets:

```bash
aws secretsmanager tag-resource \
    --region "$AWS_REGION" \
    --secret-id SECRET_ARN \
    --tags \
        Key=Project,Value="$TAG_PROJECT" \
        Key=Environment,Value="$TAG_ENVIRONMENT" \
        Key=Application,Value="$TAG_APPLICATION"
```

Do not print secret values.

Gate 08 requires only metadata.

---

# Step 18 — Inventory Database Resources

Depending on the current Balerica architecture, database resources may include:

```text
RDS

RDS SQL Server

DynamoDB

EC2-hosted database

Other lab database resources
```

Example RDS inventory:

```bash
aws rds describe-db-instances \
    --region "$AWS_REGION" \
    --query "DBInstances[].{
        Identifier:DBInstanceIdentifier,
        Engine:Engine,
        ARN:DBInstanceArn
    }" \
    --output table
```

Tag only actual Balerica resources.

---

# Tagging Is Classification

Do not tag a resource simply because:

```text
"It might be useful later."
```

The correct question is:

```text
Does this resource actually belong to the Balerica Bank workload?
```

If yes:

```text
Project=BalericaBank
```

If no:

```text
Project=SomethingElse
```

---

# Part 5 — Create the Negative-Test Control Resource

Gate 08 requires at least one unrelated resource.

This is important because Gate 11 must prove:

```text
AUTHENTICATION = SUCCESS

BUT

AUTHORIZATION = DENIED
```

---

# Preferred Control Resource

Use:

```text
NOT-BALERICA-TEST01
```

with:

```text
Project=OtherProject

Environment=SEIR

Application=ControlResource
```

---

# Option A — Use an Existing Safe EC2 Instance

If the class account already contains a harmless unrelated test EC2 instance, use it.

Do not use:

```text
Production

Shared infrastructure

Instructor-critical systems
```

Rename/tag only if safe and appropriate.

---

# Option B — Create NOT-BALERICA-TEST01

If no safe control resource exists, create a small disposable Amazon Linux EC2 instance.

Use:

```text
Name=NOT-BALERICA-TEST01

Project=OtherProject

Environment=SEIR

Application=ControlResource
```

A stopped instance is sufficient for later negative authorization testing.

The class does not need to install an application on it.

---

# Why EC2 Makes a Good Control Resource

Gate 09 can allow:

```text
ec2:StartInstances

ec2:StopInstances

ec2:RebootInstances
```

only when:

```text
Project=BalericaBank
```

Gate 11 can then attempt the same action against:

```text
Project=OtherProject
```

and expect:

```text
AccessDenied
```

AWS explicitly documents policies that allow EC2 start/stop based on resource tags.

---

# Step 19 — Locate the Control Instance

After creation or selection:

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
echo "$CONTROL_INSTANCE_ID"
```

---

# Step 20 — Tag the Control Resource

```bash
aws ec2 create-tags \
    --region "$AWS_REGION" \
    --resources "$CONTROL_INSTANCE_ID" \
    --tags \
        Key=Project,Value="$CONTROL_PROJECT" \
        Key=Environment,Value="$TAG_ENVIRONMENT" \
        Key=Application,Value="ControlResource"
```

---

# Step 21 — Verify Control Tags

```bash
aws ec2 describe-tags \
    --region "$AWS_REGION" \
    --filters \
        "Name=resource-id,Values=$CONTROL_INSTANCE_ID" \
    --query "Tags[?Key=='Project' || Key=='Environment' || Key=='Application'].{
        Key:Key,
        Value:Value
    }" \
    --output table
```

Expected:

```text
Application    ControlResource
Environment    SEIR
Project        OtherProject
```

---

# Positive vs Negative Resource Pair

We now have:

```text
BALBANK-APP01

Project=BalericaBank
```

and:

```text
NOT-BALERICA-TEST01

Project=OtherProject
```

This is the critical authorization test pair.

---

# Gate 08 Authorization Experiment

Gate 09 will eventually produce:

```text
AWS_Balerica_Operators
        |
        v
Permission Set
        |
        v
ec2:StartInstances
ec2:StopInstances
ec2:RebootInstances
```

with:

```text
Condition:

Project=BalericaBank
```

Then:

```text
BALBANK-APP01
Project=BalericaBank

ALLOW
```

while:

```text
NOT-BALERICA-TEST01
Project=OtherProject

DENY
```

---

# Part 6 — Build a Balerica Resource Inventory

Create a simple record for every tagged resource.

Recommended fields:

```text
Resource Type

Resource Name

Resource ID / ARN

Project

Environment

Application

Dedicated or Shared

Reason
```

Example:

```text
EC2
BALBANK-APP01
i-0123456789abcdef0
Project=BalericaBank
Environment=SEIR
Application=BalericaLegacyBank
Dedicated
Primary Balerica application server
```

---

# Step 22 — Query Balerica Resources Globally

Where supported:

```bash
aws resourcegroupstaggingapi get-resources \
    --region "$AWS_REGION" \
    --tag-filters \
        Key=Project,Values=BalericaBank \
        Key=Environment,Values=SEIR \
    --query "ResourceTagMappingList[].{
        ARN:ResourceARN,
        Tags:Tags
    }" \
    --output json
```

---

# Step 23 — Query the Control Project

```bash
aws resourcegroupstaggingapi get-resources \
    --region "$AWS_REGION" \
    --tag-filters \
        Key=Project,Values=OtherProject \
    --query "ResourceTagMappingList[].{
        ARN:ResourceARN,
        Tags:Tags
    }" \
    --output json
```

At minimum, the control EC2 resource should be identifiable.

---

# Important Tagging API Limitation

The Resource Groups Tagging API covers many, but not every, AWS resource type and behavior.

Therefore:

```text
NO RESULTS
```

does not always mean:

```text
RESOURCE DOES NOT EXIST
```

Use the native service API when necessary.

Examples:

```text
aws ec2 describe-tags

aws lambda list-tags

aws secretsmanager list-secret-version-ids

aws s3api get-bucket-tagging
```

depending on the resource.

---

# Part 7 — Validate BALBANK-APP01 Explicitly

Run:

```bash
aws ec2 describe-instances \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --region "$AWS_REGION" \
    --query "Reservations[0].Instances[0].{
        InstanceId:InstanceId,
        State:State.Name,
        Name:Tags[?Key=='Name']|[0].Value,
        Project:Tags[?Key=='Project']|[0].Value,
        Environment:Tags[?Key=='Environment']|[0].Value,
        Application:Tags[?Key=='Application']|[0].Value
    }" \
    --output table
```

Expected:

```text
Name          BALBANK-APP01
Project       BalericaBank
Environment   SEIR
Application   BalericaLegacyBank
```

---

# Part 8 — Validate NOT-BALERICA-TEST01 Explicitly

```bash
aws ec2 describe-instances \
    --instance-ids "$CONTROL_INSTANCE_ID" \
    --region "$AWS_REGION" \
    --query "Reservations[0].Instances[0].{
        InstanceId:InstanceId,
        State:State.Name,
        Name:Tags[?Key=='Name']|[0].Value,
        Project:Tags[?Key=='Project']|[0].Value,
        Environment:Tags[?Key=='Environment']|[0].Value,
        Application:Tags[?Key=='Application']|[0].Value
    }" \
    --output table
```

Expected:

```text
Name          NOT-BALERICA-TEST01
Project       OtherProject
Environment   SEIR
Application   ControlResource
```

---

# Final Resource Boundary

```text
AWS ACCOUNT
    |
    +-------------------------------------------------+
    |                                                 |
    v                                                 v

BALBANK-APP01                              NOT-BALERICA-TEST01

Project=BalericaBank                       Project=OtherProject
Environment=SEIR                           Environment=SEIR
Application=BalericaLegacyBank             Application=ControlResource

       |                                             |
       v                                             v

Future Gate 09                             Future Gate 09
ALLOW                                      DENY
```

---

# Do Not Give Operators Tagging Power Yet

This deserves repeating.

If Operators receive:

```text
ec2:CreateTags

ec2:DeleteTags
```

without restrictions, a student could theoretically do:

```text
NOT-BALERICA-TEST01

Project=OtherProject
       |
       v
Change Tag
       |
       v
Project=BalericaBank
```

and potentially move the resource across the authorization boundary.

Therefore the first version of:

```text
BalericaBank-Operator
```

should not permit operators to modify the `Project` tag.

---

# Future Hardening

A later advanced ABAC implementation could allow safe tagging while protecting authorization keys using conditions such as:

```text
aws:TagKeys

aws:RequestTag/...
```

But that is outside the initial Gate 09 scope.

---

# Tag Mutation Principle

Authorization tags should be controlled more tightly than descriptive tags.

For example:

```text
Project
```

may determine access.

Therefore protect it.

Whereas a descriptive tag such as:

```text
MaintenanceWindow=Saturday
```

might safely be editable by operators.

This distinction matters in real ABAC designs.

---

# Screenshot Evidence

Students must provide:

## Screenshot 1 — BALBANK-APP01 Tags

Show:

```text
Project=BalericaBank

Environment=SEIR

Application=BalericaLegacyBank
```

---

## Screenshot 2 — Control Resource Tags

Show:

```text
NOT-BALERICA-TEST01

Project=OtherProject

Environment=SEIR

Application=ControlResource
```

---

## Screenshot 3 — AWS CLI Positive Resource

Capture:

```bash
aws ec2 describe-instances \
    --instance-ids "$BALBANK_INSTANCE_ID" \
    --region "$AWS_REGION" \
    --query "Reservations[0].Instances[0].{
        Name:Tags[?Key=='Name']|[0].Value,
        Project:Tags[?Key=='Project']|[0].Value,
        Environment:Tags[?Key=='Environment']|[0].Value,
        Application:Tags[?Key=='Application']|[0].Value
    }" \
    --output table
```

---

## Screenshot 4 — AWS CLI Negative Resource

Capture the equivalent output for:

```text
NOT-BALERICA-TEST01
```

---

## Screenshot 5 — Balerica Resource Inventory

Show the identified Balerica Bank resources and their tags.

---

# Student Deliverables

Students submit:

```text
BALBANK-APP01 Instance ID

BALBANK-APP01 Tags

Control Instance ID

Control Instance Tags

Balerica Resource Inventory

Dedicated vs Shared Resource Decisions

Screenshot Evidence
```

---

# Do Not Submit

```text
AWS Credentials

Passwords

SCIM Tokens

Session Tokens

Secrets Manager Secret Values
```

---

# Gate 08 Success Criteria

Gate 08 is complete when:

- [ ] AWS authentication works.
- [ ] `BALBANK-APP01` is located.
- [ ] `BALBANK-APP01` has `Project=BalericaBank`.
- [ ] `BALBANK-APP01` has `Environment=SEIR`.
- [ ] `BALBANK-APP01` has `Application=BalericaLegacyBank`.
- [ ] Attached Balerica EBS volumes are tagged where appropriate.
- [ ] Dedicated Balerica network resources are identified.
- [ ] Shared resources are not falsely labeled as Balerica-owned.
- [ ] Existing database resources have been inventoried.
- [ ] Existing S3 resources have been inventoried.
- [ ] Existing Lambda resources have been inventoried.
- [ ] Existing Secrets Manager resources have been inventoried.
- [ ] Applicable Balerica resources are consistently tagged.
- [ ] `NOT-BALERICA-TEST01` or another safe control resource exists.
- [ ] Control resource has `Project=OtherProject`.
- [ ] Control resource is clearly distinguishable from Balerica resources.
- [ ] Students understand that tags do not automatically create permissions.
- [ ] Students understand that not every AWS API supports resource-tag conditions.
- [ ] Students understand why authorization tags must be protected from modification.
- [ ] Balerica resource inventory has been recorded.

---

# Stop Conditions

Stop if:

```text
BALBANK-APP01

Project != BalericaBank
```

Stop if:

```text
Control Resource

Project = BalericaBank
```

Stop if shared infrastructure was falsely tagged as Balerica-owned.

Stop if the student cannot explain:

```text
Why Project=BalericaBank
is an authorization boundary.
```

Do not proceed to Gate 09 until positive and negative resources are clearly distinguishable.

---

# Troubleshooting Order

Use:

```text
Correct AWS account?
        |
        v
Correct region?
        |
        v
BALBANK-APP01 found?
        |
        v
Current tags inspected?
        |
        v
Canonical tags applied?
        |
        v
Tags visible?
        |
        v
Control resource exists?
        |
        v
Control resource Project=OtherProject?
        |
        v
Positive and negative resources clearly separated?
```

---

# Common Failure 1 — Wrong Instance Tagged

Verify:

```text
Name

Instance ID

VPC

Subnet
```

before applying authorization tags.

Do not trust only the `Name` tag if multiple student copies exist.

---

# Common Failure 2 — Shared Infrastructure Tagged as Balerica

Determine ownership.

If:

```text
one resource supports several projects
```

do not label it:

```text
Project=BalericaBank
```

unless that classification is genuinely correct.

---

# Common Failure 3 — Tags Appear Correct but Gate 09 Still Denies

Possible causes include:

```text
Wrong IAM condition key

Action does not support resource-level conditions

Wrong tag value capitalization

Permission set not provisioned

Resource ARN mismatch
```

Gate 09 will address these.

---

# Common Failure 4 — Describe Works on Every EC2 Instance

That is expected.

Many:

```text
ec2:Describe*
```

actions require:

```text
Resource="*"
```

and cannot be restricted to an individual tagged resource.

The security proof should focus on actions such as:

```text
StartInstances

StopInstances

RebootInstances
```

that support instance-level authorization.

---

# Common Failure 5 — Student Thinks Tag Visibility Means Access

No.

```text
CAN SEE RESOURCE
```

does not necessarily mean:

```text
CAN MODIFY RESOURCE
```

This distinction becomes extremely useful during Gate 11.

---

# What Gate 08 Proves

Gate 07 established:

```text
WHO BELONGS TO THE OPERATORS GROUP?
```

Gate 08 establishes:

```text
WHICH AWS RESOURCES BELONG TO BALERICA BANK?
```

We now have both sides of the future authorization decision:

```text
IDENTITY SIDE
AWS_Balerica_Operators
```

and:

```text
RESOURCE SIDE
Project=BalericaBank
```

Gate 09 finally joins them.

---

# Final Gate 08 Architecture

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
                            X
                            |
                 Permission Set next
                            |
                            v
                     AWS RESOURCES
                            |
             +--------------+--------------+
             |                             |
             v                             v

     Project=BalericaBank           Project=OtherProject

        BALBANK-APP01              NOT-BALERICA-TEST01

             |                             |
             v                             v

         FUTURE ALLOW                  FUTURE DENY
```

---

# Next Gate — Gate 09

Gate 09 creates:

```text
BalericaBank-Operator
```

and connects:

```text
AWS_Balerica_Operators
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

The initial policy will separate:

```text
READ / DISCOVERY
```

from:

```text
TAG-SCOPED OPERATIONAL ACTIONS
```

so the student may be able to:

```text
SEE
NOT-BALERICA-TEST01
```

while being unable to:

```text
START
STOP
REBOOT
NOT-BALERICA-TEST01
```

That is a much stronger enterprise authorization demonstration than simply hiding the resource.
