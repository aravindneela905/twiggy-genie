"use client";

import { useState } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { ArrowRight, Eye, EyeOff, Leaf, Sparkles } from "lucide-react";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import type { DietaryPreference } from "@/lib/types";

const diets: Array<{ value: DietaryPreference; label: string }> = [
  { value: "veg", label: "Vegetarian" },
  { value: "jain", label: "Jain" },
  { value: "eggetarian", label: "Eggetarian" },
  { value: "nonveg", label: "Non-vegetarian" },
];

function AuthBackdrop({ children, mode }: { children: React.ReactNode; mode: "login" | "signup" }) {
  return (
    <main className="auth-page">
      <div className="auth-art" aria-hidden="true">
        <div className="auth-art-glow" />
        <div className="auth-art-copy">
          <div className="brand-mark brand-mark-light"><Leaf size={19} strokeWidth={2.5} /></div>
          <span className="eyebrow light">A little magic, a lot of flavour</span>
          <h2>Good food.<br />Good mood.<br /><em>Great company.</em></h2>
          <p>Your cravings have a new best friend. Tell Genie what sounds good and let the good stuff find you.</p>
          <div className="art-stamp"><Sparkles size={15} /> Made for your kind of appetite</div>
        </div>
        <div className="auth-food-shape" aria-hidden="true"><span>✦</span></div>
      </div>
      <section className="auth-form-side">
        <div className="auth-form-wrap">
          <Link href="/" className="auth-brand"><span className="brand-mark"><Leaf size={18} /></span> Twiggy <b>Genie</b></Link>
          {children}
          <p className="auth-legal">By continuing, you agree to our <a href="#terms">Terms</a> and <a href="#privacy">Privacy Policy</a>.</p>
        </div>
        <span className="auth-corner-label">{mode === "login" ? "WELCOME BACK" : "YOUR TABLE IS READY"}</span>
      </section>
    </main>
  );
}

function getSafeNextPath(): string {
  if (typeof window === "undefined") return "/";
  const next = new URLSearchParams(window.location.search).get("next");
  if (!next || !next.startsWith("/") || next.startsWith("//") || next.startsWith("/\\")) return "/";
  if (next === "/login" || next === "/signup") return "/";
  return next;
}

export function LoginForm() {
  const router = useRouter();
  const { login } = useAuth();
  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await login(email, password);
      router.replace(getSafeNextPath());
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Couldn't sign in. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthBackdrop mode="login">
      <div className="auth-heading">
        <span className="eyebrow">YOUR GENIE MISSED YOU</span>
        <h1>Welcome back</h1>
        <p>Sign in to pick up right where the cravings left off.</p>
      </div>
      <form className="auth-form" onSubmit={submit}>
        {error && <div className="form-error" role="alert">{error}</div>}
        <label>Email address<input type="email" autoComplete="email" required value={email} onChange={(event) => setEmail(event.target.value)} placeholder="you@example.com" /></label>
        <label>Password
          <span className="password-wrap"><input type={showPassword ? "text" : "password"} autoComplete="current-password" required value={password} onChange={(event) => setPassword(event.target.value)} placeholder="Enter your password" /><button className="password-toggle" type="button" onClick={() => setShowPassword((current) => !current)} aria-label={showPassword ? "Hide password" : "Show password"}>{showPassword ? <EyeOff size={17} /> : <Eye size={17} />}</button></span>
        </label>
        <div className="auth-inline"><label className="check-label"><input type="checkbox" /> Remember this device</label><a href="#forgot">Forgot password?</a></div>
        <button className="primary-button auth-submit" type="submit" disabled={busy}>{busy ? <span className="spinner" /> : <>Sign in <ArrowRight size={17} /></>}</button>
      </form>
      <p className="auth-switch">New around here? <Link href="/signup">Create an account</Link></p>
    </AuthBackdrop>
  );
}

export function SignupForm() {
  const router = useRouter();
  const { signup } = useAuth();
  const [form, setForm] = useState({ name: "", email: "", password: "", city: "", delivery_address: "", dietary_preference: "veg" as DietaryPreference, allergens: "", budget: "500" });
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [busy, setBusy] = useState(false);
  const set = (key: keyof typeof form, value: string) => setForm((current) => ({ ...current, [key]: value }));

  async function submit(event: React.FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (busy) return;
    setBusy(true);
    setError("");
    try {
      await signup({
        name: form.name,
        email: form.email,
        password: form.password,
        city: form.city,
        delivery_address: form.delivery_address,
        dietary_preference: form.dietary_preference,
        allergens: form.allergens.split(",").map((item) => item.trim()).filter(Boolean),
        default_budget_inr: form.budget ? Number(form.budget) : null,
      });
      router.replace(getSafeNextPath());
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Couldn't create your account. Please try again.");
    } finally {
      setBusy(false);
    }
  }

  return (
    <AuthBackdrop mode="signup">
      <div className="auth-heading signup-heading">
        <span className="eyebrow">A FRESH START, A FULL PLATE</span>
        <h1>Meet your Genie</h1>
        <p>A few details help us make every recommendation feel like yours.</p>
      </div>
      <form className="auth-form signup-form" onSubmit={submit}>
        {error && <div className="form-error" role="alert">{error}</div>}
        <label>Your name<input autoComplete="name" required value={form.name} onChange={(event) => set("name", event.target.value)} placeholder="How should we call you?" /></label>
        <label>Email address<input type="email" autoComplete="email" required value={form.email} onChange={(event) => set("email", event.target.value)} placeholder="you@example.com" /></label>
        <label>Password<span className="password-wrap"><input type={showPassword ? "text" : "password"} autoComplete="new-password" minLength={8} required value={form.password} onChange={(event) => set("password", event.target.value)} placeholder="At least 8 characters" /><button className="password-toggle" type="button" onClick={() => setShowPassword((current) => !current)} aria-label={showPassword ? "Hide password" : "Show password"}>{showPassword ? <EyeOff size={17} /> : <Eye size={17} />}</button></span></label>
        <div className="form-row"><label>City<input required value={form.city} onChange={(event) => set("city", event.target.value)} placeholder="Hyderabad" /></label><label>Food preference<select value={form.dietary_preference} onChange={(event) => set("dietary_preference", event.target.value)}>{diets.map((diet) => <option key={diet.value} value={diet.value}>{diet.label}</option>)}</select></label></div>
        <label>Delivery address<input required value={form.delivery_address} onChange={(event) => set("delivery_address", event.target.value)} placeholder="Flat, street, landmark" /></label>
        <div className="form-row"><label>Allergens <span className="field-hint">comma separated</span><input value={form.allergens} onChange={(event) => set("allergens", event.target.value)} placeholder="peanut, tree_nut" /></label><label>Usual budget <span className="field-hint">₹ per order</span><input type="number" min="0" step="1" value={form.budget} onChange={(event) => set("budget", event.target.value)} /></label></div>
        <button className="primary-button auth-submit" type="submit" disabled={busy}>{busy ? <span className="spinner" /> : <>Create account <ArrowRight size={17} /></>}</button>
      </form>
      <p className="auth-switch">Already have an account? <Link href="/login">Sign in</Link></p>
    </AuthBackdrop>
  );
}
