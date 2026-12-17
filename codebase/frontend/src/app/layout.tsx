// Type for "anything React can show"
import type { ReactNode } from "react";

// The browser tab title
export const metadata = { title: "MarketLane Campaign Lab" };

// The frame around every page; children is the current page
export default function RootLayout({ children }: { children: ReactNode }) {
  // Return the page structure: an English HTML document with the page inside its body
  return (
    <html lang="en">
      <body>{children}</body>
    </html>
  );
}
