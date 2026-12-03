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


def make_event(body, sub="abc123"):
    return {
        "requestContext": {"authorizer": {"claims": {"sub": sub}}},
        "body": json.dumps(body),
    }


good = {
    "CustomerName": "Example Trading Co.",
    "ContactPerson": "Sara Test",
    "Email": "sara@example.com",
    "City": "Riyadh",
    "Status": "LEAD",
}

print("1 valid       ->", app.lambda_handler(make_event(good), None)["statusCode"], "(expect 201)")
print("2 no claims   ->", app.lambda_handler({"body": json.dumps(good)}, None)["statusCode"], "(expect 401)")
print("3 bad status  ->", app.lambda_handler(make_event({**good, "Status": "VIP"}), None)["statusCode"], "(expect 400)")
print("4 extra field ->", app.lambda_handler(make_event({**good, "PK": "USER#sara"}), None)["statusCode"], "(expect 400)")
print("5 missing     ->", app.lambda_handler(make_event({"CustomerName": "X"}), None)["statusCode"], "(expect 400)")

print("saved items:", len(fake.items), "(expect 1)")
print("PK:", fake.items[0]["PK"], "| GSI1PK:", fake.items[0]["GSI1PK"])