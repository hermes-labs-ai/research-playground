# What can "No known vulnerabilities found" miss?

`pip-audit` asks PyPI by default. Some published advisories never reach PyPI's API, so the default can print `No known vulnerabilities found` while a public advisory lists the version you pinned. Ask both services and compare the answers:

```sh
pip-audit -r requirements.txt -s pypi -f json -o pypi.json
pip-audit -r requirements.txt -s osv -f json -o osv.json
python3 check.py pypi.json osv.json
```

For a file that pins `mako==1.4.1`, on December 28, 2026, the first command found nothing and the second found one vulnerability. `check.py` printed:

```text
Only in the first report: 0
Only in the second report: 1
  mako 1.4.1  CVE-2026-102991, GHSA-5639-2j2p-m4mx, PYSEC-2026-4243  fix versions: 1.4.2
Packages where the first lists nothing and the second lists something: 1
A report does not record which service produced it. Check that the first file is from -s pypi and the second from -s osv.
```

**Run both services. Do not switch from one to the other.** The `osv` service can be incomplete too: in pip-audit 2.10.1, the current release on December 28, it reads only the first page of an answer that OSV splits into pages. A proposed fix, [pip-audit#1171](https://github.com/pypa/pip-audit/pull/1171), was closed without being merged.

## How many are missing?

On December 28, 2026, outside the TensorFlow packages, **142 vulnerabilities in 85 packages** were listed by OSV but not reported by PyPI on any release we asked about. For each one we asked about the oldest, middle and newest affected releases that still have files on PyPI.

This number should shrink. Two of the three known causes are fixed, and lost advisories should reappear when OSV sends them again.

We also ran pip-audit 2.10.1 both ways on one pinned release of each of 88 packages. We picked those packages because an earlier capture that day had found an advisory missing for each, so they are not a sample of PyPI. The `osv` service listed 104 vulnerabilities that the default did not. The default listed none that `osv` did not. For 39 packages the default listed nothing and `osv` listed something.

**This is not a pip-audit bug.** It shows what PyPI returns. A listed advisory does not show that your project can be exploited, and we did not check whether each advisory is correct.

### TensorFlow is a different case

Another 230 are in `tensorflow-cpu` and `tensorflow-gpu`. PyPI does report 218 of them, but on another release and not on the newest one the advisory lists. That is mainly a disagreement about which versions are affected, and the newest affected release is most often 2.5.0 (114) or 2.7.0 (110). [pypa/advisory-database#460](https://github.com/pypa/advisory-database/issues/460) describes that problem in the PyPA records. We did not match our list to it one by one. The other 12 were not reported on any release we asked about.

## Why they go missing

In [pypi/warehouse#21142](https://github.com/pypi/warehouse/issues/21142), a PyPI contributor named three causes:

1. OSV sent advisories without a content type, and PyPI rejected some of them. OSV [fixed this](https://github.com/google/osv.dev/pull/6599).
2. A CDN problem at PyPI. PyPI fixed this.
3. When an advisory names several packages, OSV's [publisher](https://github.com/google/osv.dev/blob/3e5abe47f74a5f6e4ae48ad1d25c61ccd6db8cb0/gcp/functions/pypi/main.py#L51) sends PyPI only the first. This is still open.

The third cause is visible in the data. For GitHub advisories that name several packages, PyPI returned the GitHub advisory as its own record for 601 of 605 first packages and for 1 of 1,073 later ones. Another 1,030 of the later ones are still covered, because PyPI returned a separate PyPA record that gives the GitHub ID as an alias.

Of the 143 missing outside TensorFlow, 119 come only from records that name the package first, 20 only from records that name it later, and 4 from both. For the first group, loss in delivery (causes 1 and 2) is the likely reason. We have not proved it record by record.

## Read the check

| Exit code | Meaning |
| --- | --- |
| 0 | These two reports list the same vulnerabilities. If both are empty, that means only that both listed nothing. |
| 1 | They differ. Each difference is listed with its package, version, IDs and fix versions. |
| 2 | They cannot be compared. The packages or versions differ, a package was skipped, there are no packages, or a file is missing, cut short or malformed. |

- **Exit code 0 is not a pass.** Both reports may list the same ten vulnerabilities. Keep acting on what pip-audit finds.
- **Label the files correctly.** The JSON does not record which service produced it, so `check.py` cannot tell if you swapped them.
- **In CI, let both audits finish.** pip-audit exits with 1 when it finds something, which can stop the job before the second audit. Start without old report files, so that a failed audit leaves no file and `check.py` exits with 2.
- **A package that is not on PyPI gives exit code 2.** The `pypi` service skips it. Leave it out of the file and check it another way.
- **Fix versions are printed, not compared.** If both reports list the same vulnerability with different fix versions, that is not a difference here.
- **One vulnerability can have several IDs.** Records in one report that share an ID, directly or through a third record, count as one. If a shared ID joins two CVEs, a report that lists only one of them still counts as a match.

## Recount it

`replay.py` recounts every count above from saved data, except the `mako` example. It needs Python 3.10 or later and no network.

```sh
git clone https://github.com/hermes-labs-ai/research-playground
cd research-playground/examples/audit-gap
python3 replay.py
```

```text
captured 2026-12-28T19:40:22Z to 2026-12-28T19:49:17Z
OSV export sha256 6a2225c66993fa0f4ccad54dc49ae7f441163c27e5c8729a6a397c91d96e5d7b

Advisory and package records checked                                14862
Projects                                                            1624
Records missing on the newest affected release                      465
The same, with GHSA and PYSEC copies joined                         373
Outside TensorFlow                                                  143
  not reported on any release we asked about                        142
  packages those are in                                             85
  reported on another release                                       1
  every record names the package first                              119
  every record names it later                                       20
  some first, some later                                            4
TensorFlow                                                          230
  TensorFlow, reported on another release                           218
  TensorFlow, not reported on any release we asked about            12
  TensorFlow, newest affected release is 2.5.0                      114
  TensorFlow, newest affected release is 2.7.0                      110
GHSA record returned for the first of several packages              601 of 605
GHSA record returned for a later package                            1 of 1073
  later packages with the GHSA ID only as an alias of a PyPA record 1030
Packages in the saved pip-audit reports                             88
  only in -s pypi                                                   0
  only in -s osv                                                    104
  packages where -s pypi lists nothing and -s osv something         39

REPRODUCED: the snapshot and every count match the README.
```

Exit code 0 means every count was reproduced, 1 means something differs and 2 means the recount could not run. `python3 -m unittest` runs the tests offline.

**How we counted.** We took every PyPI advisory in OSV's export except withdrawn ones and malware reports, and kept those listing a release that still has files on PyPI. We asked PyPI about at least one listed release for each. If an ID or alias was absent from any of those answers, we asked again about the newest listed release, leaving out pre-releases where possible. If it was still absent there, we counted it. An advisory that PyPI reported every time in the first round was not asked about again, so the count may be low. "Any release we asked about" includes releases of the package that the advisory does not list.

`snapshot.json.gz` holds every answer from all three rounds. To make a new one, install `packaging` and run `python3 capture.py new.json.gz`. It downloads about 40 MB from OSV, asks PyPI about 4,000 times with at most 8 requests at once, and took about nine minutes. Then run `python3 replay.py --snapshot new.json.gz`. It exits with 1 because the data has changed, and shows what moved.

## Who found this

The gap was already known. We add the count and the check.

- [al62to](https://github.com/al62to) reported it in [pypi/warehouse#21142](https://github.com/pypi/warehouse/issues/21142) and kept checking which advisories came back.
- [Alc-Alc](https://github.com/Alc-Alc) traced the causes on the PyPI side and named all three there. [another-rex](https://github.com/another-rex) wrote the OSV fix for the first.
- [phlppgdfry](https://github.com/phlppgdfry) reported the TensorFlow version ranges in [pypa/advisory-database#460](https://github.com/pypa/advisory-database/issues/460).
- [pip-audit#274](https://github.com/pypa/pip-audit/issues/274) asked in 2022 for pip-audit to use both services or say that they may differ. The missing advisory in that report was fixed at the time.

Our own [supersearch release workflow](https://github.com/hermes-labs-ai/supersearch/blob/main/.github/workflows/publish.yml) currently runs pip-audit 2.10.1 with the default service only.

## Data and licence

The advisory data comes from the [PyPA Advisory Database](https://github.com/pypa/advisory-database), the [GitHub Advisory Database](https://github.com/github/advisory-database) and, for four records, [OSS-Fuzz](https://github.com/google/oss-fuzz-vulns), through [OSV](https://google.github.io/osv.dev/data/). All three are licensed under [CC BY 4.0](https://creativecommons.org/licenses/by/4.0/). We trimmed the data: the snapshot keeps IDs, aliases, package names and release numbers, and the saved pip-audit reports have their descriptions removed.
