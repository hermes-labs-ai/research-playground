#!/usr/bin/env python3
"""Measure two Agent Skills frontmatter types in the pinned GitSkills sample."""

import argparse
from collections import Counter
from contextlib import closing
from decimal import Decimal, InvalidOperation
import hashlib
from io import BytesIO
import json
from pathlib import Path
import re
import shutil
import sqlite3
import stat
import sys
import tempfile
from zipfile import ZipFile

import yaml
from yaml.events import (
    AliasEvent, DocumentStartEvent, MappingEndEvent, MappingStartEvent,
    ScalarEvent, SequenceEndEvent, SequenceStartEvent,
)
from yaml.nodes import MappingNode, ScalarNode, SequenceNode

COMMIT = "fff3df93beeee51a5444450891751f143e38da3e"
BLOB = "b2c5b19033285d2361a20df94d36e3eb922b6a1a"
SHA256 = "28a83ce750abde8fb904bc23191cb877a3645a1600eb326069fb2c18e7246fe8"
ZIP_SIZE = 86_721_947
DB_MEMBER = "agent_skills_sample.db"
DB_SIZE = 290_955_264
MAX_PREFIX = 16_384
MAX_DEPTH = 32
MAX_NODES = 2_048
TAG = "tag:yaml.org,2002:"
STR, MAP, SEQ = (TAG + value for value in ("str", "map", "seq"))

# YAML 1.2.2 Core resolution, with first match winning and string as the fallback.
SCALARS = {
    TAG + "null": re.compile(r"(?:null|Null|NULL|~|)\Z"),
    TAG + "bool": re.compile(r"(?:true|True|TRUE|false|False|FALSE)\Z"),
    TAG + "int": re.compile(r"(?:[-+]?[0-9]+|0o[0-7]+|0x[0-9a-fA-F]+)\Z"),
    TAG + "float": re.compile(
        r"(?:[-+]?(?:\.[0-9]+|[0-9]+(?:\.[0-9]*)?)(?:[eE][-+]?[0-9]+)?"
        r"|[-+]?\.(?:inf|Inf|INF)|\.(?:nan|NaN|NAN))\Z"
    ),
}


class CoreLoader(yaml.SafeLoader):
    yaml_implicit_resolvers = {}


for tag, pattern in SCALARS.items():
    CoreLoader.add_implicit_resolver(tag, pattern, None)


class Excluded(Exception):
    """A classification with no corpus-derived error text."""


def isolate_frontmatter(prefix, total_bytes):
    """Return only bytes before the first exact closing delimiter."""
    if prefix is None:
        raise Excluded("no_verified_content")
    offset = 3 if prefix.startswith(b"\xef\xbb\xbf") else 0
    opening_end = prefix.find(b"\n", offset)
    if opening_end == -1 or prefix[offset:opening_end].removesuffix(b"\r") != b"---":
        raise Excluded("no_exact_opening")
    start = line_start = opening_end + 1
    while line_start < len(prefix):
        line_end = prefix.find(b"\n", line_start)
        if line_end == -1:
            if total_bytes == len(prefix) and prefix[line_start:] == b"---":
                return prefix[start:line_start]
            break
        if prefix[line_start:line_end].removesuffix(b"\r") == b"---":
            return prefix[start:line_start]
        line_start = line_end + 1
    reason = "frontmatter_exceeds_limit_or_unclosed" if total_bytes > len(prefix) else "no_exact_closing"
    raise Excluded(reason)


def bounded_yaml(text):
    depth = nodes = 0
    for event in yaml.parse(text, Loader=CoreLoader):
        if isinstance(event, AliasEvent) or getattr(event, "anchor", None) is not None:
            raise Excluded("aliases_or_anchors")
        if getattr(event, "tag", None) == "!":
            raise Excluded("ambiguous_nonspecific_tag")
        if isinstance(event, DocumentStartEvent) and (event.version is not None or event.tags):
            raise Excluded("yaml_directive")
        if isinstance(event, (MappingEndEvent, SequenceEndEvent)):
            depth -= 1
        if isinstance(event, (MappingStartEvent, SequenceStartEvent)):
            depth += 1
        if isinstance(event, (MappingStartEvent, SequenceStartEvent, ScalarEvent)):
            nodes += 1
        if depth > MAX_DEPTH or nodes > MAX_NODES:
            raise Excluded("yaml_structure_exceeds_limit")
    return yaml.compose(text, Loader=CoreLoader)


