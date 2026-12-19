// Type for "anything React can show"
import type { ReactNode } from "react";
// The shared sign-in and the frame around every page
import { AuthProvider } from "@/components/auth";
import { Shell } from "@/components/shell";
// The design used by all pages
import "./globals.css";

// The browser tab title
export const metadata = { title: "MarketLane Campaign Lab" };

// The frame around every page; children is the current page
export default function RootLayout({ children }: { children: ReactNode }) {
  return (
    <html lang="en">
      <body>
        <AuthProvider>
          <Shell>{children}</Shell>
        </AuthProvider>
      </body>
    </html>
  );
}
