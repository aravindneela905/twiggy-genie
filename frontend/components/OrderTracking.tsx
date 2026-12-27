"use client";

import Link from "next/link";
import { useEffect, useState } from "react";
import { ArrowRight, Check, Clock3, MapPin, PackageCheck, RefreshCw, Truck } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { inr, titleCase } from "@/lib/format";
import type { Order, OrderStatus } from "@/lib/types";

const progress: OrderStatus[] = ["placed", "accepted", "preparing", "ready", "out_for_delivery", "delivered"];
const terminalStatuses: ReadonlySet<OrderStatus> = new Set(["delivered", "cancelled"]);

function OrderProgress({ order }: { order: Order }) {
  const position = progress.indexOf(order.status);
  if (order.status === "cancelled") return <div className="cancelled-ribbon">This order was cancelled</div>;
  return <div className="order-progress" aria-label={`Order status ${titleCase(order.status)}`}>
    {progress.map((status, index) => <div className={`progress-step ${index < position ? "done" : ""} ${index === position ? "current" : ""}`} key={status}>
      <span className="progress-dot">{index < position ? <Check size={12} /> : index === position ? <span /> : null}</span>
      <small>{titleCase(status)}</small>
      {index < progress.length - 1 && <i className={index < position ? "filled" : ""} />}
    </div>)}
  </div>;
}

export function OrderTracking({ refreshKey = 0 }: { refreshKey?: number }) {
  const [orders, setOrders] = useState<Order[]>([]);
  const [loading, setLoading] = useState(true);
  const [refreshing, setRefreshing] = useState(false);
  const [error, setError] = useState("");
  const [working, setWorking] = useState<string | null>(null);

  async function load(manual = false) {
    if (manual) setRefreshing(true);
    else setLoading(true);
    setError("");
    try { setOrders((await api.orders()).orders); }
    catch (reason) { setError(reason instanceof ApiError ? reason.message : "Couldn't load your orders."); }
    finally {
      setLoading(false);
      setRefreshing(false);
    }
  }

  useEffect(() => { void load(); }, [refreshKey]);

  function replaceOrder(updated: Order) {
    setOrders((current) => current.map((item) => item.id === updated.id ? updated : item));
  }

  async function refreshOrder(order: Order) {
    setWorking(`refresh:${order.id}`);
    setError("");
    try {
      replaceOrder(await api.order(order.id));
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Couldn't refresh this order.");
    } finally { setWorking(null); }
  }

  async function advanceOrder(order: Order) {
    setWorking(`advance:${order.id}`);
    setError("");
    try {
      replaceOrder(await api.simulateNextOrderStatus(order.id));
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Couldn't advance this order.");
    } finally { setWorking(null); }
  }

  async function cancel(order: Order) {
    setWorking(`cancel:${order.id}`);
    setError("");
    try {
      replaceOrder(await api.cancelOrder(order.id));
    } catch (reason) {
      setError(reason instanceof ApiError ? reason.message : "Couldn't cancel this order.");
    } finally { setWorking(null); }
  }

  return (
    <section className="orders-page-content">
      <div className="orders-toolbar">
        <button className="text-button" type="button" onClick={() => void load(true)} disabled={loading || refreshing}>
          <RefreshCw size={14} className={refreshing ? "spin" : ""} />
          {refreshing ? "Refreshing…" : "Refresh orders"}
        </button>
      </div>
      {error && <div className="inline-error" role="alert">{error}<button onClick={() => void load()}>Retry</button></div>}
      {loading ? <div className="orders-loading"><span className="spinner" />Loading your orders…</div> : orders.length ? <div className="order-list">
        {orders.map((order) => <article className="order-card" key={order.id}>
          <div className="order-card-head"><div className="order-icon"><PackageCheck size={19} /></div><div className="order-heading"><div><span className="eyebrow">ORDER · {order.id.slice(0, 8).toUpperCase()}</span><h2>{titleCase(order.status)}</h2></div><span className="order-total">{inr(order.total_inr)}</span></div></div>
          <OrderProgress order={order} />
          <div className="order-card-grid"><div className="order-summary-items"><span className="order-subhead">ITEMS</span>{order.items.map((item, index) => <div className="order-item-line" key={`${item.dish_id}-${index}`}><span>{item.quantity} × {item.dish_name}</span><b>{inr(item.subtotal_inr)}</b></div>)}</div><div className="order-delivery"><span className="order-subhead">DELIVERY</span><p><MapPin size={14} />{order.delivery_address || "Address not available"}</p>{order.estimated_delivery_minutes != null && order.status !== "delivered" && order.status !== "cancelled" && <span className="eta"><Clock3 size={14} /> {order.estimated_delivery_minutes === 0 ? "Arriving now" : `About ${order.estimated_delivery_minutes} min`}</span>}</div></div>
          {order.status_history.length > 0 && <details className="order-history">
            <summary>Status history ({order.status_history.length})</summary>
            <ol>
              {order.status_history.map((entry, index) => <li key={`${entry.status}-${entry.created_at}-${index}`}>
                <strong>{titleCase(entry.status)}</strong>
                {entry.note && <span>{entry.note}</span>}
                <time dateTime={entry.created_at}>{new Date(entry.created_at).toLocaleString()}</time>
              </li>)}
            </ol>
          </details>}
          <div className="order-card-foot">
            <span>Placed {new Date(order.created_at).toLocaleString()}</span>
            <div className="order-card-actions">
              <button className="text-button" type="button" onClick={() => void refreshOrder(order)} disabled={working === `refresh:${order.id}`}>
                <RefreshCw size={13} className={working === `refresh:${order.id}` ? "spin" : ""} /> Refresh
              </button>
              {!terminalStatuses.has(order.status) && <button className="simulate-order" type="button" onClick={() => void advanceOrder(order)} disabled={working === `advance:${order.id}`}>
                {working === `advance:${order.id}` ? <span className="mini-spinner" /> : "Advance status"}
              </button>}
              {["placed", "accepted"].includes(order.status) && <button className="cancel-order" type="button" onClick={() => void cancel(order)} disabled={working === `cancel:${order.id}`}>
                {working === `cancel:${order.id}` ? <span className="mini-spinner" /> : "Cancel order"}
              </button>}
              {order.status === "out_for_delivery" && <span className="on-the-way"><Truck size={14} /> On the way</span>}
            </div>
          </div>
        </article>)}
      </div> : !error && <div className="orders-empty"><div className="empty-bowl"><PackageCheck size={22} /></div><span className="eyebrow">YOUR NEXT GOOD MEAL IS CLOSE</span><h2>No orders just yet</h2><p>Ask your Genie to help you find something delicious.</p><Link className="primary-button" href="/">Chat with Genie <ArrowRight size={16} /></Link></div>}
    </section>
  );
}
