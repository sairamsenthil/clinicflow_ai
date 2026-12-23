-- ClinicFlow AI
-- Appointment overlap protection (PostgreSQL)
--
-- Purpose:
--   Prevent two active appointments for the same dentist from overlapping.
--
-- IMPORTANT:
--   The production schema change was applied through the Alembic migration:
--   29fb3a0be736_add_appointment_overlap_constraint.py
--   This file is a reusable SQL reference and verification script.
--   Keep Alembic as the source of truth for schema migrations.
--
-- Active statuses:
--   pending, confirmed
--
-- Time range:
--   [) includes the start and excludes the end, so appointments may be
--   scheduled back-to-back (for example, 10:00-10:30 and 10:30-11:00).

---------------------------------------------------------------------------
-- 1. PRE-MIGRATION SAFETY CHECK
--    Run before adding the exclusion constraint to an existing database.
--    Expected result: zero rows.
---------------------------------------------------------------------------

SELECT
    a1.id AS appointment_1,
    a2.id AS appointment_2,
    a1.doctor_id,
    a1.start_at AS first_start,
    a1.end_at AS first_end,
    a2.start_at AS second_start,
    a2.end_at AS second_end
FROM appointments AS a1
JOIN appointments AS a2
  ON a1.doctor_id = a2.doctor_id
 AND a1.id < a2.id
 AND tstzrange(a1.start_at, a1.end_at, '[)')
     && tstzrange(a2.start_at, a2.end_at, '[)')
WHERE a1.status IN ('pending', 'confirmed')
  AND a2.status IN ('pending', 'confirmed');


---------------------------------------------------------------------------
-- 2. MIGRATION SQL REFERENCE
--    Already applied through Alembic revision 29fb3a0be736.
--    Do not run this separately on a database managed by Alembic.
---------------------------------------------------------------------------

-- Required GiST operator support for UUID equality:
-- CREATE EXTENSION IF NOT EXISTS btree_gist;

-- Database-level protection:
-- ALTER TABLE appointments
-- ADD CONSTRAINT ex_appointments_no_doctor_overlap
-- EXCLUDE USING gist (
--     doctor_id WITH =,
--     tstzrange(start_at, end_at, '[)') WITH &&
-- )
-- WHERE (status IN ('pending', 'confirmed'));


---------------------------------------------------------------------------
-- 3. VERIFY THE CONSTRAINT
--    Safe, read-only query. Expected: one row.
---------------------------------------------------------------------------

SELECT
    conname AS constraint_name,
    pg_get_constraintdef(oid) AS constraint_definition
FROM pg_constraint
WHERE conname = 'ex_appointments_no_doctor_overlap';


---------------------------------------------------------------------------
-- 4. VERIFY THE REQUIRED EXTENSION
--    Safe, read-only query. Expected: btree_gist.
---------------------------------------------------------------------------

SELECT
    extname AS extension_name,
    extversion AS extension_version
FROM pg_extension
WHERE extname = 'btree_gist';


---------------------------------------------------------------------------
-- 5. OPTIONAL: CHECK FOR CURRENT ACTIVE APPOINTMENT OVERLAPS
--    Safe, read-only diagnostic query. Expected: zero rows.
---------------------------------------------------------------------------

SELECT
    a1.id AS appointment_1,
    a2.id AS appointment_2,
    a1.doctor_id,
    a1.start_at AS first_start,
    a1.end_at AS first_end,
    a2.start_at AS second_start,
    a2.end_at AS second_end
FROM appointments AS a1
JOIN appointments AS a2
  ON a1.doctor_id = a2.doctor_id
 AND a1.id < a2.id
 AND tstzrange(a1.start_at, a1.end_at, '[)')
     && tstzrange(a2.start_at, a2.end_at, '[)')
WHERE a1.status IN ('pending', 'confirmed')
  AND a2.status IN ('pending', 'confirmed');


---------------------------------------------------------------------------
-- 6. ROLLBACK REFERENCE
--    Normally use `alembic downgrade 0cc360275fdd` to reverse this
--    revision in a controlled development environment.
--    The SQL equivalent of dropping only this constraint is below.
--    Do not run unless intentionally reversing the protection.
---------------------------------------------------------------------------

-- ALTER TABLE appointments
-- DROP CONSTRAINT IF EXISTS ex_appointments_no_doctor_overlap;

-- Note: The Alembic downgrade drops the constraint but leaves btree_gist
-- installed. The extension may be used by other database constraints.


---------------------------------------------------------------------------
-- 7. DIAGNOSTIC: LIST APPOINTMENTS FOR A DOCTOR ON A SPECIFIC DATE
--    Read-only query. No database changes.
---------------------------------------------------------------------------

SELECT
    id AS appointment_id,
    clinic_id,
    patient_id,
    doctor_id,
    start_at AT TIME ZONE 'Asia/Kolkata' AS start_ist,
    end_at AT TIME ZONE 'Asia/Kolkata' AS end_ist,
    status
FROM appointments
WHERE doctor_id = '133d67fc-798f-4439-862e-81e25ef0a102'
  AND (start_at AT TIME ZONE 'Asia/Kolkata')::date = DATE '2026-12-24'
ORDER BY start_at;