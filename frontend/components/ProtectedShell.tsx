"use client";

import Link from "next/link";
import { usePathname, useRouter } from "next/navigation";
import { useEffect } from "react";
import { ChevronDown, CircleHelp, Compass, Leaf, LogOut, PackageCheck, Settings2, Sparkles } from "lucide-react";
import { useAuth } from "@/components/AuthProvider";

const links = [
  { href: "/", label: "Genie chat", icon: Sparkles },
  { href: "/orders", label: "Your orders", icon: PackageCheck },
  { href: "/profile", label: "Preferences", icon: Settings2 },
];

export function ProtectedShell({ children, pageTitle }: { children: React.ReactNode; pageTitle?: string }) {
  const { profile, ready, logout } = useAuth();
  const router = useRouter();
  const pathname = usePathname();

  useEffect(() => {
    if (ready && !profile) router.replace(`/login?next=${encodeURIComponent(pathname)}`);
  }, [ready, profile, router, pathname]);

  if (!ready || !profile) {
    return <div className="protected-loading"><span className="spinner" /><span>Waking up your Genie…</span></div>;
  }

  return (
    <div className="app-frame">
      <aside className="sidebar">
        <Link href="/" className="brand-lockup"><span className="brand-mark"><Leaf size={19} strokeWidth={2.4} /></span><span>Twiggy <b>Genie</b></span></Link>
        <div className="side-label">YOUR SPACE</div>
        <nav className="side-nav" aria-label="Main navigation">
          {links.map(({ href, label, icon: Icon }) => {
            const active = pathname === href || (href !== "/" && pathname.startsWith(href));
            return <Link key={href} href={href} className={`side-link ${active ? "active" : ""}`} aria-current={active ? "page" : undefined}><Icon size={18} strokeWidth={active ? 2.3 : 1.9} /><span>{label}</span>{active && <span className="active-dot" />}</Link>;
          })}
        </nav>
        <div className="sidebar-bottom">
          <div className="side-tip"><div className="side-tip-icon"><CircleHelp size={16} /></div><div><strong>Need a hand?</strong><span>Just ask your Genie.</span></div></div>
          <button className="profile-chip" onClick={() => router.push("/profile")} aria-label="Open profile preferences"><span className="avatar">{profile.name.trim().slice(0, 1).toUpperCase()}</span><span className="profile-chip-copy"><b>{profile.name}</b><small>{profile.city || "Your profile"}</small></span><ChevronDown size={15} /></button>
          <button className="logout-link" onClick={() => { logout(); router.replace("/login"); }}><LogOut size={16} /> Sign out</button>
        </div>
      </aside>
      <div className="app-main">
        <header className="topbar">
          <div className="mobile-brand"><Link href="/" className="brand-lockup"><span className="brand-mark"><Leaf size={17} /></span><span>Twiggy <b>Genie</b></span></Link></div>
          <div className="topbar-location"><Compass size={16} /><span>Delivering to</span><b>{profile.city || "Your city"}</b><ChevronDown size={14} /></div>
          <div className="topbar-right"><span className="online-dot" /> Genie is ready</div>
        </header>
        {pageTitle && <div className="mobile-page-title">{pageTitle}</div>}
        <main className="page-content">{children}</main>
      </div>
    </div>
  );
}
