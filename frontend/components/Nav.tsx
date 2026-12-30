"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";

const PAGES = [{ href: "/", name: "Markets" }, { href: "/portfolio", name: "Portfolio" }];

export function Nav() {
  const path = usePathname();
  return (
    <nav className="nav" aria-label="Pages">
      {PAGES.map((p) => (
        <Link key={p.href} href={p.href} aria-current={path === p.href ? "page" : undefined}>
          {p.name}
        </Link>
      ))}
    </nav>
  );
}
