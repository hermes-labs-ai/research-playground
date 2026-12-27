"""Check that the pinned source files the examples use can still be downloaded.

Run: python3 check_urls.py [URL ...]
Without arguments it checks the list below. Exits 1 if any file is unavailable.
"""

import http.client
import sys
from urllib.request import Request, urlopen

RAW = "https://raw.githubusercontent.com"
HUGGING_FACE = "https://huggingface.co/datasets"
APPROVALS = f"{RAW}/AAkhtanin/radiolaria-experiments/6a87887a23b47ba27f937325e99b38a7de74459c/experiments/p4-approval-binding/exports"
GEMINI = f"{RAW}/hermes-labs-ai/the-asymmetric-burden-of-proof/1ca1a3dbd7c78b3780b5f92af7690581f10e3551/replications/2026-09-02-gemini-current-model"
WORKFLOWS = f"{RAW}/wfcommons/WfInstances/2ad063fa93db9e6803c34b5644ca91d175d061a4/nextflow/legacy"
PLAYGROUND = f"{RAW}/hermes-labs-ai/research-playground/22a00128633538ecdbf8b2bd55e046de1e836013/examples"

# Each file, and the place in this repository that names its revision.
URLS = {
    f"{APPROVALS}/same.otlp.json": "examples/agent-traces/citations/cite.py",
    f"{APPROVALS}/changed.otlp.json": "examples/agent-traces/citations/cite.py",
    f"{APPROVALS}/expired.otlp.json": "examples/agent-traces/citations/cite.py",
    f"{GEMINI}/data/prompts.json": "examples/gemini-lm-eval/README.md",
    f"{GEMINI}/raw/responses.jsonl": "examples/gemini-lm-eval/README.md",
    f"{GEMINI}/src/analyze.py": "examples/gemini-lm-eval/README.md",
    f"{GEMINI}/results/analysis.json": "examples/gemini-lm-eval/README.md",
    # One of the 31 files that rebuild.py reads at this revision.
    f"{HUGGING_FACE}/mvaccargiu/gitskills/resolve/8eea51573fbc6064ac48164417a262017ce68d0c/data/artifacts/part-00000.parquet":
        "examples/skill-frontmatter/rebuild.py",
    f"{RAW}/agno-agi/agno/6da90d81128c7b1053554c4c42dd686e87c001e6/cookbook/02_agents/08_guardrails/little_canary_tool_results.py":
        "examples/tool-return/README.md",
    f"{WORKFLOWS}/sarek-dirt02-001.json": "examples/workflow-runtimes/medians.md",
    f"{WORKFLOWS}/viralrecon-dirt02-001.json": "examples/workflow-runtimes/medians.md",
    f"{PLAYGROUND}/donor-updates/paired.csv": "queries/README.md",
    f"{PLAYGROUND}/page-evidence/files.csv": "queries/README.md",
    f"{PLAYGROUND}/page-evidence/pages.csv": "queries/README.md",
    f"{HUGGING_FACE}/hermes-labs-ai/precise-records-telemetry-aggregates/resolve/bc286c05c250481cf948a93ed9165ed6fb0809e5/activity_cap_sensitivity.csv":
        "queries/README.md",
}


def problem(url, timeout=30):
    """Return why the file is unavailable, or None. Only the first byte is read."""
    try:
        with urlopen(Request(url, headers={"User-Agent": "source-link-check"}), timeout=timeout) as response:
            return None if response.read(1) else "empty file"
    except (OSError, http.client.HTTPException) as error:  # HTTP errors and timeouts are OSErrors
        return str(error) or type(error).__name__


def main(urls):
    failed = 0
    for url in urls or URLS:
        reason = problem(url)
        failed += reason is not None
        used_by = f"  (used by {URLS[url]})" if url in URLS else ""
        print(f"{'FAILED: ' + reason if reason else 'ok'}  {url}{used_by}", flush=True)
    print(f"{failed} of {len(urls or URLS)} files unavailable")
    return 1 if failed else 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
