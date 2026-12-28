"use client";

import { useState } from "react";
import type { FormEvent } from "react";

const API_URL = process.env.NEXT_PUBLIC_API_URL || "http://127.0.0.1:8000";
const CLINIC_ID = process.env.NEXT_PUBLIC_CLINIC_ID!;

interface Message {
  role: "user" | "assistant";
  content: string;
}

interface ChatResponse {
  conversation_id: string;
  response: string;
  requires_confirmation: boolean;
  confirmation_status: string;
  workflow_action: string | null;
  appointment_created: boolean;
  interrupted: boolean;
}
export default function Home() {
  const [token, setToken] = useState("");

  const [email, setEmail] = useState("");
  const [password, setPassword] = useState("");
  const [messages, setMessages] = useState<Message[]>([]);
  const [conversationId, setConversationId] = useState("");
  const [input, setInput] = useState("");
  const [loading, setLoading] = useState(false);
  const [loginLoading, setLoginLoading] = useState(false);
  const [error, setError] = useState("");

  // Keep your handleLogin function below this

  async function handleLogin(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");
    setLoginLoading(true);

    try {
      const response = await fetch(`${API_URL}/api/v1/auth/login`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
        },
        body: JSON.stringify({
          clinic_id: CLINIC_ID,
          email: email,
          password: password,
        }),
      });

      const data = await response.json();

      if (!response.ok) {
        throw new Error(
          typeof data.detail === "string"
            ? data.detail
            : "Login failed. Please check your credentials.",
        );
      }

      if (!data.access_token) {
        throw new Error("Access token was not returned by the server.");
      }

      localStorage.setItem("clinicflow_token", data.access_token);
      setToken(data.access_token);
      setPassword("");
    } catch (err) {
      setError(err instanceof Error ? err.message : "Unable to log in.");
    } finally {
      setLoginLoading(false);
    }
  }

  async function handleSendMessage(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();

    const message = input.trim();

    if (!message || loading || !token) return;

    setError("");
    setInput("");
    setMessages((previous) => [
      ...previous,
      { role: "user", content: message },
    ]);
    setLoading(true);

    try {
      const response = await fetch(`${API_URL}/api/v1/chat/`, {
        method: "POST",
        headers: {
          "Content-Type": "application/json",
          Accept: "application/json",
          Authorization: `Bearer ${token}`,
        },
        body: JSON.stringify({
          message,
          ...(conversationId ? { conversation_id: conversationId } : {}),
        }),
      });

      const data: ChatResponse & { detail?: string } = await response.json();

      if (response.status === 401) {
        localStorage.removeItem("clinicflow_token");
        setToken("");
        setMessages([]);
        setConversationId("");
        throw new Error("Your session has expired. Please log in again.");
      }

      if (!response.ok) {
        throw new Error(data.detail || "Unable to send your message.");
      }

      setConversationId(data.conversation_id);

      setMessages((previous) => [
        ...previous,
        {
          role: "assistant",
          content: data.response,
        },
      ]);
    } catch (err) {
      setError(err instanceof Error ? err.message : "Something went wrong.");
    } finally {
      setLoading(false);
    }
  }

  function handleLogout() {
    localStorage.removeItem("clinicflow_token");
    setToken("");
    setMessages([]);
    setConversationId("");
    setInput("");
    setError("");
  }

  function startNewConversation() {
    setConversationId("");
    setMessages([]);
    setError("");
  }

  if (!token) {
    return (
      <main className="flex min-h-screen items-center justify-center bg-slate-100 px-4">
        <div className="w-full max-w-md rounded-2xl bg-white p-8 shadow-lg">
          <div className="mb-8 text-center">
            <div className="mb-3 text-4xl">🦷</div>
            <h1 className="text-3xl font-bold text-slate-800">ClinicFlow AI</h1>
            <p className="mt-2 text-sm text-slate-500">
              Your intelligent dental clinic assistant
            </p>
          </div>

          <form onSubmit={handleLogin} className="space-y-5">
            <div>
              <label
                htmlFor="email"
                className="mb-2 block text-sm font-medium text-slate-700"
              >
                Email address
              </label>
              <input
                id="email"
                type="email"
                value={email}
                onChange={(event) => setEmail(event.target.value)}
                required
                autoComplete="username"
                placeholder="Enter your email"
                className="w-full rounded-lg border border-slate-300 bg-white px-4 py-3 text-slate-900 placeholder:text-slate-400 caret-slate-900 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
              />
            </div>

            <div>
              <label
                htmlFor="password"
                className="mb-2 block text-sm font-medium text-slate-700"
              >
                Password
              </label>
              <input
                id="password"
                type="password"
                value={password}
                onChange={(event) => setPassword(event.target.value)}
                required
                autoComplete="current-password"
                placeholder="Enter your password"
                className="w-full rounded-lg border border-slate-300 bg-white px-4 py-3 text-slate-900 placeholder:text-slate-400 caret-slate-900 outline-none focus:border-blue-500 focus:ring-2 focus:ring-blue-100"
              />
            </div>

            {error && (
              <p className="rounded-lg bg-red-50 p-3 text-sm text-red-600">
                {error}
              </p>
            )}

            <button
              type="submit"
              disabled={loginLoading}
              className="w-full rounded-lg bg-blue-600 px-4 py-3 font-semibold text-white transition hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-60"
            >
              {loginLoading ? "Signing in..." : "Sign in"}
            </button>
          </form>

          <p className="mt-6 text-center text-xs text-slate-400">
            Secure patient access · SmileCare Dental Clinic
          </p>
        </div>
      </main>
    );
  }

  return (
    <main className="flex min-h-screen flex-col bg-slate-100">
      <header className="flex items-center justify-between border-b border-slate-200 bg-white px-5 py-4 shadow-sm md:px-10">
        <div>
          <h1 className="text-xl font-bold text-slate-800">ClinicFlow AI</h1>
          <p className="text-xs text-slate-500">SmileCare Dental Clinic</p>
        </div>

        <div className="flex items-center gap-3">
          <button
            onClick={startNewConversation}
            className="rounded-lg border border-slate-300 px-3 py-2 text-sm font-medium text-slate-600 hover:bg-slate-50"
          >
            New chat
          </button>

          <button
            onClick={handleLogout}
            className="rounded-lg bg-slate-800 px-3 py-2 text-sm font-medium text-white hover:bg-slate-700"
          >
            Logout
          </button>
        </div>
      </header>

      <section className="mx-auto flex w-full max-w-4xl flex-1 flex-col px-4 py-6">
        <div className="mb-5 text-center">
          <h2 className="text-2xl font-bold text-slate-800">
            How can we help you?
          </h2>
          <p className="mt-1 text-sm text-slate-500">
            Ask about clinic policies, doctors, appointments and availability.
          </p>
        </div>

        <div className="flex-1 space-y-4 rounded-2xl border border-slate-200 bg-white p-4 shadow-sm md:p-6">
          {messages.length === 0 && (
            <div className="flex min-h-64 flex-col items-center justify-center text-center">
              <div className="mb-4 text-5xl">💬</div>
              <h3 className="font-semibold text-slate-700">
                Welcome to ClinicFlow AI
              </h3>
              <p className="mt-2 max-w-sm text-sm text-slate-500">
                I can help you understand clinic policies, find doctors, check
                appointment availability and manage appointments.
              </p>
            </div>
          )}

          {messages.map((message, index) => (
            <div
              key={index}
              className={`flex ${
                message.role === "user" ? "justify-end" : "justify-start"
              }`}
            >
              <div
                className={`max-w-[85%] whitespace-pre-wrap rounded-2xl px-4 py-3 text-sm leading-6 ${
                  message.role === "user"
                    ? "rounded-br-sm bg-blue-600 text-white"
                    : "rounded-bl-sm bg-slate-100 text-slate-800"
                }`}
              >
                {message.content}
              </div>
            </div>
          ))}

          {loading && (
            <div className="flex justify-start">
              <div className="rounded-2xl rounded-bl-sm bg-slate-100 px-4 py-3 text-sm text-slate-500">
                ClinicFlow AI is thinking...
              </div>
            </div>
          )}

          {error && (
            <p className="rounded-lg bg-red-50 p-3 text-sm text-red-600">
              {error}
            </p>
          )}
        </div>

        <form
          onSubmit={handleSendMessage}
          className="mt-4 flex items-center gap-2 rounded-xl border border-slate-200 bg-white p-2 shadow-sm"
        >
          <input
            type="text"
            value={input}
            onChange={(event) => setInput(event.target.value)}
            placeholder="Ask ClinicFlow AI something..."
            disabled={loading}
            className="min-w-0 flex-1 bg-transparent px-3 py-3 text-sm text-slate-800 outline-none placeholder:text-slate-400"
          />

          <button
            type="submit"
            disabled={loading || !input.trim()}
            className="rounded-lg bg-blue-600 px-5 py-3 text-sm font-semibold text-white hover:bg-blue-700 disabled:cursor-not-allowed disabled:opacity-50"
          >
            Send
          </button>
        </form>

        <p className="mt-3 text-center text-xs text-slate-400">
          For urgent dental concerns, please contact the clinic directly.
        </p>
      </section>
    </main>
  );
}
