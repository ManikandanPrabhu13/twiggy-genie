import type { Metadata } from "next";
import { AppProvider } from "@/components/AppContext";
import { AppShell } from "@/components/AppShell";
import "./globals.css";

export const metadata: Metadata = {
  title: "Twiggy Genie — AI Food Intelligence & Discovery",
  description:
    "Conversational food discovery, cross-restaurant intelligence, dietary-aware recommendations, and safe commerce.",
};

export default function RootLayout({
  children,
}: {
  children: React.ReactNode;
}) {
  return (
    <html lang="en">
      <body>
        <AppProvider>
          <AppShell>{children}</AppShell>
        </AppProvider>
      </body>
    </html>
  );
}