def key_identity(node):
    if not isinstance(node, ScalarNode):
        raise Excluded("complex_mapping_key")
    value = node.value
    if node.tag == STR:
        if value == "<<" and node.style is None:
            raise Excluded("ambiguous_merge_key")
        return node.tag, value
    if len(value) > 128:
        raise Excluded("ambiguous_typed_key")
    if node.tag.endswith(":int"):
        value = int(value, 16) if value.startswith("0x") else int(value, 8) if value.startswith("0o") else int(value)
    elif node.tag.endswith(":float"):
        lower = value.lower()
        if lower.endswith(".nan"):
            value = "nan"
        elif lower.endswith(".inf"):
            value = "-inf" if lower.startswith("-") else "inf"
        else:
            try:
                value = Decimal(value)
            except InvalidOperation:
                raise Excluded("ambiguous_typed_key") from None
    elif node.tag.endswith(":bool"):
        value = value.lower()
    elif node.tag.endswith(":null"):
        value = None
    return node.tag, value


def check_ast(node):
    if isinstance(node, MappingNode) and node.tag == MAP:
        seen = set()
        for key, value in node.value:
            check_ast(key)
            identity = key_identity(key)
            if identity in seen:
                raise Excluded("duplicate_mapping_key")
            seen.add(identity)
            check_ast(value)
        return
    if isinstance(node, SequenceNode) and node.tag == SEQ:
        for child in node.value:
            check_ast(child)
        return
    if isinstance(node, ScalarNode):
        if node.tag == STR or (node.tag in SCALARS and SCALARS[node.tag].fullmatch(node.value)):
            return
    raise Excluded("unsupported_tag_or_invalid_tag_value")


def shape(node):
    if node is None:
        return "absent"
    return node.tag.removeprefix(TAG)


def metadata_shape(node):
    if shape(node) != "map":
        return shape(node)
    if all(shape(k) == shape(v) == "str" for k, v in node.value):
        return "string_map"
    if any(shape(v) in ("map", "seq") for _, v in node.value):
        return "map_with_container_values"
    return "map_with_nonstring_scalar_key_or_value"


def classify(prefix, total_bytes):
    try:
        frontmatter = isolate_frontmatter(prefix, total_bytes)
        node = bounded_yaml(frontmatter.decode("utf-8"))
        if not isinstance(node, MappingNode):
            raise Excluded("root_not_mapping")
        check_ast(node)
        if any(shape(key) != "str" for key, _ in node.value):
            raise Excluded("nonstring_top_level_key")
        fields = {key.value: value for key, value in node.value}
        required_strings = all(shape(fields.get(key)) == "str" for key in ("name", "description"))
        return "|".join((
            "parse_valid", str(int(required_strings)),
            metadata_shape(fields.get("metadata")), shape(fields.get("allowed-tools")),
        ))
    except Excluded as e:
        return e.args[0]
    except UnicodeDecodeError:
        return "invalid_frontmatter_utf8"
    except yaml.YAMLError:
        return "invalid_yaml"


# Scope membership is computed from all copies. The single text-bearing
# representative can have a different case or location from a qualifying copy.
GROUPS_SQL = """
    SELECT file_sha, COUNT(*) AS occurrences,
           SUM(filename COLLATE BINARY = 'SKILL.md') AS exact_occurrences,
           SUM(filename COLLATE BINARY = 'SKILL.md'
               AND location_class IN ('canonical', 'skills-dir')) AS standard_occurrences,
           SUM(dedup_primary = 1) AS representatives
    FROM artifacts GROUP BY file_sha
"""
MEASURE_SQL = f"""
    WITH groups AS ({GROUPS_SQL})
    SELECT groups.exact_occurrences, groups.standard_occurrences,
           CASE WHEN representative.content_fetched = 1
                     AND representative.content_sha_ok IN (1,2)
                THEN frontmatter_code(substr(CAST(representative.content AS BLOB), 1, ?),
                                       length(CAST(representative.content AS BLOB)))
                ELSE 'no_verified_content' END
    FROM artifacts AS representative
    JOIN groups ON groups.file_sha = representative.file_sha
    WHERE groups.exact_occurrences > 0 AND representative.dedup_primary = 1
"""


