# Registry normalization

The ClinicalTrials.gov normalizer preserves the original payload and raw recruitment status alongside normalized fields. Unknown statuses remain unknown. Partial dates retain their original text without inventing missing components. Registry recruitment status, location recruitment status and verified participant availability are separate fields.

CTRI and WHO mappings are not operational. Define and test source-specific mappings against authorized samples before activation. Preserve original values and leave unavailable fields null.
