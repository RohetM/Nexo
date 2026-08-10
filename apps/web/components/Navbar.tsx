"use client";

import { useState, useEffect, useRef } from "react";
import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import {
  Film,
  Tv,
  Search,
  Sparkles,
  FolderSync,
  Activity,
  FolderSearch,
  Menu,
  X,
  SlidersHorizontal,
  ChevronDown,
} from "lucide-react";
import { cn } from "@/lib/utils";

export function Navbar() {
  const pathname = usePathname();
  const router = useRouter();
  const [searchQuery, setSearchQuery] = useState("");
  const [mobileMenuOpen, setMobileMenuOpen] = useState(false);
  const [manageDropdownOpen, setManageDropdownOpen] = useState(false);
  const searchInputRef = useRef<HTMLInputElement>(null);
  const dropdownRef = useRef<HTMLDivElement>(null);

  // Keyboard shortcut '/' to focus search
  useEffect(() => {
    const handleKeyDown = (e: KeyboardEvent) => {
      if (
        e.key === "/" &&
        document.activeElement?.tagName !== "INPUT" &&
        document.activeElement?.tagName !== "TEXTAREA"
      ) {
        e.preventDefault();
        searchInputRef.current?.focus();
      }
    };
    window.addEventListener("keydown", handleKeyDown);
    return () => window.removeEventListener("keydown", handleKeyDown);
  }, []);

  // Close dropdown on outside click
  useEffect(() => {
    const handleClickOutside = (e: MouseEvent) => {
      if (dropdownRef.current && !dropdownRef.current.contains(e.target as Node)) {
        setManageDropdownOpen(false);
      }
    };
    document.addEventListener("mousedown", handleClickOutside);
    return () => document.removeEventListener("mousedown", handleClickOutside);
  }, []);

  // Close mobile menu on route change
  useEffect(() => {
    setMobileMenuOpen(false);
    setManageDropdownOpen(false);
  }, [pathname]);

  const handleSearchSubmit = (e: React.FormEvent) => {
    e.preventDefault();
    if (searchQuery.trim()) {
      router.push(`/search?q=${encodeURIComponent(searchQuery.trim())}`);
    }
  };

  const discoverNav = [
    { name: "Home", href: "/", icon: Film, exact: true },
    { name: "Movies", href: "/movies", icon: Film },
    { name: "TV Shows", href: "/series", icon: Tv },
  ];

  const manageNav = [
    { name: "Library & Folders", href: "/library", icon: FolderSearch },
    { name: "Review Queue", href: "/reviews", icon: Sparkles },
    { name: "Organization", href: "/organize", icon: FolderSync },
    { name: "System Status", href: "/system", icon: Activity },
  ];

  const isManageActive = manageNav.some(
    (item) => pathname === item.href || pathname.startsWith(item.href)
  );

  return (
    <header className="sticky top-0 z-50 w-full border-b border-[#1A1C28]/80 bg-[#08080A]/90 backdrop-blur-xl">
      <div className="max-w-[1600px] mx-auto px-4 sm:px-6 lg:px-8 h-16 flex items-center justify-between gap-4">
        {/* Left: Brand & Discover Navigation */}
        <div className="flex items-center gap-6 lg:gap-8">
          <Link href="/" className="flex items-center gap-2.5 group flex-shrink-0">
            <div className="w-9 h-9 rounded-xl bg-gradient-to-br from-red-600 via-red-700 to-red-900 flex items-center justify-center font-black text-xl text-white shadow-lg shadow-red-950/50 group-hover:scale-105 transition-all">
              N
            </div>
            <span className="text-xl font-extrabold tracking-wider text-white flex items-center gap-2">
              NEXO
              <span className="text-[9px] uppercase tracking-widest px-1.5 py-0.5 rounded bg-red-950/60 text-red-400 border border-red-800/40 font-bold hidden sm:inline">
                Intelligence
              </span>
            </span>
          </Link>

          {/* Desktop Discover Links */}
          <nav className="hidden md:flex items-center space-x-1">
            {discoverNav.map((item) => {
              const isActive = item.exact
                ? pathname === item.href
                : pathname === item.href || pathname.startsWith(item.href);
              return (
                <Link
                  key={item.name}
                  href={item.href}
                  className={cn(
                    "px-3.5 py-1.5 rounded-lg text-sm font-medium transition-all flex items-center gap-2",
                    isActive
                      ? "text-white bg-white/10 shadow-sm"
                      : "text-gray-400 hover:text-white hover:bg-white/5"
                  )}
                >
                  <item.icon className="w-4 h-4 opacity-80" />
                  {item.name}
                </Link>
              );
            })}

            {/* Manage Dropdown */}
            <div className="relative" ref={dropdownRef}>
              <button
                onClick={() => setManageDropdownOpen(!manageDropdownOpen)}
                className={cn(
                  "px-3.5 py-1.5 rounded-lg text-sm font-medium transition-all flex items-center gap-1.5",
                  isManageActive
                    ? "text-white bg-white/10 shadow-sm"
                    : "text-gray-400 hover:text-white hover:bg-white/5"
                )}
              >
                <SlidersHorizontal className="w-4 h-4 opacity-80" />
                Manage
                <ChevronDown className={cn("w-3.5 h-3.5 transition-transform", manageDropdownOpen && "rotate-180")} />
              </button>

              {manageDropdownOpen && (
                <div className="absolute left-0 mt-2 w-56 bg-[#0E1018] border border-[#222638] rounded-xl shadow-2xl p-1.5 z-50 space-y-0.5">
                  <div className="px-3 py-1.5 text-[10px] uppercase tracking-wider font-semibold text-gray-500">
                    Management Tools
                  </div>
                  {manageNav.map((item) => {
                    const isActive = pathname === item.href || pathname.startsWith(item.href);
                    return (
                      <Link
                        key={item.name}
                        href={item.href}
                        className={cn(
                          "w-full px-3 py-2 rounded-lg text-xs font-medium transition-colors flex items-center gap-2.5",
                          isActive
                            ? "text-white bg-white/10"
                            : "text-gray-300 hover:text-white hover:bg-white/5"
                        )}
                      >
                        <item.icon className="w-4 h-4 text-gray-400" />
                        {item.name}
                      </Link>
                    );
                  })}
                </div>
              )}
            </div>
          </nav>
        </div>

        {/* Right: Search Bar & Actions */}
        <div className="flex items-center gap-3 flex-1 justify-end max-w-md">
          {/* Global Search Box */}
          <form onSubmit={handleSearchSubmit} className="relative w-full max-w-xs">
            <input
              ref={searchInputRef}
              type="text"
              placeholder="Search library... (/)"
              value={searchQuery}
              onChange={(e) => setSearchQuery(e.target.value)}
              className="w-full bg-[#12141F] border border-[#242738] rounded-full py-1.5 pl-9 pr-8 text-xs text-white placeholder-gray-500 focus:outline-none focus:border-red-500/60 focus:bg-[#161826] transition-all"
            />
            <Search className="w-3.5 h-3.5 text-gray-500 absolute left-3 top-1/2 -translate-y-1/2" />
            <kbd className="hidden sm:inline-block absolute right-2.5 top-1/2 -translate-y-1/2 text-[10px] text-gray-600 bg-white/5 border border-white/10 px-1.5 py-0.2 rounded font-mono">
              /
            </kbd>
          </form>

          {/* Review Queue Badge */}
          <Link
            href="/reviews"
            title="Review Queue"
            className="hidden sm:flex items-center gap-1.5 px-3 py-1.5 rounded-full bg-[#161824] border border-[#262A3C] text-xs text-amber-300 hover:border-amber-500/50 hover:bg-amber-950/20 transition-all flex-shrink-0"
          >
            <Sparkles className="w-3.5 h-3.5 text-amber-400 animate-pulse" />
            <span className="font-semibold text-[11px]">Review</span>
          </Link>

          {/* Mobile Menu Toggle */}
          <button
            onClick={() => setMobileMenuOpen(!mobileMenuOpen)}
            className="md:hidden p-2 rounded-lg bg-white/5 border border-white/10 text-gray-400 hover:text-white"
          >
            {mobileMenuOpen ? <X className="w-5 h-5" /> : <Menu className="w-5 h-5" />}
          </button>
        </div>
      </div>

      {/* Mobile Drawer Menu */}
      {mobileMenuOpen && (
        <div className="md:hidden border-t border-[#1C1F2E] bg-[#090A10] px-4 py-4 space-y-4">
          <div className="space-y-1">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-gray-500 px-2 mb-1">
              Discover
            </p>
            {discoverNav.map((item) => (
              <Link
                key={item.name}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors",
                  pathname === item.href
                    ? "bg-white/10 text-white"
                    : "text-gray-400 hover:text-white hover:bg-white/5"
                )}
              >
                <item.icon className="w-4 h-4" />
                {item.name}
              </Link>
            ))}
          </div>

          <div className="space-y-1 pt-2 border-t border-white/5">
            <p className="text-[10px] font-semibold uppercase tracking-wider text-gray-500 px-2 mb-1">
              Management
            </p>
            {manageNav.map((item) => (
              <Link
                key={item.name}
                href={item.href}
                className={cn(
                  "flex items-center gap-3 px-3 py-2.5 rounded-xl text-sm font-medium transition-colors",
                  pathname === item.href
                    ? "bg-white/10 text-white"
                    : "text-gray-400 hover:text-white hover:bg-white/5"
                )}
              >
                <item.icon className="w-4 h-4" />
                {item.name}
              </Link>
            ))}
          </div>
        </div>
      )}
    </header>
  );
}
