import pytest
from chonkie.types import Chunk

from ticket_triage.chunking import policy_chunker
from ticket_triage.chunking.policy_chunker import chunk_policy_markdown


class _ParagraphNeuralChunker:
    def chunk(self, text: str) -> list[Chunk]:
        return [Chunk(text=part) for part in text.split("\n\n") if part.strip()]


def test_chunk_policy_markdown_uses_document_title_in_chunk_ids(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(
        policy_chunker,
        "_neural_chunker",
        lambda min_characters_per_chunk, model: _ParagraphNeuralChunker(),
    )
    records = chunk_policy_markdown(
        "# Billing\n\nRefund within 14 days.\n\n## Account\n\nPassword reset is self-serve.",
        "handbook",
        chunk_size=400,
        min_characters_per_chunk=80,
        overlap_characters=0,
    )
    assert records
    assert all(record.chunk_id.startswith("handbook:") for record in records)
    assert all(record.document_title == "handbook" for record in records)
    assert all(record.content for record in records)


def test_table_section_stays_single_chunk(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr(
        policy_chunker,
        "_neural_chunker",
        lambda min_characters_per_chunk, model: _ParagraphNeuralChunker(),
    )
    markdown = (
        "## Billing\n\n"
        "### Refunds\n\n"
        "| Rule | Value |\n"
        "|------|-------|\n"
        "| Window | 14 days |\n\n"
        "Renewals are non-refundable unless required by law."
    )
    records = chunk_policy_markdown(
        markdown,
        "handbook",
        chunk_size=200,
        min_characters_per_chunk=80,
        overlap_characters=0,
    )
    with_table = [record for record in records if "| Rule |" in record.content]
    assert len(with_table) == 1
    assert "| Window | 14 days |" in with_table[0].content