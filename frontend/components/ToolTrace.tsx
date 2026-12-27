"use client";

import { Check, ChevronDown, CircleAlert, LoaderCircle, ShieldCheck, Wrench } from "lucide-react";
import type { ToolEvent } from "@/lib/types";
import { titleCase } from "@/lib/format";

function safeSummary(summary: Record<string, unknown>): Record<string, unknown> {
  return Object.fromEntries(
    Object.entries(summary).filter(([key]) => !/(token|password|secret|api.?key|confirmation)/i.test(key)),
  );
}

const friendlyNames: Record<string, string> = {
  search_restaurants: "Searching restaurants",
  get_menu: "Checking the menu",
  add_to_cart: "Updating your cart",
  view_cart: "Checking your cart",
  preview_order: "Preparing your order preview",
  place_order: "Placing your confirmed order",
  track_order: "Checking order status",
  cancel_order: "Requesting order cancellation",
};

export function ToolTrace({ event }: { event: ToolEvent }) {
  const summary = safeSummary(event.input_summary || {});
  const failed = event.status === "failed" || event.status === "blocked";
  return (
    <details className={`tool-trace ${failed ? "tool-trace-error" : ""}`}>
      <summary>
        <span className={`trace-status ${failed ? "failed" : "complete"}`}>{failed ? <CircleAlert size={14} /> : <Check size={14} />}</span>
        <span className="trace-name">{friendlyNames[event.tool_name] || titleCase(event.tool_name)}</span>
        <span className="trace-status-word">{event.status === "blocked" ? "Not run" : failed ? "Needs attention" : "Done"}</span>
        <ChevronDown className="trace-chevron" size={14} />
      </summary>
      <div className="trace-detail">
        {Object.keys(summary).length > 0 && <div><span>Request</span><code>{JSON.stringify(summary)}</code></div>}
        {event.result_summary && <div><span>Result</span><p>{event.result_summary}</p></div>}
        {event.error && <div className="trace-error-copy"><span><ShieldCheck size={13} /> Backend response</span><p>{event.error}</p></div>}
        {!event.result_summary && !event.error && <div><span>Action</span><p><Wrench size={13} /> {titleCase(event.tool_name)}</p></div>}
      </div>
    </details>
  );
}

export function ThinkingTrace() {
  return <div className="thinking-row"><span className="thinking-icon"><LoaderCircle size={15} className="spin" /></span><span>Genie is thinking</span><span className="thinking-dots"><i /><i /><i /></span></div>;
}
