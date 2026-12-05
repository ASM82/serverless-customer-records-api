import json
import os
import uuid
from datetime import datetime, timezone

ALLOWED_FIELDS = {"CustomerName", "ContactPerson", "Email", "City", "Status"}
VALID_STATUSES = {"LEAD", "ACTIVE", "INACTIVE"}
RETURNED_FIELDS = ["CustomerID", "CustomerName", "ContactPerson", "Email", "City", "Status", "CreatedAt", "UpdatedAt"]


# ---------- Database access (the only place that talks to DynamoDB) ----------

def get_table():
    import boto3  # imported here so local tests work without boto3

    return boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])


def customer_key(user_id, customer_id):
    # The key is built from the verified user id + the customer id. Never from the request alone.
    return {"PK": f"USER#{user_id}", "SK": f"CUSTOMER#{customer_id}"}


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


def fetch_customer(user_id, customer_id):
    """Return the item, or None if this user has no such customer."""
    return get_table().get_item(Key=customer_key(user_id, customer_id)).get("Item")


def update_customer(user_id, customer_id, data, now):
    """Update the customer. Return False if this user has no such customer."""
    table = get_table()
    try:
        table.update_item(
            Key=customer_key(user_id, customer_id),
            UpdateExpression="SET #cn = :cn, #cp = :cp, #em = :em, #ci = :ci, #st = :st, GSI1PK = :g, UpdatedAt = :u",
            ConditionExpression="attribute_exists(PK)",
            ExpressionAttributeNames={
                "#cn": "CustomerName",
                "#cp": "ContactPerson",
                "#em": "Email",
                "#ci": "City",
                "#st": "Status",
            },
            ExpressionAttributeValues={
                ":cn": data["CustomerName"].strip(),
                ":cp": data["ContactPerson"].strip(),
                ":em": data["Email"].strip(),
                ":ci": data["City"].strip(),
                ":st": data["Status"],
                ":g": f"USER#{user_id}#STATUS#{data['Status']}",
                ":u": now,
            },
        )
        return True
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        return False


def remove_customer(user_id, customer_id):
    """Delete the customer. Return False if this user has no such customer."""
    table = get_table()
    try:
        table.delete_item(
            Key=customer_key(user_id, customer_id),
            ConditionExpression="attribute_exists(PK)",
        )
        return True
    except table.meta.client.exceptions.ConditionalCheckFailedException:
        return False


# ---------- Helpers ----------

def response(status_code, body):
    return {
        "statusCode": status_code,
        "headers": {
            "Content-Type": "application/json",
            "Access-Control-Allow-Origin": os.environ.get("ALLOWED_ORIGIN", "https://d2s5tmvytu79c5.cloudfront.net"),
            "Access-Control-Allow-Headers": "Content-Type,Authorization",
            "Access-Control-Allow-Methods": "GET,POST,PUT,DELETE,OPTIONS",
        },
        "body": json.dumps(body),
    }


def parse_customer_body(event):
    """Return (data, None) if the body is valid, or (None, error_response)."""
    try:
        data = json.loads(event.get("body") or "{}")
    except json.JSONDecodeError:
        return None, response(400, {"message": "Body must be valid JSON"})

    if not isinstance(data, dict) or set(data) != ALLOWED_FIELDS:
        return None, response(400, {"message": "Body must contain exactly: " + ", ".join(sorted(ALLOWED_FIELDS))})

    if any(not isinstance(v, str) or not v.strip() for v in data.values()):
        return None, response(400, {"message": "All fields must be non-empty text"})

    if data["Status"] not in VALID_STATUSES:
        return None, response(400, {"message": "Status must be LEAD, ACTIVE or INACTIVE"})

    return data, None


def valid_customer_id(value):
    try:
        uuid.UUID(value)
        return True
    except (ValueError, AttributeError, TypeError):
        return False


# ---------- Operations ----------

def create_customer(user_id, event):
    data, error = parse_customer_body(event)
    if error:
        return error

    customer_id = str(uuid.uuid4())
    now = datetime.now(timezone.utc).isoformat()
    item = {
        **customer_key(user_id, customer_id),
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


def get_customer(user_id, customer_id):
    item = fetch_customer(user_id, customer_id)
    if item is None:
        return response(404, {"message": "Customer not found"})
    return response(200, {field: item[field] for field in RETURNED_FIELDS if field in item})


def edit_customer(user_id, customer_id, event):
    data, error = parse_customer_body(event)
    if error:
        return error
    now = datetime.now(timezone.utc).isoformat()
    if not update_customer(user_id, customer_id, data, now):
        return response(404, {"message": "Customer not found"})
    return response(200, {"message": "Customer updated", "CustomerID": customer_id})


def delete_customer(user_id, customer_id):
    if not remove_customer(user_id, customer_id):
        return response(404, {"message": "Customer not found"})
    return response(200, {"message": "Customer deleted", "CustomerID": customer_id})


# ---------- Entry point ----------

def lambda_handler(event, context):
    # Identity comes only from the verified token claims.
    try:
        user_id = event["requestContext"]["authorizer"]["claims"]["sub"]
    except (KeyError, TypeError):
        return response(401, {"message": "Unauthorized"})

    method = event.get("httpMethod")
    customer_id = (event.get("pathParameters") or {}).get("customerId")

    if customer_id is None:
        if method == "POST":
            return create_customer(user_id, event)
        if method == "GET":
            return list_customers(user_id, event)
        return response(405, {"message": "Method not allowed"})

    if not valid_customer_id(customer_id):
        return response(400, {"message": "customerId is not valid"})

    if method == "GET":
        return get_customer(user_id, customer_id)
    if method == "PUT":
        return edit_customer(user_id, customer_id, event)
    if method == "DELETE":
        return delete_customer(user_id, customer_id)
    return response(405, {"message": "Method not allowed"})