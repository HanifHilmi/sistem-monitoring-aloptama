-- PRD v2.31 (FR-REG-008, D:EQUIP): the station's supporting equipment, such as servers, computers, links and power.
-- It is never counted anywhere: the figures read ``component`` only. A part record belongs either to a sensor or to a
-- piece of equipment. The list itself is not in this file: the repository is public, so it is loaded once with
-- `simola import-equipment`. Additive only (NFR-OPS-002): earlier code reads parts by their component.
CREATE TABLE equipment (
    id              integer GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    system_id       smallint NOT NULL REFERENCES system (id),
    -- other applications keep their history under it: chosen once, never changed
    code            text NOT NULL CHECK (code ~ '^[A-Z0-9]+(-[A-Z0-9]+)*$' AND length(code) <= 20),
    name            text NOT NULL CHECK (length(btrim(name)) BETWEEN 1 AND 60),
    site_id         smallint REFERENCES site (id),             -- null: the server room and the clients
    cdp_id          smallint UNIQUE REFERENCES cdp_node (id),  -- a computer SIMOLA reads from
    in_service_from timestamptz,
    in_service_to   timestamptz,
    notes           text CHECK (notes IS NULL OR length(notes) <= 500),
    created_by      text NOT NULL,
    created_at      timestamptz NOT NULL DEFAULT now(),
    updated_by      text,
    updated_at      timestamptz,
    UNIQUE (system_id, code),
    CHECK (in_service_from < in_service_to),
    CHECK (cdp_id IS NULL OR in_service_to IS NULL)            -- SIMOLA still reads it
);

ALTER TABLE component_part ALTER COLUMN component_id DROP NOT NULL;
ALTER TABLE component_part ADD COLUMN equipment_id integer REFERENCES equipment (id);
ALTER TABLE component_part ADD CONSTRAINT component_part_owner CHECK (num_nonnulls(component_id, equipment_id) = 1);
CREATE INDEX component_part_equipment ON component_part (equipment_id, id) WHERE equipment_id IS NOT NULL;
