import json


def lambda_handler(event, context):
    for record in event.get("Records", []):
        action = record.get("eventName")
        db = record.get("dynamodb", {})
        keys = db.get("Keys", {})
        old_img = db.get("OldImage", {})
        new_img = db.get("NewImage", {})

        pk = keys.get("PK", {}).get("S", "")
        sk = keys.get("SK", {}).get("S", "")

        audit_entry = {
            "auditEvent": action,
            "userId": pk.removeprefix("USER#"),
            "customerId": sk.removeprefix("CUSTOMER#"),
            "customerName": new_img.get("CustomerName", old_img.get("CustomerName", {})).get("S"),
            "oldStatus": old_img.get("Status", {}).get("S"),
            "newStatus": new_img.get("Status", {}).get("S"),
        }
        print(json.dumps(audit_entry))

    return {"processed": len(event.get("Records", []))}