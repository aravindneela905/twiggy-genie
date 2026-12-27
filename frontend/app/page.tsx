"use client";

import Link from "next/link";
import { useCallback, useState } from "react";
import { ArrowRight, ArrowUpRight, Clock3, MapPin, PackageCheck, Sparkles, UtensilsCrossed } from "lucide-react";
import { CartPanel } from "@/components/CartPanel";
import { ChatPanel } from "@/components/ChatPanel";
import { ProtectedShell } from "@/components/ProtectedShell";
import { RestaurantBrowser } from "@/components/RestaurantBrowser";
import { useAuth } from "@/components/AuthProvider";
import type { ToolEvent } from "@/lib/types";

export default function HomePage() {
  const { profile } = useAuth();
  const [cartRevision, setCartRevision] = useState(0);
  const handleActivity = useCallback((events: ToolEvent[]) => {
    if (events.some((event) => ["add_to_cart", "view_cart", "preview_order", "place_order"].includes(event.tool_name))) {
      setCartRevision((current) => current + 1);
    }
  }, []);

  return <ProtectedShell>
    <div className="dashboard-layout">
      <div className="dashboard-main-column">
        <section className="welcome-hero">
          <div className="hero-copy"><span className="eyebrow"><Sparkles size={13} /> YOUR VERY OWN FOOD SIDEKICK</span><h1>Hey {profile?.name.split(" ")[0] || "there"},<br /><em>what sounds good?</em></h1><p>Tell Genie what you're craving. We'll find something that feels just right.</p><div className="hero-meta"><span><MapPin size={14} /> {profile?.city || "Choose your city"}</span><i /><span><span className="hero-diet-dot" /> {profile?.dietary_preference || "Your"} choices, respected</span></div></div>
          <div className="hero-illustration" aria-hidden="true"><div className="hero-sun" /><div className="hero-plate"><span className="plate-leaf leaf-one" /><span className="plate-leaf leaf-two" /><span className="plate-tomato" /><span className="plate-grain" /></div><span className="hero-sparkle sparkle-one">✦</span><span className="hero-sparkle sparkle-two">✧</span><span className="hero-art-caption">freshly picked<br />for you</span></div>
        </section>

        <div className="dashboard-section-label"><span><UtensilsCrossed size={15} /> YOUR GENIE</span><span>Private, personal, and always on your side</span></div>
        <ChatPanel onActivity={handleActivity} userId={profile?.user_id} />
        <RestaurantBrowser onAdded={() => setCartRevision((current) => current + 1)} />
      </div>
      <div className="dashboard-side-column">
        <CartPanel refreshKey={cartRevision} onPreview={() => window.dispatchEvent(new Event("twiggy:ask-preview"))} />
        <div className="quick-order-card"><span className="quick-order-icon"><PackageCheck size={17} /></span><div><strong>Already ordered?</strong><span>Keep an eye on your delivery.</span></div><Link href="/orders" aria-label="View your orders"><ArrowUpRight size={16} /></Link></div>
        <div className="side-perk"><div className="side-perk-icon"><Clock3 size={15} /></div><div><b>Good food, no guesswork.</b><p>Genie checks your saved food preferences before adding a dish.</p></div><ArrowRight size={15} /></div>
      </div>
    </div>
  </ProtectedShell>;
}
