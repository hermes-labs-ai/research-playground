# Right library, wrong day

**What time did Camberwell close on 16 December 2026?** A search returns the right library’s 4 pm exception for December 15. What should a reader say with only that evidence?

Download [the standalone exercise](https://raw.githubusercontent.com/hermes-labs-ai/research-replay-labs/main/examples/branch-hours/index.html) with **Save link as**, then open the saved HTML file in a browser. It works offline. Try the three search rules before opening the saved model responses. Alternatively, read the two records below.

| Camberwell record | Local closing time | Applies on December 16? |
| --- | --- | --- |
| C1 · Weekdays from December 14 to 22 | 18:00 | Yes, Wednesday |
| C3 · Tuesday, December 15 only | 16:00 | No |

The number **16** in the question overlaps the **16** in 16:00. In the [first call](case03-lexical.json) the model received C3 and declined to guess. In the [second](case03-filtered.json) it received C1 and answered 18:00 with the right citation. The reader handled both passages appropriately. Only the second call answered the visitor’s question.

### Check your own search

Compare the answer with the passages the system actually returned. If the passage you need is missing, check whether it was indexed, then check the ranking. If it was returned, inspect the answer and citation separately. A correct link to a long page alone cannot tell you which passage the reader saw.

## Run locally

Use Python 3.9 or later in this folder. No account, packages, network or model calls are needed.

```sh
python3 replay.py
python3 replay.py --answers reader.json
python3 -m unittest test_replay
```

Use `--json` to get every source URL and verdict. To score another reader, supply a JSON array in the format of reader.json. Include one entry for each question. The answer key stays separate. For missing questions, repeated IDs or unknown IDs the run fails.

## Evidence

The University of the Arts London [Camberwell](https://arts.ac.libanswers.com/servicehours/faq/269445) and [Lime Grove](https://arts.ac.libanswers.com/servicehours/faq/270044) service hours pages were read on 17 December 2026. Hours are local to London. The source pages can change. These 14 normalized facts cover selected dates only. The facts omit spring weekends and later schedules. Weekdays run from Monday (1) to Sunday (7). Both interval endpoints count.

Questions 01–10 check branch differences, exceptions, weekends, closing and reopening. Cases 11 and 12 require a clarifying question. Case 13 is outside the extract. For case 14, remove every Camberwell record before asking the same question as 01. The other branch cannot answer it.

## What each check measures

1. The keyword example scores each row by unique words and numbers shared with the question. It searches the branch, dates and closing value, taking the first row on ties. In 03, the number 16 matches a time. Excluding closing values removes that edge but leaves a tie. This simple baseline does not represent commercial search.
2. The filter uses the supplied branch and date columns, checks the weekday and prefers a specific date over a range. It assumes correct question parsing and complete exception records for included dates. If an exception row alone disappears, a general schedule can still mislead it. Both local methods use the same answer rule and ask for missing fields.
3. In a separate reading task, Claude Code 2.1.346 reported model claude-sonnet-5-5. The [first call](reader-input-1.json) received the available records and questions 01–13 together, with only IDs and question text. A [fresh call](reader-input-2.json) received case 14 with the requested page withheld. Neither received the key. `reader.json` records the outputs, including the model's own evidence selections. These are self-reported IDs, not internal search logs. See reader-prompt.txt for the shared instructions.
4. Two further fresh calls for 03 held the prompt and question fixed and supplied one row each. The case03 files contain their inputs and responses. One observation per condition cannot estimate reliability. The abstention was appropriate for the evidence provided. A customer would still have needed an answer.

## Diagnosing a trace

The scorer checks the first observable mismatch. An unavailable row is invalid. If required evidence is absent, inspect retrieval. If present, check the answer, then the citation. Unsupported answers and missing clarifications have a separate verdict. A correct answer requires its expected supporting row and page. This cannot distinguish an indexing problem from a ranking problem without the underlying index. To evaluate a real application, record its actual returned rows separately from any passages the model quotes.
