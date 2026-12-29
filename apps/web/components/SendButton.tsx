"use client";
import { useFormStatus } from "react-dom";
/** Cannot be pressed twice: a second email request would break the link from the first. */
export default function SendButton({ label, busy, main }: { label: string; busy: string; main?: boolean }) {
  const { pending } = useFormStatus();
  return <button className={main ? "main" : undefined} disabled={pending}>{pending ? busy : label}</button>;
}
