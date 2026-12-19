CREATE TABLE policy_chunks (
    chunk_id TEXT PRIMARY KEY,
    document_title TEXT NOT NULL,
    content TEXT NOT NULL,
    embedding vector(1536),
    created_at TIMESTAMPTZ NOT NULL DEFAULT now()
);

CREATE INDEX policy_chunks_document_title_idx ON policy_chunks (document_title);

CREATE INDEX policy_chunks_embedding_hnsw_idx
    ON policy_chunks USING hnsw (embedding vector_cosine_ops);