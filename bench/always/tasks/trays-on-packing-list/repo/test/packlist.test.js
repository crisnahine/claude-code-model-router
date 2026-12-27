import assert from "node:assert/strict";
import { spawnSync } from "node:child_process";
import test from "node:test";
import { fileURLToPath } from "node:url";
import { packingList } from "../src/list.js";
import { printList } from "../src/print.js";

const BIN = fileURLToPath(new URL("../bin/packlist.js", import.meta.url));
const run = (...args) => spawnSync(process.execPath, [BIN, ...args], { encoding: "utf8" });

const PRODUCTS = [
  { code: "ROL", name: "Plain roll", perTray: 60 },
  { code: "BAG", name: "Baguette" },
  { code: "PRZ", name: "Pretzel", perTray: 24 },
];
const SHOPS = [
  { code: "A", name: "Fennel Row", tour: 1, stop: 2 },
  { code: "B", name: "Old Tannery", tour: 1, stop: 1 },
];
const list = (...orders) =>
  packingList({
    date: "2026-12-04",
    products: PRODUCTS,
    shops: SHOPS,
    orders: orders.map(([shop, product, pieces]) => ({ shop, product, pieces })),
  });

test("shops are in the order of the tour, and rows of one product are added up", () => {
  const [tour] = list(["A", "ROL", 50], ["B", "BAG", 12], ["A", "ROL", 20]).tours;
  assert.deepEqual(tour.stops, [
    { shop: "Old Tannery", items: [{ product: "Baguette", pieces: 12 }] },
    { shop: "Fennel Row", items: [{ product: "Plain roll", pieces: 70 }] },
  ]);
});

test("the paper shows each shop and then the van", () => {
  const text = printList(list(["B", "ROL", 130], ["B", "BAG", 45], ["A", "ROL", 70], ["A", "PRZ", 9]));
  assert.equal(
    text,
    [
      "Packing list for Friday 4 December 2026",
      "",
      "Tour 1",
      "",
      "  Old Tannery",
      "    Plain roll                     130",
      "    Baguette                        45",
      "",
      "  Fennel Row",
      "    Plain roll                      70",
      "    Pretzel                          9",
      "",
      "  On the van of tour 1",
      "    Plain roll                     200",
      "    Baguette                        45",
      "    Pretzel                          9",
      "",
    ].join("\n"),
  );
});

test("a day without orders for the tour has nothing to pack", () => {
  assert.equal(printList(list()), "Packing list for Friday 4 December 2026\n\nNothing to pack.\n");
});

test("--json gives the same list in pieces", () => {
  const { stdout, status } = run("2026-12-04", "--tour", "3", "--json");
  assert.equal(status, 0);
  assert.deepEqual(JSON.parse(stdout), {
    date: "2026-12-04",
    tours: [
      {
        tour: 3,
        stops: [
          {
            shop: "Hospital canteen",
            items: [{ product: "Spelt loaf 500 g", pieces: 20 }, { product: "Plain roll", pieces: 300 }],
          },
        ],
        load: [{ product: "Spelt loaf 500 g", pieces: 20 }, { product: "Plain roll", pieces: 300 }],
      },
    ],
  });
});

test("wrong arguments and missing days end with 2", () => {
  assert.equal(run().status, 2);
  assert.equal(run("2026-12-04", "--tour", "x").status, 2);
  assert.match(run("2020-01-01").stderr, /no such file/);
});
