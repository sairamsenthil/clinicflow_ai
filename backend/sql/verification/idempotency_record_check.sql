SELECT
    id,
    clinic_id,
    user_id,
    idempotency_key,
    request_hash,
    status,
    response_data,
    created_at,
    expires_at
FROM idempotency_records
WHERE idempotency_key = 'clinicflow-idempotency-test-002';


-- ClinicFlow AI
-- Idempotency records verification
-- Purpose: Inspect key ownership, request status, and expiry.
-- Read-only: No database changes.

SELECT
    id,
    clinic_id,
    user_id,
    idempotency_key,
    status,
    created_at,
    expires_at,
    CASE
        WHEN expires_at IS NULL THEN 'NO EXPIRY'
        WHEN expires_at <= NOW() THEN 'EXPIRED'
        ELSE 'ACTIVE'
    END AS expiry_state
FROM idempotency_records
ORDER BY created_at DESC;