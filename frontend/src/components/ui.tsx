/* shadcn/ui-style primitives (cva + tailwind-merge), written locally. */
import { Slot } from "@radix-ui/react-slot";
import { cva, type VariantProps } from "class-variance-authority";
import { clsx, type ClassValue } from "clsx";
import type { ButtonHTMLAttributes, HTMLAttributes, ReactNode } from "react";
import { twMerge } from "tailwind-merge";
import { errorMessage } from "../services/api";

export const cn = (...inputs: ClassValue[]) => twMerge(clsx(inputs));

const buttonStyles = cva(
  "inline-flex items-center justify-center gap-2 rounded-md text-sm font-medium transition disabled:opacity-50",
  {
    variants: {
      variant: {
        default: "bg-primary text-primary-fg hover:opacity-90",
        outline: "border border-line bg-card hover:bg-bg",
        ghost: "hover:bg-bg",
        danger: "border border-bad text-bad hover:bg-bad/10",
      },
      size: { default: "px-4 py-2", sm: "px-2.5 py-1 text-xs" },
    },
    defaultVariants: { variant: "default", size: "default" },
  },
);
type ButtonProps = ButtonHTMLAttributes<HTMLButtonElement> & VariantProps<typeof buttonStyles> & { asChild?: boolean };
export function Button({ variant, size, asChild, className, ...props }: ButtonProps) {
  const Component = asChild ? Slot : "button";
  return <Component className={cn(buttonStyles({ variant, size }), className)} {...props} />;
}

export function Card({ title, actions, className, children }: {
  title?: string; actions?: ReactNode; className?: string; children: ReactNode;
}) {
  return (
    <section className={cn("min-w-0 rounded-xl border border-line bg-card p-4 shadow-sm", className)}>
      {(title || actions) && (
        <header className="mb-3 flex flex-wrap items-center justify-between gap-2">
          <h2 className="font-semibold">{title}</h2>
          {actions}
        </header>
      )}
      {children}
    </section>
  );
}

const tones: Record<string, string> = {
  accepted: "text-ok", ok: "text-ok", indexed: "text-ok", completed: "text-ok", SUPPORTED: "text-ok",
  repaired: "text-ok", PASS: "text-ok", failed: "text-bad", fail: "text-bad", error: "text-bad",
  CONTRADICTED: "text-bad", FAIL: "text-bad", exhausted: "text-bad", UNSUPPORTED: "text-warn",
};
export function Badge({ value, className, ...props }: { value: string } & HTMLAttributes<HTMLSpanElement>) {
  return (
    <span className={cn("inline-block rounded-full border border-current px-2 py-0.5 text-xs font-medium",
      tones[value] ?? "text-muted", className)} {...props}>{value}</span>
  );
}
export const Check = ({ name, value }: { name: string; value: boolean | null | undefined }) => (
  <Badge value={value == null ? "not run" : value ? "PASS" : "FAIL"} title={name} />
);
export const Code = ({ value }: { value: unknown }) => (
  <pre className="max-h-72 overflow-auto whitespace-pre-wrap break-words rounded-md bg-bg p-3 text-xs">
    {typeof value === "string" ? value : JSON.stringify(value, null, 2)}
  </pre>
);

/** Loading, error and empty states for a query. */
export function Status({ query, empty }: {
  query: { isPending: boolean; isError: boolean; error: unknown }; empty?: boolean;
}) {
  if (query.isError) return <p role="alert" className="py-4 text-sm text-bad">{errorMessage(query.error)}</p>;
  if (query.isPending) return <p role="status" className="animate-pulse py-4 text-sm text-muted">Loading…</p>;
  return empty ? <p className="py-4 text-sm text-muted">Nothing here yet.</p> : null;
}

export function Table({ head, children }: { head: string[]; children: ReactNode }) {
  return (
    <div className="overflow-x-auto">
      <table className="w-full">
        <thead><tr>{head.map((h) => <th key={h}>{h}</th>)}</tr></thead>
        <tbody>{children}</tbody>
      </table>
    </div>
  );
}

export function Pager({ page, size, total, onPage }: {
  page: number; size: number; total: number; onPage: (page: number) => void;
}) {
  const pages = Math.max(1, Math.ceil(total / size));
  return (
    <div className="mt-3 flex items-center justify-end gap-2 text-sm text-muted">
      <span>Page {page} of {pages} · {total} total</span>
      <Button size="sm" variant="outline" disabled={page <= 1} onClick={() => onPage(page - 1)}>Previous</Button>
      <Button size="sm" variant="outline" disabled={page >= pages} onClick={() => onPage(page + 1)}>Next</Button>
    </div>
  );
}
