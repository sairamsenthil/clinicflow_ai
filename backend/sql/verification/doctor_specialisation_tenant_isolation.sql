-- ClinicFlow AI
-- Doctor–Specialisation Clinic Isolation
--
-- Purpose:
--   Verify that every doctor references a specialisation belonging to
--   the same clinic, before and after adding the composite foreign key.
--
-- This file contains read-only verification queries.
-- It does not modify database schema or data.
--
-- Proposed database relationship:
--   doctors (clinic_id, specialisation_id)
--       REFERENCES specialisations (clinic_id, id)
--
-- Required constraints:
--   specialisations: UNIQUE (clinic_id, id)
--   doctors: FOREIGN KEY (clinic_id, specialisation_id)
--            REFERENCES specialisations (clinic_id, id)

---------------------------------------------------------------------------
-- 1. PRE-MIGRATION SAFETY CHECK
--    Expected result: zero rows.
--    Any returned row represents a doctor assigned to a specialisation
--    belonging to a different clinic.
---------------------------------------------------------------------------

SELECT
    d.id AS doctor_id,
    d.full_name AS doctor_name,
    d.clinic_id AS doctor_clinic_id,
    s.id AS specialisation_id,
    s.name AS specialisation_name,
    s.clinic_id AS specialisation_clinic_id
FROM doctors AS d
JOIN specialisations AS s
  ON s.id = d.specialisation_id
WHERE d.clinic_id <> s.clinic_id;


---------------------------------------------------------------------------
-- 2. CHECK FOR DOCTORS WITH A MISSING SPECIALISATION
--    Expected result: zero rows.
--    The existing single-column FK should already prevent these, but
--    this is useful as an explicit integrity check.
---------------------------------------------------------------------------

SELECT
    d.id AS doctor_id,
    d.full_name AS doctor_name,
    d.specialisation_id
FROM doctors AS d
LEFT JOIN specialisations AS s
  ON s.id = d.specialisation_id
WHERE s.id IS NULL;


---------------------------------------------------------------------------
-- 3. VERIFY THE NEW UNIQUE CONSTRAINT
--    Run after the migration.
--    Expected: uq_specialisations_clinic_id_id.
---------------------------------------------------------------------------

SELECT
    conname AS constraint_name,
    pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'specialisations'::regclass
  AND conname = 'uq_specialisations_clinic_id_id';


---------------------------------------------------------------------------
-- 4. VERIFY THE NEW COMPOSITE FOREIGN KEY
--    Run after the migration.
--    Expected: fk_doctors_clinic_specialisation.
---------------------------------------------------------------------------

SELECT
    conname AS constraint_name,
    pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'doctors'::regclass
  AND conname = 'fk_doctors_clinic_specialisation';


---------------------------------------------------------------------------
-- 5. LIST ALL FOREIGN KEYS ON DOCTORS
--    Run after the migration to inspect the final relationship structure.
---------------------------------------------------------------------------

SELECT
    conname AS constraint_name,
    pg_get_constraintdef(oid) AS definition
FROM pg_constraint
WHERE conrelid = 'doctors'::regclass
  AND contype = 'f'
ORDER BY conname;


---------------------------------------------------------------------------
-- EXPECTED RESULT
--
-- A doctor may reference a specialisation only when both records share
-- the same clinic_id. PostgreSQL enforces this even if an application
-- code path accidentally attempts to create an invalid relationship.
--------------------------------------------------------------------------- 
