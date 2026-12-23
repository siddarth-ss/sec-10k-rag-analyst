from eval import key_numbers, contains_number, score


def test_compare_takes_two_numbers():
    assert key_numbers("$391,035 million vs $245,122 million", "compare") == ["391,035", "245,122"]


def test_lookup_takes_one_number():
    assert key_numbers("$391,035 million vs $245,122 million", "lookup") == ["391,035"]


def test_ignores_commas():
    assert contains_number("$155237 million", "155,237")


def test_unanswerable_correct_when_refused():
    q = {"type": "unanswerable", "relevant_chunk_ids": []}
    row = score(q, "I don't know based on the provided filings.", [])
    assert row["correct"] is True

def test_rejects_2_15_for_2_1():
    assert contains_number("about 2.15 million", "2.1") is False

def test_compare_missing_one_number():
    q = {"type": "compare", "expected_answer": "2.1 million vs 167,000", "relevant_chunk_ids": []}
    row = score(q, "Walmart has 2.1 million associates.", [])
    assert row["correct"] is False
    assert row["missing_numbers"] == ["167,000"]