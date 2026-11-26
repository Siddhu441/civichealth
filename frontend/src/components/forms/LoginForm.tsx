import { zodResolver } from "@hookform/resolvers/zod";
import { LogIn } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { errorMessage } from "../../services/api";

const schema = z.object({
  email: z.string().trim().min(3, "Enter your email").max(255).regex(/^[^\s@]+@[^\s@]+$/, "Enter a valid email address"),
  password: z.string().min(1, "Enter your password").max(256),
});
export type LoginValues = z.infer<typeof schema>;

export function LoginForm({ onSubmit }: { onSubmit: (v: LoginValues) => Promise<unknown> }) {
  const [serverError, setServerError] = useState<string | null>(null);
  const { register, handleSubmit, formState: { errors, isSubmitting } } = useForm<LoginValues>({ resolver: zodResolver(schema) });

  const submit = handleSubmit(async (values) => {
    setServerError(null);
    try {
      await onSubmit(values);
    } catch (e) {
      setServerError(errorMessage(e));
    }
  });

  return (
    <form onSubmit={submit} noValidate className="space-y-4" aria-label="Sign in">
      {serverError && <p role="alert" className="rounded-lg border border-red-300 bg-red-50 px-3 py-2 text-sm text-red-800 dark:bg-red-950/40 dark:text-red-200">{serverError}</p>}
      <div>
        <label htmlFor="email" className="label">Email</label>
        <input id="email" type="email" autoComplete="username" className="input" aria-invalid={!!errors.email}
               aria-describedby={errors.email ? "email-error" : undefined} {...register("email")} />
        {errors.email && <p id="email-error" className="mt-1 text-xs text-[color:var(--status-critical)]">{errors.email.message}</p>}
      </div>
      <div>
        <label htmlFor="password" className="label">Password</label>
        <input id="password" type="password" autoComplete="current-password" className="input" aria-invalid={!!errors.password}
               aria-describedby={errors.password ? "password-error" : undefined} {...register("password")} />
        {errors.password && <p id="password-error" className="mt-1 text-xs text-[color:var(--status-critical)]">{errors.password.message}</p>}
      </div>
      <button type="submit" className="btn-primary w-full" disabled={isSubmitting}>
        <LogIn className="h-4 w-4" aria-hidden /> {isSubmitting ? "Signing in…" : "Sign in"}
      </button>
    </form>
  );
}
