"use client";
// The frame around every page: the menu on the left and who is signed in.

import Link from "next/link";
import { usePathname } from "next/navigation";
import type { ReactNode } from "react";
import { useAuth } from "./auth";
import { Icon, PAGES } from "./pages";

export function Shell({ children }: { children: ReactNode }) {
  const path = usePathname();
  const { token, role, signOut } = useAuth();

  return (
    <div className="shell">
      <aside className="side">
        <div className="logo"><span className="logo-mark">M</span> MarketLane Lab</div>
        <nav className="nav">
          {PAGES.map((page) => (
            <Link key={page.href} href={page.href} className={path === page.href ? "active" : ""}>
              <Icon path={page.icon} />
              {page.name}
            </Link>
          ))}
        </nav>
        <div className="who">
          {token ? (
            <>
              Signed in as <strong>{role}</strong>
              <button className="small" onClick={signOut}>Sign out</button>
            </>
          ) : (
            "Not signed in"
          )}
        </div>
      </aside>
      <main className="main">{children}</main>
    </div>
  );
}
