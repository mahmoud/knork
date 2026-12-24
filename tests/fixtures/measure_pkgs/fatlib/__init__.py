"""Stands in for a heavy upstream: importing it pulls in more of the standard library."""
import decimal
import email
import json


def dumps(value) -> str:
    return json.dumps(value)
