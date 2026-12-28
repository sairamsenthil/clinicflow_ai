"use client";

import { useState, type FormEvent } from "react";
import Link from "next/link";
import { useRouter } from "next/navigation";
import { z } from "zod";
import { Eye, EyeOff, Lock, Mail, Phone, User } from "lucide-react";
import { useAuth } from "@/components/features/auth/auth-provider";
import { EnvErrorBanner } from "@/components/features/auth/env-error-banner";
import { Button } from "@/components/ui/button";
import { Input } from "@/components/ui/input";
import { Alert } from "@/components/ui/alert";
import { useToast } from "@/components/ui/toast";

const registerSchema = z.object({
  full_name: z
    .string()
    .trim()
    .min(2, "Full name must be at least 2 characters.")
    .max(150, "Full name is too long."),
  email: z.string().trim().email("Please enter a valid email address."),
  phone: z.string().trim().max(20, "Phone number is too long.").optional(),
  password: z
    .string()
    .min(12, "Password must be at least 12 characters.")
    .max(128, "Password must be under 128 characters."),
});

export function RegisterForm() {
  const router = useRouter();
  const { register } = useAuth();
  const { toast } = useToast();

  const [fullName, setFullName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [password, setPassword] = useState("");
  const [showPassword, setShowPassword] = useState(false);
  const [error, setError] = useState("");
  const [loading, setLoading] = useState(false);

  const passwordLength = password.length;

  async function handleSubmit(event: FormEvent<HTMLFormElement>) {
    event.preventDefault();
    setError("");

    const parsed = registerSchema.safeParse({
      full_name: fullName,
      email,
      phone: phone || undefined,
      password,
    });

    if (!parsed.success) {
      setError(parsed.error.issues[0]?.message ?? "Please check the form.");
      return;
    }

    setLoading(true);
    try {
      await register(parsed.data);
      toast({
        title: "Account created",
        description: "Welcome to SmileCare Dental Clinic.",
        variant: "success",
      });
      router.replace("/dashboard");
    } catch (err) {
      setError(
        err instanceof Error
          ? err.message
          : "Unable to create account. Please try again."
      );
    } finally {
      setLoading(false);
    }
  }

  return (
    <div className="w-full max-w-sm">
      <div className="mb-7">
        <h1 className="text-2xl font-semibold tracking-tight text-slate-900">
          Create patient account
        </h1>
        <p className="mt-1.5 text-sm text-slate-500">
          Book visits, manage appointments, and chat with ClinicFlow AI.
        </p>
      </div>

      <EnvErrorBanner />

      <form onSubmit={handleSubmit} className="space-y-4" noValidate>
        <div className="space-y-1.5">
          <label
            htmlFor="reg-name"
            className="block text-xs font-medium text-slate-700"
          >
            Full name
          </label>
          <div className="relative">
            <User className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <Input
              id="reg-name"
              type="text"
              autoComplete="name"
              value={fullName}
              onChange={(e) => setFullName(e.target.value)}
              placeholder="Aarav Sharma"
              className="pl-9 h-10"
              required
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <label
            htmlFor="reg-email"
            className="block text-xs font-medium text-slate-700"
          >
            Email address
          </label>
          <div className="relative">
            <Mail className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <Input
              id="reg-email"
              type="email"
              autoComplete="email"
              value={email}
              onChange={(e) => setEmail(e.target.value)}
              placeholder="you@example.com"
              className="pl-9 h-10"
              required
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <label
            htmlFor="reg-phone"
            className="block text-xs font-medium text-slate-700"
          >
            Phone number <span className="text-slate-400">(optional)</span>
          </label>
          <div className="relative">
            <Phone className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <Input
              id="reg-phone"
              type="tel"
              autoComplete="tel"
              value={phone}
              onChange={(e) => setPhone(e.target.value)}
              placeholder="+91 98765 43210"
              className="pl-9 h-10"
            />
          </div>
        </div>

        <div className="space-y-1.5">
          <div className="flex items-center justify-between">
            <label
              htmlFor="reg-password"
              className="block text-xs font-medium text-slate-700"
            >
              Password
            </label>
            <span
              className={`text-[11px] tabular-nums ${
                passwordLength >= 12 ? "text-emerald-600" : "text-slate-400"
              }`}
            >
              {passwordLength}/12 min
            </span>
          </div>
          <div className="relative">
            <Lock className="pointer-events-none absolute left-3 top-1/2 h-4 w-4 -translate-y-1/2 text-slate-400" />
            <Input
              id="reg-password"
              type={showPassword ? "text" : "password"}
              autoComplete="new-password"
              value={password}
              onChange={(e) => setPassword(e.target.value)}
              placeholder="At least 12 characters"
              className="pl-9 pr-10 h-10"
              required
            />
            <button
              type="button"
              onClick={() => setShowPassword((prev) => !prev)}
              aria-label={showPassword ? "Hide password" : "Show password"}
              className="absolute right-2.5 top-1/2 -translate-y-1/2 rounded-md p-1 text-slate-400 hover:text-slate-600"
            >
              {showPassword ? (
                <EyeOff className="h-4 w-4" />
              ) : (
                <Eye className="h-4 w-4" />
              )}
            </button>
          </div>
        </div>

        {error && <Alert variant="error">{error}</Alert>}

        <Button
          type="submit"
          size="lg"
          loading={loading}
          className="w-full mt-2"
        >
          {loading ? "Creating account..." : "Create account"}
        </Button>
      </form>

      <p className="mt-6 text-center text-xs text-slate-500">
        Already have an account?{" "}
        <Link
          href="/login"
          className="font-medium text-teal-700 hover:text-teal-800 hover:underline underline-offset-2"
        >
          Sign in
        </Link>
      </p>
    </div>
  );
}
