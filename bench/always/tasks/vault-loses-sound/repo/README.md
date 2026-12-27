# Strongroom

Strongroom keeps the sound of Radio Thornquay: 58 years of tapes that we are still digitising, and what goes on air today.
Most of our recordings share something, such as the jingles, the pips and the same interview in three programmes. So a vault
stores each piece of sound once and remembers who needs it.

It is Node 22 without any packages.

```bash
node bin/strongroom.js init --vault /srv/vault
node bin/strongroom.js take harbour-lights-0412 tape-0412.raw --title "Harbour Lights, 12 April" --vault /srv/vault
node bin/strongroom.js trim harbour-lights-0412 --from 3.5 --to 1795 --vault /srv/vault
node bin/strongroom.js export harbour-lights-0412 out.raw --vault /srv/vault
node bin/strongroom.js sweep --vault /srv/vault
npm test
```

## Where to look

| Page | What it has |
| :-- | :-- |
| [docs/commands.md](docs/commands.md) | Every command, what it prints and how it ends. |
| [docs/vault.md](docs/vault.md) | The files of a vault, and the formats that it has had. |
| [docs/chunks.md](docs/chunks.md) | How a sound is cut into chunks, and why. |
| [docs/sweeping.md](docs/sweeping.md) | When a chunk is deleted. |
| [docs/running.md](docs/running.md) | The vaults that we have, and what runs at night. |
| [support/](support/) | What people wrote to us. |
| [CONTRIBUTING.md](CONTRIBUTING.md) | How we work on it. |
