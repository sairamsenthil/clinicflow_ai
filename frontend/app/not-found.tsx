import Link from "next/link";
import { ArrowLeft, SearchX } from "lucide-react";
import { Button } from "@/components/ui/button";

export default function NotFound() {
  return (
    <div className="flex min-h-screen flex-col items-center justify-center bg-slate-50 px-6 text-center">
      <div className="mb-4 flex h-12 w-12 items-center justify-center rounded-2xl border border-slate-200 bg-white text-slate-500 shadow-xs">
        <SearchX className="h-5 w-5" />
      </div>
      <h1 className="text-xl font-semibold tracking-tight text-slate-900">
        Page not found
      </h1>
      <p className="mt-1.5 max-w-sm text-sm text-slate-500">
        The page you are looking for does not exist or has been moved.
      </p>
      <Link href="/dashboard" className="mt-6">
        <Button variant="primary">
          <ArrowLeft className="h-4 w-4" />
          Back to Overview
        </Button>
      </Link>
    </div>
  );
}
