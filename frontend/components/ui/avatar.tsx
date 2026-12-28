import { cn } from "@/lib/utils";
import { getInitials } from "@/lib/format";

export interface AvatarProps {
  name: string;
  size?: "sm" | "md" | "lg";
  className?: string;
}

const sizeMap = {
  sm: "h-7 w-7 text-[11px]",
  md: "h-9 w-9 text-xs",
  lg: "h-11 w-11 text-sm",
};

export function Avatar({ name, size = "md", className }: AvatarProps) {
  return (
    <div
      aria-hidden="true"
      className={cn(
        "inline-flex shrink-0 items-center justify-center rounded-full bg-teal-50 font-semibold text-teal-800 ring-1 ring-inset ring-teal-200/80 select-none",
        sizeMap[size],
        className
      )}
    >
      {getInitials(name)}
    </div>
  );
}
