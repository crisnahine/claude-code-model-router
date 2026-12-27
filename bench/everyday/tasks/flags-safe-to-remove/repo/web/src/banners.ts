import { isOn } from "./flags/client";

export type Slot = "home" | "checkout";

export interface Banner {
  slot: Slot;
  text: string;
  link: string;
  from: string;
  until: string;
}

/** The banner of a slot, or nothing. The newest one wins when two overlap. */
export function bannerFor(slot: Slot, banners: Banner[], today: string): Banner | undefined {
  if (!isOn(`web.banner.${slot}`)) return undefined;
  return banners
    .filter((banner) => banner.slot === slot && banner.from <= today && today <= banner.until)
    .sort((a, b) => (a.from < b.from ? 1 : -1))[0];
}

export function dismissedKey(banner: Banner): string {
  return `banner-dismissed:${banner.slot}:${banner.from}`;
}
