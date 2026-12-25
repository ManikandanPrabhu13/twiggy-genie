"use client";

import Link from "next/link";
import { usePathname } from "next/navigation";
import {
  BarChart3,
  Compass,
  Menu,
  Package,
  ShoppingBag,
  SlidersHorizontal,
  Sparkles,
  User,
  X,
} from "lucide-react";
import { useState } from "react";
import { DEMO_USER_LABEL } from "@/lib/api";
import { useApp } from "./AppContext";
import { CartDrawer } from "./CartDrawer";

const NAV_ITEMS = [
  { href: "/", label: "Assistant", icon: Sparkles },
  { href: "/discover", label: "Discover", icon: Compass },
  { href: "/intelligence", label: "Food Intelligence", icon: BarChart3 },
  { href: "/orders", label: "My Orders", icon: Package },
  { href: "/preferences", label: "Preferences", icon: SlidersHorizontal },
];

export function AppShell({ children }: { children: React.ReactNode }) {
  const pathname = usePathname();
  const { cart, setCartDrawerOpen, readiness } = useApp();
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);

  const itemCount =
    cart?.items.reduce((sum, item) => sum + item.quantity, 0) ?? 0;

  return (
    <div className="flex min-h-screen bg-[#faf8f5] text-[#1a1614]">
      {/* Desktop Sidebar */}
      <aside className="hidden w-64 shrink-0 flex-col border-r border-[#e7dfd4] bg-white lg:flex">
        <div className="border-b border-[#e7dfd4] px-5 py-5">
          <Link href="/" className="flex items-center gap-2.5">
            <div className="flex h-9 w-9 items-center justify-center rounded-xl bg-[#d94f2a] text-white shadow-sm">
              <Sparkles className="h-5 w-5" />
            </div>
            <div>
              <span className="font-serif-editorial text-lg font-semibold tracking-tight">
                Twiggy Genie
              </span>
              <p className="text-[11px] text-[#6b6159]">Food Intelligence &amp; AI</p>
            </div>
          </Link>
        </div>

        <nav className="flex-1 space-y-1 p-3">
          {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
            const active =
              href === "/" ? pathname === "/" : pathname.startsWith(href);
            return (
              <Link
                key={href}
                href={href}
                className={`flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium transition-colors ${
                  active
                    ? "bg-[#fdf0eb] text-[#d94f2a]"
                    : "text-[#544a42] hover:bg-[#f4efe8] hover:text-[#1a1614]"
                }`}
              >
                <Icon className="h-4 w-4 shrink-0" />
                {label}
              </Link>
            );
          })}
        </nav>

        <div className="space-y-2 border-t border-[#e7dfd4] p-4">
          <button
            onClick={() => setCartDrawerOpen(true)}
            className="btn-secondary flex w-full items-center justify-between px-3.5 py-2.5 text-sm"
          >
            <span className="inline-flex items-center gap-2">
              <ShoppingBag className="h-4 w-4 text-[#d94f2a]" />
              Cart
            </span>
            <span className="rounded-full bg-[#fdf0eb] px-2 py-0.5 text-xs font-semibold text-[#d94f2a]">
              {itemCount}
            </span>
          </button>

          <div className="rounded-xl bg-[#f4efe8] px-3 py-2.5 text-xs">
            <div className="flex items-center gap-2 font-medium text-[#1a1614]">
              <User className="h-3.5 w-3.5 text-[#6b6159]" />
              {DEMO_USER_LABEL}
            </div>
            <p className="mt-1 text-[11px] text-[#6b6159]">
              DB:{" "}
              <span className="font-medium">
                {readiness?.database === "available"
                  ? "Connected"
                  : "Not configured"}
              </span>
            </p>
          </div>
        </div>
      </aside>

      {/* Main content area */}
      <div className="flex min-w-0 flex-1 flex-col">
        {/* Mobile Header */}
        <header className="sticky top-0 z-30 flex items-center justify-between border-b border-[#e7dfd4] bg-white px-4 py-3 lg:hidden">
          <Link href="/" className="flex items-center gap-2">
            <div className="flex h-8 w-8 items-center justify-center rounded-lg bg-[#d94f2a] text-white">
              <Sparkles className="h-4 w-4" />
            </div>
            <span className="font-serif-editorial text-base font-semibold">
              Twiggy Genie
            </span>
          </Link>

          <div className="flex items-center gap-2">
            <button
              onClick={() => setCartDrawerOpen(true)}
              className="btn-secondary inline-flex items-center gap-1.5 px-2.5 py-1.5 text-xs"
            >
              <ShoppingBag className="h-4 w-4 text-[#d94f2a]" />
              {itemCount}
            </button>
            <button
              onClick={() => setMobileMenuOpen((v) => !v)}
              className="rounded-lg p-1.5 text-[#544a42] hover:bg-[#f4efe8]"
              aria-label="Toggle navigation"
            >
              {mobileMenuOpen ? <X className="h-5 w-5" /> : <Menu className="h-5 w-5" />}
            </button>
          </div>
        </header>

        {mobileMenuOpen && (
          <nav className="border-b border-[#e7dfd4] bg-white p-3 lg:hidden">
            <div className="grid gap-1">
              {NAV_ITEMS.map(({ href, label, icon: Icon }) => {
                const active =
                  href === "/" ? pathname === "/" : pathname.startsWith(href);
                return (
                  <Link
                    key={href}
                    href={href}
                    onClick={() => setMobileMenuOpen(false)}
                    className={`flex items-center gap-3 rounded-xl px-3.5 py-2.5 text-sm font-medium ${
                      active
                        ? "bg-[#fdf0eb] text-[#d94f2a]"
                        : "text-[#544a42] hover:bg-[#f4efe8]"
                    }`}
                  >
                    <Icon className="h-4 w-4" />
                    {label}
                  </Link>
                );
              })}
            </div>
          </nav>
        )}

        <main className="flex-1">{children}</main>
      </div>

      <CartDrawer />
    </div>
  );
}
