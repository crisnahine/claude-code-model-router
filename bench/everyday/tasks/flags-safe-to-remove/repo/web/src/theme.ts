import { isOn } from "./flags/client";
import { Flag } from "./flags/keys";

export type Theme = "light" | "dark";

export interface Palette {
  page: string;
  text: string;
  accent: string;
}

/** The colours of an operator are made for a light page. On a dark one they are lifted until they can be read. */
export function palette(theme: Theme, accent: string): Palette {
  if (theme === "light") return { page: "#ffffff", text: "#1b2430", accent };
  return { page: "#121a24", text: "#e8edf3", accent: lift(accent, 0.35) };
}

export function pickTheme(prefersDark: boolean, chosen: Theme | null): Theme {
  if (!isOn(Flag.darkTheme, { fallback: true })) return "light";
  return chosen ?? (prefersDark ? "dark" : "light");
}

export function lift(hex: string, by: number): string {
  const parts = [1, 3, 5].map((at) => parseInt(hex.slice(at, at + 2), 16));
  return "#" + parts.map((n) => Math.round(n + (255 - n) * by).toString(16).padStart(2, "0")).join("");
}
