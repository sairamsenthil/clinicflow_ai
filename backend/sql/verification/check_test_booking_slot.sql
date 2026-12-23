-- 1. Check clinic holiday
SELECT *
FROM clinic_holidays
WHERE clinic_id = 'f7246795-f1cb-4dc8-b1d4-eed34e819e15'
  AND holiday_date = '2026-12-22';


-- 2. Check doctor availability conflicts
SELECT id, start_at, end_at, status
FROM appointments
WHERE doctor_id = '133d67fc-798f-4439-862e-81e25ef0a102'
  AND status IN ('pending', 'confirmed')
  AND start_at < TIMESTAMPTZ '2026-12-22 10:30:00+05:30'
  AND end_at > TIMESTAMPTZ '2026-12-22 10:00:00+05:30';


-- 3. Check patient availability conflicts
SELECT id, start_at, end_at, status
FROM appointments
WHERE clinic_id = 'f7246795-f1cb-4dc8-b1d4-eed34e819e15'
  AND patient_id = 'c302f818-00ee-4848-90b2-52a859180294'
  AND status IN ('pending', 'confirmed')
  AND start_at < TIMESTAMPTZ '2026-12-22 10:30:00+05:30'
  AND end_at > TIMESTAMPTZ '2026-12-22 10:00:00+05:30';