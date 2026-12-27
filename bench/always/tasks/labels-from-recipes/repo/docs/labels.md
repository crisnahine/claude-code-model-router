# Labels

So far Ingrid writes our labels by hand, and they're behind the recipes. From February on, the program makes them. These
are the rules as we agreed on them with the food inspector on 4 December 2026. What the fields of the data mean is in
[data.md](data.md).

## 1. The label

A label is for a product and a day, the day on which it's baked. Recipes, specifications and the range are those of that
day. It has two or three lines, however long they get:

```
Plum bun, 90 g
Ingredients: WHEAT flour, plum jam 24% (plums, sugar, gelling agent: pectins), water, butter (MILK), yeast, salt.
May contain HAZELNUTS, SESAME and SOYA.
```

1. The first line is the product as `products` prints it, without the code.
2. The second is `Ingredients: `, the list of sections 2 to 6 with commas, and a full stop.
3. The third is for traces (section 7). Without any it isn't there.

## 2. What is in the list

1. Weights are those in the bowl, as the recipe gives them. Water alone is different (section 3).
2. A `base` isn't on the label. Its parts go into the list of the recipe that uses it, by the share that is used: with
   300 g of a base whose parts weigh 1,200 g together, a quarter of each part counts.
3. A `named` recipe stands in the list as one ingredient, under its `label`, and has a list of its own in brackets
   behind it.
4. An ingredient stands under the `name` in the specification of its main supplier. If that has `parts`, these are its
   own list in brackets.
5. What has the same name is there once in a list, with the weights added up, whatever codes it has. Each list is for
   itself: sugar in the dough and sugar in the filling are not added up.

Below, a *compound* is anything with a list of its own: a `named` recipe or an ingredient with `parts`. Compounds can
have compounds in them.

## 3. Water and the oven

1. The *finished weight* is the weight of all parts of the product's recipe less its `loss`. Wherever this page says "of
   the finished weight", also about something in brackets, it means this one.
2. What goes in the oven is water. So the whole loss comes off the water in the product's own list, where the water of
   its bases is counted too. If the loss is more than that water, none is left. Water in brackets stays as it is.
3. If the water that is left in the product's own list is less than 5% of the finished weight, it isn't on the label.
   Otherwise it stands where the weight that is left puts it.

## 4. Order

1. In every list the heaviest comes first. Of equal weights, the first in the alphabet comes first. Capitals make no
   difference to the order of the alphabet, here or below.
2. In the product's own list, and only there, everything under 2% of the finished weight stands at the end, in the order
   of the alphabet, whatever it weighs.
3. A compound under 2% of the finished weight has no list on the label, wherever it stands. If there are allergens in
   it, brackets name them instead, in the order of the alphabet: `vanilla crumble (contains MILK, WHEAT)`. If there are
   none, only its name is there.

## 5. Allergens and additives

1. The specifications mark allergens with square brackets. On the label the brackets are gone and what was in them is in
   capitals: `[wheat] flour` is `WHEAT flour`, and `lecithins ([soya])` is `lecithins (SOYA)`.
2. An additive stands behind its class: `raising agent: sodium carbonates`. Additives of one class in the same list
   stand together, as one ingredient with their weights added up, and the class gets an s: `raising agents:
   diphosphates, sodium carbonates`. Among themselves the heaviest comes first, as in 4.1. In the order of the alphabet,
   their place is that of the class.
3. A part that is `carried` isn't on the label, unless its name has an allergen. Then it's there like any other part.

## 6. Percentages

1. What the product's list `stressed` names gets a percentage behind its name, before the brackets with its list or with
   `contains`: `plum jam 24% (plums, sugar)`, `vanilla crumble 1% (contains MILK, WHEAT)`, `butter (MILK) 18%`.
2. The percentage is everything of that name in the product, in the product's own list and in compounds at any depth,
   also in those whose list isn't shown. It's of the finished weight, rounded to a whole number with halves going up,
   and at least 1%.
3. It stands once, at the first place where the name is in a list on the label. Behind `contains` and in the third line
   there are only allergens, so these are no such places. If the name is in no list on the label, there's no percentage.

## 7. Traces

1. The third line names allergens that aren't in the product and may still get into it, in capitals and in the order of
   the alphabet: `May contain MILK.`, `May contain MILK and SOYA.`, `May contain HAZELNUTS, MILK and SOYA.`
2. For every ingredient in the product, at any depth, look at the specifications of all its suppliers that hold on that
   day, not only of the main one: their `traces` count, and so do the allergens that are marked in them.
3. Then look at the line: the allergens in every other product that is made on the same line and is in the range on that
   day. Only what is in those products counts, not what they may contain.
4. An allergen that is in the product itself isn't named here.

## 8. Commands

1. `label <product> [--date]` prints the label.
2. `changed --since <day> [--date]` prints the products whose labels have to be printed again: those in the range on
   `--date` whose label isn't word for word what it was on the day `--since`, or that weren't in the range on that day.
   They are printed as `products` prints them. If there are none, it prints `No label has changed.`
3. `card` takes the lines after the first from the label of the day, instead of from `data/labels-by-hand.json`. Then
   nothing reads that file any more, so it goes, along with the code that read it.
4. An ingredient whose main supplier has no specification that holds on the day is a mistake in the data. The message
   names the code of the ingredient. It's no mistake when another supplier has none.
