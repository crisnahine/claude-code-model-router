"""The texts of the notices to traders: kind -> (subject, body). A name with a $ is filled in by notices.py."""

TEXTS = {
    "booking_confirmed": ("Your pitch at $market on $day", """Hello $name,

Your pitch is booked. This is what we have down for you:

  Booking   $booking
  Market    $market
  Pitch     $pitch
  Day       $day
  To pay    $total

Please be on your pitch an hour before the market opens, and have your public liability certificate with you: the
market manager will ask to see it. Vehicles have to be off the square by the time the market opens.

If your plans change, tell the office as soon as you can. We refund a cancelled booking in full up to seven days before
the market.

Penhallow Markets
"""),
    "payment_failed": ("Your payment for invoice $invoice didn't go through", """Hello $name,

Your card payment of $total for invoice $invoice didn't go through. The terminal said: $why

Your pitch is still yours. Please pay at the counter, or ring the office and pay by phone, before the day of the market.
Traders who haven't paid by then may be asked to leave their pitch.

If you think the payment did go through, send us a copy of your statement and we'll look into it.

Penhallow Markets
"""),
    "refund": ("Your refund for booking $booking", """Hello $name,

We have cancelled booking $booking and refunded $total, the full amount of invoice $invoice. The money goes back to the
card you paid with. Most banks show it within five working days.

We hope to see you at one of our markets again soon.

Penhallow Markets
"""),
}
