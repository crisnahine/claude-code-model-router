"""Goes through all rooms once a minute."""
from coldwatch import calls, defrost, hours, rooms, rules
from coldwatch.watch import Watch


class Service:
    """`mail` gets the groups, the room and the rule, `call` the extensions, the room and the rule."""

    def __init__(self, found, register, people, mail, call):
        self.people = people
        self.mail = mail
        self.call = call
        self.watches = [Watch(rule, row) for row in rooms.watched(register) for rule in rules.for_room(found, row["room"]).values()]

    def minute(self, now, readings):
        """`now` is the time in the port, `readings` is {(room, measure): value}."""
        night = not hours.working(now)
        for watch in self.watches:
            rule, room = watch.rule, watch.row["room"]
            if (room, rule.measure) not in readings:
                continue
            if rule.measure == "temperature" and defrost.quiet(watch.row, now):
                watch.forget()
                continue
            if watch.reading(int(now.timestamp() // 60), readings[room, rule.measure], night):
                groups = rule.tell_off_hours if night else rule.tell
                if night and calls.rings(rule):
                    self.call(calls.numbers(self.people, groups, watch.times), room, rule)
                else:
                    self.mail(groups, room, rule)

    def confirm(self, room):
        """Somebody has it in hand: nobody is told again until all is well and goes wrong once more."""
        for watch in self.watches:
            if watch.row["room"] == room and watch.told is not None:
                watch.confirmed = True
