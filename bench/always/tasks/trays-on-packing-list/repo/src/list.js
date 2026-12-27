import { ReadError } from "./read.js";

/**
 * What the night shift packs: for each tour its shops in the order in which the van gets to them, for each shop its
 * products in the order of products.json, and what is on the van altogether. All quantities are pieces.
 */
export function packingList({ date, products, shops, orders }, { tour = null } = {}) {
  const pieces = new Map();
  for (const order of orders) {
    if (!shops.some((shop) => shop.code === order.shop)) throw new ReadError(`no such shop: ${order.shop}`);
    if (!products.some((product) => product.code === order.product)) {
      throw new ReadError(`no such product: ${order.product}`);
    }
    const key = `${order.shop} ${order.product}`;
    pieces.set(key, (pieces.get(key) ?? 0) + order.pieces);
  }
  const numbers = [...new Set(shops.map((shop) => shop.tour))].sort((a, b) => a - b);
  const tours = numbers
    .filter((number) => tour === null || number === tour)
    .map((number) => oneTour(number, products, shops, pieces))
    .filter((found) => found.stops.length > 0);
  return { date, tours };
}

function oneTour(number, products, shops, pieces) {
  const stops = shops
    .filter((shop) => shop.tour === number)
    .sort((a, b) => a.stop - b.stop)
    .map((shop) => ({
      shop: shop.name,
      items: products
        .map((product) => ({ product: product.name, pieces: pieces.get(`${shop.code} ${product.code}`) ?? 0 }))
        .filter((item) => item.pieces > 0),
    }))
    .filter((stop) => stop.items.length > 0);
  const load = products
    .map((product) => ({ product: product.name, pieces: sum(stops, product.name) }))
    .filter((item) => item.pieces > 0);
  return { tour: number, stops, load };
}

function sum(stops, name) {
  return stops
    .flatMap((stop) => stop.items)
    .filter((item) => item.product === name)
    .reduce((total, item) => total + item.pieces, 0);
}
