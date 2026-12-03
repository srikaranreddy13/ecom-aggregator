"""
Query-relevance filtering.

WHY THIS EXISTS. Google Shopping (via SerpApi) does not return "no results" for
a query it cannot really match -- it falls back to a loose, generic set of
results in the same rough category. Searching "iphone 18 pro max 1 tb" (not a
real product) returned 40 listings for a OnePlus, a Vivo, a JioPhone, several
no-name Android handsets -- anything tagged as a phone, because nothing
actually named "iPhone 18" exists for it to match. The pipeline fetched and
rendered all 40 as if they were candidate answers, with confident TOPSIS
scores attached, which is actively misleading: a ranked, scored list of
unrelated products looks like an answer.

This module drops listings that share no distinctive word with the query,
so an unanswerable query produces an honest empty result instead of a
confident wrong one.

WHY DOCUMENT FREQUENCY, NOT A FIXED STOPWORD LIST. "headphones" is a
meaningless filter word for a headphones query (every candidate says
"headphones"), but it is exactly the word you'd want to keep for a query
mixing categories. Instead of guessing a stopword list per category, a query
word is "distinctive" only if it does NOT already appear in most of this
particular result set -- computed fresh per query, from the results that
query actually got. A word that occurs in most of the batch isn't doing any
discriminating work, whether or not it is content-bearing.

WHY A FIXED MARKETING-SUFFIX LIST ON TOP OF THAT. "Pro" occurred in only 17.5%
of the (completely unrelated) results for "iphone 18 pro max 1 tb" -- rare
enough to look "distinctive" by the document-frequency test alone, while
matching "Nothing Phone Pro" and "Motorola Edge 60 Pro". Marketing suffixes
like this recur across unrelated product lines by design (every brand has a
"Pro"), so they are excluded outright rather than trusted to be rare in any
one batch.

FAIL-OPEN, ON PURPOSE, in two places:
  - too few listings, or the query has no tokens worth considering: nothing
    reliable to compute document frequency from, so nothing is dropped.
  - every query token is non-distinctive (matches most of the batch anyway):
    that means the batch is already mostly on-topic, so there is nothing to
    filter -- this is what keeps a perfectly good query (most of this batch
    really is "iPhone 15 128GB") from losing results to its own success.
Only a query whose distinctive words then match ZERO listings returns empty --
that is the one case this module exists to produce.
"""

from __future__ import annotations

import re
from typing import TYPE_CHECKING

if TYPE_CHECKING:
    from ..adapters.base import Listing

_STOPWORDS = {
    "the", "a", "an", "and", "or", "for", "with", "of", "to", "in", "on",
    "by", "is", "are", "this", "that", "my", "me", "best", "buy", "cheap",
    "new", "under", "top", "some", "suggest",
}

# Marketing suffixes reused across unrelated product lines -- see module
# docstring. Matching one of these alone is not evidence of relevance.
_MARKETING_SUFFIXES = {
    "pro", "max", "plus", "ultra", "lite", "mini", "air", "se", "note",
    "edge", "neo", "prime", "5g", "4g", "gen",
}

_TOKEN_RE = re.compile(r"[a-z0-9]+")
# "128 GB" and "128GB" must tokenise identically, or a listing that merely
# phrases its storage with a space falls out of a storage-specific query.
_UNIT_GAP_RE = re.compile(r"(\d)\s+(gb|tb|mb)\b", re.I)

MAX_DISTINCTIVE_DOC_FREQ = 0.6
MIN_LISTINGS_TO_FILTER = 3


def _tokens(text: str) -> set[str]:
    normalised = _UNIT_GAP_RE.sub(r"\1\2", text or "")
    return {
        t for t in _TOKEN_RE.findall(normalised.lower())
        if len(t) >= 2 and t not in _STOPWORDS
    }


def filter_by_relevance(query: str, listings: list[Listing]) -> list[Listing]:
    """Drop listings that share no distinctive word with the query.

    No-op (returns `listings` unchanged) for category browsing (empty query),
    small result sets, and queries where nothing in them is distinctive --
    see the module docstring for why each of those is deliberate.
    """
    query_tokens = _tokens(query)
    if not query_tokens or len(listings) < MIN_LISTINGS_TO_FILTER:
        return listings

    title_tokens = [_tokens(l.title) for l in listings]
    n = len(listings)
    doc_freq = {
        tok: sum(1 for tt in title_tokens if tok in tt) / n
        for tok in query_tokens
    }
    distinctive = {
        tok for tok in query_tokens
        if tok not in _MARKETING_SUFFIXES and doc_freq[tok] <= MAX_DISTINCTIVE_DOC_FREQ
    }
    if not distinctive:
        return listings

    return [l for l, tt in zip(listings, title_tokens) if distinctive & tt]
