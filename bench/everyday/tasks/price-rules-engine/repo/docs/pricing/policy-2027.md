# Trade pricing policy 2027

Agreed by the pricing group on 3 December 2026. It covers every order dated in 2027 and replaces the policy in
docs/pricing-2026/ as a whole. Nothing of the 2026 policy carries over unless it is written here too.

The policy is this document and the four beside it:

- `lists/`: the price lists, one for each product family. What is on none of them isn't sold in 2027.
- `contract-prices.md`: prices agreed with single customers.
- `delivery.md`: zones and delivery charges.
- `corrections.md`: mistakes found after the other documents were printed. Where it differs from one of them, or from
  this document, the corrections are right.

## 1. How we count

1.1 *Rounded* means rounded to a whole penny, with half a penny going up. An amount is rounded only where this policy says
so. Until then it is exact.

1.2 A period includes its first day and its last day. The day that counts is the date of the order.

1.3 To *spread* an amount over some lines in proportion to something, work out the exact share of each line and cut it down
to whole pennies. Then give the pennies that are left over to the lines one each: first to the line that lost the largest
part of a penny, and so on. Of two lines that lost the same, the one that comes first in the order goes first. £10.00
spread over three equal lines is £3.34, £3.33 and £3.33.

1.4 A *point* is one percentage point: 5 points less than 22.5% is 17.5%.

## 2. The gross amount of a line

2.1 Each price list has three quantity columns. The quantity that picks the column is what the whole order has of the
product, all its lines together. Every unit of the product then has the price of that column, on each of those lines.

2.2 A dash in a column means that the product has no price of its own for that quantity. The price in the column to the left
of it holds on.

2.3 The unit is given in the list. Fixings are counted in single pieces and priced by the 100, and any number of pieces can
be ordered: 250 pieces at £3.12 per 100 are £7.80.

2.4 The gross amount of a line is its quantity times the price, rounded.

2.5 Where `contract-prices.md` has a price for the customer and the product that is in its period, and the order has at
least the quantity given there (all lines of the product together), that price is used in place of the list's. It stands
even where the customer would pay less without it. A line at a contract price gets no discount, no promotion and no rebate,
whatever the rest of this policy says.

2.6 The lists mark some products:

| Mark | Meaning |
| :-- | :-- |
| N | Net product. It gets no trade discount and no rebate, and a promotion only as 4.3 says. |
| L | Long goods. See `delivery.md`. |
| Z | Zero-rated for VAT. See section 8. |

## 3. Trade discount

3.1 A customer's tier is in data/customers.csv. A customer without a tier gets no trade discount. The others get this
percentage of the gross amount:

| Letters | Family | Bronze | Silver | Gold |
| :-- | :-- | --: | --: | --: |
| AB | Abrasives | 5% | 10% | 15% |
| AD | Adhesives and sealants | 4% | 8% | 12% |
| FX | Fixings | 10% | 15% | 22.5% |
| TM | Timber | 0% | 2.5% | 7.5% |
| SH | Sheet materials | 2.5% | 5% | 7.5% |
| HT | Hand tools | 5% | 10% | 12.5% |
| FN | Finishes | 5% | 7.5% | 12.5% |
| WW | Workwear and safety | 0% | 5% | 10% |

3.2 On a line that has the price of the last quantity column of its list, the trade discount is 5 points less than
in the table, but never less than nothing. A product with a dash in the last column never has the price of that column.

3.3 Net products get no trade discount.

## 4. Promotions

4.1 An order can name one promotion:

| Code | Covers | Off | First day | Last day | Limit for one order |
| :-- | :-- | --: | :-- | :-- | --: |
| NEWYEAR27 | Abrasives, Adhesives and sealants, Fixings, Hand tools, Finishes, Workwear and safety | 12% | 2 January 2027 | 31 January 2027 | £60.00 |
| GRIT15 | Abrasives | 15% | 1 February 2027 | 14 March 2027 | £40.00 |
| FIXFEST | Fixings, Adhesives and sealants | 20% | 19 April 2027 | 2 May 2027 | £75.00 |
| SHARPEN | only AB-170, HT-610, HT-611, HT-612, HT-613, HT-660 | 17.5% | 10 May 2027 | 31 May 2027 | none |
| DECKDAYS | Timber, Finishes | 10% | 1 June 2027 | 31 July 2027 | £120.00 |
| SAFE27 | Workwear and safety | 15% | 6 September 2027 | 30 September 2027 | £50.00 |
| WINTERFIT | Adhesives and sealants, Sheet materials, Finishes | 7.5% | 1 November 2027 | 12 December 2027 | £90.00 |

4.2 A code is good in its period. A code that we don't have, or that is out of its period, changes nothing about the order.
Upper and lower case make no difference.

