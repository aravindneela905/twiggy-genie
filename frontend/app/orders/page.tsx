"use client";

import { ArrowLeft, PackageCheck, Sparkles } from "lucide-react";
import Link from "next/link";
import { OrderTracking } from "@/components/OrderTracking";
import { ProtectedShell } from "@/components/ProtectedShell";

export default function OrdersPage() {
  return <ProtectedShell pageTitle="Your orders"><div className="inner-page orders-page">
    <Link className="back-link" href="/"><ArrowLeft size={15} /> Back to Genie</Link>
    <div className="inner-page-heading"><div className="heading-kicker"><span className="heading-icon"><PackageCheck size={18} /></span><span className="eyebrow">FROM CART TO YOUR DOOR</span></div><h1>Your orders</h1><p>Follow along while the good stuff makes its way to you.</p></div>
    <div className="orders-tip"><Sparkles size={16} /><span>Order progress updates are provided by the backend delivery service.</span></div>
    <OrderTracking />
  </div></ProtectedShell>;
}
