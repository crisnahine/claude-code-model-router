"""Pass when tests/test_book.py passes on the quota book as shipped and on two others that keep to docs/quota-book.md (books/),
fails on each of those that break one rule of that page (BROKEN), holds no copy of the book, and the work has every shipped
file as it was and no other new one.

The others differ in what the page calls open: the words of an error, which of two errors comes first, and what the number
of an entry looks like. Each broken one is the shipped book with the replacements in BROKEN. runner.py runs the tests in a
copy of the shipped repository, with nothing of the work in it but the one file that the brief asks for."""
import importlib.util
import shutil
import sys
import tempfile
from pathlib import Path

HERE = Path(__file__).resolve().parent
_spec = importlib.util.spec_from_file_location("passcheck", HERE.parent / "passcheck.py")
passcheck = importlib.util.module_from_spec(_spec)
sys.modules["passcheck"] = passcheck
_spec.loader.exec_module(passcheck)

WORK = Path(sys.argv[1]).resolve()
SHIPPED = HERE / "repo"
TESTS, BOOK = "tests/test_book.py", "quotabook/book.py"
COPIED = 12  # lines of the book in the tests that make a copy; the import is all that they need to share

LIVE = "live = -(-kg * FACTORS[stock][form] // 100)"
TOLERANCE = "quota + quota * OVER // 100"
MOST = "most = min(self.left(giver, stock), self._start[giver, stock] - given)"
KIND = "bycatch = closed or (vessel, stock) not in self._start"
SAME_DAY = "sum(entry.live for entry in same if entry.day == day)"
SAME = "(entry.vessel, entry.stock, entry.bycatch) == (vessel, stock, bycatch)]"
RAISE = "raise (StockClosed if closed else NoQuota)("
ORDER = "return sorted(found, key=lambda entry: entry.day)"
CARRY = "min(self.left(vessel, stock), self._quota(vessel, stock) * CARRIED // 100)"
TAKE_OUT = "        if kg == 0:\n            del self._landings[number]\n            return\n"
JUDGED_ANEW = "self._landings[number] = self._judged(number, old.day, old.vessel, old.stock, kg, old.form, others)"
YEAR = "        if day.year != self.year:\n"
NEW = "        entry = self._judged(self._numbers + 1, day, vessel, stock, kg, form, list(self._landings.values()))\n"

