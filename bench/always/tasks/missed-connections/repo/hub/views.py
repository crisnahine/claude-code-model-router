"""Lists for the desk."""
from hub import rooms, times
from hub.desk import known


def trains(state):
    lines = []
    for number, train in sorted(state["trains"].items(), key=lambda item: (item[1]["departs"], item[0])):
        units, kilos, sockets = rooms.left(state, number)
        lines.append(f"{number}  {train['to']:<10} {times.spoken(train['departs']):<16} {train['status']:<9}"
                     f" {units:3d} units {kilos // 1000:4d} t {sockets:2d} sockets{'  fast' if train['fast'] else ''}")
    return "\n".join(lines)


def boxes(state, number):
    known(state, "trains", number)
    return "\n".join(f"{each}  {box['feet']} ft  {box['kilos']} kg  {box['arrival']}  {state['customers'][box['customer']]['name']}"
                     for each, box in rooms.aboard(state, number).items()) or "empty"


def journal(state):
    return "\n".join("  ".join([entry["at"], entry["what"]] + [str(value or "-") for key, value in entry.items() if key not in ("at", "what")])
                     for entry in state["journal"]) or "empty"
