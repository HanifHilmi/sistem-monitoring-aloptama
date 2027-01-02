-- PRD v2.46 (FR-L10N-001): on the Indonesian screens the AWOS's category reads "Kat. III" and "Kat. I"; English keeps
-- "CAT.III" and "CAT.I" (Product Owner, 2027-01-02). Every other name still reads the same in both languages (0011).
-- Names only: the systems' codes, which other applications read, don't change.
UPDATE system_type SET name_id = 'AWOS Kat. III' WHERE code = 'AWOS_CAT3';
UPDATE system_type SET name_id = 'AWOS Kat. I' WHERE code = 'AWOS_CAT1';
UPDATE system SET name_id = 'AWOS Kat. III WIDN' WHERE code = 'WIDN-CAT3';
UPDATE system SET name_id = 'AWOS Kat. I WIDB' WHERE code = 'WIDB-CAT1';
