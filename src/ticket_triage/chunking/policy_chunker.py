import re
from functools import lru_cache

from chonkie import NeuralChunker, RecursiveChunker
from chonkie.refinery.overlap import OverlapRefinery
from chonkie.types import Chunk
from chonkie.types.recursive import RecursiveLevel, RecursiveRules

from ticket_triage.repositories.policy_repo import PolicyChunkRecord

_DEFAULT_TOKENIZER = "character"
_DEFAULT_NEURAL_MODEL = "mirth/chonky_distilbert_base_uncased_1"
_HEADING_LINE = re.compile(r"^(#{1,6})\s+")
_TABLE_ROW = re.compile(r"^\s*\|")
_MAX_ATOMIC_SECTION_CHARS = 1600


@lru_cache(maxsize=1)
def _policy_recursive_rules() -> RecursiveRules:
    return RecursiveRules(
        levels=[
            RecursiveLevel(delimiters=["\n\n", "\r\n\n"], include_delim="prev"),
            RecursiveLevel(delimiters=["\n### ", "\n## ", "\n# "], include_delim="next"),
            RecursiveLevel(delimiters=[". ", "! ", "? "], include_delim="prev"),
            RecursiveLevel(delimiters=["; "], include_delim="prev"),
            RecursiveLevel(whitespace=True, include_delim="prev"),
        ],
    )


@lru_cache(maxsize=4)
def _recursive_chunker(chunk_size: int, min_characters_per_chunk: int) -> RecursiveChunker:
    return RecursiveChunker(
        tokenizer=_DEFAULT_TOKENIZER,
        chunk_size=chunk_size,
        min_characters_per_chunk=min_characters_per_chunk,
        rules=_policy_recursive_rules(),
    )


@lru_cache(maxsize=4)
def _neural_chunker(min_characters_per_chunk: int, model: str) -> NeuralChunker:
    return NeuralChunker(
        model=model,
        device_map="cpu",
        min_characters_per_chunk=min_characters_per_chunk,
    )


@lru_cache(maxsize=2)
def _overlap_refinery(context_size: int) -> OverlapRefinery:
    return OverlapRefinery(
        tokenizer=_DEFAULT_TOKENIZER,
        context_size=context_size,
        method="prefix",
        merge=True,
        inplace=False,
    )


def _heading_level(line: str) -> int | None:
    match = _HEADING_LINE.match(line)
    if not match:
        return None
    return len(match.group(1))


def _section_slices(markdown: str) -> list[tuple[str, int, int]]:
    lines = markdown.splitlines(keepends=True)
    headings: list[tuple[int, int, str]] = []
    offset = 0
    for line in lines:
        level = _heading_level(line)
        if level is not None:
            headings.append((offset, level, line))
        offset += len(line)
    if not headings:
        return [("", 0, len(markdown))]

    slices: list[tuple[str, int, int]] = []
    for index, (start, level, _heading_line) in enumerate(headings):
        if level >= 4:
            continue
        end = len(markdown)
        boundary_level = 2 if level == 1 else level
        has_child_heading = False
        for next_start, next_level, _ in headings[index + 1 :]:
            if next_level <= boundary_level:
                end = next_start
                break
            if next_level == level + 1:
                has_child_heading = True
        if has_child_heading and level >= 2:
            continue
        body = markdown[start:end].strip()
        if not body or body == "---":
            continue
        parent_line = ""
        for _prev_start, prev_level, prev_line in reversed(headings[:index]):
            if prev_level < level:
                parent_line = prev_line.strip()
                break
        prefix = f"{parent_line}\n\n" if parent_line and level >= 3 else ""
        slices.append((prefix, start, end))
    return slices


def _section_has_table(text: str) -> bool:
    return any(_TABLE_ROW.match(line) for line in text.splitlines())


def _keep_section_intact(text: str) -> bool:
    if len(text.strip()) > _MAX_ATOMIC_SECTION_CHARS:
        return False
    return _section_has_table(text) or "```" in text


def _chunk_section_text(
    text: str,
  *,
    chunk_size: int,
    min_characters_per_chunk: int,
    neural_model: str,
) -> list[str]:
    stripped = text.strip()
    if not stripped:
        return []

    if len(stripped) <= chunk_size:
        return [stripped]

    if _keep_section_intact(stripped):
        return [stripped]

    neural_threshold = chunk_size * 2
    if (
        not _section_has_table(stripped)
        and "```" not in stripped
        and len(stripped) > neural_threshold
    ):
        neural = _neural_chunker(min_characters_per_chunk, neural_model)
        pieces = [c.text.strip() for c in neural.chunk(stripped) if c.text.strip()]
        if pieces and all(len(p) >= min_characters_per_chunk for p in pieces):
            return pieces

    chunker = _recursive_chunker(chunk_size, min_characters_per_chunk)
    pieces = [c.text.strip() for c in chunker.chunk(stripped) if c.text.strip()]
    return _coalesce_short_pieces(pieces, min_characters_per_chunk)


def _coalesce_short_pieces(pieces: list[str], min_characters_per_chunk: int) -> list[str]:
    merged = list(pieces)
    while len(merged) > 1 and len(merged[-1]) < min_characters_per_chunk:
        merged[-2] = f"{merged[-2]}\n\n{merged[-1]}".strip()
        merged.pop()
    return merged


def _merge_context_prefix(prefix: str, chunk_text: str) -> str:
    body = chunk_text.strip()
    if not prefix.strip():
        return body
    if body.startswith(prefix.strip()):
        return body
    return f"{prefix.strip()}\n\n{body}"


def chunk_policy_markdown(
    markdown: str,
    document_title: str,
    *,
    chunk_size: int,
    min_characters_per_chunk: int,
    overlap_characters: int,
    neural_model: str = _DEFAULT_NEURAL_MODEL,
) -> list[PolicyChunkRecord]:
    texts: list[str] = []
    for prefix, start, end in _section_slices(markdown):
        section_body = markdown[start:end]
        for piece in _chunk_section_text(
            section_body,
            chunk_size=chunk_size,
            min_characters_per_chunk=min_characters_per_chunk,
            neural_model=neural_model,
        ):
            texts.append(_merge_context_prefix(prefix, piece).strip())

    if overlap_characters > 0 and len(texts) > 1:
        overlapped = _overlap_refinery(overlap_characters).refine([Chunk(text=t) for t in texts])
        texts = [chunk.text.strip() for chunk in overlapped if chunk.text.strip()]

    records: list[PolicyChunkRecord] = []
    for content in texts:
        records.append(
            PolicyChunkRecord(
                chunk_id=f"{document_title}:{len(records)}",
                document_title=document_title,
                content=content,
            )
        )
    return records