import json
import os
import uuid
from datetime import datetime, timezone

ALLOWED_FIELDS = {"CustomerName", "ContactPerson", "Email", "City", "Status"}
VALID_STATUSES = {"LEAD", "ACTIVE", "INACTIVE"}


def get_table():
    import boto3  # imported here so local tests work without boto3

    return boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {"Content-Type": "application/json"},
        "body": json.dumps(body),
    }


def lambda_handler(event, context):
    # 1. Identity comes only from the verified token claims.
    try:
        user_id = event["requestContext"]["authorizer"]["claims"]["sub"]
    except (KeyError, TypeError):
        return response(401, {"message": "Unauthorized"})

    # 2. Read and validate the request body.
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

    # 3. Build the item. Keys are built by the code, never taken from the request.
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

    # 4. Save it.
    get_table().put_item(Item=item)
    return response(201, {"message": "Customer created", "CustomerID": customer_id})