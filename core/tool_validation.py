"""Validate contracts once, then validate an entire provider turn before dispatch."""
import inspect
import json
import re
import math
from jsonschema import Draft7Validator


def audit(tools, handlers, groups, risky):
    validators = {}
    for tool in tools:
        fn = tool["function"]
        name = fn["name"]
        if (tool["type"] != "function" or not re.fullmatch(r"[A-Za-z0-9_-]{1,64}", name)
                or name in validators or not callable(handlers.get(name))):
            raise ValueError(f"Invalid registration for {name}")
        schema = fn["parameters"]
        if schema.get("type") != "object" or not set(schema.get("required", [])) <= schema["properties"].keys():
            raise ValueError(f"Invalid object schema for {name}")
        schema["additionalProperties"] = False
        Draft7Validator.check_schema(schema)
        signature = inspect.signature(handlers[name])
        for keys in (schema.get("required", []), schema["properties"]):
            signature.bind(**dict.fromkeys(keys))
        validators[name] = Draft7Validator(schema)
    if set(validators) != set(handlers) or set.union(*groups.values()) != set(handlers) or not risky <= handlers.keys():
        raise ValueError("Tool policies and registrations disagree")
    return validators


def parse_calls(calls, allowed, validators, seen):
    parsed = []
    for call in calls:
        name = call.function.name
        if (getattr(call, "type", "function") != "function" or not isinstance(call.id, str)
                or not call.id.strip() or call.id in seen or name not in allowed):
            raise ValueError("Invalid or unavailable tool call")
        if not isinstance(call.function.arguments, str):
            raise ValueError("Expected encoded JSON arguments")
        args = json.loads(call.function.arguments, parse_constant=reject_constant,
                          parse_float=finite_float, object_pairs_hook=unique_object)
        validators[name].validate(args)
        seen.add(call.id)
        parsed.append((call, name, args))
    return parsed


def finite_float(value):
    number = float(value)
    if not math.isfinite(number):
        raise ValueError("Out-of-range argument")
    return number


def unique_object(pairs):
    result = dict(pairs)
    if len(result) != len(pairs):
        raise ValueError("Duplicate argument")
    return result


def reject_constant(value):
    raise ValueError("Non-finite JSON number")
