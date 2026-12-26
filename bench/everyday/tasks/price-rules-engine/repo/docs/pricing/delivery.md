# Delivery 2027

An order that is collected pays nothing for delivery, long goods included. For an order that we deliver:

## 1. The zone

The first half of the postcode is the district (`LV15` in `LV15 4RT`), and the letters at its start are the area (`LV`). A
district that has a line of its own in the second table is in that zone. Every other district is in the zone of its area. We
don't deliver to areas that aren't in the first table.

| Zone | Areas |
| :-- | :-- |
| A | KD, MR, LV |
| B | TB, WN, HX, RF |
| C | GA, SK, PZ |
| D | OI, SV |

Districts that are not in the zone of their area:

| District | Zone |
| :-- | :-- |
| KD21 | B |
| KD22 | B |
| MR9 | B |
| LV15 | C |
| TB1 | A |
| TB2 | A |
| WN30 | C |
| HX7 | C |
| RF11 | A |
| GA1 | B |
| SK14 | D |
| PZ20 | D |
| OI1 | C |

## 2. The charge by weight

The weight of an order is the sum over its lines of the quantity times the weight in the price list. For fixings the list
gives the weight of 100 pieces. The weight isn't rounded, and packaging doesn't count. An order of exactly 5 kg is in the
column "up to 5 kg".

| Zone | Up to 5 kg | Up to 25 kg | Up to 100 kg | Each further 50 kg |
| :-- | --: | --: | --: | --: |
| A | £4.50 | £7.95 | £18.00 | £6.00 |
| B | £6.50 | £11.50 | £27.50 | £9.50 |
| C | £11.00 | £19.75 | £49.00 | £17.25 |
| D | £18.50 | £36.00 | £88.00 | £31.00 |

Above 100 kg, the charge is the one for 100 kg and the last column for each further 50 kg or part of it. 100.5 kg and 150 kg
are one such step, 150.5 kg is two.

## 3. Free delivery

The charge by weight is dropped when the goods total of the order (section 6.5 of the policy) is £200.00 or more in zone A,
or £350.00 or more in zone B. There is no free delivery in zones C and D.

## 4. Long goods

An order with at least one product marked L pays for a long vehicle on top of the charge by weight: £14.00 in zones A and
B, £22.50 in zones C and D. It is charged once for the order, and also when section 3 drops the charge by weight.
