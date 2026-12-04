import json

import app


class FakeTable:
    """Pretends to be DynamoDB so we can test without touching AWS."""

    def __init__(self):
        self.items = []

    def put_item(self, Item):
        self.items.append(Item)


fake = FakeTable()
app.get_table = lambda: fake


def fake_query_customers(user_id, status=None):
    # Same rule DynamoDB applies: only items under THIS user's key.
    items = [i for i in fake.items if i["PK"] == f"USER#{user_id}"]
    if status is not None:
        items = [i for i in items if i["GSI1PK"] == f"USER#{user_id}#STATUS#{status}"]
    return items


app.query_customers = fake_query_customers


def make_event(method, sub="ahmad-sub", body=None, query=None):
    return {
        "httpMethod": method,
        "requestContext": {"authorizer": {"claims": {"sub": sub}}},
        "body": json.dumps(body) if body is not None else None,
        "queryStringParameters": query,
    }


def customer(name, status):
    return {"CustomerName": name, "ContactPerson": "Test Person", "Email": "test@example.com", "City": "Riyadh", "Status": status}


def names(result):
    return sorted(c["CustomerName"] for c in json.loads(result["body"])["customers"])


# Ahmad creates 2 customers, Sara creates 1.
app.lambda_handler(make_event("POST", "ahmad-sub", customer("Ahmad Co 1", "LEAD")), None)
app.lambda_handler(make_event("POST", "ahmad-sub", customer("Ahmad Co 2", "ACTIVE")), None)
app.lambda_handler(make_event("POST", "sara-sub", customer("Sara Co 1", "ACTIVE")), None)

ahmad = app.lambda_handler(make_event("GET", "ahmad-sub"), None)
sara = app.lambda_handler(make_event("GET", "sara-sub"), None)
print("1 Ahmad list    ->", ahmad["statusCode"], names(ahmad), "(expect 200, Ahmad Co 1 + 2)")
print("2 Sara list     ->", sara["statusCode"], names(sara), "(expect 200, Sara Co 1 only)")

active = app.lambda_handler(make_event("GET", "ahmad-sub", query={"status": "ACTIVE"}), None)
print("3 Ahmad ACTIVE  ->", active["statusCode"], names(active), "(expect Ahmad Co 2 only)")

# Ahmad tries to see Sara's data by sending her name in the request.
sneaky = app.lambda_handler(make_event("GET", "ahmad-sub", query={"user": "sara-sub"}), None)
print("4 sneaky user   ->", sneaky["statusCode"], names(sneaky), "(expect Ahmad's only, never Sara's)")

print("5 bad status    ->", app.lambda_handler(make_event("GET", "ahmad-sub", query={"status": "VIP"}), None)["statusCode"], "(expect 400)")
print("6 no claims     ->", app.lambda_handler({"httpMethod": "GET"}, None)["statusCode"], "(expect 401)")
print("7 DELETE        ->", app.lambda_handler(make_event("DELETE"), None)["statusCode"], "(expect 405)")