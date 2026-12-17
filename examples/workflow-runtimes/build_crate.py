"""Package numeric summaries of two pinned WfInstances files. No workflow execution."""

import argparse
import csv
import hashlib
import io
import json
from pathlib import Path
from zipfile import ZipFile, ZipInfo

from check import runtimes
from check_times import describe
from medians import REVISION

SOURCES = {
    "Sarek": "41876ee0c232d1a704d6efa1bdfe6f6fe36fbee0413bbd8410235bb1cc9f10ed",
    "ViralRecon": "e73cd2795bcb7974f4d4cec6cad8f0987e1ea249f7420840b3f50628892d4ccb",
}
BASE = f"https://github.com/wfcommons/WfInstances/blob/{REVISION}/nextflow/legacy/"
LICENSE = "https://creativecommons.org/licenses/by/4.0/"
PROFILE = "https://w3id.org/ro/crate/1.2"
HERE = Path(__file__).resolve().parent


def ref(identifier):
    return {"@id": identifier}


def entry(name):
    info = ZipInfo(name, date_time=(1980, 1, 1, 0, 0, 0))
    info.create_system = 3  # Keep the ZIP header identical on Unix and Windows.
    return info


def build(folder, target):
    table = io.StringIO()
    writer = csv.writer(table, lineterminator="\n")
    writer.writerow(["run", "runtimeInSeconds", "makespanInSeconds"])
    sources, results = [], []
    for name, digest in SOURCES.items():
        filename = name.lower() + "-dirt02-001.json"
        raw = (folder / filename).read_bytes()
        if hashlib.sha256(raw).hexdigest() != digest:
            raise ValueError(f"source digest mismatch: {filename}")
        document = json.loads(raw)
        times = sorted(runtimes(document).values())
        elapsed = document["workflow"]["execution"]["makespanInSeconds"]
        writer.writerows((name, value, elapsed) for value in times)
        results.append(describe(name, times, elapsed))
        sources.append({**ref(BASE + filename), "@type": "CreativeWork",
                        "name": f"WfCommons WfInstances · {filename}",
                        "description": f"SHA-256 of the original JSON file: {digest}"})

    files = {
        "times.csv": ("text/csv", "Sorted task times and repeated run duration", table.getvalue().encode()),
        "check_times.py": ("text/x-python", "Check the files and recalculate medians",
                           (HERE / "check_times.py").read_bytes().replace(b"\r\n", b"\n")),
        "worksheet.html": ("text/html", "Compare the two runs", preview(results, sources).encode()),
    }
    descriptions = {
        "times.csv": "One row per task, with the run duration repeated for grouping. All durations in seconds.",
        "check_times.py": "Python 3.10+ standard library script for local hashes, counts and medians.",
        "worksheet.html": "Read the two worked examples and instructions in an offline browser.",
    }
    graph = [
        {**ref("ro-crate-metadata.json"), "@type": "CreativeWork",
         "about": ref("./"), "conformsTo": ref(PROFILE)},
        {**ref("./"), "@type": "Dataset", "name": "Which tasks count toward the median?",
         "description": "Two WfCommons timing summaries with and without recorded zeros. "
                        "The elapsed time describes each whole run.",
         "datePublished": "2026-12-17", "license": ref(LICENSE),
         "creator": ref("https://hermes-labs.ai/"),
         "publisher": ref("https://hermes-labs.ai/"),
         "hasPart": [ref(name) for name in files],
         "isBasedOn": [ref(item["@id"]) for item in sources]},
        {**ref("https://hermes-labs.ai/"), "@type": "Organization", "name": "Hermes Labs",
         "url": "https://hermes-labs.ai/", "contactPoint": ref("https://hermes-labs.ai/#contact")},
        {**ref("https://hermes-labs.ai/#contact"), "@type": "ContactPoint",
         "name": "Hermes Labs inquiries", "url": "https://hermes-labs.ai/#contact"},
        {**ref(LICENSE), "@type": "CreativeWork", "name": "Creative Commons Attribution 4.0 International",
         "description": "CC BY 4.0 covers the original teaching material. Linked sources retain their terms."},
        *sources,
    ]
    with ZipFile(target, "x") as archive:
        for path, (mime, title, data) in files.items():
            graph.append({**ref(path), "@type": "File", "name": title, "encodingFormat": mime,
                          "description": descriptions[path], "contentSize": str(len(data)),
                          "sha256": hashlib.sha256(data).hexdigest()})
            archive.writestr(entry(path), data)
        metadata = {"@context": PROFILE + "/context", "@graph": graph}
        archive.writestr(entry("ro-crate-metadata.json"), json.dumps(metadata, indent=2) + "\n")


