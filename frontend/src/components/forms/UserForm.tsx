import { zodResolver } from "@hookform/resolvers/zod";
import { UserPlus } from "lucide-react";
import { useState } from "react";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { errorMessage } from "../../services/api";
import { adminService } from "../../services/datasets.service";

const schema = z.object({
  name: z.string().trim().min(1, "Enter a name").max(120),
  email: z.string().trim().email("Enter a valid email address"),
  password: z.string().min(10, "At least 10 characters").max(256),
  role: z.enum(["viewer", "analyst", "admin"]),
});
type Values = z.infer<typeof schema>;

export function UserForm({ onCreated }: { onCreated: () => void }) {
  const [error, setError] = useState<string | null>(null);
  const { register, handleSubmit, reset, formState: { errors, isSubmitting } } = useForm<Values>({
    resolver: zodResolver(schema),
    defaultValues: { role: "viewer" },
  });
  const submit = handleSubmit(async (v) => {
    setError(null);
    try {
      await adminService.createUser(v);
      reset({ name: "", email: "", password: "", role: "viewer" });
      onCreated();
    } catch (e) {
      setError(errorMessage(e));
    }
  });
  const field = (name: keyof Values, label: string, type = "text", auto?: string) => (
    <div>
      <label htmlFor={`user-${name}`} className="label">{label}</label>
      <input id={`user-${name}`} type={type} autoComplete={auto} className="input" aria-invalid={!!errors[name]} {...register(name)} />
      {errors[name] && <p className="mt-1 text-xs text-[color:var(--status-critical)]">{errors[name]?.message}</p>}
    </div>
  );
  return (
    <form onSubmit={submit} noValidate className="grid gap-3 sm:grid-cols-2 lg:grid-cols-5 lg:items-end" aria-label="Create user">
      {field("name", "Name")}
      {field("email", "Email", "email", "off")}
      {field("password", "Initial password", "password", "new-password")}
      <div>
        <label htmlFor="user-role" className="label">Role</label>
        <select id="user-role" className="input" {...register("role")}>
          <option value="viewer">Viewer</option>
          <option value="analyst">Analyst</option>
          <option value="admin">Admin</option>
        </select>
      </div>
      <button type="submit" className="btn-primary" disabled={isSubmitting}><UserPlus className="h-4 w-4" aria-hidden /> Add user</button>
      {error && <p role="alert" className="text-xs text-[color:var(--status-critical)] sm:col-span-2 lg:col-span-5">{error}</p>}
    </form>
  );
}
