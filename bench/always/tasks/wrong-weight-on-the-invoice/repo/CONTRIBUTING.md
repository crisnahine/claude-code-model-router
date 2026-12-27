# Working on Fishhall

- Python 3.9 and the standard library. The machine in the hall has no network on auction days.
- What the program promises is in docs/. When code and page differ, the code is wrong.
- The journal is what the tax office looks at. Nothing here writes to it, corrects it or puts it in another order. The
  scales and the clocks alone add to it.
- Weights are whole numbers in units of 100 g, money is whole cents. No floats.
- Tests run with `python3 -m unittest discover -s tests -t .`. They go through the commands or the functions behind them,
  and write to temporary folders alone.
