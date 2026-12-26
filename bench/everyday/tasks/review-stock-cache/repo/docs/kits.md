# Kits

A kit is an item that we pack from other items when it is ordered. `KIT-WEEKEND` is a tent, two mats and a stove. Nobody
ever counts a kit, since none exists until somebody packs one.

- The parts of a kit are items, never other kits. `define_kit` refuses a kit as a part.
- The parts of one kit order come from one warehouse. We don't pack a tent in Halverby around a stove in Norrask.
- So the level of a kit in a warehouse follows from the levels of its parts there: for each part, what is available in the
  channel divided by how many the kit takes, rounded down, and then the smallest of these. `on_hand` is worked out in the
  same way from the parts' `on_hand`. `reserved` is always 0, because a reservation is kept on the parts.
- The network level of a kit is the sum of its levels in the online warehouses, like that of any item.
- To reserve a kit is to reserve its parts. An order for a kit and for one of its parts reserves the sum.
- A kit can't be received, adjusted or transferred. Its parts can.

A part can be in many kits: `STOVE-1` is in four of them today. When a stove is sold by itself, four other figures
move in that warehouse, and four more in the network.

A kit has no safety stock of its own. The safety stock of its parts already counts, because `available` of a part is
what is left after it.
