# Did your CSV loader put every value under the right column name?

The US Federal Election Commission (FEC) publishes a [file of 2024 presidential contributions from Wyoming](https://www.fec.gov/files/bulk-downloads/Presidential_Map/2024/P00000001/P00000001-WY.zip). Its header has 18 fields. Each of its 38,456 data rows has 19, because every row ends with a comma. Hugging Face `load_dataset("csv")` loads all the rows without an error or a warning, and all 18 columns are wrong: `cmte_id` holds the candidate ID, `cand_id` holds the candidate name, and so on.

`load_dataset` reads CSV files with pandas. When the first data row has more fields than the header, pandas treats the leading fields as row labels, so every name moves to a later field. This is [documented pandas behavior](https://pandas.pydata.org/docs/user_guide/io.html#index-columns-and-trailing-delimiters), not a pandas bug, and it is [not our discovery](#already-reported).

Some files are meant to load this way. R's [`write.table`](https://stat.ethz.ch/R-manual/R-devel/library/utils/html/write.table.html) writes row names without a column name by default, and pandas then puts every column under its right name.

**What to do depends on the extra fields:**

| Extra fields | Rows wider than the header | Do this |
| --- | --- | --- |
| All empty | Every row, by the same number of fields, as in the FEC file | Load with `index_col=False`. Every FEC column is then aligned. |
| All empty | Only some, or by different numbers | Check the wider rows first. If they only end in extra commas, load with `index_col=False`. If a comma split a value, repair the file. |
| Some hold text | Every row, by the same number of fields | Check the first field. If it is a row label, the default load is right and the header only lacks a name for it. Otherwise repair the file. |
| Some hold text | Only some, or by different numbers | Repair the file. |

If any extra field holds text, `index_col=False` would cut that text off.

```python
load_dataset("csv", data_files="P00000001-WY.csv", index_col=False)
```

## Check your own file

`check.py` reads the file with Python's `csv` module, loads it with the library you have installed, and compares every named column in every row. Run it with the Python that has your `datasets` or `pandas`, version 3.10 or later.

```sh
git clone https://github.com/hermes-labs-ai/research-playground
cd research-playground/examples/shifted-columns
python3 check.py samples/trailing-commas.csv
```

```text
Header fields: 3. Data rows: 3. Rows wider than the header: 3 (first: data row 1).
Columns not aligned: 3 of 3
  id: 3 of 3 rows differ. 3 hold the next column's value.
  text: 3 of 3 rows differ. 3 hold the next column's value.
  label: 3 of 3 rows differ. 3 hold the next column's value.
Row labels made from the leading fields: __index_level_0__
What to do: load with index_col=False. Every extra field is empty.
```

Add `--index-col-false` to test that repair before you use it, or `--loader pandas` to check `pandas.read_csv` instead of `datasets`. The report shows column names and counts, never cell values.

| Exit code | Meaning |
| --- | --- |
| 0 | Every named column is aligned with the file. |
| 1 | A column is not aligned, or a row has text beyond the last header. This includes files with unnamed row labels, which can be right as they are. The report then says what to check. |
| 2 | The check cannot decide or could not run. |

- **Exit code 0 does not mean the values are untouched.** Changes of type are ignored, so `007` loaded as `7` and `NA` loaded as missing both count as aligned.
- **Exit code 2 comes without repair advice.** It covers another delimiter, text that is not UTF-8, empty or repeated header names, rows shorter than the header, no data rows, a CSV parsing error, more than one file, a loader error and a missing library.
- **Another delimiter can be missed if a header name contains a comma.** The check then recognizes only semicolon, tab, pipe, caret and Control-A, and it gives exit code 2 for any header that contains one of them.
- **Row labels with an empty last column look like trailing commas.** If the first field of your file is a row label, keep the default load, even if the report suggests `index_col=False`.
- **If only some rows are wider, look at those rows.** A stray comma moves the rest of its own row. If that row's last field was empty, the extra field is empty too, and `index_col=False` leaves that row wrong with exit code 0. The report says when only some rows are wider.
- **Lost records are a different check.** [Reconcile invoices by ID](../invoice-reconciliation) shows how equal counts and totals can hide one.

### If you only want to check the file

`csv-quality-gate structure`, which Hermes Labs also makes, already finds rows wider than the header without loading anything:

```sh
pip install csv-quality-gate==0.4.0
csv-quality-gate structure samples/trailing-commas.csv
```

This example adds what the loaders do with such a file, and whether `index_col=False` repairs the load or loses text.

## What the loaders do

One comma is enough. In `samples/stray-comma.csv` only the first data row has an extra, unquoted comma, and the two undamaged rows shift as well. The second row of that file is `t2,app crashes,bug`:

| Library | What you get for row 2 |
| --- | --- |
| `datasets` 5.2.0 | `id` is "app crashes", `text` is "bug", `label` is missing |
| LlamaIndex, `SimpleDirectoryReader` (readers-file 0.8.0) | The text "app crashes, bug, nan". The ID is gone. |
| DeepEval 4.3.7, `add_test_cases_from_csv_file` | Asked for `id` and `text`, it returns "app crashes" and "bug" |

The same extra comma in a later row stops `datasets` with an error. Only the first data row decides whether pandas makes row labels.

With `datasets`, three more things hide the shift:

- **`__index_level_0__` may be your first column.** If a dataset that came from a CSV has it, check it before you remove it.
- **It is not always there.** With the IDs 1, 2 and 3 in `samples/numbered.csv`, the columns shift and no extra column appears. Declaring `features` removes it as well.
- **One bad file can hide behind a good one.** With declared features, a clean file and one with trailing commas load as a single dataset. The first half is right and the second half is shifted.

`index_col=False` gives the right rows for the trailing commas in `datasets` and in LlamaIndex, where you pass it as `PandasCSVReader(pandas_config={"index_col": False})`. For the stray comma it puts the undamaged rows right and drops the label "billing" from the first. The DeepEval method has no such option, so repair the file first.

On the FEC file, none of the 17 committee IDs appear in the text LlamaIndex loads by default. When DeepEval is asked for `cmte_id`, it returns the candidate ID in every row.

## Run the replay

It needs Python 3.12 to 3.14, a connection to PyPI and about 950 MB of disk space. It installs pinned releases in three temporary environments and loads the files in [`samples`](samples), which are synthetic. No account, API key or AI model is used.

```sh
python3 replay.py
```

It prints every loaded row and ends with:

```text
REPRODUCED: all three libraries shift the columns of both bad files. In datasets and LlamaIndex,
index_col=False repairs the trailing commas and cuts text off the row with the stray comma.
```

Exit code 0 means every row and exit code matched, 1 means something differs and 2 means the replay could not run. `python3 -m unittest` tests both scripts offline with stand-ins for the libraries.

## Already reported

pandas users have reported this since 2012, and the maintainers have explained that it is deliberate: some programs, such as R, write row names without a header for them.

- [Issue 2442](https://github.com/pandas-dev/pandas/issues/2442), opened by [wesm](https://github.com/wesm) in 2012, covers trailing delimiters. The FEC's files already come up in that discussion, and so does the idea of `index_col=False`.
- [Issue 2886](https://github.com/pandas-dev/pandas/issues/2886) by [dragoljub](https://github.com/dragoljub) covers several extra commas per row.
- [Issue 9295](https://github.com/pandas-dev/pandas/issues/9295) by [kousu](https://github.com/kousu) shows one extra comma in the first row shifting every row.
- [Issue 14124](https://github.com/pandas-dev/pandas/issues/14124) by [jzwinck](https://github.com/jzwinck) covers trailing commas. [jorisvandenbossche](https://github.com/jorisvandenbossche) answers there that the behavior is intentional and documented.
- [Issue 15203](https://github.com/pandas-dev/pandas/issues/15203) by [mattayes](https://github.com/mattayes) covers extra fields that become the index.
- [Issue 47490](https://github.com/pandas-dev/pandas/issues/47490) by [vnlitvinov](https://github.com/vnlitvinov) shows that a wide row is handled differently when it comes first. It is the only one of the six still open on December 29, 2026. An open pull request, [72183](https://github.com/pandas-dev/pandas/pull/72183), would treat such a row as a bad line when `on_bad_lines` is `"warn"`, `"skip"` or a function. The default would not change.

## What this does not show

We found one real file. How common this is in data used for AI is unknown.

We downloaded the FEC file on December 29, 2026. The CSV inside the ZIP had the SHA-256 `55184aa1053b982b9ea338940a7e9fb4d799f6051d9aecf4314cad618e0fff57`. The FEC may change it. It holds the names and addresses of private people, so no part of it is in this repository.
