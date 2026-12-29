import { apiRequest } from "@/lib/api/client";
import type { DoctorResponse, SpecialisationResponse } from "@/lib/types";

export function listDoctors(params?: {
  q?: string;
  specialisation?: string;
}): Promise<DoctorResponse[]> {
  const search = new URLSearchParams();
  if (params?.q?.trim()) {
    search.set("q", params.q.trim());
  }
  if (params?.specialisation?.trim()) {
    search.set("specialisation", params.specialisation.trim());
  }
  const query = search.toString();
  return apiRequest<DoctorResponse[]>(
    `/api/v1/doctors/${query ? `?${query}` : ""}`,
    {
      method: "GET",
      auth: true,
    }
  );
}

export function listSpecialisations(): Promise<SpecialisationResponse[]> {
  return apiRequest<SpecialisationResponse[]>("/api/v1/doctors/specialisations", {
    method: "GET",
    auth: true,
  });
}
