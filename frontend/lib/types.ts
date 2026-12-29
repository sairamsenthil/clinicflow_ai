export interface UserResponse {
  id: string;
  clinic_id: string;
  full_name: string;
  email: string;
  role: string;
}

export interface AuthResponse {
  access_token: string;
  token_type: string;
  user: UserResponse;
}

export interface LoginRequest {
  clinic_id: string;
  email: string;
  password: string;
}

export interface PatientRegistrationRequest {
  clinic_id: string;
  full_name: string;
  email: string;
  phone?: string | null;
  password: string;
}

export type ConfirmationStatus =
  | "not_required"
  | "pending"
  | "confirmed"
  | "rejected"
  | string;

export interface ChatRequest {
  message: string;
  conversation_id?: string;
}

export interface ChatConfirmationRequest {
  conversation_id: string;
  confirmed: boolean;
}

export interface ChatResponse {
  conversation_id: string;
  response: string;
  requires_confirmation: boolean;
  confirmation_status: ConfirmationStatus;
  workflow_action: string | null;
  appointment_created: boolean;
  interrupted: boolean;
}

export interface ChatMessage {
  id: string;
  role: "user" | "assistant";
  content: string;
  createdAt: string;
  status?: "sent" | "failed";
  meta?: {
    requiresConfirmation?: boolean;
    confirmationStatus?: ConfirmationStatus;
    workflowAction?: string | null;
    appointmentCreated?: boolean;
    interrupted?: boolean;
  };
}

export interface ChatThread {
  conversationId: string;
  title: string;
  messages: ChatMessage[];
  createdAt: string;
  updatedAt: string;
}

export type AppointmentStatus =
  | "pending"
  | "confirmed"
  | "cancelled"
  | "completed"
  | "no_show"
  | string;

export interface AppointmentCreateRequest {
  doctor_id: string;
  start_at: string;
  end_at: string;
}

export interface AppointmentResponse {
  id: string;
  clinic_id: string;
  patient_id: string;
  doctor_id: string;
  start_at: string;
  end_at: string;
  status: AppointmentStatus;
  created_at: string;

  doctor_name: string;
  doctor_qualification?: string | null;
  specialisation_name: string;
  clinic_name: string;
  clinic_address?: string | null;
  clinic_phone?: string | null;
  clinic_email?: string | null;
}

export interface AvailabilitySlotResponse {
  start_at: string;
  end_at: string;
}

export interface DoctorResponse {
  doctor_id: string;
  doctor_name: string;
  qualification: string | null;
  specialisation: string | null;
  appointment_duration_minutes: number;
}

export interface SpecialisationResponse {
  specialisation_id: string;
  name: string;
  description: string | null;
}

export interface WorkflowStartResponse {
  thread_id: string;
  confirmation_status: ConfirmationStatus;
  requires_confirmation: boolean;
  response: string;
}

export interface WorkflowConfirmationResponse {
  thread_id: string;
  confirmation_status: ConfirmationStatus;
  response: string;
  appointment_created?: boolean;
  appointment_id?: string | null;
  error?: string | null;
}

export interface SavedDoctorDirectoryEntry {
  id: string;
  label: string;
  specialisation?: string;
}
