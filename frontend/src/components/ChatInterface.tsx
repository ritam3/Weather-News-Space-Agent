import { FormEvent, useEffect, useRef, useState } from "react";
import ReactMarkdown from "react-markdown";
import remarkGfm from "remark-gfm";

import { sendMessage } from "../services/api";

type Message = {
  id: string;
  role: "user" | "assistant";
  content: string;
};

const starterPrompts = [
  "What's the weather in Phoenix tomorrow?",
  "Give me the latest technology headlines.",
  "Show me today's astronomy picture from NASA.",
];

function createId() {
  return `${Date.now()}-${Math.random().toString(36).slice(2, 8)}`;
}

function Sidebar() {
  return (
    <aside className="hidden w-80 shrink-0 flex-col justify-between border-r border-white/10 bg-slate-950 px-6 py-8 text-slate-100 lg:flex">
      <div className="space-y-8">
        <div className="space-y-3">
          <div className="inline-flex items-center rounded-full border border-cyan-400/30 bg-cyan-400/10 px-3 py-1 text-xs font-semibold uppercase tracking-[0.22em] text-cyan-200">
            Agentic Console
          </div>
          <h1 className="max-w-xs text-3xl font-semibold leading-tight tracking-tight">
            Multi-agent answers across weather, news, and space.
          </h1>
          <p className="max-w-sm text-sm leading-6 text-slate-400">
            Ask one question and let the right specialists step in only when
            they are actually needed.
          </p>
        </div>

        <div className="space-y-3">
          <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">
            Try asking
          </p>
          <div className="space-y-2">
            {starterPrompts.map((prompt) => (
              <div
                key={prompt}
                className="rounded-2xl border border-white/8 bg-white/5 px-4 py-3 text-sm leading-6 text-slate-300"
              >
                {prompt}
              </div>
            ))}
          </div>
        </div>
      </div>

      <div className="rounded-3xl border border-white/10 bg-white/5 p-4">
        <p className="text-xs font-semibold uppercase tracking-[0.2em] text-slate-500">
          Specialists
        </p>
        <div className="mt-3 space-y-3 text-sm text-slate-300">
          <div className="flex items-center justify-between rounded-2xl bg-white/5 px-3 py-2">
            <span>Meteorologist</span>
            <span className="text-cyan-300">Weather</span>
          </div>
          <div className="flex items-center justify-between rounded-2xl bg-white/5 px-3 py-2">
            <span>News Analyst</span>
            <span className="text-amber-300">News</span>
          </div>
          <div className="flex items-center justify-between rounded-2xl bg-white/5 px-3 py-2">
            <span>Space Scientist</span>
            <span className="text-emerald-300">NASA</span>
          </div>
        </div>
      </div>
    </aside>
  );
}

function ThinkingIndicator() {
  return (
    <div className="flex items-center gap-3">
      <div className="rounded-3xl rounded-bl-md border border-slate-200 bg-white px-4 py-3 shadow-sm">
        <div className="flex items-center gap-2">
          <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-slate-400" />
          <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-slate-300 [animation-delay:150ms]" />
          <span className="h-2.5 w-2.5 animate-pulse rounded-full bg-slate-200 [animation-delay:300ms]" />
        </div>
      </div>
      <span className="text-xs font-medium uppercase tracking-[0.18em] text-slate-400">
        Thinking
      </span>
    </div>
  );
}

function EmptyState() {
  return (
    <div className="flex flex-1 items-center justify-center px-6 py-10">
      <div className="max-w-2xl text-center">
        <div className="mx-auto mb-5 inline-flex items-center rounded-full border border-slate-200 bg-white px-4 py-2 text-xs font-semibold uppercase tracking-[0.22em] text-slate-500 shadow-sm">
          Agentic Chat
        </div>
        <h2 className="text-balance text-3xl font-semibold tracking-tight text-slate-900 sm:text-4xl">
          Ask one question. Get the right specialist mix.
        </h2>
        <p className="mx-auto mt-4 max-w-xl text-sm leading-7 text-slate-500 sm:text-base">
          Weather insights, relevant headlines, and NASA data all flow into one
          conversation. Responses stream live as the agents finish thinking.
        </p>
      </div>
    </div>
  );
}

