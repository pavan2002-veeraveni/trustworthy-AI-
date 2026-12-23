import { zodResolver } from "@hookform/resolvers/zod";
import { useForm } from "react-hook-form";
import { z } from "zod";
import { useAuth } from "../services/auth";
import { Button } from "./ui";

export const generationSchema = z.object({
  title: z.string().trim().min(3, "Title needs at least 3 characters").max(80, "Title is limited to 80 characters"),
  audience: z.enum(["developer", "end-user", "admin"]),
  prompt: z.string().trim().min(5, "Describe what the note should cover").max(2000),
  context: z.string().max(4000),
});
export type GenerationInput = z.infer<typeof generationSchema>;

export function GenerationForm({ onSubmit, busy, label }: {
  onSubmit: (input: GenerationInput) => void; busy: boolean; label: string;
}) {
  const { user } = useAuth();
  const isEndUser = user?.role === "end-user";
  const { register, handleSubmit, formState: { errors } } = useForm<GenerationInput>({
    resolver: zodResolver(generationSchema),
    defaultValues: { title: "", audience: isEndUser ? "end-user" : "developer", prompt: "", context: "" },
  });
  const problem = (message?: string) => message && <p role="alert" className="mt-1 text-xs text-bad">{message}</p>;
  return (
    <form className="space-y-3" onSubmit={handleSubmit(onSubmit)} noValidate>
      <div><label htmlFor="title">Release note title</label><input id="title" {...register("title")} />{problem(errors.title?.message)}</div>
      <div>
        <label htmlFor="audience">Audience</label>
        <select id="audience" {...register("audience")} disabled={isEndUser}>
          {!isEndUser && <option>developer</option>}
          <option>end-user</option>
          {!isEndUser && <option>admin</option>}
        </select>
        {isEndUser && <p className="mt-1 text-xs text-muted">End-user accounts are scoped to the <code>end-user</code> audience.</p>}
      </div>
      <div><label htmlFor="prompt">Prompt</label><textarea id="prompt" rows={3} placeholder="What changed in API rate limits?" {...register("prompt")} />{problem(errors.prompt?.message)}</div>
      <div><label htmlFor="context">Context (optional, never citable)</label><textarea id="context" rows={3} {...register("context")} />{problem(errors.context?.message)}</div>
      <Button disabled={busy}>{busy ? "Working…" : label}</Button>
    </form>
  );
}
