# 1. The register is one CSV file

2024-10-20

The office kept the register in a spreadsheet, and twice a sort went over half of the columns only. We thought about a
database. But the register has some hundreds of lines, one person changes it at a time, and the office wants to be able to
open it in a pinch. So it is a CSV file, and Oarlist is the only program that writes it.

`import` writes a new file beside the old one and then puts it in its place, so a crash leaves the old register whole.
