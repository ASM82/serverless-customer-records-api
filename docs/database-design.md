# Database Design

Status: Created in us-east-1. Create, list, get, update, delete and the StatusIndex query were tested through direct Lambda invocation.

## Table: CustomerRecords

| Key | Type | Value |
|-----|------|-------|
| PK (partition key) | String | USER#<sub> |
| SK (sort key) | String | CUSTOMER#<CustomerID> |

Capacity mode: On-demand.

## Global Secondary Index: StatusIndex

| Key | Type | Value |
|-----|------|-------|
| GSI1PK (partition key) | String | USER#<sub>#STATUS#<Status> |
| GSI1SK (sort key) | String | CUSTOMER#<CustomerID> |

Projection: All attributes. GSI reads are eventually consistent.

## Attributes

| Attribute | Set by |
|-----------|--------|
| CustomerID | Application |
| CustomerName | User |
| ContactPerson | User |
| Email | User |
| City | User |
| Status (LEAD, ACTIVE, INACTIVE) | User |
| CreatedAt | Application |
| UpdatedAt | Application |

## Access Patterns

| Access pattern | Operation |
|----------------|-----------|
| Create a customer | PutItem |
| List my customers | Query on the table by PK |
| Get one customer | GetItem |
| Update a customer | UpdateItem |
| Delete a customer | DeleteItem |
| List my customers by status | Query on StatusIndex |

## Security Rules

- The user identity (sub) comes only from the verified token claims, never from the request.
- The application builds PK and GSI1PK from that identity.
- When Status changes, the application updates GSI1PK in the same operation.