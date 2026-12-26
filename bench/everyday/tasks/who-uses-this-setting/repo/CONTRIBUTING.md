# House rules

- Python 3.9 with the standard library, and Pillow where a picture has to be opened. Shell scripts are for bash 5 and start with
  `set -euo pipefail`. The storefront is plain Node 20 without a build step.
- A new setting goes into `config/base.json` with a value that works on a laptop. The files of the environments hold only what
  differs there.
- New Python code asks `common/settings.py` and doesn't touch `os.environ`. Some older code still does. Shell and Node can't
  use the settings, so they read the environment.
- A size in a name says its unit: `_mb`, `_bytes`, `_px`. Note that not all of our programs mean the same by a megabyte.
- Before a value in `deploy/production.env` changes, somebody writes down what the change does, as in
  [docs/setting-changes.md](docs/setting-changes.md).
- A job must be able to run twice in a row without harm.
