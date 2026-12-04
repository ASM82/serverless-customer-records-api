# Serverless Customer Records API

A serverless REST API on AWS for managing customer records. This is my AWS Solutions Architect - Associate graduation project.

## Status

In progress. Tested on AWS by invoking the Lambda function directly with simulated identity claims: the DynamoDB table with StatusIndex, the IAM execution role, and a Lambda function that supports create, list (with status filter), get, update and delete of customer records, with per-user data isolation. Not built yet: API Gateway, Cognito authentication, WAF, X-Ray and a frontend.

## Planned AWS Services

- Amazon API Gateway
- Amazon Cognito
- AWS Lambda (Python)
- Amazon DynamoDB
- AWS WAF
- AWS X-Ray
- Amazon CloudFront
- Amazon S3

All data used in this project is synthetic.