const IMAGE_URL_PATTERN = /^https?:\/\/\S+\.(?:png|jpe?g|gif|webp|svg|avif)(?:\?\S*)?$/i;

function isImageUrl(value: string) {
  return IMAGE_URL_PATTERN.test(value.trim());
}

function AssistantMessageContent({ content }: { content: string }) {
  return (
    <div className="markdown-body">
      <ReactMarkdown
        remarkPlugins={[remarkGfm]}
        components={{
          p: ({ children }) => <p className="mb-3 last:mb-0">{children}</p>,
          strong: ({ children }) => <strong className="font-semibold text-slate-900">{children}</strong>,
          em: ({ children }) => <em className="italic">{children}</em>,
          ul: ({ children }) => <ul className="mb-3 list-disc space-y-1 pl-5 last:mb-0">{children}</ul>,
          ol: ({ children }) => <ol className="mb-3 list-decimal space-y-1 pl-5 last:mb-0">{children}</ol>,
          li: ({ children }) => <li className="pl-1">{children}</li>,
          code: ({ className, children }) =>
            className ? (
              <code className="block overflow-x-auto rounded-2xl bg-slate-950/95 p-4 text-sm text-slate-100">
                {children}
              </code>
            ) : (
              <code className="rounded-md bg-slate-100 px-1.5 py-0.5 font-medium text-sky-700">
                {children}
              </code>
            ),
          pre: ({ children }) => <pre className="mb-3 last:mb-0">{children}</pre>,
          a: ({ href, children }) => {
            const url = href ?? "";
            if (isImageUrl(url)) {
              return (
                <img
                  src={url}
                  alt="Assistant provided visual"
                  className="my-3 max-h-[32rem] w-full rounded-2xl border border-slate-200 object-contain shadow-sm"
                />
              );
            }

            return (
              <a
                href={url}
                target="_blank"
                rel="noreferrer"
                className="font-medium text-sky-700 underline decoration-sky-300 underline-offset-4 hover:text-sky-800"
              >
                {children}
              </a>
            );
          },
          img: ({ src, alt }) => (
            <img
              src={src ?? ""}
              alt={alt ?? "Assistant provided visual"}
              className="my-3 max-h-[32rem] w-full rounded-2xl border border-slate-200 object-contain shadow-sm"
            />
          ),
          blockquote: ({ children }) => (
            <blockquote className="mb-3 border-l-4 border-sky-200 bg-sky-50/70 px-4 py-2 italic text-slate-600 last:mb-0">
              {children}
            </blockquote>
          ),
        }}
      >
        {content}
      </ReactMarkdown>
    </div>
  );
}

function MessageBubble({ message }: { message: Message }) {
  const isUser = message.role === "user";

  return (
    <div className={`flex ${isUser ? "justify-end" : "justify-start"}`}>
      <div
        className={[
          "max-w-[90%] rounded-3xl px-4 py-3 text-sm leading-7 shadow-sm sm:max-w-[75%]",
          isUser
            ? "rounded-br-md bg-slate-950 text-white"
            : "rounded-bl-md border border-slate-200 bg-white text-slate-700",
        ].join(" ")}
      >
        {isUser ? (
          <p className="whitespace-pre-wrap">{message.content}</p>
        ) : (
          <AssistantMessageContent content={message.content} />
        )}
      </div>
    </div>
  );
}

