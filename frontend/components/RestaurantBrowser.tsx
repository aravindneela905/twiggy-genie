"use client";

import { useEffect, useMemo, useRef, useState } from "react";
import { ArrowUpRight, Clock3, MapPin, Search, ShieldCheck, Star, X } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { inr } from "@/lib/format";
import { useAuth } from "@/components/AuthProvider";
import type { Dish, Menu, Restaurant } from "@/lib/types";

const artThemes = ["sage", "tomato", "plum", "gold"];
const mealIcons = ["🥗", "🍛", "🥘", "🍲"];

export function RestaurantBrowser({ onAdded }: { onAdded: () => void }) {
  const { profile } = useAuth();
  const [city, setCity] = useState(profile?.city || "");
  const initializedCityRef = useRef(false);
  const [restaurants, setRestaurants] = useState<Restaurant[]>([]);
  const [loading, setLoading] = useState(true);
  const [error, setError] = useState("");
  const [activeRestaurant, setActiveRestaurant] = useState<Restaurant | null>(null);
  const [menu, setMenu] = useState<Menu | null>(null);
  const [menuLoading, setMenuLoading] = useState(false);
  const [menuError, setMenuError] = useState("");
  const [workingDish, setWorkingDish] = useState<string | null>(null);
  const [actionError, setActionError] = useState("");

  async function search(nextCity = city) {
    setLoading(true);
    setError("");
    try {
      const result = await api.searchRestaurants(nextCity);
      setRestaurants(result.restaurants);
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Couldn't load restaurants.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => {
    if (!initializedCityRef.current && profile?.city) {
      setCity(profile.city);
      initializedCityRef.current = true;
    }
  }, [profile?.city]);

  useEffect(() => { void search(profile?.city || ""); }, [profile?.city]);

  async function openMenu(restaurant: Restaurant) {
    setActiveRestaurant(restaurant);
    setMenu(null);
    setMenuError("");
    setMenuLoading(true);
    try { setMenu(await api.menu(restaurant.id, profile?.dietary_preference)); }
    catch (reason) { setMenuError(reason instanceof ApiError ? reason.message : "Couldn't load this menu."); }
    finally { setMenuLoading(false); }
  }

  const safeDishes = useMemo(() => {
    if (!menu || !profile?.allergens.length) return menu?.dishes || [];
    const restricted = new Set(profile.allergens.map((allergen) => allergen.toLowerCase()));
    return menu.dishes.filter((dish) => dish.allergens.length > 0 && !dish.allergens.some((allergen) => restricted.has(allergen.toLowerCase())));
  }, [menu, profile?.allergens]);

  async function addDish(dish: Dish) {
    setWorkingDish(dish.id);
    setActionError("");
    try {
      await api.addCartItem(dish.id, 1);
      onAdded();
    } catch (reason) {
      setActionError(reason instanceof ApiError ? reason.message : "Couldn't add this dish.");
    } finally { setWorkingDish(null); }
  }

  return (
    <section className="restaurant-section" aria-labelledby="restaurants-title">
      <div className="section-heading-row"><div><span className="eyebrow">A FEW GOOD IDEAS</span><h2 id="restaurants-title">Good spots, near you</h2><p>Real restaurants from the Twiggy Genie catalog.</p></div><form className="restaurant-search" onSubmit={(event) => { event.preventDefault(); void search(); }}><MapPin size={16} /><input aria-label="Search city" value={city} onChange={(event) => setCity(event.target.value)} placeholder="Search a city" /><button aria-label="Search restaurants" type="submit"><Search size={16} /></button></form></div>
      {error && <div className="inline-error" role="alert">{error}<button onClick={() => void search()}>Try again</button></div>}
      {loading ? <div className="restaurant-grid">{[0, 1, 2].map((item) => <div className="restaurant-skeleton" key={item}><div /><span /><span /></div>)}</div> : restaurants.length ? <div className="restaurant-grid">
        {restaurants.slice(0, 6).map((restaurant, index) => <button className="restaurant-card" key={restaurant.id} onClick={() => void openMenu(restaurant)}>
          <div className={`restaurant-art theme-${artThemes[index % artThemes.length]}`}><span className="restaurant-art-mark">{mealIcons[index % mealIcons.length]}</span><span className={`open-badge ${restaurant.is_open ? "open" : "closed"}`}><i />{restaurant.is_open ? "Open now" : "Closed"}</span><span className="art-decoration art-decoration-one" /><span className="art-decoration art-decoration-two" /></div>
          <div className="restaurant-copy"><div className="restaurant-name-row"><h3>{restaurant.name}</h3><span className="rating"><Star size={13} fill="currentColor" /> {Number(restaurant.rating).toFixed(1)}</span></div><p>{restaurant.cuisine} <span>·</span> {restaurant.city}</p><div className="restaurant-meta"><span><Clock3 size={13} /> {restaurant.open_hours}</span><span>{"₹".repeat(restaurant.price_band)}<ArrowUpRight size={13} /></span></div></div>
        </button>)}
      </div> : !error && <div className="no-restaurants"><Search size={19} /><span>No restaurant matches yet. Try another city.</span></div>}

      {activeRestaurant && <div className="modal-backdrop" role="presentation" onMouseDown={(event) => { if (event.target === event.currentTarget) setActiveRestaurant(null); }}>
        <section className="menu-modal" role="dialog" aria-modal="true" aria-label={`${activeRestaurant.name} menu`}>
          <div className="menu-modal-head"><div><span className="eyebrow">{activeRestaurant.cuisine} · {activeRestaurant.city}</span><h2>{activeRestaurant.name}</h2><span className="menu-safety"><ShieldCheck size={14} /> Showing your saved dietary preference: {profile?.dietary_preference}</span></div><button className="icon-button close-modal" onClick={() => setActiveRestaurant(null)} aria-label="Close menu"><X size={19} /></button></div>
          {actionError && <div className="inline-error" role="alert">{actionError}<button onClick={() => setActionError("")}>Dismiss</button></div>}
          {menuLoading ? <div className="menu-loading"><span className="spinner" />Loading the menu…</div> : menuError ? <div className="menu-error" role="alert">{menuError}<button className="text-button" onClick={() => void openMenu(activeRestaurant)}>Retry</button></div> : safeDishes.length ? <div className="menu-dishes">{safeDishes.map((dish) => <article className="menu-dish" key={dish.id}><div className={`dish-veg-mark ${dish.dietary_classification === "nonveg" ? "nonveg" : ""}`}><i /></div><div className="dish-main"><div className="dish-title"><h3>{dish.name}</h3><strong>{inr(dish.price_inr)}</strong></div><div className="dish-details"><span>Spice {dish.spice_level}/5</span><span>{dish.preparation_time_minutes} min</span>{dish.jain_friendly && <span className="dish-jain">Jain-friendly</span>}</div>{dish.allergens.length > 0 && <span className="dish-allergens">Contains {dish.allergens.join(", ")}</span>}</div><button className="add-dish-button" onClick={() => void addDish(dish)} disabled={workingDish === dish.id || !activeRestaurant.is_open}>{workingDish === dish.id ? <span className="mini-spinner" /> : "+ Add"}</button></article>)}</div> : <div className="menu-error">No dishes match your saved dietary and allergen preferences.</div>}
          {profile?.allergens.length ? <div className="menu-guardrail"><ShieldCheck size={14} /> Dishes with declared allergens or unknown allergen details are hidden.</div> : null}
        </section>
      </div>}
    </section>
  );
}
