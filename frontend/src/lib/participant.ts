const KEY = "los_participant_token";

/** A random id kept in this browser so a guest can only answer each question once. */
export function getParticipantToken(): string {
  try {
    let t = localStorage.getItem(KEY);
    if (!t || !/^[A-Za-z0-9_-]{16,64}$/.test(t)) {
      t = crypto.randomUUID();
      localStorage.setItem(KEY, t);
    }
    return t;
  } catch {
    return crypto.randomUUID();
  }
}