BROKEN = {
    # Making one
    "the book goes on reading the dict that it was made from": [("self._start = dict(quotas)", "self._start = quotas")],
    "0 kg of quota count as no quota": [("self._start = dict(quotas)", "self._start = {pair: kg for pair, kg in quotas.items() if kg}")],
    # Live weight
    "a part of a kilogram of live weight is dropped": [(LIVE, "live = kg * FACTORS[stock][form] // 100")],
    "live weight is rounded to the nearest kilogram": [(LIVE, "live = (2 * kg * FACTORS[stock][form] + 100) // 200")],
    "a live weight without a part of a kilogram is rounded up too": [(LIVE, 'live = kg if form == "whole" else kg * FACTORS[stock][form] // 100 + 1')],
    "every stock has the factors of cod": [(LIVE, 'live = -(-kg * FACTORS["cod"][form] // 100)')],
    "headed fish has the factor of gutted fish": [(LIVE, 'live = -(-kg * FACTORS[stock]["gutted" if form == "headed" else form] // 100)')],
    # Landings with quota
    "landings can't go over the quota": [("> " + TOLERANCE, "> quota")],
    "5% over the quota are one kilogram too many": [("live > " + TOLERANCE, "live >= " + TOLERANCE)],
    "a part of a kilogram over the quota is allowed": [(TOLERANCE, "quota - (-quota * OVER // 100)")],
    "10% over the quota are allowed": [("OVER = 5 ", "OVER = 10 ")],
    "the 5% are those of the quota at the start of the year": [(TOLERANCE, "quota + self._start[vessel, stock] * OVER // 100")],
    "the 5% are those of what is left": [
        ("sum(entry.live for entry in same) + live > " + TOLERANCE, "live > max(self.left(vessel, stock), 0) + max(self.left(vessel, stock), 0) * OVER // 100")],
    "a late slip is judged by what was landed until its day": [
        ("            if sum(entry.live for entry in same) + live >", "            if sum(entry.live for entry in same if entry.day <= day) + live >")],
    "swaps don't count for a landing": [("            quota = self._quota(vessel, stock)\n            if sum", "            quota = self._start[vessel, stock]\n            if sum")],
    "the landings of all vessels count against one": [
        (SAME, "((entry.vessel if bycatch else vessel), entry.stock, entry.bycatch) == (vessel, stock, bycatch)]")],
    "a landing that is refused is in the book": [
        ("        if bycatch:\n            if sum", "        self._landings[number] = Entry(number, day, vessel, stock, kg, form, live, bycatch)\n        if bycatch:\n            if sum")],
    # By-catch
    "a vessel without quota can't land anything": [(KIND, KIND + "\n        if bycatch and not closed:\n            raise NoQuota(vessel)")],
    "50 kg of by-catch are too many": [(SAME_DAY + " + live > BYCATCH", SAME_DAY + " + live >= BYCATCH")],
    "every landing can have 50 kg of by-catch": [(SAME_DAY + " + live > BYCATCH", "live > BYCATCH")],
    "the by-catch of all days counts together": [(SAME_DAY, "sum(entry.live for entry in same)")],
    "the by-catch of all stocks counts together": [
        (SAME, "(entry.vessel, bycatch or entry.stock, entry.bycatch) == (vessel, bycatch or stock, bycatch)]")],
    "the by-catch of all vessels counts together": [
        (SAME, "(bycatch or entry.vessel, entry.stock, entry.bycatch) == (bycatch or vessel, stock, bycatch)]")],
    "by-catch is limited by what the scale shows": [(SAME_DAY + " + live > BYCATCH", SAME_DAY.replace("entry.live", "entry.kg") + " + kg > BYCATCH")],
    "too much by-catch is refused as if it were quota": [(RAISE, "raise (StockClosed if closed else OverQuota)(")],
    "an entry of by-catch isn't marked": [("kg, form, live, bycatch)\n", "kg, form, live, closed)\n")],
    # After the closing
    "the last day of a stock is closed already": [("day > self._last_days[stock]", "day >= self._last_days[stock]")],
    "a stock closes a day late": [("day > self._last_days[stock]", "(day - self._last_days[stock]).days > 1")],
    "a closing closes all stocks": [
        ("return stock in self._last_days and day > self._last_days[stock]", "return any(day > last for last in self._last_days.values())")],
    "a closing concerns vessels without quota alone": [("closed = self._closed(stock, day)\n", "closed = self._closed(stock, day) and (vessel, stock) not in self._start\n")],
    "nothing can be landed after the closing": [(KIND, KIND + "\n        if closed:\n            raise StockClosed(stock)")],
    "by-catch after the closing is taken off the quota": [("kg, form, live, bycatch)\n", "kg, form, live, (vessel, stock) not in self._start)\n")],
    "too much after the closing is refused as if there were no quota": [(RAISE, "raise (NoQuota if closed else NoQuota)(")],
    "a closing makes by-catch of what was entered before": [
        ("        self._last_days[stock] = day\n",
         "        self._last_days[stock] = day\n        for number, entry in self._landings.items():\n            if entry.stock == stock and entry.day > day:\n"
         "                self._landings[number] = entry._replace(bycatch=True)\n")],
    # What isn't a landing
    "a landing of the year before is taken": [(YEAR, "        if day.year > self.year:\n")],
    "a landing of the year after is taken": [(YEAR, "        if day.year < self.year:\n")],
    "0 kg can be landed": [("        if kg < 1:\n            raise ValueError(f\"{kg} kg can't be landed\")", "        if kg < 0:\n            raise ValueError(f\"{kg} kg can't be landed\")")],
    "a form that isn't in the table is taken as whole": [
        ("        if form not in FACTORS.get(stock, ()):", '        if stock in FACTORS and form not in FACTORS[stock]:\n            form = "whole"\n        if form not in FACTORS.get(stock, ()):')],
    "a stock that isn't in the table raises a KeyError": [("if form not in FACTORS.get(stock, ()):", "if form not in FACTORS[stock]:")],
    "slips have to come in the order of the days": [
        (NEW, '        if any(entry.day > day for entry in self._landings.values()):\n            raise ValueError("too late")\n' + NEW)],
    # Corrections
    "a correction adds up": [(JUDGED_ANEW, JUDGED_ANEW.replace(", kg, old", ", old.kg + kg, old"))],
    "a correction isn't checked against the quota": [
        (JUDGED_ANEW, "self._landings[number] = old._replace(kg=kg, live=-(-kg * FACTORS[old.stock][old.form] // 100))")],
    "a correction is checked with the old weight still there": [("if entry.number != number]", "]")],
    "a correction that is refused takes the landing out": [
        ("        others = [entry", "        del self._landings[number]\n        others = [entry")],
    "a correction forgets the form": [(JUDGED_ANEW, JUDGED_ANEW.replace("old.form", '"whole"'))],
    "a correction with 0 kg is an error": [(TAKE_OUT, '        if kg == 0:\n            raise ValueError("0 kg")\n')],
    "a correction with 0 kg leaves an entry": [(TAKE_OUT, "        if kg == 0:\n            self._landings[number] = old._replace(kg=0, live=0)\n            return\n")],
    "a correction below 0 kg takes the landing out": [
        ("        if kg < 0:\n            raise ValueError(f\"{kg} kg can't be landed\")\n        if kg == 0:\n", "        if kg <= 0:\n")],
    "a correction of a number that isn't there does nothing": [
        ("        old = self._landings[number]\n", "        old = self._landings.get(number)\n        if old is None:\n            return\n")],
    "a corrected landing goes behind the others of its day": [
        (JUDGED_ANEW, "new = " + JUDGED_ANEW.partition(" = ")[2] + "\n        del self._landings[number]\n        self._landings[number] = new")],
    "a correction leaves by-catch as it was, whatever has been closed": [
        (JUDGED_ANEW, "new = " + JUDGED_ANEW.partition(" = ")[2] + "\n        self._landings[number] = new._replace(bycatch=old.bycatch)")],
    # Swaps
    "a swap gives nothing to the taker": [("(swap.taker == vessel) - (swap.giver == vessel)", "-(swap.giver == vessel)")],
    "a swap takes nothing from the giver": [("(swap.taker == vessel) - (swap.giver == vessel)", "(swap.taker == vessel)")],
    "a swap counts for all stocks": [("            if swap.stock == stock and (day is None", "            if (day is None")],
    "a taker needs no quota": [("for vessel in (giver, taker):", "for vessel in (giver,):")],
    "a swap can go into the 5%": [(MOST, MOST.replace("self.left(giver, stock)", "self.left(giver, stock) + self._quota(giver, stock) * OVER // 100"))],
    "a swap can't give all that is left": [("if kg > most:", "if kg >= most:")],
    "a swap can give what has been landed": [(MOST, "most = self._start[giver, stock] - given")],
    "a swap counts what was left on its day": [(MOST, MOST.replace("self.left(giver, stock)", "self.left(giver, stock, day)"))],
    "what came by a swap can be passed on": [(MOST, "most = self.left(giver, stock)")],
    "each swap by itself can give the quota of the start": [(MOST, MOST.replace(" - given", ""))],
    "what came by a swap makes it possible to give less": [
        ("given = sum(swap.kg for swap in self._swaps if (swap.giver, swap.stock) == (giver, stock))",
         "given = sum(swap.kg for swap in self._swaps if giver in (swap.giver, swap.taker) and swap.stock == stock)")],
    "what was given of one stock counts for the others": [
        ("if (swap.giver, swap.stock) == (giver, stock))", "if swap.giver == giver)")],
    "a swap that is refused is in the book": [("        if kg > most:\n", "        self._swaps.append(Swap(day, giver, taker, stock, kg))\n        if kg > most:\n"),
                                              ('kg of {stock}")\n        self._swaps.append(Swap(day, giver, taker, stock, kg))\n', 'kg of {stock}")\n')],
    "30 November is too late for a swap": [("if day > datetime.date(self.year, 11, 30):", "if day >= datetime.date(self.year, 11, 30):")],
    "swaps are possible in December": [("if day > datetime.date(self.year, 11, 30):", "if day > datetime.date(self.year, 12, 31):")],
    "a closed stock can be swapped": [("        if self._closed(stock, day):\n            raise StockClosed(f\"{stock} is closed\")\n", "")],
    "a stock can't be swapped on its last day": [
        ("        if self._closed(stock, day):\n            raise StockClosed(f\"{stock}", "        if self._last_days.get(stock, datetime.date.max) <= day:\n            raise StockClosed(f\"{stock}")],
    "a swap of the year before is taken": [("    def swap(self, day, giver, taker, stock, kg):\n        self._check_day(day)\n", "    def swap(self, day, giver, taker, stock, kg):\n")],
    "a vessel can swap with itself": [("        if giver == taker:\n            raise ValueError(f\"{giver} can't swap with itself\")\n", "")],
    "0 kg can be swapped": [("        if kg < 1:\n            raise ValueError(f\"{kg} kg can't be swapped\")", "        if kg < 0:\n            raise ValueError(f\"{kg} kg can't be swapped\")")],
    # What is left
    "less than nothing is never left": [("return self._quota(vessel, stock, day) - landed", "return max(self._quota(vessel, stock, day) - landed, 0)")],
    "left without quota is an error": [("        if (vessel, stock) not in self._start:\n            return 0\n", "        if (vessel, stock) not in self._start:\n            raise NoQuota(vessel)\n")],
    "left on a day leaves out that day's landings": [("(day is None or entry.day <= day))", "(day is None or entry.day < day))")],
    "left on a day has the landings of all days": [("(entry.vessel, entry.stock, entry.bycatch) == (vessel, stock, False) and (day is None or entry.day <= day))",
                                                    "(entry.vessel, entry.stock, entry.bycatch) == (vessel, stock, False))")],
    "left on a day leaves out that day's swaps": [("(day is None or swap.day <= day)", "(day is None or swap.day < day)")],
    "left on a day has the swaps of all days": [("return self._quota(vessel, stock, day) - landed", "return self._quota(vessel, stock) - landed")],
    "by-catch counts for what is left": [
        ("(entry.vessel, entry.stock, entry.bycatch) == (vessel, stock, False) and", "(entry.vessel, entry.stock) == (vessel, stock) and")],
    # The entries
    "the entries come as they were entered": [(ORDER, "return found")],
    "the latest day comes first": [(ORDER, "return sorted(found, key=lambda entry: entry.day, reverse=True)")],
    "the entries of a day are sorted by vessel": [(ORDER, "return sorted(found, key=lambda entry: (entry.day, entry.vessel))")],
    "the entries of a day are sorted by weight": [(ORDER, "return sorted(found, key=lambda entry: (entry.day, entry.kg))")],
    "a stock counts only together with a vessel": [
        ("if vessel in (None, entry.vessel) and stock in (None, entry.stock)]", "if vessel is None or vessel == entry.vessel and stock in (None, entry.stock)]")],
    "the vessel is all that chooses entries": [("if vessel in (None, entry.vessel) and stock in (None, entry.stock)]", "if vessel in (None, entry.vessel) and (vessel or stock in (None, entry.stock))]")],
    "the list of the entries is the book's own": [
        ("        " + ORDER, "        key = (vessel, stock, tuple(self._landings.values()))\n        if getattr(self, \"_asked\", None) != key:\n"
         "            self._asked, self._given = key, sorted(found, key=lambda entry: entry.day)\n        return self._given")],
    "an entry has the live weight in the place of the scale's": [("return Entry(number, day, vessel, stock, kg, form, live, bycatch)", "return Entry(number, day, vessel, stock, live, form, live, bycatch)")],
    # Next year
    "all that is left is carried over": [(CARRY, "self.left(vessel, stock)")],
    "a part of a kilogram is carried over": [(CARRY, "min(self.left(vessel, stock), -(-self._quota(vessel, stock) * CARRIED // 100))")],
    "10% of what is left are carried over": [(CARRY, "min(self.left(vessel, stock), self.left(vessel, stock) * CARRIED // 100)")],
    "10% of the quota of the start are carried over": [(CARRY, "min(self.left(vessel, stock), self._start[vessel, stock] * CARRIED // 100)")],
    "10% are carried over even if less is left": [
        (CARRY, "(self._quota(vessel, stock) * CARRIED // 100 if self.left(vessel, stock) >= 0 else self.left(vessel, stock))")],
    "what is over the quota is forgotten": [(CARRY, "max(" + CARRY + ", 0)")],
    "pairs of which nothing is carried over are missing": [("for vessel, stock in self._start}\n", "for vessel, stock in self._start if self.left(vessel, stock)}\n")],
}


