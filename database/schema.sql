CREATE TABLE IF NOT EXISTS attractions (
    id INTEGER PRIMARY KEY CHECK (id > 0),
    name TEXT NOT NULL UNIQUE CHECK (length(trim(name)) > 0),
    category TEXT NOT NULL CHECK (category IN
        ('history','culture','architecture','nature','shopping','sightseeing')),
    description TEXT NOT NULL,
    latitude REAL NOT NULL CHECK (latitude BETWEEN -90 AND 90),
    longitude REAL NOT NULL CHECK (longitude BETWEEN -180 AND 180),
    entry_fee INTEGER NOT NULL CHECK (entry_fee >= 0),
    duration_minutes INTEGER NOT NULL CHECK (duration_minutes > 0),
    is_hidden_gem INTEGER NOT NULL CHECK (is_hidden_gem IN (0, 1)),
    image_url TEXT NOT NULL,
    opening_hours TEXT NOT NULL,
    visit_notes TEXT NOT NULL,
    source_url TEXT NOT NULL,
    coordinate_source TEXT NOT NULL,
    verified_at TEXT NOT NULL
) STRICT;
