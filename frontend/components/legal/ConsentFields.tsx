"use client";

import Link from "next/link";
import { useState } from "react";

import { AGE_GROUPS } from "@/lib/consent";

/** How old are you, a parent's agreement if 13 to 17, and the Terms tick. Read with consentFrom(). */
export default function ConsentFields({ errors = {} }: { errors?: Record<string, string> }) {
  const [age, setAge] = useState("");
  const err = (k: string) => errors[k] && <span className="mt-1 block text-xs text-bad">{errors[k]}</span>;
  return (
    <div className="space-y-3">
      <fieldset>
        <legend className="label text-sm">How old are you?</legend>
        <div className="mt-1 flex flex-wrap gap-2">
          {AGE_GROUPS.map((g) => (
            <label key={g.value} className="flex min-h-11 cursor-pointer items-center gap-2 border border-line px-3 text-sm has-[:checked]:border-accent">
              <input type="radio" name="age_group" value={g.value} required checked={age === g.value} onChange={() => setAge(g.value)} className="accent-[var(--lion)]" />
              {g.label}
            </label>
          ))}
        </div>
        {age === "under13" && <p className="mt-2 text-xs text-bad">Sorry, you must be 13 or older to join TDL.</p>}
        {err("age_group")}
      </fieldset>
      {age === "teen" && (
        <label className="flex items-start gap-2 text-sm">
          <input type="checkbox" name="guardian_ok" required className="mt-1 h-4 w-4 accent-[var(--lion)]" />
          <span>My parent or guardian agrees to me joining TDL. (Predictions are for 18+ only.)</span>
        </label>
      )}
      {err("guardian_ok")}
      <label className="flex items-start gap-2 text-sm">
        <input type="checkbox" name="accept_terms" required className="mt-1 h-4 w-4 accent-[var(--lion)]" />
        <span>
          I accept the{" "}
          <Link href="/terms" target="_blank" className="text-accent underline">
            Terms of Use
          </Link>{" "}
          and have read the{" "}
          <Link href="/privacy" target="_blank" className="text-accent underline">
            Privacy Policy
          </Link>
          . If I&apos;m signed in, my visits are linked to my account (I can turn this off on My account).
        </span>
      </label>
      {err("accept_terms")}
    </div>
  );
}
