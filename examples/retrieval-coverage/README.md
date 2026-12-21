# What did your retrieval score leave out?

Three runs score 0.50 on the same two judged questions. In one, the system skips the second question. In another, it returns a document ID the corpus does not contain. In the third, it returns an available document that does not answer the question.

From the repository root, run:

```sh
python3 examples/retrieval-coverage/replay.py
```

The exercise runs offline with Python 3.10 or later. Before running it, predict how many topics will still have a result after the scorer discards unknown document IDs.

| Second topic | Topics with results | Unknown IDs | Release nDCG@10 |
| --- | ---: | ---: | ---: |
| Omitted | 1 of 2 | 0 | 0.50 |
| Unknown document ID | 1 of 2 | 1 | 0.50 |
| Valid but irrelevant document | 2 of 2 | 0 | 0.50 |
| Valid and relevant document | 2 of 2 | 0 | 1.00 |
| All judgments explicitly zero | 2 of 2 | 0 | 0.50 |

The last row changes the gold judgment for the second topic. The simple scorer drops that topic and reports 1.00 across one topic. The release scorer keeps it and reports 0.50 across two. When comparing runs, check both the number of topics with usable results and which judged topics are included in the average.

Hermes Labs verified the five fictional cases with [both RETECO Track 2 scoring programs at the same revision](https://github.com/DataScienceUIBK/RETECO/tree/069fd1bc88ae5f480f5e9c82986803624f295438/starter_kit). This local exercise illustrates those cases. The two public development domains checked, economics and robotics, contained 167 topics in total and had no topics with only zero judgments. The exercise makes no claim about hidden test data or leaderboard results. [Development data](https://huggingface.co/datasets/DataScience-UIBK/RETECO-SemEval2027) · [Task and evaluation](https://datascienceuibk.github.io/RETECO/evaluation.html)

Original exercise by Hermes Labs, [CC BY 4.0](../../LICENSE).
