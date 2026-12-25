"""Local control records for campaign runs."""

from evalarium.experimental.gabriel.campaigns.core.evidence.receipts import (
    RunReceipt,
    load_receipts,
    merge_receipts,
)


__all__ = [
    "RunReceipt",
    "load_receipts",
    "merge_receipts",
]
