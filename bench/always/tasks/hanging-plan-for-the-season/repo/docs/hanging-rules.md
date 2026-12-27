# How to decide what hangs where

By Ansgar, for whoever does it when I'm not here. The files and their fields are in [data.md](data.md).

## 1. What a piece weighs

1.1 A **cloth** weighs what its fabric weighs: height times width, with the extra width of the fullness. A cloth 10 m wide
with a fullness of 50 has 15 m of fabric. The hem comes on top of that. It is as long as the cloth is wide when it hangs,
so the fullness doesn't count for it.

1.2 A **built** piece weighs what the list says.

1.3 Cloths and built pieces are tied and shackled to the bar. Add 5 per cent of their weight for that.

1.4 **Lamps** weigh what the stock says for each lamp and for what it needs. For every six lamps of a piece, of whatever kind, and for
what is left over when there are fewer than six, comes one `strip`, the power strip, from the stock. It needs nothing else. There are no
5 per cent for lamps.

1.5 Don't round on the way. At the end, round the weight of each piece up to a full gram.

## 2. What hangs together

2.1 A piece with a bar of its own and all pieces that are `on` it are one **load**. A bar never has more than one load
on the same day.

2.2 A load weighs what its pieces weigh together. It is as deep as the deepest of them, and it moves when one of
them moves. Where it wants to hang and how far it can give is that of the piece that has the bar.

## 3. Blocks

3.1 On a bar with a cradle, blocks balance the load. We have blocks of 12, 6 and 2 kg, and take as few as possible.

3.2 A load that stays where it is gets as many kilograms of blocks as can be made without being heavier than the load: up
to 2 kg are left without a block, and the brake holds them. A load that moves has to be closer. It gets the weight that can
be made of blocks and is nearest to the load, and the heavier one if two are equally near.

3.3 A bar with a motor gets no blocks.

## 4. Who comes first

4.1 First come all loads that have to hang exactly where they are wanted, with a give of 0, of all stays. Then come
all the others.

4.2 In both rounds, take the stay that begins first. If two begin on the same day, take the one whose show code comes
first in the alphabet. Within a stay, go by the order of the hang list, by the place of the piece that has the bar.

4.3 What has a bar keeps it for the whole stay. Nothing is moved to make room for a load that comes later in this order.

## 5. Which bar

Take the load and the days of its stay, and go through these questions in turn. Each one leaves fewer bars than the one
before.

5.1 **Which bars are in reach?** Those for the shows whose position isn't further from the wanted one than the load can
give, and which aren't out of service on any day of the stay. If there are none, the load isn't hung: `no_bar`.

5.2 **Which of them are empty?** Those that have no other load on any day of the stay. If there are none: `taken`.

5.3 **Which of them carry it?** The load weighs no more than the limit of the bar, and its blocks have room in the cradle.
If there are none: `too_heavy`.

5.4 **Where does it hang free?** The gap to every load on another bar has to be wide enough, if they hang there on the
same day at least once. The gap is the distance between the two bars less half the depth of each load. It has to be 5 cm at
least, and 15 cm at least when one of the two moves or both do. What hangs on the bars of the house counts as a load that is there
every day and doesn't move. If there are none: `too_close`.

5.5 Of the bars that are left, take the one nearest to where the load is wanted. If two are equally near, take the one
further to the front.

5.6 **Does the grid carry it?** On every day of the stay, all that hangs that day, with the house's own and this load,
may weigh as much as the limit of the grid and no more. If not: `grid_full`.

5.7 When a load isn't hung, none of its pieces is. It then takes no bar, weighs nothing and is in nobody's way. Go on with
the next one.
