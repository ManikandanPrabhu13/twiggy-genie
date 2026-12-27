"use client";

import Link from "next/link";
import {
  AlertTriangle,
  ArrowRight,
  CheckCircle2,
  Loader2,
  Send,
  ShoppingBag,
  Sparkles,
  Trash2,
  Wrench,
  XCircle,
} from "lucide-react";
import { useEffect, useRef, useState } from "react";
import { useApp } from "@/components/AppContext";
import { AuthOnboarding } from "@/components/AuthOnboarding";
import { ErrorBanner, formatRupees } from "@/components/Badges";
import { ApiError, api, getAuthToken } from "@/lib/api";
import type { CheckoutPreview, ToolExecutionSummary } from "@/lib/types";

interface ChatMessageItem {
  id: string;
  role: "user" | "assistant";
  content: string;
  tool_calls?: ToolExecutionSummary[];
  warnings?: string[];
  pending_checkout?: CheckoutPreview | null;
  clarification_needed?: boolean;
}

const STARTER_PROMPTS = [
  "Find the best vegetarian restaurants in Chennai.",
  "Show me Jain-friendly food under ₹250.",
  "Compare biryani across nearby restaurants.",
  "Recommend low-spice dinner options.",
  "Find the best value-for-money dishes.",
];

export default function AssistantPage() {
  const {
    conversationId,
    setConversationId,
    refreshCart,
    toast,
  } = useApp();

  const [messages, setMessages] = useState<ChatMessageItem[]>([]);
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [error, setError] = useState<{ status: number; message: string } | null>(null);
  const [hydrating, setHydrating] = useState(false);
  const [authenticated, setAuthenticated] = useState(false);
  const scrollEndRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    setAuthenticated(Boolean(getAuthToken()));
  }, []);

  useEffect(() => {
    scrollEndRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, loading]);

  // Restore existing session conversation if the backend still holds it.
  useEffect(() => {
    if (!conversationId || messages.length > 0) return;
    let cancelled = false;
    setHydrating(true);
    api
      .getConversation(conversationId)
      .then((detail) => {
        if (cancelled) return;
        setMessages(
          detail.messages.map((m, i) => ({
            id: `hist-${i}-${m.at}`,
            role: m.role === "assistant" ? "assistant" : "user",
            content: m.content,
          }))
        );
      })
      .catch((err) => {
        if (cancelled) return;
        if (err instanceof ApiError && (err.isNotFound || err.isForbidden)) {
          setConversationId(null);
        }
      })
      .finally(() => {
        if (!cancelled) setHydrating(false);
      });
    return () => {
      cancelled = true;
    };
  }, [conversationId, messages.length, setConversationId]);

  const sendMessage = async (raw: string) => {
    const text = raw.trim();
    if (!text || loading) return;
    setError(null);
    setInput("");

    const userMsg: ChatMessageItem = {
      id: `u-${Date.now()}`,
      role: "user",
      content: text,
    };
    setMessages((prev) => [...prev, userMsg]);
    setLoading(true);

    try {
      const response = await api.sendChat({
        message: text,
        conversation_id: conversationId ?? undefined,
      });
      setConversationId(response.conversation_id);
      const assistantMsg: ChatMessageItem = {
        id: `a-${Date.now()}`,
        role: "assistant",
        content: response.reply,
        tool_calls: response.tool_calls,
        warnings: response.warnings,
        pending_checkout: response.pending_checkout,
        clarification_needed: response.clarification_needed,
      };
      setMessages((prev) => [...prev, assistantMsg]);
      if (response.active_cart_id) {
        void refreshCart();
      }
    } catch (err) {
      if (err instanceof ApiError) {
        setError({ status: err.status, message: err.detail });
      } else {
        setError({
          status: 0,
          message: err instanceof Error ? err.message : "Failed to send message.",
        });
      }
    } finally {
      setLoading(false);
    }
  };

  const handleClear = async () => {
    if (conversationId) {
      try {
        await api.deleteConversation(conversationId);
      } catch {
        // Ignore if already expired/restarted on backend.
      }
    }
    setConversationId(null);
    setMessages([]);
    setError(null);
    toast("Conversation cleared", "info");
  };

  return (
    <div className="mx-auto flex h-[calc(100vh-57px)] max-w-4xl flex-col lg:h-screen">
      {/* Header */}
      <div className="flex items-center justify-between border-b border-[#e7dfd4] bg-white px-5 py-4 lg:px-8">
        <div>
          <h1 className="font-serif-editorial text-xl font-semibold text-[#1a1614]">
            AI Food Assistant
          </h1>
          <p className="text-xs text-[#6b6159]">
            Powered by Gemini &amp; 8 policy-gated MCP tools · Explicit confirmation required for orders
          </p>
        </div>
        {(messages.length > 0 || conversationId) && (
          <button
            onClick={() => void handleClear()}
            className="btn-secondary inline-flex items-center gap-1.5 px-3 py-1.5 text-xs"
          >
            <Trash2 className="h-3.5 w-3.5" />
            Clear chat
          </button>
        )}
      </div>

      {/* Scrollable conversation area */}
      <div className="flex-1 overflow-y-auto px-5 py-6 lg:px-8">
        <div className="mb-5">
          <AuthOnboarding
            onAuthenticated={() => {
              setAuthenticated(true);
              void refreshCart();
            }}
          />
        </div>

        {!authenticated && (
          <p className="mb-4 text-center text-xs text-[#6b6159]">
            Start an evaluation session above to chat with Twiggy Genie, manage your cart, and place orders.
          </p>
        )}

        {hydrating && (
          <div className="flex items-center gap-2 text-sm text-[#6b6159]">
            <Loader2 className="h-4 w-4 animate-spin text-[#d94f2a]" />
            Restoring conversation…
          </div>
        )}

        {!hydrating && messages.length === 0 && (
          <div className="flex flex-col items-center py-8 text-center lg:py-14">
            <div className="mb-4 flex h-14 w-14 items-center justify-center rounded-2xl bg-[#fdf0eb] text-[#d94f2a]">
              <Sparkles className="h-7 w-7" />
            </div>
            <h2 className="font-serif-editorial text-2xl font-semibold tracking-tight text-[#1a1614] lg:text-3xl">
              What are you craving today?
            </h2>
            <p className="mt-2 max-w-lg text-sm leading-relaxed text-[#6b6159]">
              Ask in natural language to discover restaurants, compare dishes across menus,
              filter by dietary needs, or manage your cart with full price and safety transparency.
            </p>

            <div className="mt-7 grid w-full max-w-2xl gap-2.5 sm:grid-cols-2">
              {STARTER_PROMPTS.map((prompt) => (
                <button
                  key={prompt}
                  onClick={() => void sendMessage(prompt)}
                  className="card group flex items-center justify-between gap-2 px-4 py-3.5 text-left text-sm font-medium text-[#1a1614] transition-colors hover:border-[#d94f2a] hover:bg-[#fffaf8]"
                >
                  <span>{prompt}</span>
                  <ArrowRight className="h-4 w-4 shrink-0 text-[#c9bcae] transition-colors group-hover:text-[#d94f2a]" />
                </button>
              ))}
            </div>

            <div className="mt-8 flex flex-wrap items-center justify-center gap-3 text-xs text-[#6b6159]">
              <Link href="/discover" className="underline underline-offset-4 hover:text-[#d94f2a]">
                Browse 120 restaurants &amp; 3,000 dishes
              </Link>
              <span>·</span>
              <Link href="/intelligence" className="underline underline-offset-4 hover:text-[#d94f2a]">
                Explore Food Intelligence
              </Link>
            </div>
          </div>
        )}

        <div className="space-y-5">
          {messages.map((msg) => (
            <div
              key={msg.id}
              className={`flex ${msg.role === "user" ? "justify-end" : "justify-start"}`}
            >
              <div
                className={`max-w-[88%] rounded-2xl px-4 py-3 text-sm leading-relaxed lg:max-w-[78%] ${
                  msg.role === "user"
                    ? "bg-[#1a1614] text-white"
                    : "card text-[#1a1614]"
                }`}
              >
                <p className="whitespace-pre-wrap">{msg.content}</p>

                {/* Structured tool executions */}
                {msg.tool_calls && msg.tool_calls.length > 0 && (
                  <div className="mt-3 space-y-1.5 border-t border-[#efe9e0] pt-2.5">
                    <p className="flex items-center gap-1.5 text-[11px] font-semibold uppercase tracking-wide text-[#6b6159]">
                      <Wrench className="h-3 w-3" />
                      Tools executed ({msg.tool_calls.length})
                    </p>
                    <div className="flex flex-wrap gap-1.5">
                      {msg.tool_calls.map((tc, idx) => (
                        <span
                          key={`${tc.name}-${idx}`}
                          className={`inline-flex items-center gap-1 rounded-full border px-2.5 py-0.5 text-[11px] font-medium ${
                            tc.ok
                              ? "border-[#b9dfc4] bg-[#ebf5ee] text-[#1f5a30]"
                              : "border-[#f0c7be] bg-[#fff5f2] text-[#8a2d19]"
                          }`}
                        >
                          {tc.ok ? (
                            <CheckCircle2 className="h-3 w-3" />
                          ) : (
                            <XCircle className="h-3 w-3" />
                          )}
                          {tc.name}
                        </span>
                      ))}
                    </div>
                  </div>
                )}

                {/* Pending checkout preview card */}
                {msg.pending_checkout && (
                  <div className="mt-3 rounded-xl border border-[#f2d3be] bg-[#fffaf6] p-3.5 text-xs">
                    <div className="flex items-center justify-between gap-2">
                      <span className="inline-flex items-center gap-1.5 font-semibold text-[#8a4b1f]">
                        <ShoppingBag className="h-3.5 w-3.5" />
                        Checkout Preview (Order NOT Placed)
                      </span>
                      <span className="font-bold text-[#1a1614]">
                        {formatRupees(msg.pending_checkout.subtotal)}
                      </span>
                    </div>
                    <p className="mt-1 text-[#6b6159]">
                      {msg.pending_checkout.items.length} item(s). Review and explicitly confirm
                      before any order is placed.
                    </p>
                    <Link
                      href="/checkout"
                      className="btn-primary mt-2.5 inline-flex items-center gap-1.5 px-3 py-1.5 text-xs"
                    >
                      Review &amp; Confirm Order <ArrowRight className="h-3 w-3" />
                    </Link>
                  </div>
                )}

                {/* Safety, allergen, and untrusted-data warnings */}
                {msg.warnings && msg.warnings.length > 0 && (
                  <div className="mt-3 space-y-1 rounded-xl bg-[#f4efe8] p-2.5 text-[11px] text-[#544a42]">
                    {msg.warnings.map((w) => (
                      <p key={w} className="flex items-start gap-1.5">
                        <AlertTriangle className="mt-0.5 h-3 w-3 shrink-0 text-[#b7791f]" />
                        <span>{w}</span>
                      </p>
                    ))}
                  </div>
                )}
              </div>
            </div>
          ))}

          {loading && (
            <div className="flex justify-start">
              <div className="card inline-flex items-center gap-2 px-4 py-3 text-sm text-[#6b6159]">
                <Loader2 className="h-4 w-4 animate-spin text-[#d94f2a]" />
                Thinking &amp; running tools…
              </div>
            </div>
          )}

          {error && (
            <ErrorBanner
              title={
                error.status === 503
                  ? "Gemini AI is not configured"
                  : error.status === 0
                    ? "Backend unreachable"
                    : `Chat error (${error.status})`
              }
              message={error.message}
              hint={
                error.status === 503
                  ? "Set GEMINI_API_KEY in the backend environment to enable live AI responses. You can still use Discover and Food Intelligence now."
                  : undefined
              }
            />
          )}
        </div>
        <div ref={scrollEndRef} />
      </div>

      {/* Composer */}
      <div className="border-t border-[#e7dfd4] bg-white px-5 py-4 lg:px-8">
        <form
          onSubmit={(e) => {
            e.preventDefault();
            void sendMessage(input);
          }}
          className="flex items-end gap-2.5"
        >
          <textarea
            value={input}
            onChange={(e) => setInput(e.target.value)}
            onKeyDown={(e) => {
              if (e.key === "Enter" && !e.shiftKey) {
                e.preventDefault();
                void sendMessage(input);
              }
            }}
            rows={1}
            placeholder="Ask Twiggy Genie for recommendations, comparisons, or cart actions…"
            className="input-field max-h-32 flex-1 resize-none px-4 py-3 text-sm"
            disabled={loading}
          />
          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="btn-primary inline-flex h-[46px] items-center gap-2 px-5 text-sm"
          >
            <Send className="h-4 w-4" />
            <span className="hidden sm:inline">Send</span>
          </button>
        </form>
        {conversationId && (
          <p className="mt-2 text-[11px] text-[#6b6159]">
            Conversation ID: <code className="font-mono">{conversationId}</code>
          </p>
        )}
      </div>
    </div>
  );
}
