CREATE TABLE match_corrections (
    match_id bigint PRIMARY KEY REFERENCES matches(id) ON DELETE CASCADE,
    fingerprint text NOT NULL,
    items_json text NOT NULL
);
