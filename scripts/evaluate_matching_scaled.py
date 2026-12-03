# -*- coding: utf-8 -*-
"""
Entity-resolution evaluation on a larger, less hand-curated set (~50-100 listings).

WHY THIS SCRIPT EXISTS. `scripts/evaluate_matching.py` reports a clean 1.000 F1
on `data/sample_listings.json` -- 15 listings, 7 products, hand-built
specifically to demonstrate the specification-veto mechanism. That number is
real, but it is easy to mistake for "the resolver is perfect," which is not a
claim this project makes or needs. This script answers the natural follow-up --
"what happens on a bigger, messier set you didn't hand-pick?" -- using a second
source of ground truth that is just as honest, but was not built by curating
pairs to prove a point:

    data/catalogue.json already carries a `title_variants` list per product --
    alternate phrasings ("APPLE iPhone 15 128 GB Blue Smartphone" vs
    "iPhone 15 - 128GB - Blue (Unlocked)") meant to imitate how different
    retailers word the same listing. It existed in the fixture, unused, before
    this script wired it up.

GROUND TRUTH, NOT MANUAL LABELLING. Every listing here is generated from one of
`SyntheticMarketAdapter`'s four seller profiles against a real catalogue
product, so `raw["product_id"]` IS the correct cluster -- known by construction,
not eyeballed by a human afterwards. Each of the (up to) 4 sellers for a product
is assigned a different title phrasing (cycling through the title plus its
variants), so the text genuinely varies the way four different retailer feeds
would, rather than four sellers listing the identical string -- which would
make resolution trivially easy and prove nothing.

Scope: smartphone / laptop / audio / wearable categories only -- the ones with
real near-duplicate hazards (storage tiers, model generations), which is the
whole reason this project enforces a specification veto in the first place.

Run:  python -m scripts.evaluate_matching_scaled
"""

from __future__ import annotations

import sys
from itertools import combinations
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(ROOT))

from src.adapters.synthetic_adapter import synthetic_market  # noqa: E402
from src.catalogue import FileCatalogue  # noqa: E402
from src.matching.embedder import Embedder  # noqa: E402
from src.matching.resolver import EntityResolver  # noqa: E402

CATEGORIES = {"smartphone", "laptop", "audio", "wearable"}


def pairwise_prf(clusters, gold_by_key):
    pred_pairs = set()
    for c in clusters:
        for a, b in combinations(sorted(l.key for l in c.listings), 2):
            pred_pairs.add((a, b))

    by_gold: dict[str, list[str]] = {}
    for key, g in gold_by_key.items():
        by_gold.setdefault(g, []).append(key)
    true_pairs = set()
    for keys in by_gold.values():
        for a, b in combinations(sorted(keys), 2):
            true_pairs.add((a, b))

    tp = len(pred_pairs & true_pairs)
    fp = len(pred_pairs - true_pairs)
    fn = len(true_pairs - pred_pairs)
    prec = tp / (tp + fp) if tp + fp else 0.0
    rec = tp / (tp + fn) if tp + fn else 0.0
    f1 = 2 * prec * rec / (prec + rec) if prec + rec else 0.0
    return prec, rec, f1, tp, fp, fn, pred_pairs - true_pairs, true_pairs - pred_pairs


def build_listings() -> tuple[list, dict]:
    """Up to 4 differently-worded listings per product, for the hard categories."""
    products = [p for p in FileCatalogue().all_products() if p.category in CATEGORIES]
    adapters = synthetic_market(products=products)  # one per seller archetype

    listings = []
    gold: dict[str, str] = {}
    for product in products:
        variants = [product.title] + list((product.raw or {}).get("title_variants") or [])
        for i, adapter in enumerate(adapters):
            offer = adapter.listings_on(adapter.as_of, query="", limit=10_000)
            offer = next((l for l in offer if l.raw.get("product_id") == product.product_id), None)
            if offer is None:
                continue  # stockout that day for this seller -- a real adapter behaviour, left alone
            # Reword exactly as a different retailer's copy would -- the catalogue
            # product identity (and hence the gold label) is unchanged either way.
            offer.title = variants[i % len(variants)]
            listings.append(offer)
            gold[offer.key] = product.product_id

    return listings, gold


def main() -> int:
    listings, gold = build_listings()
    embedder = Embedder()
    resolver = EntityResolver(embedder=embedder, use_blocking=True, enforce_model_constraint=True)
    clusters = resolver.resolve(listings)

    prec, rec, f1, tp, fp, fn, fp_pairs, fn_pairs = pairwise_prf(clusters, gold)

    print(f"\nEmbedding backend : {embedder.backend}")
    print(f"Listings          : {len(listings)}  (products: {len(set(gold.values()))}, "
          f"categories: {sorted(CATEGORIES)})")
    print(f"Predicted clusters: {len(clusters)}")
    print(f"\n{'Precision':<12}{'Recall':<12}{'F1':<12}{'TP':<6}{'FP':<6}{'FN':<6}")
    print(f"{prec:<12.3f}{rec:<12.3f}{f1:<12.3f}{tp:<6}{fp:<6}{fn:<6}")

    by_key = {l.key: l for l in listings}
    if fp_pairs:
        print(f"\nFalse merges ({len(fp_pairs)}) -- different products placed in one cluster:")
        for a, b in sorted(fp_pairs)[:15]:
            print(f"    {by_key[a].title[:48]:<48} | {by_key[b].title[:48]}")
    if fn_pairs:
        print(f"\nMissed merges ({len(fn_pairs)}) -- same product split across clusters:")
        for a, b in sorted(fn_pairs)[:15]:
            print(f"    {by_key[a].title[:48]:<48} | {by_key[b].title[:48]}")
    if not fp_pairs and not fn_pairs:
        print("\nNo errors on this set either -- report this honestly, including the "
              "set size and category scope above, rather than treating it as a bigger "
              "version of the same claim.")
    print()
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
