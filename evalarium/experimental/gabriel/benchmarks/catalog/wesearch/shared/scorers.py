"""Shared WeSearch extraction metrics."""

from __future__ import annotations

from collections import Counter

import re


_TOKEN_RE = re.compile(r"[A-Za-z0-9_]+")


def tokenize(text: str) -> list[str]:
    """Return lowercase alphanumeric tokens."""
    return _TOKEN_RE.findall(text.lower())


def token_f1(pred: str, ref: str) -> float:
    """Return token-overlap F1 between prediction and reference."""
    pred_tokens = tokenize(pred)
    ref_tokens = tokenize(ref)
    if not pred_tokens and not ref_tokens:
        return 1.0
    if not pred_tokens or not ref_tokens:
        return 0.0
    common = sum((Counter(pred_tokens) & Counter(ref_tokens)).values())
    if common == 0:
        return 0.0
    precision = common / len(pred_tokens)
    recall = common / len(ref_tokens)
    return 2 * precision * recall / (precision + recall)


def normalized_char_similarity(pred: str, ref: str) -> float:
    """Return bigram Jaccard similarity after whitespace normalization."""
    pred_text = " ".join(pred.split())
    ref_text = " ".join(ref.split())
    if not pred_text and not ref_text:
        return 1.0
    if not pred_text or not ref_text:
        return 0.0

    def bigrams(text: str) -> Counter[str]:
        if len(text) < 2:
            return Counter([text])
        return Counter(text[index : index + 2] for index in range(len(text) - 1))

    pred_bigrams = bigrams(pred_text)
    ref_bigrams = bigrams(ref_text)
    intersection = sum((pred_bigrams & ref_bigrams).values())
    union = sum((pred_bigrams | ref_bigrams).values())
    return intersection / union if union else 1.0


__all__ = ["normalized_char_similarity", "token_f1", "tokenize"]
