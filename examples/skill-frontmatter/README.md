# When does valid YAML fail a skill’s portable field types?

In the published GitSkills sample, **1,160 of 11,460 parse-valid distinct contents (10.12%)** with an exact `SKILL.md` copy departed from the specified type of `metadata`, `allowed-tools`, or both. Among contents with an exact-name copy in a dataset-defined standard location, **682 of 8,222 (8.29%)** did so. The specification defines `metadata` as a string-to-string map and `allowed-tools` as an experimental space-separated string. The measurement covers the two field types. [Agent Skills specification](https://agentskills.io/specification#metadata-field)

| Measure | Exact `SKILL.md` anywhere | Exact `SKILL.md` in a standard location |
| --- | ---: | ---: |
| Matching file occurrences | 29,408 | 17,132 |
| Eligible distinct contents | 12,785 | 9,101 |
| Parse-valid distinct contents | 11,460 | 8,222 |
| `metadata` type mismatch | 830 (7.24%) | 456 (5.55%) |
| `allowed-tools` type mismatch | 352 (3.07%) | 244 (2.97%) |
| Both fields mismatch | 22 (0.19%) | 18 (0.22%) |
| Either field mismatches | 1,160 (10.12%) | 682 (8.29%) |

Each percentage in the table uses the corresponding parse-valid denominator. Among contents declaring the relevant field, `metadata` mismatches account for 830/1,779 (46.66%) and 456/1,135 (40.18%). For `allowed-tools`, the figures are 352/1,225 (28.73%) and 244/912 (26.75%). In the broader cohort, 751 metadata mismatches contained a mapping or sequence as a metadata value, and 349 of the 352 `allowed-tools` mismatches were sequences. All 244 `allowed-tools` mismatches in standard locations were sequences.

Requiring both `name` and `description` to be declared as strings yielded 1,153/11,249 (10.25%) and 677/8,079 (8.38%). This stricter denominator checks those two field types only.

## Sample and measurement

The MSR 2027 Mining Challenge uses GitSkills, collected through GitHub code search in July 2026. The published sample takes the 13,000 distinct contents with the lowest content hashes and retains all 29,786 file occurrences for those contents. This is a deterministic content-level sample of the collected snapshot. GitHub indexing, discovery coverage and retrieval exclusions limit its reach. The rates describe distinct sampled contents. Installation outcomes require separate client tests. [Mining Challenge](https://2027.msrconf.org/track/msr-2027-mining-challenge) · [Pinned sample description and schema](https://github.com/giuseppedestefanis/gitskills-sample/tree/fff3df93beeee51a5444450891751f143e38da3e#sample-vs-full-dataset)

The broader cohort required an exact uppercase basename on at least one copy of a content hash. The subset required that same copy to be in either the dataset's `canonical` class (the Claude skills layout) or its broader `skills-dir` class. The query used all copies to decide cohort membership, then measured the verified text representative once per hash. The two cohorts overlap because the standard-location cohort is a subset.

The SQLite database was opened read-only and immutable. A byte-bounded preparse yielded only frontmatter between exact delimiter lines. It accepted LF and CRLF and an optional UTF-8 BOM. The parser composed a YAML 1.2.2 Core AST without constructing objects. Parse validity required an unambiguous mapping with string top-level keys. It excludes malformed or missing frontmatter, complex or duplicate keys, aliases or anchors, ambiguous merge keys and tags, and input beyond the byte or YAML structure limits. Presence and type were measured independently for each optional field. The script exported counts and type categories. [YAML 1.2.2 Core schema](https://yaml.org/spec/1.2.2/#103-core-schema)

The broader cohort excluded 1,325 contents under these rules. Of those, 997 lacked an exact opening line, 10 lacked an exact closing line within complete available input, 314 had YAML syntax errors, and four fell into separately reported edge cases. The standard-location cohort excluded 879. The parser capped the prefix at 16,384 bytes, nesting at 32 collections, and the AST at 2,048 nodes. [Aggregate exclusions and shape counts](result.json)

## What the client evidence establishes

- **Format.** A sequence for `allowed-tools` or a nested value in `metadata` departs from the corresponding portable field type. The specification calls `allowed-tools` experimental and leaves support to the implementation. [Agent Skills specification](https://agentskills.io/specification#allowed-tools-field)
- **Host extensions.** OpenClaw documents its own structured eligibility metadata. Amp documents boolean gating keys inside its metadata mapping. The corpus measurement records only the field types. Determining whether a mismatch is intentional requires evidence about the intended host. [OpenClaw gating](https://docs.openclaw.ai/tools/skills#gating) · [Amp plugin guide](https://github.com/ampcode/official-plugins/blob/4e214b68fca7b9c3b3709398f712fffc1a069f81/AGENTS.md)
- **Observed tooling behavior.** In a minimal fixture, GitHub CLI 2.97.0 accepted an `allowed-tools` string and rejected the equivalent sequence during `gh skill publish --dry-run`. A separate Dockyard replay at `acefdbb9394f19370268c0b328a0eac7d490a2fb` rejected LintLang's nested OpenClaw metadata during validation and build. The corpus measurement uses static field inspection. These client observations come from the separate tests. [GitHub CLI reproduction](https://github.com/ampcode/official-plugins/pull/11) · [CLI command reference](https://cli.github.com/manual/gh_skill_publish) · [Pinned Dockyard builder](https://github.com/stacklok/dockyard/blob/acefdbb9394f19370268c0b328a0eac7d490a2fb/internal/skills/builder.go) · [LintLang portability follow-through](https://github.com/hermes-labs-ai/lintlang/pull/444)

## Reproduce

The script verifies the archive's size, Git blob SHA-1 and SHA-256 from one bounded byte snapshot, checks its single database member and declared uncompressed size before extraction, and deletes the temporary database on exit. It runs 23 harmless synthetic cases with explicit expected type, exclusion and aggregate results. An independently written SQLite query verified both cohort sizes and the output counters reconciled with their denominators. [Measurement script](measure.py) · [Aggregate JSON](result.json)

Run from this directory using Python 3.9 or later and PyYAML 6.0.3. With [uv](https://docs.astral.sh/uv/) installed, the first command below checks the synthetic cases. The archive and temporary database need at least 400 MB of scratch space.

```sh
uv run --no-project --with PyYAML==6.0.3 python measure.py
scratch=$(mktemp -d)
curl --fail --silent --show-error --max-time 120 --max-filesize 86721947 \
  'https://raw.githubusercontent.com/giuseppedestefanis/gitskills-sample/fff3df93beeee51a5444450891751f143e38da3e/agent_skills_sample.zip' \
  --output "$scratch/agent_skills_sample.zip"
uv run --no-project --with PyYAML==6.0.3 python measure.py "$scratch/agent_skills_sample.zip"
```

| Pinned input | Verified value |
| --- | --- |
| Upstream main commit | `fff3df93beeee51a5444450891751f143e38da3e` |
| Git blob SHA-1 | `b2c5b19033285d2361a20df94d36e3eb922b6a1a` |
| ZIP SHA-256 | `28a83ce750abde8fb904bc23191cb877a3645a1600eb326069fb2c18e7246fe8` |
| ZIP and database size | 86,721,947 bytes and 290,955,264 bytes |

## Compare the two denominators

Choose the standard-location column. Why does dividing 682 by the number of file occurrences answer a different question? Use `result.json` to count the distinct contents that declare each optional field, then compare the share of mismatches among declarations. Decide what evidence you would need to show that a particular client refuses an installation.

The GitSkills snapshot and sample are credited to Giuseppe Destefanis, Daniel Graziotin, Matteo Vaccargiu and Marco Ortu. The dataset card licenses the metadata, derived fields and compilation under CC BY 4.0. Individual skill files retain the rights of their authors. This replay shares aggregate counts and its own analysis code. [Dataset citation](https://arxiv.org/abs/2608.10906) · [Dataset license and ethics](https://huggingface.co/datasets/mvaccargiu/gitskills#license-and-ethics)
