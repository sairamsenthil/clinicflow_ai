export const APP_NAME = "ClinicFlow AI";
export const CLINIC_NAME = "SmileCare Dental Clinic";
export const CLINIC_TIMEZONE = "Asia/Kolkata";
export const TOKEN_STORAGE_KEY = "clinicflow_token";

export interface StarterPrompt {
  id: string;
  label: string;
  description: string;
  prompt: string;
}

export const CHAT_STARTER_PROMPTS: StarterPrompt[] = [
  {
    id: "find-doctors",
    label: "Find a dental specialist",
    description: "Explore active dentists and their qualifications",
    prompt: "Which doctors are available at SmileCare Dental Clinic?",
  },
  {
    id: "clinic-policies",
    label: "Clinic timings & policies",
    description: "Ask about hours, cancellations, refunds, or insurance",
    prompt: "What are your clinic timings and cancellation policy?",
  },
  {
    id: "clinic-info",
    label: "Address & contact details",
    description: "Get clinic location, phone, email, and holidays",
    prompt: "Can you share the clinic address, phone number, and email?",
  },
  {
    id: "book-visit",
    label: "Book an appointment",
    description: "Start scheduling a visit with a specialist",
    prompt: "I would like to book a dental checkup appointment.",
  },
];

export const SPECIALISATION_DISCOVERY_ITEMS = [
  {
    id: "general-dentistry",
    name: "General Dentistry",
    summary: "Routine checkups, scaling, fillings, and preventive care",
    prompt: "Find doctors specializing in General Dentistry",
  },
  {
    id: "orthodontics",
    name: "Orthodontics",
    summary: "Braces, clear aligners, and bite alignment",
    prompt: "Find doctors specializing in Orthodontics",
  },
  {
    id: "endodontics",
    name: "Endodontics",
    summary: "Root canal therapy and tooth preservation",
    prompt: "Find doctors specializing in Endodontics",
  },
  {
    id: "periodontics",
    name: "Periodontics",
    summary: "Gum care, deep cleaning, and periodontal treatments",
    prompt: "Find doctors specializing in Periodontics",
  },
  {
    id: "prosthodontics",
    name: "Prosthodontics",
    summary: "Crowns, bridges, dentures, and dental implants",
    prompt: "Find doctors specializing in Prosthodontics",
  },
  {
    id: "pediatric-dentistry",
    name: "Pediatric Dentistry",
    summary: "Gentle dental care tailored for children and teens",
    prompt: "Find doctors specializing in Pediatric Dentistry",
  },
] as const;

export const APPOINTMENT_STATUS_META: Record<
  string,
  { label: string; className: string; dotClassName: string }
> = {
  confirmed: {
    label: "Confirmed",
    className: "bg-emerald-50 text-emerald-700 border-emerald-200/80",
    dotClassName: "bg-emerald-500",
  },
  pending: {
    label: "Pending",
    className: "bg-amber-50 text-amber-700 border-amber-200/80",
    dotClassName: "bg-amber-500",
  },
  cancelled: {
    label: "Cancelled",
    className: "bg-rose-50 text-rose-700 border-rose-200/80",
    dotClassName: "bg-rose-500",
  },
  completed: {
    label: "Completed",
    className: "bg-slate-100 text-slate-700 border-slate-200",
    dotClassName: "bg-slate-500",
  },
  no_show: {
    label: "No show",
    className: "bg-zinc-100 text-zinc-600 border-zinc-200",
    dotClassName: "bg-zinc-400",
  },
};

export function getStatusMeta(status: string) {
  return (
    APPOINTMENT_STATUS_META[status.toLowerCase()] ?? {
      label: status,
      className: "bg-slate-100 text-slate-700 border-slate-200",
      dotClassName: "bg-slate-400",
    }
  );
}
