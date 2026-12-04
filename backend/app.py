import json
import os
import uuid
from datetime import datetime, timezone

ALLOWED_FIELDS = {"CustomerName", "ContactPerson", "Email", "City", "Status"}
VALID_STATUSES = {"LEAD", "ACTIVE", "INACTIVE"}
RETURNED_FIELDS = ["CustomerID", "CustomerName", "ContactPerson", "Email", "City", "Status", "CreatedAt", "UpdatedAt"]


def get_table():
    import boto3  # imported here so local tests work without boto3

    return boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def query_customers(user_id, status=None):
    """Return the customers of ONE user. Optionally only those with a given status."""
    from boto3.dynamodb.conditions import Key

    table = get_table()
    if status is None:
        result = table.query(
            KeyConditionExpression=Key("PK").eq(f"USER#{user_id}") & Key("SK").begins_with("CUSTOMER#")
        )
    else:
        result = table.query(
            IndexName="StatusIndex",
            KeyConditionExpression=Key("GSI1PK").eq(f"USER#{user_id}#STATUS#{status}"),
        )
    return result["Items"]


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def create_customer(user_id, event):
    try:
        data = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return response(400, {"message": "Body must be valid JSON"})

    if not isinstance(data, dict) or set(data) != ALLOWED_FIELDS:
        return response(400, {"message": "Body must contain exactly: " + ", ".join(sorted(ALLOWED_FIELDS))})

    if any(not isinstance(v, str) or not v.strip() for v in data.values()):
        return response(400, {"message": "All fields must be non-empty text"})

    if data["Status"] not in VALID_STATUSES:
        return response(400, {"message": "Status must be LEAD, ACTIVE or INACTIVE"})

    # Keys are built by the code, never taken from the request.
    customer_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    item = {
        "PK": f"USER#{user_id}",
        "SK": f"CUSTOMER#{customer_id}",
        "GSI1PK": f"USER#{user_id}#STATUS#{data['Status']}",
        "GSI1SK": f"CUSTOMER#{customer_id}",
        "CustomerID": customer_id,
        "CustomerName": data["CustomerName"].strip(),
        "ContactPerson": data["ContactPerson"].strip(),
        "Email": data["Email"].strip(),
        "City": data["City"].strip(),
        "Status": data["Status"],
        "CreatedAt": now,
        "UpdatedAt": now,
    }
    get_table().put_item(Item=item)
    return response(201, {"message": "Customer created", "CustomerID": customer_id})


def list_customers(user_id, event):
    params = event.get("queryStringParameters") or {}
    status = params.get("status")
    if status is not None and status not in VALID_STATUSES:
        return response(400, {"message": "status must be LEAD, ACTIVE or INACTIVE"})

    items = query_customers(user_id, status)
    customers = [{field: item[field] for field in RETURNED_FIELDS if field in item} for item in items]
    return response(200, {"customers": customers})


def lambda_handler(event, context):
    # Identity comes only from the verified token claims.
    try:
        user_id = event["requestContext"]["authorizer"]["claims"]["sub"]
    except (KeyError, TypeError):
        return response(401, {"message": "Unauthorized"})

    method = event.get("httpMethod")
    if method == "POST":
        return create_customer(user_id, event)
    if method == "GET":
        return list_customers(user_id, event)
    return response(405, {"message": "Method not allowed"})