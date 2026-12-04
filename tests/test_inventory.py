import pytest

from cloudpurge.inventory import collect_pages


def test_collect_pages_follows_skip_token():
    calls = []
    responses = [
        {"data": [{"id": "one"}], "skip_token": "next-page", "result_truncated": "true"},
        {"data": [{"id": "two"}], "result_truncated": "false"},
    ]

    def fetch(options):
        calls.append(options)
        return responses.pop(0)

    assert collect_pages(fetch, page_size=500) == [{"id": "one"}, {"id": "two"}]
    assert calls == [{"$top": 500}, {"$skipToken": "next-page"}]


def test_collect_pages_fails_closed_when_truncated_without_token():
    with pytest.raises(RuntimeError, match="inventory is incomplete"):
        collect_pages(lambda _options: {"data": [], "resultTruncated": "true"})


def test_collect_pages_detects_repeated_skip_token():
    response = {"data": [{"id": "one"}], "$skipToken": "same", "resultTruncated": "true"}
    with pytest.raises(RuntimeError, match="repeated paging token"):
        collect_pages(lambda _options: response)


def test_page_size_is_within_resource_graph_limits():
    with pytest.raises(ValueError):
        collect_pages(lambda _options: {}, page_size=1001)


def test_page_limit_prevents_unbounded_paging():
    calls = 0

    def fetch(_options):
        nonlocal calls
        calls += 1
        return {"data": [], "$skipToken": f"next-{calls}", "resultTruncated": "true"}

    with pytest.raises(RuntimeError, match="safety limit"):
        collect_pages(fetch, max_pages=2)
