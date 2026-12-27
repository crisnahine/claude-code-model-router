# Commands

`node bin/larder.js <command> [options]`. After a mistake in the arguments or in the data, a command ends with exit code
2 and a message on stderr that names what is wrong. Nothing is on stdout then.

These options go with more than one command:

- `--date 2026-12-14`: the day that the command is about, today if it's left out. Recipes, specifications and the range
  are those of that day.
- `--data <folder>`: another data folder than `data/`.

## card

`card <product> [--date]` prints the card for the shelf: the name, the weight, the price and the text of the label. The
text is that of `label` for the day, without its first line.

```
CHEESE TWIST  90 g
€ 2.40
Ingredients: WHEAT flour, cheese mix (cheese (MILK) 23%, mustard (water, MUSTARD seeds, vinegar, salt), rapeseed oil, water), butter (MILK), sugar, salt, SESAME seeds, skimmed MILK powder, yeast.
May contain CELERY, EGG, HAZELNUTS, LUPIN and SOYA.
```

## changed

`changed --since <day> [--date]` prints the products whose labels have to be printed again: those baked on `--date`
whose label isn't what it was on the day `--since`, or that weren't baked then. If there are none, it prints `No label
has changed.`

```
PLU45  Plum cake, 450 g
STO90  Almond stollen, 900 g
```

## check

`check` looks for recipes and ingredients that are used and aren't in the book.

## cost

`cost <product> [--date]` prints what the ingredients of one piece cost.

## label

`label <product> [--date]` prints the label of the product: its name and weight, what is in it and the allergens that it
may contain. [labels.md](labels.md) has the rules.

```
Cheese twist, 90 g
Ingredients: WHEAT flour, cheese mix (cheese (MILK) 23%, mustard (water, MUSTARD seeds, vinegar, salt), rapeseed oil, water), butter (MILK), sugar, salt, SESAME seeds, skimmed MILK powder, yeast.
May contain CELERY, EGG, HAZELNUTS, LUPIN and SOYA.
```

## products

`products [--date]` prints the products that are baked on that day, in the order of `data/products.json`:

```
PLU45  Plum cake, 450 g
HAZ60  Hazelnut ring, 600 g
```

## weigh

`weigh <product> [--date] [--pieces 40]` prints the sheet for the scales, with a part for each recipe inside the recipe.
