import type { ReactNode } from "react";
import {
  AlertCircle,
  AlertTriangle,
  CheckCircle2,
  Info,
} from "lucide-react";
import { cn } from "@/lib/utils";

type AlertVariant = "error" | "warning" | "success" | "info";

const styles: Record<
  AlertVariant,
  { container: string; iconColor: string; Icon: typeof Info }
> = {
  error: {
    container: "bg-rose-50/90 border-rose-200 text-rose-800",
    iconColor: "text-rose-600",
    Icon: AlertCircle,
  },
  warning: {
    container: "bg-amber-50/90 border-amber-200 text-amber-900",
    iconColor: "text-amber-600",
    Icon: AlertTriangle,
  },
  success: {
    container: "bg-emerald-50/90 border-emerald-200 text-emerald-900",
    iconColor: "text-emerald-600",
    Icon: CheckCircle2,
  },
  info: {
    container: "bg-teal-50/80 border-teal-200/80 text-teal-900",
    iconColor: "text-teal-600",
    Icon: Info,
  },
};

export interface AlertProps {
  variant?: AlertVariant;
  title?: string;
  children: ReactNode;
  className?: string;
}

export function Alert({
  variant = "info",
  title,
  children,
  className,
}: AlertProps) {
  const { container, iconColor, Icon } = styles[variant];
  return (
    <div
      role="alert"
      className={cn(
        "flex items-start gap-2.5 rounded-lg border px-3.5 py-2.5 text-xs leading-relaxed",
        container,
        className
      )}
    >
      <Icon className={cn("mt-0.5 h-4 w-4 shrink-0", iconColor)} />
      <div className="min-w-0 flex-1">
        {title && <p className="font-semibold mb-0.5">{title}</p>}
        <div>{children}</div>
      </div>
    </div>
  );
}
