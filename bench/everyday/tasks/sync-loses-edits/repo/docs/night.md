# The nightly run

The desk's computer runs `sync` from its scheduler at 2:30. It writes a line to `data/sync.log` with the time and what was
done, and the state goes to `data/state.json` when the sync is through. If it breaks off, because the phones' server can't
be reached for instance, the old state stays and the next night starts from there.

    2026-11-24 02:30 1 created, 3 updated

**An entry is left over.** "2 left for the next sync" means that somebody had two entries open, mostly on a phone that
went to bed with the entry on its screen. That sorts itself out the next night. Nobody has to do anything.

**A long break.** The phones' server was off for five weeks in October 2026, while the practice changed its provider. The
vets went on with the book on their phones, and the server had it all when it was back. The first sync after a break of
that length finds that its token has expired. The log says nothing about it.

**Trying things out.** Everything works on copies: make a folder with `desk.json`, `rounds.json` and `state.json` in it and
call `python3 -m bookbridge --data that-folder sync`. `--dry` shows what a sync would do and saves nothing.

**When people say that an entry is wrong** ask them which book they changed, and when. `python3 -m bookbridge show NAME` has
both entries side by side, with the time of each edit.
