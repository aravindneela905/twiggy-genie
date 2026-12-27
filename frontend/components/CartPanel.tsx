"use client";

import { useEffect, useState } from "react";
import { ArrowRight, Minus, Plus, ShoppingBag, Trash2, X } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { inr } from "@/lib/format";
import type { Cart } from "@/lib/types";

interface CartPanelProps {
  refreshKey: number;
  onPreview: () => void;
}

export function CartPanel({ refreshKey, onPreview }: CartPanelProps) {
  const [cart, setCart] = useState<Cart | null>(null);
  const [loading, setLoading] = useState(true);
  const [working, setWorking] = useState<string | null>(null);
  const [error, setError] = useState("");

  async function load() {
    setLoading(true);
    setError("");
    try {
      setCart(await api.cart());
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Couldn't load your cart.");
    } finally {
      setLoading(false);
    }
  }

  useEffect(() => { void load(); }, [refreshKey]);

  async function changeQuantity(itemId: string, quantity: number) {
    if (quantity < 1) return removeItem(itemId);
    setWorking(itemId);
    setError("");
    try { setCart(await api.updateCartItem(itemId, quantity)); }
    catch (reason) { setError(reason instanceof ApiError ? reason.message : "Couldn't update this item."); }
    finally { setWorking(null); }
  }

  async function removeItem(itemId: string) {
    setWorking(itemId);
    setError("");
    try { setCart(await api.removeCartItem(itemId)); }
    catch (reason) { setError(reason instanceof ApiError ? reason.message : "Couldn't remove this item."); }
    finally { setWorking(null); }
  }

  async function clear() {
    setWorking("clear");
    setError("");
    try { setCart(await api.clearCart()); }
    catch (reason) { setError(reason instanceof ApiError ? reason.message : "Couldn't clear your cart."); }
    finally { setWorking(null); }
  }

  return (
    <aside className="cart-panel" aria-label="Your cart">
      <div className="cart-panel-heading"><div><span className="eyebrow">THE GOOD STUFF</span><h2>Your cart <span>{cart?.items.length ?? 0}</span></h2></div><span className="cart-bag"><ShoppingBag size={19} /></span></div>
      {error && <div className="cart-error" role="alert"><span>{error}</span><button onClick={() => void load()} aria-label="Retry cart load"><X size={14} /></button></div>}
      {loading ? <div className="cart-loading"><span className="spinner" />Loading cart…</div> : cart?.items.length ? <>
        <div className="cart-items">
          {cart.items.map((item) => <article className="cart-item" key={item.item_id}>
            <div className="cart-item-art"><span>{item.dish_name.slice(0, 1)}</span></div>
            <div className="cart-item-main"><div className="cart-item-title"><strong>{item.dish_name}</strong><button className="icon-button remove-item" onClick={() => void removeItem(item.item_id)} disabled={working === item.item_id} aria-label={`Remove ${item.dish_name}`}><Trash2 size={14} /></button></div><span className="cart-restaurant">{item.restaurant_name}</span><div className="cart-item-bottom"><div className="quantity-stepper"><button onClick={() => void changeQuantity(item.item_id, item.quantity - 1)} disabled={working === item.item_id} aria-label={`Decrease ${item.dish_name} quantity`}><Minus size={12} /></button><span>{item.quantity}</span><button onClick={() => void changeQuantity(item.item_id, item.quantity + 1)} disabled={working === item.item_id} aria-label={`Increase ${item.dish_name} quantity`}><Plus size={12} /></button></div><b>{inr(item.subtotal_inr)}</b></div><span className="unit-price">{inr(item.unit_price_inr)} each</span></div>
          </article>)}
        </div>
        <button className="clear-cart" onClick={() => void clear()} disabled={working === "clear"}>Clear cart</button>
        <div className="cart-total-row"><span>Total</span><strong>{inr(cart.total_inr)}</strong></div>
        <p className="cart-budget-note">Delivery fees, if any, are shown in your order preview.</p>
        <button className="primary-button preview-button" onClick={onPreview}>Preview order <ArrowRight size={16} /></button>
      </> : <div className="cart-empty"><div className="empty-bowl"><ShoppingBag size={22} /></div><strong>Your cart is taking a breather</strong><p>Ask Genie to add something delicious, or explore nearby spots.</p><button className="text-button" onClick={onPreview}>Check my cart <ArrowRight size={14} /></button></div>}
    </aside>
  );
}