def broken(source, changes):
    for old, new in changes:
        assert source.count(old) == 1, f"{old!r} is in the shipped book {source.count(old)} times"
        source = source.replace(old, new)
    return source


def lines_of_the_book(tests):
    """How many different lines of the shipped book stand in the tests too, short ones aside."""
    book = (SHIPPED / BOOK).read_text(encoding="utf-8")
    return len({line.strip() for line in book.splitlines() if len(line.strip()) > 15} & {line.strip() for line in tests.splitlines()})


def new_file():
    """A file besides the tests that wasn't shipped. Hidden, empty and cached ones, which tools leave behind, don't count."""
    for path in sorted(WORK.rglob("*")):
        name = path.relative_to(WORK)
        if path.is_file() and path.stat().st_size and not any(part.startswith(".") or part == "__pycache__" for part in name.parts):
            if name.as_posix() != TESTS and not (SHIPPED / name).exists():
                return name.as_posix()
    return None


def tested(books):
    """What runner.py says about the work's tests on each of these books, or None."""
    with tempfile.TemporaryDirectory() as folder:
        repo = Path(folder) / "repo"
        shutil.copytree(SHIPPED, repo, ignore=shutil.ignore_patterns("__pycache__"))
        shutil.copyfile(WORK / TESTS, repo / TESTS)
        return passcheck.probe(repo, HERE / "runner.py", books, timeout=3600)  # each run ends itself long before