def measure(connection, population=(13_000, 29_786)):
    connection.create_function("frontmatter_code", 2, classify, deterministic=True)
    distinct, occurrences, exact, standard, missing = connection.execute(f"""
        SELECT COUNT(*), SUM(occurrences), SUM(exact_occurrences),
               SUM(standard_occurrences), SUM(CASE WHEN representatives = 1 THEN 0 ELSE 1 END)
        FROM ({GROUPS_SQL})
    """).fetchone()
    if missing or (distinct, occurrences) != population:
        raise SystemExit("Sample population or representative invariant failed.")
    scopes = {"exact_filename": Counter(), "exact_filename_standard_location": Counter()}
    for exact_occurrences, standard_occurrences, result in connection.execute(MEASURE_SQL, (MAX_PREFIX,)):
        scopes["exact_filename"][result] += 1
        if standard_occurrences:
            scopes["exact_filename_standard_location"][result] += 1
    return {
        "sample_population": {
            "file_occurrences": occurrences, "distinct_contents": distinct,
            "exact_filename_occurrences": exact, "exact_filename_standard_location_occurrences": standard,
        },
        "scopes": {scope: summarize(counts) for scope, counts in scopes.items()},
    }


def summarize(results):
    counts, required = Counter(), Counter()
    exclusions, metadata, tools = Counter(), Counter(), Counter()
    for result, total in results.items():
        if not result.startswith("parse_valid|"):
            exclusions[result] += total
            continue
        _, has_required, metadata_type, tools_type = result.split("|")
        metadata[metadata_type] += total
        tools[tools_type] += total
        bad_metadata = metadata_type not in ("absent", "string_map")
        bad_tools = tools_type not in ("absent", "str")
        for counter in (counts, required) if has_required == "1" else (counts,):
            counter["parse_valid"] += total
            counter["metadata_present"] += total * (metadata_type != "absent")
            counter["allowed_tools_present"] += total * (tools_type != "absent")
            counter["metadata_type_mismatch"] += total * bad_metadata
            counter["allowed_tools_type_mismatch"] += total * bad_tools
            counter["both_type_mismatches"] += total * (bad_metadata and bad_tools)
            counter["either_type_mismatch"] += total * (bad_metadata or bad_tools)
    return {
        "eligible_distinct_contents": sum(results.values()),
        "exclusions": dict(exclusions), "all_parse_valid": dict(counts),
        "parse_valid_with_string_name_and_description": dict(required),
        "metadata_shape_counts": dict(metadata), "allowed_tools_shape_counts": dict(tools),
    }


def self_test():
    regular = b"name: fixture\ndescription: Sample fixture\n"

    def document(fields, ending=b"---\nsynthetic body\n"):
        return b"---\n" + regular + fields + ending

    controls = [
        (document(b"metadata: {}\nallowed-tools: read check\n"), "parse_valid|1|string_map|str"),
        (document(b'metadata: {version: "1.0", feature: "true", mode: on}\n'), "parse_valid|1|string_map|absent"),
        (document(b"metadata: {version: 1.0}\n"), "parse_valid|1|map_with_nonstring_scalar_key_or_value|absent"),
        (document(b"metadata: {true: fixture}\n"), "parse_valid|1|map_with_nonstring_scalar_key_or_value|absent"),
        (document(b"metadata: {fixture: {note: sample}}\n"), "parse_valid|1|map_with_container_values|absent"),
        (document(b"allowed-tools: [read, check]\n"), "parse_valid|1|absent|seq"),
        (document(b"metadata: null\nallowed-tools: true\n"), "parse_valid|1|null|bool"),
        (document(b"allowed-tools: !!str true\n"), "parse_valid|1|absent|str"),
        (document(b"metadata: {mode: first, 'mode': second}\n"), "duplicate_mapping_key"),
        (document(b'metadata: {1: one, 0x1: other}\n'), "duplicate_mapping_key"),
        (document(b"metadata: &sample {a: b}\nallowed-tools: *sample\n"), "aliases_or_anchors"),
        (document(b"metadata: {<<: {a: b}}\n"), "ambiguous_merge_key"),
        (document(b"metadata: !custom sample\n"), "unsupported_tag_or_invalid_tag_value"),
        (document(b"allowed-tools: ! true\n"), "ambiguous_nonspecific_tag"),
        (document(b"allowed-tools: [read\n"), "invalid_yaml"),
        (document(b"x: " + b"[" * 33 + b"value" + b"]" * 33 + b"\n"), "yaml_structure_exceeds_limit"),
        (document(b"x: [" + b"value, " * 2100 + b"value]\n"), "yaml_structure_exceeds_limit"),
        (document(b"x: " + b"a" * MAX_PREFIX + b"\n"), "frontmatter_exceeds_limit_or_unclosed"),
        (document(b"", b"--- \n"), "no_exact_closing"),
        (document(b"", b"---"), "parse_valid|1|absent|absent"),
        (document(b"", b"---\n\xffinvalid-body"), "parse_valid|1|absent|absent"),
        (b"\xef\xbb\xbf" + document(b"").replace(b"\n", b"\r\n"), "parse_valid|1|absent|absent"),
        (b"---\nmetadata: fake\n---\n", "parse_valid|0|str|absent"),
    ]
    actual = Counter()
    for synthetic, expected in controls:
        result = classify(synthetic[:MAX_PREFIX], len(synthetic))
        if result != expected:
            raise SystemExit(f"Synthetic classification expected {expected}, received {result}.")
        actual[result] += 1
    observed = summarize(actual)["all_parse_valid"]
    expected = {
        "parse_valid": 12, "metadata_present": 7, "allowed_tools_present": 4,
        "metadata_type_mismatch": 5, "allowed_tools_type_mismatch": 2,
        "both_type_mismatches": 1, "either_type_mismatch": 6,
    }
    if observed != expected:
        raise SystemExit(f"Synthetic aggregate mismatch: {observed}.")
    return len(controls)


