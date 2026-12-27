"use client";

import { ArrowLeft, CircleCheck, Leaf, ShieldCheck } from "lucide-react";
import Link from "next/link";
import { ProtectedShell } from "@/components/ProtectedShell";
import { ProfileSettings } from "@/components/ProfileSettings";

export default function ProfilePage() {
  return <ProtectedShell pageTitle="Your preferences"><div className="inner-page profile-page">
    <Link className="back-link" href="/"><ArrowLeft size={15} /> Back to Genie</Link>
    <div className="inner-page-heading"><div className="heading-kicker"><span className="heading-icon"><Leaf size={18} /></span><span className="eyebrow">MAKE IT YOURS</span></div><h1>Your preferences</h1><p>A few details help Genie make every suggestion feel more like you.</p></div>
    <div className="profile-intro-strip"><span><ShieldCheck size={17} /></span><p>Your food preferences are used by backend safety checks before dishes can be added or ordered.</p><CircleCheck size={16} className="intro-check" /></div>
    <ProfileSettings />
  </div></ProtectedShell>;
}