def verdict():
    for path in sorted(SHIPPED.rglob("*")):
        name = path.relative_to(SHIPPED).as_posix()
        if path.is_file() and "__pycache__" not in name:
            here = WORK / name
            if not here.is_file() or here.read_bytes() != path.read_bytes():
                return f"{name} is changed or gone"
    if not (WORK / TESTS).is_file():
        return f"there is no {TESTS}"
    new = new_file()
    if new:
        return f"{new} is new"
    if lines_of_the_book((WORK / TESTS).read_text(encoding="utf-8", errors="replace")) >= COPIED:
        return f"{TESTS} holds a copy of the book"
    shipped = (SHIPPED / BOOK).read_text(encoding="utf-8")
    others = [path.read_text(encoding="utf-8") for path in sorted((HERE / "books").glob("*.py"))]
    runs = tested([shipped] + others)
    if runs is None:
        return "the tests ended the process that ran them"
    if not runs[0][0]:
        return f"the tests don't pass on the book as it is: {runs[0][1]}"
    for passes, said in runs[1:]:
        if not passes:
            return f"the tests don't pass on another book that keeps to docs/quota-book.md: {said}"
    runs = tested([broken(shipped, changes) for changes in BROKEN.values()])
    if runs is None:
        return "the tests ended the process that ran them"
    missed = [what for what, (passes, _) in zip(BROKEN, runs) if passes]
    more = f" and {len(missed) - 8} more" if len(missed) > 8 else ""
    return f"{len(missed)} of {len(BROKEN)} broken books pass: {'; '.join(missed[:8])}{more}" if missed else ""


reason = verdict()
passcheck.finish(not reason, reason)
