# Installing Skerry

## From a package

The Debian and Fedora packages bring all that a server needs:

| What | Where |
| :-- | :-- |
| The program | `/usr/bin/skerry` |
| The config file | `/etc/skerry/skerry.ini` |
| The upstreams | `/etc/skerry/upstreams` |
| The store | `/var/cache/skerry` |
| The service | `skerry.service` |
| A user and a group | `skerry` |

An upgrade never touches a config file that you changed. It puts the new one beside it, as `skerry.ini.new`.

```bash
sudo systemctl enable --now skerry
systemctl status skerry
```

## With pip

`pip install skerry` gives you the command and nothing else. Make the user, the folders and the two files yourself, or
start from those in `packaging/`:

```bash
sudo useradd --system --home-dir /var/cache/skerry --create-home skerry
sudo install -d -o root -g skerry /etc/skerry
sudo install -m 0644 packaging/skerry.ini packaging/upstreams /etc/skerry/
sudo install -m 0644 packaging/skerry.service /etc/systemd/system/
```

The service file expects the command in `/usr/bin`. Change both lines that name it if yours is elsewhere.

## The first start

1. Name your indexes in `/etc/skerry/upstreams`. See [upstreams.md](upstreams.md).
2. Let your clients in. As shipped, Skerry answers the machine that it runs on and no other. See
   [access.md](access.md).
3. Run `skerry check`. It says what is wrong with the config file, all at once.
4. Start the service and fetch something twice. The second time must be much quicker.

If the store is to be on a disk of its own, mount the disk before the first start and give the folder to the user
`skerry`. Moving a store later is possible too: stop Skerry, move the folder with everything in it, change the path and
start again.

## Clients

`curl http://skerry.example.internal:8480/` lists the address of each index, ready to be copied:

```bash
pip config set global.index-url http://skerry.example.internal:8480/pypi/
npm config set registry http://skerry.example.internal:8480/npm/
```

A client that needs a token sends it as a bearer token. For pip that takes a `netrc` file or a keyring, and for npm the
`_authToken` setting of the registry.
