import type { Metadata } from "next";
import "@fontsource-variable/pretendard";
import "@fontsource-variable/jetbrains-mono";
import "./globals.css";

export const metadata: Metadata = {
  title: "aing harness",
  description: "저장소 구조에 맞는 에이전트 설정을 PR 하나로 받아요.",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="ko">
      <body>{children}</body>
    </html>
  );
}
