import type { Metadata } from "next";

import { CheckWorkspace } from "@/components/CheckWorkspace";

export const metadata: Metadata = {
  title: "Check Workspace",
  description:
    "Inspect suspicious SMS messages, links, and screenshots with real-time evidence-backed verdicts.",
};

export default function AppPage() {
  return <CheckWorkspace />;
}
