"""
See src/matching/relevance.py for why this filter exists: a query for a
product that does not exist (e.g. "iphone 18 pro max") still gets 40
confidently-ranked results from Google Shopping, because the upstream search
falls back to "anything in the same rough category" instead of reporting no
match. This filter is what turns that into an honest empty result.
"""

from src.adapters.base import Listing
from src.matching.relevance import filter_by_relevance


def _listing(title: str, idx: int) -> Listing:
    return Listing(source="test", source_item_id=str(idx), title=title, price=100.0)


def _titles(query: str, raw_titles: list[str]) -> list[str]:
    listings = [_listing(t, i) for i, t in enumerate(raw_titles)]
    return [l.title for l in filter_by_relevance(query, listings)]


NONEXISTENT_PRODUCT_RESULTS = [
    "OnePlus 15R",
    "Vivo V80 5G",
    "Nothing Phone Pro 5G",
    "Samsung Galaxy F36 5g",
    "JioPhone Prima 4G",
    "Motorola Edge 60 Pro",
    "Lava Bold N4 Pro 5G",
]


def test_query_for_nonexistent_product_returns_nothing():
    """None of these titles have anything to do with "iPhone 18" -- the
    upstream API's generic category fallback, not a real match."""
    kept = _titles("iphone 18 pro max 1 tb", NONEXISTENT_PRODUCT_RESULTS)
    assert kept == []


def test_marketing_suffix_alone_is_not_enough():
    """"Pro" recurs across unrelated product lines and must not, by itself,
    make an unrelated listing look relevant."""
    kept = _titles("apple iphone pro", [
        "Motorola Edge 60 Pro", "Nothing Phone Pro", "Samsung Galaxy Pro",
    ])
    assert kept == []


def test_already_relevant_batch_is_not_filtered():
    """If most of the batch already matches the query, every query token is
    "non-distinctive" (matches most of the batch) and nothing is dropped --
    a good query must not lose results to its own success."""
    titles = [f"Apple iPhone 15 128GB variant {i}" for i in range(10)]
    kept = _titles("iphone 15 128gb", titles)
    assert len(kept) == len(titles)


def test_storage_variant_filters_the_mismatched_ones():
    titles = [
        "Apple iPhone 15 128GB Blue",
        "Apple iPhone 15 (128 GB) Black",   # space between number and unit
        "Apple iPhone 15 256GB Blue",
        "Apple iPhone 15 256GB Black",
    ]
    kept = _titles("iphone 15 128gb", titles)
    assert "256GB" not in " ".join(kept)
    assert len(kept) == 2


def test_space_separated_unit_is_not_penalised():
    """"128 GB" and "128GB" must tokenise the same way, or a listing that
    merely phrases storage with a space falls out of a storage query."""
    titles = [
        "Apple iPhone 15 (128 GB) Black",
        "Apple iPhone 15 256GB Black",
        "Apple iPhone 15 256GB Blue",
    ]
    kept = _titles("iphone 15 128gb", titles)
    assert kept == ["Apple iPhone 15 (128 GB) Black"]


def test_empty_query_is_a_no_op():
    """Category-chip browsing sends an empty query; nothing should be
    dropped just because there's no search text."""
    titles = ["Anything", "Something else", "A third thing"]
    assert _titles("", titles) == titles


def test_small_result_set_is_not_filtered():
    """Too few listings to trust a document-frequency computation."""
    titles = ["Totally unrelated product"]
    assert _titles("iphone 18 pro max", titles) == titles
