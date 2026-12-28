import { Alert } from "@/components/ui/alert";
import { env } from "@/lib/env";

export function EnvErrorBanner() {
  if (env.isClinicConfigured) return null;
  return (
    <Alert variant="warning" title="Clinic configuration missing" className="mb-4">
      Set <code className="font-mono text-[11px]">NEXT_PUBLIC_CLINIC_ID</code> in{" "}
      <code className="font-mono text-[11px]">frontend/.env.local</code> and
      restart the Next.js server before signing in.
    </Alert>
  );
}