def preview(results, sources):
    cards = []
    for (name, count, zeros, middle, positive, filtered, elapsed), source in zip(results, sources):
        cards.append(f"""<section>
<h2>{name}</h2>
<p>{count} task times include {zeros} zeros.</p>
<dl><dt>All {count} times</dt><dd>{middle:g} s median</dd>
<dt>{positive} positive times</dt><dd>{filtered:g} s median</dd>
<dt>Whole run</dt><dd>{elapsed:g} s elapsed</dd></dl>
<a href="{source['@id']}">Original {name} record</a>
</section>""")
    return f"""<!doctype html>
<html lang="en"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1">
<title>Which tasks count toward the median?</title>
<style>
body{{background:#f8f7f0;color:#143338;font:1.1rem/1.5 system-ui;margin:4vh auto;padding:0 5%;max-width:880px}}
h1,h2{{font:normal clamp(2rem,5vw,3rem)/1.1 Georgia,serif;margin:.4em 0}}
h2{{font-size:1.8rem}}a{{color:#07645b}}code{{overflow-wrap:anywhere}}
article{{display:grid;grid-template-columns:repeat(auto-fit,minmax(min(100%,330px),1fr));gap:1rem}}
section{{background:white;padding:1em;border-top:4px solid #07645b}}
dl{{display:grid;grid-template-columns:1fr auto;gap:.7em .3em}}dd{{margin:0;font-weight:bold}}
@media print{{body{{font-size:10pt}}article{{grid-template-columns:1fr 1fr}}}}
</style>
<main><b>HERMES LABS &nbsp; / &nbsp; WORKFLOW TIMING</b>
<h1>Which tasks count toward the median?</h1>
<p>Someone reports that Sarek took 30 seconds. Which question did they answer?
Now look at ViralRecon. Can the median tell you whether someone excluded the zeros?</p>
<article>{''.join(cards)}</article>
<p>For Sarek, 30 seconds describes the middle positive value. For ViralRecon,
excluding 60 recorded zeros leaves the median unchanged. Give the filter and the count with your answer.</p>
<h2>Check the calculation</h2>
<p>Open <a href="times.csv">times.csv</a> offline. Group by run and take the median of
<code>runtimeInSeconds</code>, then repeat for values above zero.
<code>makespanInSeconds</code> repeats on every row. Read it once per run.</p>
<p>Or run <code>python3 -I -B check_times.py</code> in the extracted folder with Python 3.10 or later.
This checks local file hashes and the two summaries. It cannot authenticate the archive.</p>
<p>Every planned task had one execution row in each original file. This sorted projection omits IDs
and event order. A recorded zero alone cannot tell us why the value was zero.</p>
<footer>Timing data derived from WfCommons WfInstances, revision <code>{REVISION[:12]}</code>.
The original records are linked above. Original teaching material by Hermes Labs, 2026 ·
<a href="{LICENSE}">CC BY 4.0</a>.</footer></main></html>
"""


if __name__ == "__main__":
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("source_folder", type=Path)
    parser.add_argument("output_zip", type=Path)
    args = parser.parse_args()
    build(args.source_folder, args.output_zip)
