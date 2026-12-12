# Serverless Customer Records API (Mini-CRM)

A full-stack, multi-tenant serverless CRM built on AWS for the **AWS Solutions Architect - Associate (SAA-C03)** Graduation Project (Project #3). The application delivers authenticated CRUD operations, per-user data isolation, event-driven audit logging via DynamoDB Streams, and a static SPA served privately over HTTPS.

- **Live Demo:** https://d2s5tmvytu79c5.cloudfront.net
- **Region:** `us-east-1`

---

## Solution Architecture

![Solution Architecture Diagram](architecture/architecture-diagram.svg)

```mermaid
flowchart LR
    User["End User / Browser (SPA)"]
    CF["Amazon CloudFront (HTTPS + OAC)"]
    S3["Amazon S3 (Private Static Hosting)"]
    Cog["Amazon Cognito (User Pool / JWT)"]
    APIGW["Amazon API Gateway (REST + Cognito Authorizer + CORS)"]
    API["AWS Lambda: customer-records-api (Python 3.14)"]
    DDB["Amazon DynamoDB: CustomerRecords (PK/SK + GSI + Streams)"]
    Audit["AWS Lambda: customer-records-audit (Python 3.14)"]
    CW["Amazon CloudWatch Logs (Structured JSON Audit Trail)"]

    User -->|"1. HTTPS GET /"| CF
    CF -->|"OAC (SigV4)"| S3
    User -->|"2. Sign In (USER_PASSWORD_AUTH)"| Cog
    User -->|"3. CRUD + Authorization: JWT"| APIGW
    APIGW -.->|"Validate JWT"| Cog
    APIGW -->|"AWS_PROXY"| API
    API -->|"Query / Put / Update / Delete"| DDB
    DDB -->|"4. Stream (NEW_AND_OLD_IMAGES)"| Audit
    Audit -->|"5. Audit JSON Logs"| CW
    API -.->|"App Logs"| CW
```

---

## Request & Event Flow

1. **Frontend Delivery:** The browser loads `index.html` from **CloudFront** over HTTPS. CloudFront fetches the file from a strictly private **S3** bucket using **Origin Access Control (OAC)**.
2. **Authentication:** The user signs in directly against **Amazon Cognito** (`USER_PASSWORD_AUTH`). Cognito returns a signed **JWT ID Token**, stored in browser `sessionStorage`.
3. **Authorized API Access:** Every API request includes `Authorization: <ID_TOKEN>`. **API Gateway** validates the token via a Cognito Authorizer before invoking Lambda, rejecting missing or invalid tokens (in our tests: `401` for a missing or made-up token, `403` for a real token with a modified signature).
4. **Isolated CRUD Execution:** `customer-records-api` extracts the verified `sub` claim from `event["requestContext"]["authorizer"]["claims"]["sub"]`, validates payloads strictly, and executes scoped queries/writes against **DynamoDB**.
5. **Event-Driven Audit Trail:** Every `INSERT`, `MODIFY`, or `REMOVE` on `CustomerRecords` triggers a **DynamoDB Stream** (`NEW_AND_OLD_IMAGES`), invoking `customer-records-audit`, which writes structured JSON audit records (`auditEvent`, `userId`, `customerId`, `customerName`, `oldStatus`, `newStatus`) to **CloudWatch Logs**.

---

## Deployed AWS Services

| Service | Resource / Configuration | Purpose |
| :--- | :--- | :--- |
| **Amazon S3** | `customer-records-ui-<ACCOUNT_ID>-use1` (Block Public Access ON) | Stores static SPA (`frontend/index.html`) |
| **Amazon CloudFront** | Distribution with OAC | Global HTTPS delivery and edge caching |
| **Amazon Cognito** | User Pool + App Client (`USER_PASSWORD_AUTH`) | User authentication and JWT issuance |
| **Amazon API Gateway** | REST API (`prod` stage), Cognito Authorizer, CORS | Managed REST endpoints and token verification |
| **AWS Lambda (API)** | `customer-records-api` (`python3.14`, `AWS_PROXY`) | Input validation, business logic, DynamoDB CRUD |
| **AWS Lambda (Audit)** | `customer-records-audit` (`python3.14`, Stream trigger) | Processes DynamoDB Stream events for audit logging |
| **Amazon DynamoDB** | `CustomerRecords` (`PAY_PER_REQUEST`, GSI `StatusIndex`, Streams) | Low-latency NoSQL storage with status filtering and change capture |
| **AWS IAM** | Scoped execution roles (`iam/`) | API Lambda: custom least-privilege policy (`permissions-policy.json`) plus the AWS managed policy `AWSXRayDaemonWriteAccess` (copy in `xray-managed-policy.json`) for tracing. Audit Lambda: AWS managed policy `AWSLambdaDynamoDBExecutionRole` (copy in `audit-execution-role.json`) |
| **Amazon CloudWatch** | Log groups for API and Audit Lambdas | Operational observability and JSON audit trail |

> *Security Note: AWS Account IDs are intentionally replaced with `<ACCOUNT_ID>` in this public repository.*

---

## Architecture & Security Design Decisions

- **Multi-Tenant Data Isolation:** Partition keys are derived exclusively from the Cognito-verified `sub` claim (`PK = USER#{sub}`, `SK = CUSTOMER#{customerId}`). Cross-user read, update, and delete attempts return `404 Not Found` because the key is always built from the verified `sub` (see [`docs/test-results.md`](docs/test-results.md)).
- **Known Limitation:** The API Lambda execution role can access every user's items in the table. Tenant isolation is enforced by application code, not by IAM, so it depends on the key-building logic and its tests. A stricter option is per-request scoped credentials using the `dynamodb:LeadingKeys` IAM policy condition.
- **Audit role scope:** The audit Lambda uses the AWS managed policy `AWSLambdaDynamoDBExecutionRole`, which grants stream and log permissions on `Resource: "*"`. This is simpler to set up but broader than least privilege. A stricter option is a custom policy limited to this table's Stream ARN and the audit function's log group.
- **Efficient Status Filtering (GSI):** A Global Secondary Index (`StatusIndex`) uses composite key `GSI1PK = USER#{sub}#STATUS#{Status}` to filter customers by `LEAD`, `ACTIVE`, or `INACTIVE` without full table scans. See [`docs/database-design.md`](docs/database-design.md).
- **Safe Mutations (Conditional Writes):** `UpdateItem` and `DeleteItem` enforce `ConditionExpression="attribute_exists(PK)"` to prevent accidental record creation on invalid IDs.
- **Defense-in-Depth Frontend & API Security:**
  - Private S3 bucket accessible exclusively through CloudFront OAC.
  - Dual-layer CORS handling: API Gateway `OPTIONS` + `GatewayResponses` (4xx/5xx) and Lambda `AWS_PROXY` response headers.
  - Strict schema validation in `backend/app.py` (exact allowed fields, non-empty values, UUID verification, status allow-list).
  - XSS mitigation in `frontend/index.html`: all user-supplied customer fields are rendered via `textContent` rather than `innerHTML`.
  - Least-privilege IAM execution policies documented in [`iam/permissions-policy.json`](iam/permissions-policy.json) and [`iam/trust-policy.json`](iam/trust-policy.json).
- **Decoupled Audit Logging:** Using DynamoDB Streams with a separate audit Lambda (`backend/audit.py`) keeps audit processing asynchronous with zero latency impact on user-facing CRUD requests.

---

## API Reference

All endpoints require a valid Cognito JWT ID Token in the `Authorization` header.

| Method | Path | Description | Success Code |
| :--- | :--- | :--- | :--- |
| `GET` | `/customers` | List all customers for the authenticated user | `200 OK` |
| `GET` | `/customers?status=ACTIVE` | Filter customers by status (`LEAD`, `ACTIVE`, `INACTIVE`) via GSI | `200 OK` |
| `POST` | `/customers` | Create a new customer record | `201 Created` |
| `GET` | `/customers/{customerId}` | Retrieve a single customer by UUID | `200 OK` |
| `PUT` | `/customers/{customerId}` | Update an existing customer record | `200 OK` |
| `DELETE` | `/customers/{customerId}` | Delete a customer record | `200 OK` |

---

## Repository Structure

```text
.
├── architecture/
│   └── architecture-diagram.svg     # Vector solution architecture diagram
├── backend/
│   ├── app.py                       # CRUD Lambda handler (customer-records-api)
│   ├── audit.py                     # DynamoDB Stream audit consumer (customer-records-audit)
│   ├── local_test.py                # Automated local unit/integration tests (14 test cases)
│   └── event-*.json / api-body-*.json # Sample API Gateway & cross-user isolation test payloads
├── docs/
│   ├── database-design.md           # DynamoDB schema, access patterns, and GSI design
│   └── test-results.md              # Recorded functional, auth, and isolation test evidence
├── frontend/
│   └── index.html                   # Single-page UI with Cognito login & XSS-safe rendering
├── iam/
│   ├── permissions-policy.json      # Least-privilege DynamoDB & CloudWatch policy
│   └── trust-policy.json            # Lambda execution trust policy
└── README.md
```

---

## Testing & Verification

- **Automated Local Suite:** `python backend/local_test.py` executes **14 test cases** covering anonymous rejection (`401`), validation errors (`400`), CRUD lifecycle, status filtering, and cross-user isolation (`404` on cross-tenant GET/PUT/DELETE).
- **Live End-to-End Verification:** Verified via the live CloudFront SPA, including Cognito login, full CRUD operations, status filtering, XSS payload safety (`<b>test</b>` rendered literally), and CloudWatch audit log output from DynamoDB Streams.
- Detailed test records are documented in [`docs/test-results.md`](docs/test-results.md).

---

## Screenshots

All screenshots use synthetic data only.

**Sign in (Cognito)**

![Sign in](docs/screenshots/00-sign-in.png)

**Customer list**

![Customer list](docs/screenshots/01-customer-list.png)

**Create a customer**

![Create customer](docs/screenshots/02-create-customer.png)

**Filter by status (GSI)**

![Status filter](docs/screenshots/03-status-filter.png)

**Audit trail in CloudWatch Logs (DynamoDB Stream)**

![Audit log](docs/screenshots/04-audit-log.png)

## Deployment

### 1. Deploy Frontend (S3 + CloudFront)

```bash
aws s3 cp frontend/index.html "s3://customer-records-ui-<ACCOUNT_ID>-use1/index.html" \
  --content-type "text/html" --cache-control "no-cache" --region us-east-1

aws cloudfront create-invalidation --distribution-id <DISTRIBUTION_ID> --paths "/*"
```

### 2. Deploy Backend CRUD Lambda

```bash
# PowerShell
Compress-Archive -Path backend\app.py -DestinationPath lambda_deploy.zip -Force
aws lambda update-function-code --function-name customer-records-api \
  --zip-file fileb://lambda_deploy.zip --region us-east-1
Remove-Item lambda_deploy.zip
```

### 3. Deploy Audit Stream Lambda

```bash
# PowerShell
Compress-Archive -Path backend\audit.py -DestinationPath audit_deploy.zip -Force
aws lambda update-function-code --function-name customer-records-audit \
  --zip-file fileb://audit_deploy.zip --region us-east-1
Remove-Item audit_deploy.zip
```

---

## Cost Optimization & Production Roadmap

This architecture is 100% serverless and scales to zero when idle:
- **DynamoDB (`PAY_PER_REQUEST`)**, **Lambda**, **API Gateway**, **Cognito**, **S3**, and **CloudFront** operate within AWS Free Tier / negligible pay-per-request cost for demo workloads.
- **Tracing:** AWS X-Ray active tracing is enabled on the API Gateway `prod` stage and on `customer-records-api`. The audit Lambda is not traced. The API Lambda role has the AWS managed policy `AWSXRayDaemonWriteAccess`, which grants X-Ray write permissions on `Resource: "*"`.
- **Optional Enterprise Add-ons (Deferred for Cost Optimization):** **AWS WAF** (~$5/month + $1/rule) and **API Gateway Response Caching** (billed hourly by cache size) incur hourly fixed charges even with zero traffic. For a production rollout, adding WAF (OWASP Managed Rules + Rate Limiting), API Gateway Usage Plans, and CloudFront fronting the API endpoint are recommended next steps.

