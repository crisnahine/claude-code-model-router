import { isOn } from "./flags/client";

const OWN_TILES = "https://maps.tarnbrook.example/{z}/{x}/{y}.png";
const CDN_TILES = "https://tiles.cdn.tarnbrook.example/v3/{z}/{x}/{y}@2x.webp";

export interface Point {
  lat: number;
  lon: number;
}

export function tileUrl(z: number, x: number, y: number): string {
  const template = isOn("web.map-tiles-cdn", { fallback: true }) ? CDN_TILES : OWN_TILES;
  return template.replace("{z}", String(z)).replace("{x}", String(x)).replace("{y}", String(y));
}

/** The tile that a point is on. */
export function tileOf(point: Point, z: number): { x: number; y: number } {
  const size = 2 ** z;
  const lat = (point.lat * Math.PI) / 180;
  return {
    x: Math.floor(((point.lon + 180) / 360) * size),
    y: Math.floor(((1 - Math.asinh(Math.tan(lat)) / Math.PI) / 2) * size),
  };
}

/** The closest zoom at which all ports of a journey are in view. */
export function zoomFor(points: Point[], tilesAcross: number): number {
  for (let z = 12; z > 3; z -= 1) {
    const xs = points.map((point) => tileOf(point, z).x);
    const ys = points.map((point) => tileOf(point, z).y);
    if (Math.max(...xs) - Math.min(...xs) < tilesAcross && Math.max(...ys) - Math.min(...ys) < tilesAcross) return z;
  }
  return 3;
}
