const RAW_API_URL = process.env.NEXT_PUBLIC_API_URL ?? "http://127.0.0.1:8000";
const RAW_CLINIC_ID = process.env.NEXT_PUBLIC_CLINIC_ID ?? "";

export const env = {
  apiUrl: RAW_API_URL.replace(/\/+$/, ""),
  clinicId: RAW_CLINIC_ID.trim(),
  isClinicConfigured: RAW_CLINIC_ID.trim().length > 0,
} as const;

export function assertClinicId(): string {
  if (!env.clinicId) {
    throw new Error(
      "NEXT_PUBLIC_CLINIC_ID is not configured. Please add it to frontend/.env.local and restart the dev server."
    );
  }
  return env.clinicId;
}
