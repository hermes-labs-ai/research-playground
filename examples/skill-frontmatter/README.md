# When does valid YAML fail a skill’s portable field types?

In a 13,000-content sample of GitSkills v1.1, **1,161 of 11,460 parse-valid distinct contents (10.13%)** with an exact `SKILL.md` copy departed from the specified type of `metadata`, `allowed-tools`, or both. Among contents with an exact-name copy in a dataset-defined standard location, **682 of 8,221 (8.30%)** did so. The specification defines `metadata` as a string-to-string map and `allowed-tools` as an experimental space-separated string. The measurement covers the two field types. [Agent Skills specification](https://agentskills.io/specification#metadata-field)

> **Before you rebuild:** the full run downloads about 6 GB, took 14 minutes and used about 2 GB of memory at its peak on an Apple silicon Mac. It needs Python 3.11 or later, PyYAML 6.0.3 and DuckDB 2.0.1. The synthetic checks need no dataset download and finish in seconds.

This example first measured the dataset authors' separately published sample. That sample is no longer available at its published address, so the original counts can no longer be reproduced. The table shows them beside the counts rebuilt from v1.1 of the full dataset.

| Measure | v1.1, exact `SKILL.md` anywhere | v1.1, standard location | Original sample, anywhere | Original sample, standard location |
| --- | ---: | ---: | ---: | ---: |
| Matching file occurrences | 29,406 | 17,131 | 29,408 | 17,132 |
| Eligible distinct contents | 12,785 | 9,100 | 12,785 | 9,101 |
| Parse-valid distinct contents | 11,460 | 8,221 | 11,460 | 8,222 |
| `metadata` type mismatch | 831 (7.25%) | 456 (5.55%) | 830 (7.24%) | 456 (5.55%) |
| `allowed-tools` type mismatch | 352 (3.07%) | 244 (2.97%) | 352 (3.07%) | 244 (2.97%) |
| Both fields mismatch | 22 (0.19%) | 18 (0.22%) | 22 (0.19%) | 18 (0.22%) |
| Either field mismatches | 1,161 (10.13%) | 682 (8.30%) | 1,160 (10.12%) | 682 (8.29%) |

The v1.1 sample has 29,784 file occurrences and the original had 29,786, a net difference of two. [v1.1 counts](result-v1.1.json) · [Original counts](result.json)

The rest of this page uses the v1.1 counts. Each percentage in the table uses the corresponding parse-valid denominator. Among contents declaring the relevant field, `metadata` mismatches account for 831/1,780 (46.69%) and 456/1,135 (40.18%). For `allowed-tools`, the figures are 352/1,225 (28.73%) and 244/912 (26.75%). In the broader cohort, 752 metadata mismatches contained a mapping or sequence as a metadata value, and 349 of the 352 `allowed-tools` mismatches were sequences. All 244 `allowed-tools` mismatches in standard locations were sequences.

Requiring both `name` and `description` to be declared as strings yielded 1,154/11,249 (10.26%) and 677/8,078 (8.38%). This stricter denominator checks those two field types only.

## Sample and measurement

The MSR 2027 Mining Challenge uses GitSkills, collected through GitHub code search in July 2026. The sample takes the 13,000 distinct contents with the lowest content hashes and retains all 29,784 file occurrences for those contents. `rebuild.py` derives the cutoff from the hashes in the pinned v1.1 files. This is a deterministic content-level sample of the collected snapshot. GitHub indexing, discovery coverage and retrieval exclusions limit its reach. The rates describe distinct sampled contents. Installation outcomes require separate client tests. [Mining Challenge](https://2027.msrconf.org/track/msr-2027-mining-challenge) · [Pinned v1.1 files](https://huggingface.co/datasets/mvaccargiu/gitskills/tree/8eea51573fbc6064ac48164417a262017ce68d0c)

The dataset stores the full text of each distinct content once, on a representative copy. Version 1.1 removed the rows of one repository, which left three contents in the full dataset with copies but no representative text. None of the three is among these 13,000 contents. If a selected content had no representative, the run would stop with an error instead of leaving that content out of the counts. [Version history](https://huggingface.co/datasets/mvaccargiu/gitskills/blob/8eea51573fbc6064ac48164417a262017ce68d0c/README.md#version-history)

The broader cohort required an exact uppercase basename on at least one copy of a content hash. The subset required that same copy to be in either the dataset's `canonical` class (the Claude skills layout) or its broader `skills-dir` class. The query used all copies to decide cohort membership, then measured the verified text representative once per hash. The two cohorts overlap because the standard-location cohort is a subset.

The selected rows were copied into a temporary SQLite database. A byte-bounded preparse yielded only frontmatter between exact delimiter lines. It accepted LF and CRLF and an optional UTF-8 BOM. The parser composed a YAML 1.2.2 Core AST without constructing objects. Parse validity required an unambiguous mapping with string top-level keys. It excludes malformed or missing frontmatter, complex or duplicate keys, aliases or anchors, ambiguous merge keys and tags, and input beyond the byte or YAML structure limits. Presence and type were measured independently for each optional field. The script exported counts and type categories. [YAML 1.2.2 Core schema](https://yaml.org/spec/1.2.2/#103-core-schema)

The broader cohort excluded 1,325 contents under these rules. Of those, 997 lacked an exact opening line, 10 lacked an exact closing line within complete available input, 314 had YAML syntax errors, and four fell into separately reported edge cases. The standard-location cohort excluded 879. The parser capped the prefix at 16,384 bytes, nesting at 32 collections, and the AST at 2,048 nodes. [Aggregate exclusions and shape counts](result-v1.1.json)

## What the client evidence establishes

- **Format.** A sequence for `allowed-tools` or a nested value in `metadata` departs from the corresponding portable field type. The specification calls `allowed-tools` experimental and leaves support to the implementation. [Agent Skills specification](https://agentskills.io/specification#allowed-tools-field)
- **Host extensions.** OpenClaw documents its own structured eligibility metadata. Amp documents boolean gating keys inside its metadata mapping. The corpus measurement records only the field types. Determining whether a mismatch is intentional requires evidence about the intended host. [OpenClaw gating](https://docs.openclaw.ai/tools/skills#gating) · [Amp plugin guide](https://github.com/ampcode/official-plugins/blob/4e214b68fca7b9c3b3709398f712fffc1a069f81/AGENTS.md)
- **Observed tooling behavior.** In a minimal fixture, GitHub CLI 2.97.0 accepted an `allowed-tools` string and rejected the equivalent sequence during `gh skill publish --dry-run`. A separate Dockyard replay at `acefdbb9394f19370268c0b328a0eac7d490a2fb` rejected LintLang's nested OpenClaw metadata during validation and build. The corpus measurement uses static field inspection. These client observations come from the separate tests. [GitHub CLI reproduction](https://github.com/ampcode/official-plugins/pull/11) · [CLI command reference](https://cli.github.com/manual/gh_skill_publish) · [Pinned Dockyard builder](https://github.com/stacklok/dockyard/blob/acefdbb9394f19370268c0b328a0eac7d490a2fb/internal/skills/builder.go) · [LintLang portability follow-through](https://github.com/hermes-labs-ai/lintlang/pull/444)

## Reproduce

Run from this directory with [uv](https://docs.astral.sh/uv/) installed. The first two commands work offline once the packages are installed. They check 23 synthetic classifications and the sample selection rule.

```sh
uv run --no-project --with PyYAML==6.0.3 python measure.py
uv run --no-project --with PyYAML==6.0.3 --with duckdb==2.0.1 python -m unittest test_rebuild
```

The third command rebuilds the sample and measures it. DuckDB fetches its `httpfs` extension on first use, then reads the needed columns of 31 Parquet files at the pinned revision. The files are processed one at a time, and the temporary database is deleted on exit.

```sh
uv run --no-project --with PyYAML==6.0.3 --with duckdb==2.0.1 python rebuild.py
```

It prints the aggregate JSON and exits with an error if the revision, the sample size or any count differs from `result-v1.1.json`. [Rebuild script](rebuild.py) · [Measurement script](measure.py) · [Selection test](test_rebuild.py)

The original run used an 86,721,947-byte archive. `result.json` keeps its digests, and `measure.py` still accepts that archive if you already have a copy.

## Compare the two denominators

Choose the standard-location column. Why does dividing 682 by the number of file occurrences answer a different question? Use `result-v1.1.json` to count the distinct contents that declare each optional field, then compare the share of mismatches among declarations. Decide what evidence you would need to show that a particular client refuses an installation.

The GitSkills dataset is credited to Giuseppe Destefanis, Daniel Graziotin, Matteo Vaccargiu and Marco Ortu. The dataset card licenses the metadata, derived fields and compilation under CC BY 4.0. Individual skill files retain the rights of their authors. This replay shares aggregate counts and its own analysis code. [Dataset citation](https://arxiv.org/abs/2608.10906) · [Dataset license and ethics](https://huggingface.co/datasets/mvaccargiu/gitskills#license-and-ethics)
