import type { Metadata } from "next";
import Link from "next/link";

import { AuthControls } from "@/components/auth-controls";

import "./globals.css";

export const metadata: Metadata = {
  title: "Project Intelligence",
  description: "AI-native project planning and delivery workspace",
};

export default function RootLayout({ children }: LayoutProps<"/">) {
  return (
    <html lang="en" className="h-full antialiased">
      <body className="min-h-full bg-slate-50 text-slate-900">
        <header className="border-b border-slate-200 bg-white">
          <div className="mx-auto flex max-w-7xl items-center justify-between gap-4 px-6 py-3">
            <Link className="font-semibold text-slate-950" href="/">
              Project Intelligence
            </Link>
            <AuthControls />
          </div>
        </header>
        {children}
      </body>
    </html>
  );
}
