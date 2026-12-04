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

## Not tested yet

AWS WAF, X-Ray tracing, expired token behaviour, and input-validation tests through the API (invalid JSON, missing fields, invalid status).