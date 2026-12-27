
"use client";

import { FormEvent, KeyboardEvent, useEffect, useRef, useState } from "react";
import { ArrowUp, Check, CornerDownLeft, RefreshCw, Sparkles, UtensilsCrossed } from "lucide-react";
import { api, ApiError } from "@/lib/api";
import { inr } from "@/lib/format";
import type { ChatResponse, ToolEvent } from "@/lib/types";
import { ThinkingTrace, ToolTrace } from "@/components/ToolTrace";

interface Message {
  id: string;
  role: "assistant" | "user";
  content: string;
  toolEvents?: ToolEvent[];
  failedMessage?: string;
}

function isStoredMessage(value: unknown): value is Message {
  if (!value || typeof value !== "object") return false;

  const message = value as Partial<Message>;

  return (
    typeof message.id === "string" &&
    (message.role === "assistant" || message.role === "user") &&
    typeof message.content === "string"
  );
}

interface ChatPanelProps {
  onActivity: (events: ToolEvent[]) => void;
  userId?: string;
}

const CONVERSATION_KEY = "twiggy.conversation_id";
const CONVERSATION_OWNER_KEY = "twiggy.conversation_owner";
const CHAT_MESSAGES_KEY = "twiggy.chat_messages";

const WELCOME_MESSAGE: Message = {
  id: "welcome",
  role: "assistant",
  content:
    "Hey, I'm Genie ✨\nTell me what you're craving, where you'd like it from, or what your budget looks like. I'll help you find a good fit.",
};

const prompts = [
  {
    icon: "🥬",
    label: "Find vegetarian food in Hyderabad",
    prompt: "Find vegetarian restaurants in Hyderabad.",
  },
  {
    icon: "🌿",
    label: "Show Jain-friendly dishes",
    prompt: "Show Jain-friendly dishes.",
  },
  {
    icon: "🧺",
    label: "What's in my cart?",
    prompt: "Show my cart.",
  },
  {
    icon: "🛵",
    label: "Track an order",
    prompt: "Track my latest order.",
  },
];

function ConfirmationCard({
  content,
  onConfirm,
}: {
  content: string;
  onConfirm: (message: string) => void;
}) {
  const isPreview = content.startsWith("Order preview:");
  const isHighConfirm =
    content.includes("confirm high-value order") && !isPreview;

  const lines = content.split("\n");

  const items = lines.flatMap((line) => {
    const match = line.match(/^•\s+(\d+)\s+×\s+(.+?)\s+—\s+₹(.+)$/);

    return match
      ? [
          {
            quantity: Number(match[1]),
            name: match[2],
            subtotal: match[3],
          },
        ]
      : [];
  });

  const total = lines
    .find((line) => line.startsWith("Total:"))
    ?.replace("Total:", "")
    .trim();

  const delivery = lines
    .find((line) => line.startsWith("Delivery:"))
    ?.replace("Delivery:", "")
    .trim();

  if (!isPreview && !isHighConfirm) return null;

  return (
    <div
      className={`order-confirm-card ${
        isHighConfirm ? "high-value-confirm" : ""
      }`}
    >
      <div className="confirm-card-heading">
        <span className="confirm-card-icon">
          <Check size={16} />
        </span>

        <div>
          <strong>
            {isHighConfirm ? "One last check" : "Your order preview"}
          </strong>

          <small>
            {isHighConfirm
              ? "High-value order confirmation"
              : "Review everything before confirming"}
          </small>
        </div>
      </div>

      {isPreview && items.length > 0 && (
        <div className="confirm-items">
          {items.map((item, index) => (
            <div
              className="confirm-line"
              key={`${item.name}-${index}`}
            >
              <span>
                <b>{item.quantity}×</b> {item.name}
              </span>

              <strong>{inr(item.subtotal)}</strong>
            </div>
          ))}
        </div>
      )}

      {isPreview && (
        <div className="confirm-total">
          <span>Total</span>
          <b>{total ? inr(total) : "—"}</b>
        </div>
      )}

      {isPreview && delivery && (
        <div className="confirm-delivery">
          <span>Delivering to</span>
          <p>{delivery}</p>
        </div>
      )}

      <p className="confirm-prompt">
        {isHighConfirm
          ? "This order is over ₹2,000. Confirm once more to place it."
          : "Your Genie will only place this order after you confirm."}
      </p>

      <button
        className={`confirm-action ${
          isHighConfirm ? "confirm-action-high" : ""
        }`}
        onClick={() =>
          onConfirm(
            isHighConfirm ? "confirm high-value order" : "confirm"
          )
        }
      >
        {isHighConfirm
          ? "Confirm order over ₹2,000"
          : "Confirm this order"}

        <Check size={15} />
      </button>

      <span className="confirm-safe-note">
        Secure confirmation handled by Twiggy Genie
      </span>
    </div>
  );
}

