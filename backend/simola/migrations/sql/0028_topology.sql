-- PRD v2.33 (FR-REG-010, D:TOPO): the drawing of a system's topology, as an Admin last saved it. One row per system;
-- none until somebody saves one. It names equipment by its id and sites by their slug, so new names show at once.
-- Addresses typed into it are for Admins only: the server leaves them out of every other answer. Nothing counts it.
-- Additive only (NFR-OPS-002).
CREATE TABLE topology (
    system_id  smallint PRIMARY KEY REFERENCES system (id),
    drawing    jsonb NOT NULL CHECK (jsonb_typeof(drawing) = 'object'),
    version    integer NOT NULL CHECK (version > 0),   -- a save that began from an older one is refused
    saved_by   text NOT NULL,
    saved_at   timestamptz NOT NULL DEFAULT now()
);
