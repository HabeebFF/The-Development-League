/** The age question and Terms tick, as sent to the server on every way of making an account. */
export type Consent = { age_group: string; accept_terms: boolean; guardian_ok: boolean };

export const AGE_GROUPS = [
  { value: "adult", label: "18 or older" },
  { value: "teen", label: "13 to 17" },
  { value: "under13", label: "Under 13" },
] as const;

/** Read the consent fields from a form (see components/legal/ConsentFields). */
export function consentFrom(form: FormData): Consent {
  return {
    age_group: String(form.get("age_group") ?? ""),
    accept_terms: form.get("accept_terms") === "on",
    guardian_ok: form.get("guardian_ok") === "on",
  };
}
