from app.workers.lambda_runner import run_scheduled_batch


def handler(event, context):
    return run_scheduled_batch(context)
