import { Suspense } from "react";
import { RepoRoute } from "@/components/RepoRoute";

export default function RepoPage() {
  return (
    <Suspense fallback={<main className="page" />}>
      <RepoRoute />
    </Suspense>
  );
}
