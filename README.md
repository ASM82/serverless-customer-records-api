# Serverless Customer Records (Mini-CRM)

A full-stack serverless CRM built on AWS with per-user data isolation.

## Architecture Flow
Browser (CloudFront + S3) -> Cognito (Sign In / JWT) -> API Gateway (REST + Authorizer) -> Lambda (Python) -> DynamoDB

## AWS Resources (us-east-1)
- **Frontend Hosting:** S3 Bucket `customer-records-ui-932617936533-use1` (private)
- **CDN & HTTPS:** CloudFront Distribution `E24J1Z7FQS2C2P` (`https://d2s5tmvytu79c5.cloudfront.net`) connected via OAC `E1QC0HVB69UOIX`
- **Authentication:** Cognito User Pool `us-east-1_s8IWSlFKE` / App Client `1hrec56ia6u4pqualg9ouac2c7` (`USER_PASSWORD_AUTH`)
- **API:** API Gateway REST API `ut6mep13vh` — Stage `prod` (`https://ut6mep13vh.execute-api.us-east-1.amazonaws.com/prod`)
- **Backend Compute:** Lambda `customer-records-api` (`python3.14`, handler `app.lambda_handler`, `AWS_PROXY` integration)
- **Database:** DynamoDB (`PK = USER#{sub}`, `SK = CUSTOMER#{id}`, GSI `StatusIndex`)

## Project Structure
- `frontend/index.html` — Single-page UI with Cognito login and full CRUD operations.
- `backend/app.py` — Lambda handler (validation, auth claims extraction, DynamoDB CRUD, CORS headers).
- `backend/local_test.py` — Local tests and sample event JSON files.

## Endpoints
- `GET /customers` (optional `?status=LEAD|ACTIVE|INACTIVE`)
- `POST /customers`
- `GET /customers/{customerId}`
- `PUT /customers/{customerId}`
- `DELETE /customers/{customerId}`

## Deployment Steps

### 1. Deploy Frontend

    aws s3 cp frontend\index.html "s3://customer-records-ui-932617936533-use1/index.html" --content-type "text/html" --cache-control "no-cache" --region us-east-1
    aws cloudfront create-invalidation --distribution-id E24J1Z7FQS2C2P --paths "/*"

### 2. Deploy Backend Lambda

    Compress-Archive -Path backend\app.py -DestinationPath lambda_deploy.zip -Force
    aws lambda update-function-code --function-name customer-records-api --zip-file fileb://lambda_deploy.zip --region us-east-1
    Remove-Item lambda_deploy.zip

## Notes
- CORS is configured in two places: API Gateway (`OPTIONS` + `GatewayResponses` for 4xx/5xx) and `backend/app.py` `response()` headers (required for `AWS_PROXY` responses).
