# 2. Times in UTC inside the program

Date: 2023-02-20

Inside the program each moment is a `datetime` in UTC. The two readers turn what they find in the files into UTC, and
only the text output turns it back into the time of the branch.

Web orders are in UTC already. The till logs have the time that the till showed, so `daybook/tills.py` needs the zone
that the till is set to.

We use `zoneinfo` from the standard library. It takes the rules from the system, so the reporting machine has to get
its updates when a country changes its clock rules.
