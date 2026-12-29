"use client";
import { useFormStatus } from "react-dom";
/** Cannot be pressed twice: a second request would break the link from the first. */
export default function SendButton() {
  const { pending } = useFormStatus();
  return <button className="main" disabled={pending}>{pending ? "Sending…" : "Email me a sign-in link"}</button>;
}
