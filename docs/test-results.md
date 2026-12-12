# Test Results

Date: 2026-12-04. Environment: AWS us-east-1, API Gateway stage `prod`, two synthetic Cognito users (user1 and user2) with real ID tokens. All data is synthetic. Tokens are not recorded here.

## Isolation and authentication tests (through API Gateway)

| # | Test | Expected | Result |
|---|------|----------|--------|
| 1 | GET /customers without a token | 401 | 401 |
| 2 | GET /customers with user1 token | 200 | 200 |
| 3 | user1 and user2 each POST a customer | 201 | 201 |
| 4 | user1 lists customers | Only user1's customer | Only user1's customer |
| 5 | user2 lists customers | Only user2's customer | Only user2's customer |
| 6 | user2 GET user1's customer by ID | 404 | 404 |
| 7 | user2 PUT user1's customer by ID | 404 | 404 |
| 8 | user2 DELETE user1's customer by ID | 404 | 404 |
| 9 | user1 GET own customer after tests 6-8 | 200, data unchanged | 200, data unchanged |
| 10 | Made-up token | 401 | 401 |
| 11 | Real token with modified end | Rejected | 403 (rejected) |

## Earlier tests (direct Lambda invocation with simulated claims)

Create, list, list by status (StatusIndex), get, update and delete were tested on the real DynamoDB table. Requests from a different user for another user's customer returned 404. These tests do not cover token verification.

## Live SPA & DynamoDB Stream Audit Verification (2026-12-05)

Tested end-to-end through the live CloudFront URL (`https://d2s5tmvytu79c5.cloudfront.net`):

| # | Test Case | Expected | Actual |
|---|-----------|----------|--------|
| 1 | Sign in via Cognito and load customer list | 200 OK, list rendered | 200 OK, records loaded |
| 2 | Submit create form with empty required field | Blocked by frontend validation | Blocked before API call |
| 3 | Create customer with `CustomerName = <b>test</b>` (XSS check) | Stored (201) and rendered literally as `<b>test</b>` via `textContent` | Rendered literally with angle brackets; no HTML execution |
| 4 | Delete the `test` record from the UI and inspect `/aws/lambda/customer-records-audit` logs | 200 OK and JSON `REMOVE` audit entry in CloudWatch | Verified (`"auditEvent": "REMOVE"`, `"customerName": "test"`, `"oldStatus": "LEAD"`, `"newStatus": null`) |

| 5 | Open CloudWatch Traces (X-Ray) after using the UI on 2026-12-12 | Traces for the API Gateway `prod` stage and `customer-records-api` | 12 traces retrieved, all status OK, nodes: API Gateway stage and Lambda `customer-records-api` |

## Not tested yet

AWS WAF, expired token behaviour, and direct API negative validation payloads (invalid JSON, unexpected fields, invalid status values).
