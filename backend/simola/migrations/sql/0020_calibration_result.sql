-- PRD v2.15 (FR-REG-005, D:LAIK): what the calibration certificate says about the component: laik (fit for operation)
-- or tidak laik. Empty while the certificate is in process, and on certificates entered before v2.15. A result needs
-- the certificate's validation date. Additive only: earlier code ignores the column (NFR-OPS-002).
ALTER TABLE calibration_record
    ADD COLUMN result text,
    ADD CONSTRAINT calibration_result_known CHECK (result IS NULL OR result IN ('laik', 'tidak_laik')),
    ADD CONSTRAINT calibration_result_validated CHECK (result IS NULL OR validated_on IS NOT NULL);
