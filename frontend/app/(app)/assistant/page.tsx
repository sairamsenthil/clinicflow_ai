import { Suspense } from "react";
import type { Metadata } from "next";
import { ChatWorkspace } from "@/components/features/chat/chat-workspace";
import { Skeleton } from "@/components/ui/skeleton";

export const metadata: Metadata = {
  title: "AI Receptionist",
};

export default function AssistantPage() {
  return (
    <Suspense
      fallback={
        <div className="flex h-full p-6">
          <Skeleton className="h-full w-full rounded-xl" />
        </div>
      }
    >
      <ChatWorkspace />
    </Suspense>
  );
}
