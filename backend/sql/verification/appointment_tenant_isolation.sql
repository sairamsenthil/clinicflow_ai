
-- ============================================================
-- ClinicFlow AI
-- Appointment Tenant Isolation - Pre-Migration Verification
-- Purpose: Detect cross-clinic appointment references.
-- READ ONLY: No database records or constraints are modified.
-- ============================================================


-- SECTION 1: Appointments referencing patients from another clinic
SELECT
    a.id AS appointment_id,
    a.clinic_id AS appointment_clinic_id,
    u.clinic_id AS patient_clinic_id,
    a.patient_id
FROM appointments a
JOIN users u
    ON u.id = a.patient_id
WHERE a.clinic_id <> u.clinic_id;


-- SECTION 2: Appointments referencing doctors from another clinic
SELECT
    a.id AS appointment_id,
    a.clinic_id AS appointment_clinic_id,
    d.clinic_id AS doctor_clinic_id,
    a.doctor_id
FROM appointments a
JOIN doctors d
    ON d.id = a.doctor_id
WHERE a.clinic_id <> d.clinic_id;


-- SECTION 3: Combined cross-clinic appointment report
SELECT
    a.id AS appointment_id,
    a.clinic_id AS appointment_clinic_id,
    u.clinic_id AS patient_clinic_id,
    d.clinic_id AS doctor_clinic_id,
    a.patient_id,
    a.doctor_id,
    a.status
FROM appointments a
JOIN users u
    ON u.id = a.patient_id
JOIN doctors d
    ON d.id = a.doctor_id
WHERE
    a.clinic_id <> u.clinic_id
    OR a.clinic_id <> d.clinic_id;


-- ============================================================
-- POST-MIGRATION VERIFICATION
-- ============================================================


-- SECTION 4: Verify composite unique constraints

SELECT
    conname AS constraint_name,
    pg_get_constraintdef(oid) AS constraint_definition
FROM pg_constraint
WHERE conrelid IN (
    'users'::regclass,
    'doctors'::regclass
)
AND conname IN (
    'uq_users_clinic_id_id',
    'uq_doctors_clinic_id_id'
)
ORDER BY conname;


-- SECTION 5: Verify appointment composite foreign keys

SELECT
    conname AS constraint_name,
    pg_get_constraintdef(oid) AS constraint_definition
FROM pg_constraint
WHERE conrelid = 'appointments'::regclass
AND conname IN (
    'fk_appointments_clinic_patient',
    'fk_appointments_clinic_doctor'
)
ORDER BY conname;


-- SECTION 6: Verify original clinic FK and overlap protection

SELECT
    conname AS constraint_name,
    contype AS constraint_type,
    pg_get_constraintdef(oid) AS constraint_definition
FROM pg_constraint
WHERE conrelid = 'appointments'::regclass
AND conname IN (
    'appointments_clinic_id_fkey',
    'ex_appointments_no_doctor_overlap'
)
ORDER BY conname;


-- SECTION 7: Verify old independent foreign keys are absent

SELECT
    conname AS constraint_name,
    pg_get_constraintdef(oid) AS constraint_definition
FROM pg_constraint
WHERE conrelid = 'appointments'::regclass
AND conname IN (
    'appointments_patient_id_fkey',
    'appointments_doctor_id_fkey'
);
