"use client";

import { useParams } from "next/navigation";
import { RepoView } from "./RepoView";

export function RepoRoute() {
  const { owner, repo } = useParams<{ owner: string; repo: string }>();
  return <RepoView key={`${owner}/${repo}`} owner={owner} name={repo} />;
}
