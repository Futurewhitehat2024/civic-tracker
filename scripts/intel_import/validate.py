"""Validator for the Intel import schemas. Covers the keywords those schemas use."""

from __future__ import annotations

import json
import re
from pathlib import Path

_ROOT = Path(__file__).resolve().parents[2] / "content" / "intel" / "schemas"


class SchemaError(ValueError):
    def __init__(self, path: str, message: str) -> None:
        self.path = path
        super().__init__(f"{path}: {message}")


def schema_path(name: str, root: Path | None = None) -> Path:
    return (root or _ROOT) / f"{name}.schema.json"


def load_schema(name: str, root: Path | None = None) -> dict:
    path = schema_path(name, root)
    return json.loads(path.read_text(encoding="utf-8"))


def validate_named(document: object, name: str, root: Path | None = None) -> None:
    validate_document(document, load_schema(name, root))


def validate_document(instance: object, schema: dict, path: str = "$") -> None:
    if "const" in schema and instance != schema["const"]:
        raise SchemaError(path, f"expected {schema['const']!r}")
    if "enum" in schema and instance not in schema["enum"]:
        raise SchemaError(path, f"value {instance!r} is not one of {schema['enum']}")
    expected = schema.get("type")
    if expected is not None and not _type_ok(instance, expected):
        raise SchemaError(path, f"expected type {expected}, got {_describe(instance)}")
    if isinstance(instance, str):
        if "minLength" in schema and len(instance) < schema["minLength"]:
            raise SchemaError(path, "string is too short")
        pattern = schema.get("pattern")
        if pattern is not None and re_fullmatch(pattern, instance) is None:
            raise SchemaError(path, f"does not match {pattern}")
    if isinstance(instance, (int, float)) and not isinstance(instance, bool):
        if "minimum" in schema and instance < schema["minimum"]:
            raise SchemaError(path, f"below minimum {schema['minimum']}")
        if "maximum" in schema and instance > schema["maximum"]:
            raise SchemaError(path, f"above maximum {schema['maximum']}")
    if isinstance(instance, list) and "items" in schema:
        if "minItems" in schema and len(instance) < schema["minItems"]:
            raise SchemaError(path, "array is too short")
        for index, item in enumerate(instance):
            validate_document(item, schema["items"], f"{path}[{index}]")
    if isinstance(instance, dict):
        required = schema.get("required", [])
        for key in required:
            if key not in instance:
                raise SchemaError(path, f"missing required field {key}")
        properties = schema.get("properties", {})
        additional = schema.get("additionalProperties", True)
        for key, value in instance.items():
            if key in properties:
                validate_document(value, properties[key], f"{path}.{key}")
            elif additional is False:
                raise SchemaError(path, f"unexpected field {key}")


def re_fullmatch(pattern: str, value: str) -> re.Match[str] | None:
    return re.fullmatch(pattern, value)


def _type_ok(instance: object, expected: str | list) -> bool:
    names = expected if isinstance(expected, list) else [expected]
    return any(_one_type(instance, name) for name in names)


def _one_type(instance: object, name: str) -> bool:
    if name == "object":
        return isinstance(instance, dict)
    if name == "array":
        return isinstance(instance, list)
    if name == "string":
        return isinstance(instance, str)
    if name == "integer":
        return isinstance(instance, int) and not isinstance(instance, bool)
    if name == "number":
        return isinstance(instance, (int, float)) and not isinstance(instance, bool)
    if name == "boolean":
        return isinstance(instance, bool)
    if name == "null":
        return instance is None
    raise SchemaError("schema", f"unsupported type keyword {name}")


def _describe(instance: object) -> str:
    if instance is None:
        return "null"
    if isinstance(instance, bool):
        return "boolean"
    return type(instance).__name__
