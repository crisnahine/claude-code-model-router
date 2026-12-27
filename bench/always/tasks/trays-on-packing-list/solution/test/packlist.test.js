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

const onPaper = (...lines) => ["Packing list for Friday 4 December 2026", "", "Tour 1", "", ...lines, ""].join("\n");

test("the paper shows each shop and then the van, in trays", () => {
  const text = printList(list(["B", "ROL", 130], ["B", "BAG", 145], ["A", "ROL", 60], ["A", "PRZ", 9]), PRODUCTS);
  assert.equal(
    text,
    onPaper(
      "  Old Tannery",
      "    Plain roll                      2 trays + 10",
      "    Baguette                                 145",
      "",
      "  Fennel Row",
      "    Plain roll                            1 tray",
      "    Pretzel                                    9",
      "",
      "  On the van of tour 1",
      "    Plain roll                      3 trays + 10",
      "    Baguette                                 145",
      "    Pretzel                                    9",
    ),
  );
});

test("loose pieces of two shops don't make a tray on the van", () => {
  const text = printList(list(["B", "ROL", 50], ["A", "ROL", 50], ["B", "PRZ", 47], ["A", "PRZ", 48]), PRODUCTS);
  assert.equal(
    text,
    onPaper(
      "  Old Tannery",
      "    Plain roll                                50",
      "    Pretzel                          1 tray + 23",
      "",
      "  Fennel Row",
      "    Plain roll                                50",
      "    Pretzel                              2 trays",
      "",
      "  On the van of tour 1",
      "    Plain roll                               100",
      "    Pretzel                         3 trays + 23",
    ),
  );
});

test("a day without orders for the tour has nothing to pack", () => {
  assert.equal(printList(list(), PRODUCTS), "Packing list for Friday 4 December 2026\n\nNothing to pack.\n");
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
