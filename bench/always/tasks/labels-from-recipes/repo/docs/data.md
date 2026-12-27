# The data folder

All files are JSON. Dates are written `2026-12-14`. What has a `from` holds from that day on, until the next one of the
same thing begins: of two versions, the one with the later `from` that isn't after the day in question.

## products.json

A list, in the order in which we print products.

| Key | |
| :-- | :-- |
| `code`, `name`, `grams`, `price` | The weight is that of one piece as it's sold. The price is in cents |
| `line` | The line in the bakery on which the product is made |
| `recipe` | The code of its recipe |
| `stressed` | What the name of the product or the picture on its bag draws attention to. The names are exactly those of the specifications, or the `label` of a recipe |
| `from`, `until` | Its first and its last day in the range. Without `until` it has no last day yet |

## recipes/

A file for each recipe.

| Key | |
| :-- | :-- |
| `code` | |
| `kind` | `product` for the recipe of a product. `base` for a dough, a sour or a sponge that goes into others. `named` for a filling, a glaze or a crumble, which customers know as a thing of its own |
| `label` | The name of a `named` recipe on labels. The other kinds have none |
| `versions` | Each with its `from`, its `parts` and, for a `product`, its `loss` |

A part is an `ingredient` or a `recipe`, each by its code, with the `grams` that go into the bowl. The grams of a recipe
add up to any number, only their proportions matter. `loss` is how much of the weight of all parts goes in the oven, in
percent. `base` and `named` recipes can use both of these kinds.

## ingredients.json

A list: `code`, `name` as we call it in the house, `centsPerKilo`, and `suppliers`, the codes of all suppliers who are
approved for it. The first is the main supplier. The others deliver when the main one can't.

## specs/

A file for each supplier with the specifications that they have sent us. Each is for one `ingredient` and holds from its
`from` on. A supplier may have none yet for an ingredient that we've approved them for. The program doesn't read this
folder so far.

| Key | |
| :-- | :-- |
| `name` | What the ingredient is called on a label. Allergens are marked with square brackets: `[wheat] flour` |
| `parts` | Only for an ingredient that is made of several things: each with its `name` and its `percent` of the weight |
| `class` | Only for an additive, here or in a part: what it's there for, such as `raising agent` |
| `carried` | `true` for an additive in a part that does its work in the ingredient and none in our product |
| `traces` | Allergens that may get into the ingredient at the supplier's, in small letters and without marks |

A name is always the same thing: a name with `parts` never stands for something without, no two ingredients with `parts`
have the same name, and an additive always has the same `class`. The names of recipes and of ingredients with `parts`
have no marks, since those are on the parts. An ingredient with `parts` has at least two that aren't `carried`.

## labels-by-hand.json

The text of the labels as Ingrid writes them today, by product: a list of lines.
