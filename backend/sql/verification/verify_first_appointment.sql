-- 1. Verify appointment record
SELECT
    id,
    clinic_id,
    patient_id,
    doctor_id,
    start_at,
    end_at,
    status,
    created_at
FROM appointments
WHERE id = '7db5911b-11bc-43fb-9ef5-25b0572d800b';


-- 2. Verify corresponding audit log
SELECT
    id,
    clinic_id,
    user_id,
    action,
    resource_type,
    resource_id,
    created_at
FROM audit_logs
WHERE resource_id = '7db5911b-11bc-43fb-9ef5-25b0572d800b';