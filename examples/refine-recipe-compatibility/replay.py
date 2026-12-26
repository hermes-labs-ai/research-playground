import argparse
import csv
import io
import json
import subprocess
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlsplit
from urllib.request import ProxyHandler, Request, build_opener


BASE = "http://127.0.0.1:38471"
HTTP = build_opener(ProxyHandler({}))
ENGINE = {"mode": "row-based", "facets": []}
ROWS = [
    ["row", "part_id", "label"],
    ["a", "00123", " sample "],
    ["b", "123", "sample"],
    ["c", "000", "\u00a0sample\u00a0"],
    ["d", "", ""],
    ["e", "  ", "\t"],
    ["f", "sku-007", "\u2003sample\u2003"],
    ["g", "1e2", "SAMPLE"],
    ["h", "BOUNDARY", "\u00a0A\u00a0B\u00a0"],
]


def request(path, data=None, content_type=None):
    headers = {"Content-Type": content_type} if content_type else {}
    return HTTP.open(Request(BASE + path, data, headers), timeout=15)


def command(name, *, query=None, fields=None):
    path = "/command/core/" + name
    if query:
        path += "?" + urlencode(query)
    if fields is None:
        return request(path)
    path += ("&" if query else "?") + urlencode({"csrf_token": csrf()})
    return request(path, urlencode(fields).encode(), "application/x-www-form-urlencoded")


def csrf():
    with command("get-csrf-token") as response:
        return json.load(response)["token"]


def create_project(csv_data):
    boundary = "HermesRecipeReplayFixtureBoundary"
    fields = {
        "project-name": "synthetic recipe replay",
        "format": "text/line-based/*sv",
        "options": json.dumps({"separator": ",", "headerLines": 1, "guessCellValueTypes": False}),
    }
    sections = []
    for name, value in fields.items():
        sections.append(f'--{boundary}\r\nContent-Disposition: form-data; name="{name}"\r\n\r\n{value}\r\n'.encode())
    sections.extend([
        f'--{boundary}\r\nContent-Disposition: form-data; name="project-file"; filename="input.csv"\r\nContent-Type: text/csv\r\n\r\n'.encode(),
        csv_data,
        f"\r\n--{boundary}--\r\n".encode(),
    ])
    path = "/command/core/create-project-from-upload?" + urlencode({"csrf_token": csrf()})
    with request(path, b"".join(sections), f"multipart/form-data; boundary={boundary}") as response:
        params = parse_qs(urlsplit(response.url).query)
        if "project" not in params:
            raise RuntimeError(f"Project creation returned {response.status} without a project redirect")
        return params["project"][0]


def export_rows(project):
    with command("export-rows", query={"project": project, "format": "csv"}, fields={"engine": json.dumps(ENGINE)}) as response:
        return response.read()


def recipe():
    def addition(base, name, index, expression):
        return {
            "op": "core/column-addition", "description": "Add " + name,
            "engineConfig": ENGINE, "baseColumnName": base, "newColumnName": name,
            "columnInsertIndex": index, "expression": "grel:" + expression, "onError": "keep-original",
        }
    return [
        addition("part_id", "match_id", 3, 'if(isBlank(value), "MISSING", value.trim().toUppercase())'),
        addition("label", "trim_label", 4, "value.trim()"),
        addition("label", "explicit_label", 5, 'value.replace(/^[\u0020\u00a0\u2003]+|[\u0020\u00a0\u2003]+$/, "")'),
    ]


def read_rows(content):
    return list(csv.reader(io.StringIO(content.decode("utf-8-sig"), newline="")))


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--ox", required=True, type=Path)
    parser.add_argument("--workdir", required=True, type=Path)
    args = parser.parse_args()
    root = args.workdir.resolve(strict=True)
    ox = args.ox.resolve(strict=True)
    if not root.is_dir() or any(root.iterdir()):
        parser.error("--workdir must be an existing empty directory")
    assert subprocess.check_output([ox, "--version"], text=True, timeout=5).strip() == "ox 0.8.3"
    fixture = io.StringIO()
    csv.writer(fixture).writerows(ROWS)
    csv_data = fixture.getvalue().encode()
    (root / "input.csv").write_bytes(csv_data)
    project = create_project(csv_data)
    initial = export_rows(project)
    (root / "openrefine-input.csv").write_bytes(initial)
    with command("export-project/source.openrefine.tar.gz", fields={"project": project}) as response:
        (root / "source.openrefine.tar.gz").write_bytes(response.read())
    operations = json.dumps(recipe(), ensure_ascii=False)
    (root / "recipe.json").write_text(operations, encoding="utf-8")
    with command("apply-operations", query={"project": project}, fields={"operations": operations}) as response:
        applied = json.load(response)
    if applied.get("code") != "ok":
        raise RuntimeError(f"OpenRefine apply returned {applied.get('code')!r}")
    (root / "openrefine-output.csv").write_bytes(export_rows(project))
    for source, result in [("input.csv", "ox-csv.csv"), ("source.openrefine.tar.gz", "ox-project.csv")]:
        subprocess.run([ox, "apply", "recipe.json", source, "-o", result], cwd=root, check=True, timeout=20)

    names = ("openrefine-input.csv", "openrefine-output.csv", "ox-csv.csv", "ox-project.csv")
    readback = {name: read_rows((root / name).read_bytes()) for name in names}
    reference, ox_csv, ox_project = (readback[name] for name in names[1:])
    assert all(len(table) == len(ROWS) for table in readback.values()), readback
    assert all(table[1][1] == "00123" and table[2][1] == "123" for table in readback.values())
    for table in (reference, ox_csv, ox_project):
        match_id = table[0].index("match_id")
        assert [table[1][match_id], table[2][match_id]] == ["00123", "123"], table
    assert reference[3][4] == "sample", reference
    assert ox_project[3][4] == ox_csv[3][4] == "\u00a0sample\u00a0", readback
    assert reference[8][4] == "A\u00a0B", reference
    assert ox_project[8][4] == ox_csv[8][4] == "\u00a0A\u00a0B\u00a0", readback
    assert all(table[1][4] == table[6][4] == "sample" for table in (reference, ox_csv, ox_project))
    assert reference[3][:4] == ox_project[3][:4] and reference[8][:4] == ox_project[8][:4]
    assert [row[5] for row in reference] == [row[5] for row in ox_csv] == [row[5] for row in ox_project]
    assert reference[8][5] == "A\u00a0B", reference
    (root / "observations.json").write_text(json.dumps(readback, indent=2) + "\n", encoding="utf-8")
    print("PASS: U+00A0 trim divergence, common controls, exact IDs and explicit boundary rule")


if __name__ == "__main__":
    main()
