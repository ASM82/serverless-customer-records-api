import json

import app


class FakeTable:
    """Pretends to be DynamoDB so we can test without touching AWS."""

    def __init__(self):
        self.items = []

    def put_item(self, Item):
        self.items.append(Item)

    def find(self, key):
        for item in self.items:
            if item["PK"] == key["PK"] and item["SK"] == key["SK"]:
                return item
        return None


fake = FakeTable()
app.get_table = lambda: fake


def fake_query_customers(user_id, status=None):
    items = [i for i in fake.items if i["PK"] == f"USER#{user_id}"]
    if status is not None:
        items = [i for i in items if i["GSI1PK"] == f"USER#{user_id}#STATUS#{status}"]
    return items


def fake_fetch_customer(user_id, customer_id):
    return fake.find(app.customer_key(user_id, customer_id))


def fake_update_customer(user_id, customer_id, data, now):
    item = fake.find(app.customer_key(user_id, customer_id))
    if item is None:
        return False
    item.update(data)
    item["GSI1PK"] = f"USER#{user_id}#STATUS#{data['Status']}"
    item["UpdatedAt"] = now
    return True


def fake_remove_customer(user_id, customer_id):
    item = fake.find(app.customer_key(user_id, customer_id))
    if item is None:
        return False
    fake.items.remove(item)
    return True


app.query_customers = fake_query_customers
app.fetch_customer = fake_fetch_customer
app.update_customer = fake_update_customer
app.remove_customer = fake_remove_customer


def make_event(method, sub, body=None, query=None, customer_id=None):
    return {
        "httpMethod": method,
        "requestContext": {"authorizer": {"claims": {"sub": sub}}},
        "body": json.dumps(body) if body is not None else None,
        "queryStringParameters": query,
        "pathParameters": {"customerId": customer_id} if customer_id else None,
    }


def customer(name, status):
    return {"CustomerName": name, "ContactPerson": "Test Person", "Email": "test@example.com", "City": "Riyadh", "Status": status}


def call(method, sub, **kwargs):
    return app.lambda_handler(make_event(method, sub, **kwargs), None)


def names(result):
    return sorted(c["CustomerName"] for c in json.loads(result["body"])["customers"])


created = call("POST", "ahmad-sub", body=customer("Ahmad Co", "LEAD"))
ahmad_cid = json.loads(created["body"])["CustomerID"]
print("1 create             ->", created["statusCode"], "(expect 201)")
print("2 get own            ->", call("GET", "ahmad-sub", customer_id=ahmad_cid)["statusCode"], "(expect 200)")
print("3 Sara gets Ahmad's  ->", call("GET", "sara-sub", customer_id=ahmad_cid)["statusCode"], "(expect 404)")
print("4 Sara edits Ahmad's ->", call("PUT", "sara-sub", customer_id=ahmad_cid, body=customer("Hacked", "ACTIVE"))["statusCode"], "(expect 404)")
print("5 Sara deletes it    ->", call("DELETE", "sara-sub", customer_id=ahmad_cid)["statusCode"], "(expect 404)")
print("6 still untouched    ->", names(call("GET", "ahmad-sub")), "(expect ['Ahmad Co'])")

print("7 Ahmad edits own    ->", call("PUT", "ahmad-sub", customer_id=ahmad_cid, body=customer("Ahmad Co v2", "ACTIVE"))["statusCode"], "(expect 200)")
print("8 ACTIVE filter      ->", names(call("GET", "ahmad-sub", query={"status": "ACTIVE"})), "(expect ['Ahmad Co v2'])")
print("9 LEAD filter        ->", names(call("GET", "ahmad-sub", query={"status": "LEAD"})), "(expect [])")

print("10 bad body on edit  ->", call("PUT", "ahmad-sub", customer_id=ahmad_cid, body={"City": "X"})["statusCode"], "(expect 400)")
print("11 bad customerId    ->", call("GET", "ahmad-sub", customer_id="not-a-uuid")["statusCode"], "(expect 400)")
print("12 Ahmad deletes own ->", call("DELETE", "ahmad-sub", customer_id=ahmad_cid)["statusCode"], "(expect 200)")
print("13 delete again      ->", call("DELETE", "ahmad-sub", customer_id=ahmad_cid)["statusCode"], "(expect 404)")
print("14 no claims         ->", app.lambda_handler({"httpMethod": "GET"}, None)["statusCode"], "(expect 401)")