"""Visit counter behind CloudFront at GET /api/visits.

One DynamoDB table holds two kinds of item:

  pk = "total"        the running count
  pk = "v#<digest>"   one marker per visitor per UTC day, removed by TTL

A visitor is counted once per day. The digest is SHA-256 over the date, a
secret salt, the IP address and the user agent, so the table never holds an
IP address and yesterday's markers can't be matched to today's.
"""
from __future__ import annotations

import hashlib
import json
import os
import re
import time
from datetime import datetime, timezone

TOTAL_KEY = "total"
MARKER_TTL_SECONDS = 48 * 3600
BOT_PATTERN = re.compile(
    r"bot|crawl|spider|slurp|preview|monitor|curl|wget|python-requests|headless|lighthouse",
    re.IGNORECASE,
)

_table = None


def get_table():
    global _table
    if _table is None:
        import boto3  # in the Lambda runtime; imported lazily so tests need no AWS SDK

        _table = boto3.resource("dynamodb").Table(os.environ["TABLE_NAME"])
    return _table


def client_ip(headers: dict) -> str:
    # CloudFront-Viewer-Address is "ip:port" (IPv6 has more colons, the port is last).
    viewer = headers.get("cloudfront-viewer-address", "")
    if viewer:
        return viewer.rsplit(":", 1)[0]
    forwarded = headers.get("x-forwarded-for", "")
    return forwarded.split(",")[0].strip()


def visitor_digest(ip: str, user_agent: str, day: str, salt: str) -> str:
    raw = "\n".join((day, salt, ip, user_agent)).encode("utf-8")
    return hashlib.sha256(raw).hexdigest()


def is_countable(ip: str, user_agent: str) -> bool:
    return bool(ip) and bool(user_agent) and not BOT_PATTERN.search(user_agent)


def register_visit(table, digest: str, now: int) -> bool:
    """Write today's marker. True if this visitor hadn't been seen today."""
    from_conditional = getattr(
        getattr(getattr(table, "meta", None), "client", None), "exceptions", None
    )
    conditional_error = getattr(from_conditional, "ConditionalCheckFailedException", None)
    try:
        table.put_item(
            Item={"pk": f"v#{digest}", "expires_at": now + MARKER_TTL_SECONDS},
            ConditionExpression="attribute_not_exists(pk)",
        )
        return True
    except Exception as err:  # narrowed just below
        if conditional_error and isinstance(err, conditional_error):
            return False
        if type(err).__name__ == "ConditionalCheckFailedException":
            return False
        raise


def increment_total(table) -> int:
    result = table.update_item(
        Key={"pk": TOTAL_KEY},
        UpdateExpression="ADD visits :one",
        ExpressionAttributeValues={":one": 1},
        ReturnValues="UPDATED_NEW",
    )
    return int(result["Attributes"]["visits"])


def read_total(table) -> int:
    item = table.get_item(Key={"pk": TOTAL_KEY}).get("Item") or {}
    return int(item.get("visits", 0))


def respond(status: int, body: dict) -> dict:
    return {
        "statusCode": status,
        "headers": {
            "content-type": "application/json; charset=utf-8",
            "cache-control": "no-store",
        },
        "body": json.dumps(body),
    }


def handler(event, context):
    http = (event.get("requestContext") or {}).get("http") or {}
    if http.get("method", "GET") != "GET":
        return respond(405, {"error": "method not allowed"})

    headers = {k.lower(): v for k, v in (event.get("headers") or {}).items()}
    ip = client_ip(headers)
    user_agent = headers.get("user-agent", "")
    table = get_table()

    if is_countable(ip, user_agent):
        now = int(time.time())
        day = datetime.fromtimestamp(now, tz=timezone.utc).strftime("%Y-%m-%d")
        digest = visitor_digest(ip, user_agent, day, os.environ["HASH_SALT"])
        if register_visit(table, digest, now):
            return respond(200, {"visits": increment_total(table)})

    return respond(200, {"visits": read_total(table)})
