-- PRD v2.32 (FR-REG-008, D:EQUIP): the code of supporting equipment can change. Its earlier codes are kept, so a link
-- with an old one still opens it; other applications go by the id. Additive only (NFR-OPS-002).
ALTER TABLE equipment ADD COLUMN former_codes text[] NOT NULL DEFAULT '{}';