function AssistantContent({
  message,
  onConfirm,
}: {
  message: Message;
  onConfirm: (value: string) => void;
}) {
  const card = (
    <ConfirmationCard
      content={message.content}
      onConfirm={onConfirm}
    />
  );

  return (
    <>
      <p className="message-copy">{message.content}</p>

      {card}

      {message.toolEvents?.map((event, index) => (
        <ToolTrace
          key={`${message.id}-${index}-${event.tool_name}`}
          event={event}
        />
      ))}

      {message.failedMessage && (
        <button
          className="retry-button"
          onClick={() =>
            onConfirm(`__retry__${message.failedMessage}`)
          }
        >
          <RefreshCw size={14} />
          Retry message
        </button>
      )}
    </>
  );
}

export function ChatPanel({ onActivity, userId }: ChatPanelProps) {
  const [messages, setMessages] = useState<Message[]>([
    WELCOME_MESSAGE,
  ]);

  const [conversationId, setConversationId] = useState<string>();
  const [draft, setDraft] = useState("");
  const [sending, setSending] = useState(false);
  const [hydrated, setHydrated] = useState(false);

  const endRef = useRef<HTMLDivElement>(null);
  const inputRef = useRef<HTMLTextAreaElement>(null);

  const sendRef = useRef<
    (value: string, retry?: boolean) => Promise<void>
  >(async () => {});

  const lastUserIdRef = useRef<string | undefined>(userId);

  useEffect(() => {
    const previousUserId = lastUserIdRef.current;

    const accountChanged = Boolean(
      previousUserId && userId && previousUserId !== userId
    );

    lastUserIdRef.current = userId;

    if (accountChanged) {
      window.sessionStorage.removeItem(CONVERSATION_KEY);
      window.sessionStorage.removeItem(CHAT_MESSAGES_KEY);

      setConversationId(undefined);
      setMessages([WELCOME_MESSAGE]);
      setDraft("");
      setHydrated(true);

      return;
    }

    const owner = window.sessionStorage.getItem(
      CONVERSATION_OWNER_KEY
    );

    if (userId && owner !== userId) {
      window.sessionStorage.removeItem(CONVERSATION_KEY);
      window.sessionStorage.removeItem(CHAT_MESSAGES_KEY);

      setConversationId(undefined);
      setMessages([WELCOME_MESSAGE]);
    } else {
      const savedConversationId =
        window.sessionStorage.getItem(CONVERSATION_KEY);

      if (savedConversationId) {
        setConversationId(savedConversationId);
      }

      try {
        const storedMessages = JSON.parse(
          window.sessionStorage.getItem(CHAT_MESSAGES_KEY) || "null"
        );

        if (
          Array.isArray(storedMessages) &&
          storedMessages.every(isStoredMessage)
        ) {
          setMessages(storedMessages);
        }
      } catch {
        window.sessionStorage.removeItem(CHAT_MESSAGES_KEY);
      }
    }

    setHydrated(true);
  }, [userId]);

  useEffect(() => {
    if (!hydrated) return;

    if (conversationId) {
      window.sessionStorage.setItem(
        CONVERSATION_KEY,
        conversationId
      );
    } else {
      window.sessionStorage.removeItem(CONVERSATION_KEY);
    }

    if (messages.length > 1 || conversationId) {
      window.sessionStorage.setItem(
        CHAT_MESSAGES_KEY,
        JSON.stringify(messages)
      );
    } else {
      window.sessionStorage.removeItem(CHAT_MESSAGES_KEY);
    }
  }, [conversationId, hydrated, messages]);

  useEffect(() => {
    const resetConversation = () => {
      setConversationId(undefined);
      setMessages([WELCOME_MESSAGE]);
      setDraft("");

      window.sessionStorage.removeItem(CONVERSATION_KEY);
      window.sessionStorage.removeItem(CHAT_MESSAGES_KEY);
    };

    window.addEventListener("twiggy:logout", resetConversation);

    return () =>
      window.removeEventListener("twiggy:logout", resetConversation);
  }, []);

  useEffect(() => {
    const requestPreview = () => {
      void sendRef.current("Preview my order.");
    };

    window.addEventListener("twiggy:ask-preview", requestPreview);

    return () =>
      window.removeEventListener(
        "twiggy:ask-preview",
        requestPreview
      );
  }, []);

  useEffect(() => {
    endRef.current?.scrollIntoView({
      behavior: "smooth",
      block: "end",
    });
  }, [messages, sending]);

  async function send(value: string, retry = false) {
    const text = value.trim();

    if (!text || sending) return;

    setSending(true);

    if (!retry) {
      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "user",
          content: text,
        },
      ]);
    }

    try {
      const response: ChatResponse = await api.chat(
        text,
        conversationId
      );

      setConversationId(response.conversation_id);

      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: response.response,
          toolEvents: response.tool_events,
        },
      ]);

      if (response.tool_events.length) {
        onActivity(response.tool_events);
      }
    } catch (reason) {
      const message =
        reason instanceof ApiError
          ? reason.message
          : "Couldn't reach your Genie. Please try again.";

      setMessages((current) => [
        ...current,
        {
          id: crypto.randomUUID(),
          role: "assistant",
          content: message,
          failedMessage: text,
        },
      ]);
    } finally {
      setSending(false);
      setDraft("");
      inputRef.current?.focus();
    }
  }

  sendRef.current = send;

  function submit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    void send(draft);
  }

  function keyDown(event: KeyboardEvent<HTMLTextAreaElement>) {
    if (event.key === "Enter" && !event.shiftKey) {
      event.preventDefault();
      void send(draft);
    }
  }

  function onConfirm(value: string) {
    if (value.startsWith("__retry__")) {
      const retryMessage = value.slice("__retry__".length);

      setMessages((current) => current.slice(0, -1));

      void send(retryMessage, true);
      return;
    }

    void send(value);
  }

  return (
    <section className="chat-card" aria-label="Genie chat">
      <div className="chat-card-head">
        <div className="genie-head-icon">
          <Sparkles size={18} />
        </div>

        <div>
          <strong>Chat with Genie</strong>
          <span>Ask anything. We'll figure it out together.</span>
        </div>

        <span className="chat-secure">
          <span className="online-dot" /> PRIVATE CHAT
        </span>
      </div>

      <div
        className="chat-scroll"
        role="log"
        aria-live="polite"
        aria-label="Chat messages"
      >
        {messages.map((message) => (
          <div
            className={`chat-message ${message.role}`}
            key={message.id}
          >
            {message.role === "assistant" && (
              <span className="chat-avatar">
                <Sparkles size={15} />
              </span>
            )}

            <div className="message-stack">
              <div
                className={`message-bubble ${
                  message.role === "assistant"
                    ? "assistant-bubble"
                    : "user-bubble"
                }`}
              >
                {message.role === "assistant" ? (
                  <AssistantContent
                    message={message}
                    onConfirm={onConfirm}
                  />
                ) : (
                  <p className="message-copy">{message.content}</p>
                )}
              </div>
            </div>
          </div>
        ))}

        {sending && (
          <div className="chat-message assistant">
            <span className="chat-avatar">
              <Sparkles size={15} />
            </span>

            <div className="message-stack">
              <div className="message-bubble assistant-bubble">
                <ThinkingTrace />
              </div>
            </div>
          </div>
        )}

        {messages.length === 1 && !sending && (
          <div className="suggestion-area">
            <span className="suggestion-label">
              <UtensilsCrossed size={14} /> TRY ASKING
            </span>

            <div className="suggestion-list">
              {prompts.map((prompt) => (
                <button
                  key={prompt.label}
                  onClick={() => void send(prompt.prompt)}
                >
                  <span>{prompt.icon}</span>
                  {prompt.label}
                </button>
              ))}
            </div>
          </div>
        )}

        <div ref={endRef} />
      </div>

      <form className="chat-composer" onSubmit={submit}>
        <textarea
          ref={inputRef}
          rows={1}
          maxLength={2000}
          placeholder="Tell Genie what you're in the mood for…"
          value={draft}
          onChange={(event) => setDraft(event.target.value)}
          onKeyDown={keyDown}
          aria-label="Message Genie"
          disabled={sending}
        />

        <div className="composer-foot">
          <span>
            <CornerDownLeft size={13} /> Enter to send
            <span className="composer-sep">·</span>
            Shift + Enter for a new line
          </span>

          <button
            type="submit"
            className="send-button"
            disabled={sending || !draft.trim()}
            aria-label="Send message"
          >
            <ArrowUp size={18} />
          </button>
        </div>
      </form>
    </section>
  );
}