export function ChatInterface() {
  const [messages, setMessages] = useState<Message[]>([]);
  const [input, setInput] = useState("");
  const [isLoading, setIsLoading] = useState(false);
  const [error, setError] = useState<string | null>(null);
  const scrollAnchorRef = useRef<HTMLDivElement | null>(null);

  useEffect(() => {
    scrollAnchorRef.current?.scrollIntoView({ behavior: "smooth" });
  }, [messages, isLoading]);

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    const trimmed = input.trim();
    if (!trimmed || isLoading) {
      return;
    }

    const userMessage: Message = {
      id: createId(),
      role: "user",
      content: trimmed,
    };
    const assistantMessageId = createId();

    const nextMessages = [
      ...messages,
      userMessage,
      { id: assistantMessageId, role: "assistant" as const, content: "" },
    ];

    setMessages(nextMessages);
    setInput("");
    setError(null);
    setIsLoading(true);

    try {
      await sendMessage(
        trimmed,
        messages.map(({ role, content }) => ({ role, content })),
        (chunk) => {
          setMessages((current) =>
            current.map((message) =>
              message.id === assistantMessageId
                ? { ...message, content: message.content + chunk }
                : message,
            ),
          );
        },
      );
    } catch (caughtError) {
      const message =
        caughtError instanceof Error
          ? caughtError.message
          : "Something went wrong while contacting the backend.";

      setError(message);
      setMessages((current) =>
        current.map((entry) =>
          entry.id === assistantMessageId
                ? {
                ...entry,
                content:
                  entry.content ||
                  "Please Try Again Later",
              }
            : entry,
        ),
      );
    } finally {
      setIsLoading(false);
    }
  }

  return (
    <div className="flex min-h-screen bg-slate-100 text-slate-900">
      <Sidebar />

      <main className="relative flex min-h-screen flex-1 flex-col bg-[radial-gradient(circle_at_top,_rgba(14,165,233,0.10),_transparent_28%),linear-gradient(to_bottom,_#f8fafc,_#eef2ff_50%,_#f8fafc)]">
        <div className="border-b border-slate-200/80 bg-white/70 px-4 py-4 backdrop-blur sm:px-6 lg:hidden">
          <div className="flex items-center justify-between">
            <div>
              <p className="text-xs font-semibold uppercase tracking-[0.22em] text-slate-500">
                Agentic Console
              </p>
              <h1 className="mt-1 text-lg font-semibold text-slate-900">
                Weather, news, and NASA chat
              </h1>
            </div>
            <div className="rounded-full bg-slate-950 px-3 py-1 text-xs font-medium text-white">
              Live
            </div>
          </div>
        </div>

        <section className="flex min-h-0 flex-1 flex-col">
          <div className="mx-auto flex w-full max-w-5xl flex-1 flex-col px-4 pb-36 pt-4 sm:px-6 sm:pt-6">
            {messages.length === 0 ? (
              <EmptyState />
            ) : (
              <div className="flex flex-1 flex-col gap-4 py-4">
                {messages.map((message) => (
                  <MessageBubble key={message.id} message={message} />
                ))}
                {isLoading && <ThinkingIndicator />}
                {error && (
                  <div className="rounded-2xl border border-rose-200 bg-rose-50 px-4 py-3 text-sm text-rose-700">
                    {error}
                  </div>
                )}
                <div ref={scrollAnchorRef} />
              </div>
            )}
          </div>
        </section>

        <div className="pointer-events-none absolute inset-x-0 bottom-0 h-32 bg-gradient-to-t from-slate-100 via-slate-100/95 to-transparent" />

        <div className="absolute inset-x-0 bottom-0 px-4 pb-4 sm:px-6 sm:pb-6">
          <div className="mx-auto w-full max-w-5xl">
            <form
              onSubmit={handleSubmit}
              className="pointer-events-auto rounded-[2rem] border border-slate-200 bg-white p-3 shadow-[0_20px_60px_-25px_rgba(15,23,42,0.25)]"
            >
              <div className="flex flex-col gap-3 sm:flex-row sm:items-end">
                <label className="flex-1">
                  <span className="sr-only">Message</span>
                  <textarea
                    value={input}
                    onChange={(event) => setInput(event.target.value)}
                    rows={1}
                    placeholder="Ask about the weather, latest news, or NASA data..."
                    className="max-h-40 min-h-[56px] w-full resize-y border-0 bg-transparent px-3 py-3 text-sm leading-6 text-slate-900 outline-none placeholder:text-slate-400 sm:text-base"
                  />
                </label>
                <button
                  type="submit"
                  disabled={isLoading || !input.trim()}
                  className="inline-flex h-14 items-center justify-center rounded-2xl bg-slate-950 px-6 text-sm font-semibold text-white transition hover:bg-slate-800 disabled:cursor-not-allowed disabled:bg-slate-300 sm:h-12"
                >
                  {isLoading ? "Sending..." : "Send"}
                </button>
              </div>
            </form>
          </div>
        </div>
      </main>
    </div>
  );
}
