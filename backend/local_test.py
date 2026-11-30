from app import lambda_handler

logged_in_event = {
    "requestContext": {"authorizer": {"claims": {"sub": "abc123"}}}
}

anonymous_event = {"body": '{"userId": "abc123"}'}

print(lambda_handler(logged_in_event, None))
print(lambda_handler(anonymous_event, None))