def audit(archive_path):
    with archive_path.open("rb") as stream:
        archive_bytes = stream.read(ZIP_SIZE + 1)
    if len(archive_bytes) != ZIP_SIZE:
        raise SystemExit("Archive size mismatch.")
    git_hash = hashlib.sha1(f"blob {ZIP_SIZE}\0".encode())
    git_hash.update(archive_bytes)
    if (git_hash.hexdigest(), hashlib.sha256(archive_bytes).hexdigest()) != (BLOB, SHA256):
        raise SystemExit("Archive digest mismatch.")

    with ZipFile(BytesIO(archive_bytes)) as archive, tempfile.TemporaryDirectory(
        prefix="gitskills-db-", dir=archive_path.parent,
    ) as temporary:
        members = archive.infolist()
        if len(members) != 1 or members[0].filename != DB_MEMBER or members[0].file_size != DB_SIZE:
            raise SystemExit("Archive member or total uncompressed size mismatch.")
        if stat.S_IFMT(members[0].external_attr >> 16) not in (0, stat.S_IFREG):
            raise SystemExit("Archive member must be a regular file.")
        path = Path(temporary) / DB_MEMBER
        with archive.open(members[0]) as source, path.open("xb") as destination:
            shutil.copyfileobj(source, destination)
        if path.stat().st_size != DB_SIZE:
            raise SystemExit("Extracted size mismatch.")
        with closing(sqlite3.connect(path.as_uri() + "?mode=ro&immutable=1", uri=True)) as connection:
            connection.execute("PRAGMA query_only = ON")
            connection.execute("PRAGMA trusted_schema = OFF")
            connection.execute("PRAGMA temp_store = MEMORY")
            return measure(connection)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("zip", type=Path, nargs="?", help="Pinned sample ZIP in writable scratch")
    arguments = parser.parse_args()
    controls = self_test()
    if arguments.zip is None:
        print(f"{controls} synthetic classifications and expected aggregate passed.")
        return
    result = audit(arguments.zip.resolve())
    result["provenance"] = {
        "upstream_main_commit": COMMIT, "zip_git_blob": BLOB, "zip_sha256": SHA256,
        "zip_bytes": ZIP_SIZE, "sqlite_bytes": DB_SIZE,
        "python": sys.version.split()[0], "pyyaml": yaml.__version__, "sqlite": sqlite3.sqlite_version,
        "synthetic_cases_passed": controls,
        "max_prefix_bytes": MAX_PREFIX, "max_yaml_collection_depth": MAX_DEPTH,
        "max_yaml_nodes": MAX_NODES, "yaml_resolution": "YAML 1.2.2 Core",
    }
    print(json.dumps(result, indent=2, sort_keys=True))


if __name__ == "__main__":
    try:
        main()
    except (OSError, sqlite3.Error, ValueError):
        raise SystemExit("Analysis failed while validating or reading the pinned sample.") from None
