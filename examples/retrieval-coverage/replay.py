"""Compare retrieval coverage and nDCG@10 on two fictional topics."""

from math import log2
from statistics import mean


CORPUS_IDS = {"A", "B", "C"}
CASES = (
    ("Omitted", None, 1),
    ("Unknown document ID", "stale", 1),
    ("Valid but irrelevant document", "C", 1),
    ("Valid and relevant document", "B", 1),
    ("Zero-only relevance judgments", "B", 0),
)


def discounted_gain(grades):
    return sum(grade / log2(rank + 1) for rank, grade in enumerate(grades[:10], 1))


def compare(second_document, second_grade):
    # Topic 1 always retrieves its relevant document. Topic 2 varies by case.
    judgments = {1: {"A": 1}, 2: {"B": second_grade, "C": 0}}
    submitted = {1: ["A"]}
    if second_document is not None:
        submitted[2] = [second_document]

    # A submitted topic can have no usable documents after corpus validation.
    usable = {
        topic: [document for document in documents if document in CORPUS_IDS]
        for topic, documents in submitted.items()
    }
    usable_topics = sum(bool(documents) for documents in usable.values())
    unknown_ids = sum(len(documents) - len(usable[topic]) for topic, documents in submitted.items())

    topic_scores = {}
    positive_topics = set()
    for topic, grades in judgments.items():
        ideal_gain = discounted_gain(sorted(grades.values(), reverse=True))
        if ideal_gain:
            positive_topics.add(topic)
            retrieved_grades = [grades.get(document, 0) for document in usable.get(topic, [])]
            topic_scores[topic] = discounted_gain(retrieved_grades) / ideal_gain
        else:
            topic_scores[topic] = 0.0

    positive_missing = len(positive_topics - submitted.keys())
    positive_score = mean(topic_scores[topic] for topic in positive_topics)
    all_judged_score = mean(topic_scores.values())
    return positive_missing, usable_topics, len(judgments), unknown_ids, positive_score, all_judged_score


def main():
    print(
        "Second topic | Positive-only missing from run | Usable topics | Unknown IDs"
        " | Positive-only nDCG@10 | All-judged nDCG@10"
    )
    for label, document, grade in CASES:
        missing, usable, total, unknown, positive_score, all_score = compare(document, grade)
        print(
            f"{label} | {missing} | {usable} of {total} | {unknown}"
            f" | {positive_score:.2f} | {all_score:.2f}"
        )


if __name__ == "__main__":
    main()
