
-- Check for overlapping active appointments
-- belonging to the same patient within the same clinic.

SELECT
    a1.clinic_id,
    a1.patient_id,
    a1.id AS appointment_1,
    a1.start_at AS appointment_1_start,
    a1.end_at AS appointment_1_end,
    a2.id AS appointment_2,
    a2.start_at AS appointment_2_start,
    a2.end_at AS appointment_2_end
FROM appointments a1
JOIN appointments a2
    ON a1.clinic_id = a2.clinic_id
    AND a1.patient_id = a2.patient_id
    AND a1.id < a2.id
    AND a1.start_at < a2.end_at
    AND a1.end_at > a2.start_at
WHERE
    a1.status IN ('pending', 'confirmed')
    AND a2.status IN ('pending', 'confirmed');
