"use client";

import { FormEvent, useEffect, useState } from "react";
import { Check, CircleAlert, ShieldCheck, UserRound } from "lucide-react";
import { ApiError } from "@/lib/api";
import { useAuth } from "@/components/AuthProvider";
import type { DietaryPreference } from "@/lib/types";

const diets: Array<{ value: DietaryPreference; label: string; description: string }> = [
  { value: "veg", label: "Vegetarian", description: "No meat or fish" },
  { value: "jain", label: "Jain", description: "Jain-friendly dishes only" },
  { value: "eggetarian", label: "Eggetarian", description: "Vegetarian plus eggs" },
  { value: "nonveg", label: "Non-vegetarian", description: "All menu categories" },
];

export function ProfileSettings() {
  const { profile, updateProfile } = useAuth();
  const [form, setForm] = useState({ name: "", city: "", delivery_address: "", dietary_preference: "veg" as DietaryPreference, allergens: "", budget: "" });
  const [saving, setSaving] = useState(false);
  const [notice, setNotice] = useState("");
  const [error, setError] = useState("");

  useEffect(() => {
    if (profile) setForm({
      name: profile.name,
      city: profile.city || "",
      delivery_address: profile.delivery_address || "",
      dietary_preference: profile.dietary_preference,
      allergens: profile.allergens.join(", "),
      budget: profile.default_budget_inr || "",
    });
  }, [profile]);

  function set(key: keyof typeof form, value: string) { setForm((current) => ({ ...current, [key]: value })); }

  async function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    if (saving) return;
    setSaving(true);
    setNotice("");
    setError("");
    try {
      await updateProfile({
        name: form.name,
        city: form.city,
        delivery_address: form.delivery_address,
        dietary_preference: form.dietary_preference,
        allergens: form.allergens.split(",").map((item) => item.trim()).filter(Boolean),
        default_budget_inr: form.budget ? form.budget : null,
      });
      setNotice("Your preferences are saved. Genie will use them for future suggestions.");
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Couldn't save your preferences.");
    } finally { setSaving(false); }
  }

  return (
    <form className="profile-settings" onSubmit={submit}>
      <section className="settings-card"><div className="settings-card-heading"><span className="settings-icon"><UserRound size={18} /></span><div><h2>Your details</h2><p>We use these details for your account and delivery.</p></div></div><div className="settings-fields"><label>Full name<input required value={form.name} onChange={(event) => set("name", event.target.value)} /></label><label>Email address<input value={profile?.email || ""} disabled /><small>Your email is used to sign in and can't be changed here.</small></label><div className="form-row"><label>City<input required value={form.city} onChange={(event) => set("city", event.target.value)} /></label><label>Default order budget <span className="field-hint">₹ per order</span><input type="number" min="0" step="1" value={form.budget} onChange={(event) => set("budget", event.target.value)} placeholder="No limit set" /></label></div><label>Delivery address<textarea rows={3} required value={form.delivery_address} onChange={(event) => set("delivery_address", event.target.value)} /></label></div></section>
      <section className="settings-card"><div className="settings-card-heading"><span className="settings-icon leafy"><ShieldCheck size={18} /></span><div><h2>Food preferences</h2><p>Your saved preference and allergens are enforced during cart and order checks.</p></div></div><div className="diet-choice-grid">{diets.map((diet) => <label className={`diet-choice ${form.dietary_preference === diet.value ? "selected" : ""}`} key={diet.value}><input type="radio" name="dietary_preference" value={diet.value} checked={form.dietary_preference === diet.value} onChange={() => set("dietary_preference", diet.value)} /><span className="diet-radio"><i /></span><span><b>{diet.label}</b><small>{diet.description}</small></span>{form.dietary_preference === diet.value && <Check size={15} className="diet-selected-check" />}</label>)}</div><div className="settings-fields allergen-field"><label>Allergens <span className="field-hint">separate multiple with commas</span><input value={form.allergens} onChange={(event) => set("allergens", event.target.value)} placeholder="peanut, tree_nut" /></label><p><CircleAlert size={15} /> If a dish has missing allergen details, it won't be added when you have declared allergens.</p></div></section>
      {error && <div className="form-error" role="alert">{error}</div>}{notice && <div className="save-success" role="status"><Check size={16} />{notice}</div>}
      <div className="settings-save-row"><span>Changes apply to your future recommendations and orders.</span><button className="primary-button" type="submit" disabled={saving}>{saving ? <span className="spinner" /> : <>Save preferences <Check size={16} /></>}</button></div>
    </form>
  );
}