4.3 A promotion covers the families or the products that the table names. It covers a net product only when the table names
the product itself.

4.4 No line gets both a trade discount and a promotion. A line that the promotion covers gets the one with the higher
percentage, after 3.2 has been applied to the trade discount. If the two are equal, the line gets the trade discount.

4.5 The promotion takes its percentage of the gross amount, like a trade discount.

## 5. Working out the discount

5.1 The discount of a line is its percentage, from section 3 or 4, of its gross amount, rounded.

5.2 Some products have a floor price, per unit as in their list:

| Code | Product | Floor price |
| :-- | :-- | --: |
| AB-122 | Hook-and-loop discs 150 mm, P80 | £14.50 |
| AB-140 | Abrasive roll 115 mm x 50 m, P80 | £20.40 |
| AD-203 | PVA wood glue, 5 litres | £22.40 |
| AD-231 | Two-part epoxy, 1 kg | £27.95 |
| FX-306 | Wood screws 5.0 x 100 mm, countersunk | £6.90 |
| FX-321 | Coach screws M10 x 100 mm, zinc | £25.25 |
| SH-504 | Birch plywood 12 mm, 2440 x 1220 | £62.00 |
| TM-421 | Treated decking board 28 x 120 mm | £3.92 |
| HT-613 | Bevel-edge chisels, set of 4 in roll | £35.90 |
| HT-621 | Smoothing plane no. 4 | £64.75 |
| FN-711 | Hardwax oil, clear satin, 2.5 litres | £76.50 |
| FN-760 | Decking oil, natural, 5 litres | £38.70 |
| WW-810 | Safety boots, black, S3 | £55.75 |
| WW-870 | Dust mask FFP3, valved | £19.60 |

The floor amount of a line is its quantity times the floor price, rounded. The discount is cut to what takes the line down
to its floor amount. A line whose gross amount is already at its floor amount or below it gets no discount, and its gross
amount stays as it is. Floor prices limit discounts only. They play no part for the rebate of section 6 or for contract
prices.

5.3 After that comes the limit of the promotion in the last column of the table in 4.1. Add up the discounts that the
promotion gives on the order. If they come to more than the limit, the promotion takes off exactly the limit instead: spread
it over the lines that have a promotion discount, in proportion to those discounts. Trade discounts on other lines are left
alone, and the choice made in 4.4 isn't made again.

5.4 What is left of the gross amount after the discount is the discounted amount of the line.

## 6. Order rebate

6.1 The rebate depends on the sum of the discounted amounts of all lines, leaving out lines at a contract price and net
products:

| From a sum of | Rebate |
| --: | --: |
| £500.00 | 1% |
| £1,500.00 | 2% |
| £4,000.00 | 3.5% |

The percentage is of the whole sum, not only of the part above the step.

6.2 The rebate is rounded, and it is never more than £200.00.

6.3 An order on which a promotion took something off gets no rebate.

6.4 The rebate is spread over the lines that count for 6.1, in proportion to their discounted amounts. The discounted
amount of a line less its part of the rebate is its net amount. For a line without a part of the rebate, the net amount is
the discounted amount.

6.5 The *goods total* is the sum of the net amounts of all lines, those at a contract price and net products included.

## 7. Charges

7.1 An order with a goods total below £30.00 is charged £4.95 as a small order. Gold customers and orders that are
collected are not charged this.

7.2 Delivery is charged as `delivery.md` says.

## 8. VAT

8.1 VAT is 20%. Products marked Z are zero-rated: their lines carry no VAT.

8.2 The small order charge and delivery carry VAT, unless every line of the order is a product marked Z. Then they carry
none.

8.3 The VAT of an order is worked out once: 20% of the sum of all amounts that carry it, which are the net amounts of lines
and the charges of section 7. It is cut down to a whole penny, not rounded.

## 9. An example

An order of 9 May 2027 from Jessamy Restoration (C1010, Bronze), to be delivered to TB14 3RD, without a promotion:

| Product | Quantity | How | Gross | Discount | Net |
| :-- | --: | :-- | --: | --: | --: |
| FX-303 | 350 | 3.50 times £2.27, 10% | £7.95 | £0.80 | £7.15 |
| HT-612 | 6 | £11.31 from 5, for 8 in the order, 5% | £67.86 | £3.39 | £64.47 |
| WW-801 | 2 | £9.85, no discount for Bronze | £19.70 | £0.00 | £19.70 |
| HT-612 | 2 | £11.31 from 5, for 8 in the order, 5% | £22.62 | £1.13 | £21.49 |

The goods total is £112.81, so there is no rebate and no charge for a small order. District TB14 is in zone B like the
rest of TB, and the order weighs 3.55 kg: delivery is £6.50. The helmets are zero-rated, so VAT is 20% of £99.61, cut
down to £19.92. The total is £139.23.
