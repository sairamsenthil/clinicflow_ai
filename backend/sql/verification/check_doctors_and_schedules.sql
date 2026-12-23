SELECT
    d.full_name,
    s.name AS specialisation,
    d.appointment_duration_minutes,
    d.is_active
FROM doctors d
JOIN specialisations s
    ON s.id = d.specialisation_id
   AND s.clinic_id = d.clinic_id
WHERE d.clinic_id = 'f7246795-f1cb-4dc8-b1d4-eed34e819e15'
ORDER BY d.full_name;

SELECT
    d.full_name,
    ds.weekday,
    ds.start_time,
    ds.end_time,
    ds.is_active
FROM doctor_schedules ds
JOIN doctors d ON d.id = ds.doctor_id
WHERE d.clinic_id = 'f7246795-f1cb-4dc8-b1d4-eed34e819e15'
ORDER BY d.full_name, ds.weekday;