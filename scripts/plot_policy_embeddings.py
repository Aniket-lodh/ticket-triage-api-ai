import asyncio
from pathlib import Path

import asyncpg
import matplotlib.pyplot as plt
import numpy as np
import umap

from ticket_triage.config import get_settings

OUTPUT = Path(__file__).resolve().parent.parent / "tmp" / "policy_embeddings_2d.png"


def parse_pgvector(raw: object) -> np.ndarray:
    if isinstance(raw, (list, tuple)):
        return np.asarray(raw, dtype=np.float64)
    text = str(raw).strip()
    if text.startswith("[") and text.endswith("]"):
        text = text[1:-1]
    return np.fromstring(text, sep=",", dtype=np.float64)


async def load_rows(dsn: str) -> list[asyncpg.Record]:
    conn = await asyncpg.connect(dsn)
    try:
        return await conn.fetch(
            """
            SELECT chunk_id, content, embedding::text AS embedding_text
            FROM policy_chunks
            WHERE embedding IS NOT NULL
            ORDER BY chunk_id
            """
        )
    finally:
        await conn.close()


def main() -> None:
    settings = get_settings()
    dsn = settings.database_url.replace("postgresql+asyncpg://", "postgresql://", 1)
    rows = asyncio.run(load_rows(dsn))
    if len(rows) < 2:
        raise SystemExit(f"Need at least 2 chunks with embeddings, found {len(rows)}")

    ids = [r["chunk_id"] for r in rows]
    snippets = [str(r["content"])[:60].replace("\n", " ") for r in rows]
    X = np.vstack([parse_pgvector(r["embedding_text"]) for r in rows])

    n_neighbors = min(15, max(2, len(rows) - 1))
    xy = umap.UMAP(
        n_components=2, metric="cosine", n_neighbors=n_neighbors, random_state=42
    ).fit_transform(X)

    OUTPUT.parent.mkdir(parents=True, exist_ok=True)
    fig, ax = plt.subplots(figsize=(10, 6))
    ax.scatter(xy[:, 0], xy[:, 1], s=120)
    for i, (x, y) in enumerate(xy):
        ax.annotate(str(i), (x, y), xytext=(4, 4), textcoords="offset points")
    ax.set_title("Policy chunks (2D map)")
    fig.text(
        0.02, 0.02, "\n".join(f"{i}: {ids[i]} — {s}…" for i, s in enumerate(snippets)), fontsize=6
    )
    fig.savefig(OUTPUT, dpi=150)
    plt.close(fig)
    print(f"Open: {OUTPUT}")


if __name__ == "__main__":
    main()
