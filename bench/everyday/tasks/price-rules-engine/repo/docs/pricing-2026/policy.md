# Trade pricing policy 2026

Covers orders dated in 2026. This is what `counter/quoting.py` and `counter/delivery.py` do today.

1. Every product has one price, in data/catalog/. Fixings are priced by the 100.
2. The gross amount of a line is its quantity times that price, rounded to a penny, half a penny up.
3. A customer's tier gives a discount on every line: 5% for Bronze, 7.5% for Silver and 10% for Gold. The discount is
   rounded to a penny, half a penny up.
4. Delivery is one amount by zone: £5.95 in zone A, £8.95 in zone B, £16.50 in zone C and £29.00 in zone D. The zone goes by
   the area letters of the postcode. An order with goods of £150.00 or more after discount is delivered free in zones A
   and B.
5. VAT is 20% of the net amounts of the lines that aren't zero-rated and of delivery, rounded to a penny, half a penny up.
