import "./globals.css";
import type { Metadata } from "next";

export const metadata: Metadata = { title: "Atlas RAG", description: "Ask questions, get cited answers." };

export default function RootLayout({ children }: { children: React.ReactNode }) {
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
