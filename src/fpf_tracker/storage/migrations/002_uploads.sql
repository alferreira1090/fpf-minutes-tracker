CREATE TABLE upload_batches (
    id uuid PRIMARY KEY,
    club_id bigint NOT NULL REFERENCES clubs(id),
    league_label text,
    expires_at timestamptz NOT NULL DEFAULT (clock_timestamp() + interval '1 hour')
);
CREATE INDEX upload_batches_expiry ON upload_batches(expires_at);

CREATE TABLE upload_files (
    batch_id uuid NOT NULL REFERENCES upload_batches(id) ON DELETE CASCADE,
    file_index integer NOT NULL CHECK (file_index >= 0),
    filename text NOT NULL,
    size bigint NOT NULL CHECK (size >= 0),
    outcome jsonb,
    PRIMARY KEY (batch_id, file_index)
);

CREATE TABLE upload_chunks (
    batch_id uuid NOT NULL,
    file_index integer NOT NULL,
    chunk_index integer NOT NULL CHECK (chunk_index >= 0),
    digest bytea NOT NULL,
    data bytea,
    PRIMARY KEY (batch_id, file_index, chunk_index),
    FOREIGN KEY (batch_id, file_index) REFERENCES upload_files(batch_id, file_index) ON DELETE CASCADE
);
