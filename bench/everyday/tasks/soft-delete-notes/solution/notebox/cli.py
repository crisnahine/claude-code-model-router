"""The command line, for cron and for whoever looks after the server. docs/commands.md describes the commands."""
import argparse
import sys
from pathlib import Path

from notebox import backup, db, digest, exporter, notebooks, notes, people, reminders, server, times
from notebox.errors import NoteboxError


def add_person(database, args):
    print(f"person {people.add(database, args.name)}: {args.name}")


def add_member(database, args):
    people.set_role(database, notebooks.find(database, args.notebook), args.name, args.role)
    print(f"{args.name} is {args.role} of {args.notebook}")


def delete_note(database, args):
    note = notes.find(database, args.note)
    people.require(database, note["notebook_id"], args.person, "editor")
    notes.delete(database, args.note, args.person, args.now)
    print(f"deleted note {args.note}: {note['title']}")


def restore_note(database, args):
    note = notes.find_deleted(database, args.note)
    people.require(database, note["notebook_id"], args.person, "editor")
    notes.restore(database, args.note, args.person, args.now)
    print(f"restored note {args.note}: {note['title']}")


def print_digest(database, args):
    sys.stdout.write(digest.week(database, notebooks.find(database, args.notebook), args.now))


def export_notebook(database, args):
    count = exporter.export(database, notebooks.find(database, args.notebook), args.folder)
    print(f"{count} notes in {args.folder}")


def send_reminders(database, args):
    for person, note_id, title in reminders.send(database, args.now):
        print(f"{person}\t{note_id}\t{title}")


def write_backup(database, args):
    Path(args.file).write_text(backup.dump(database), encoding="utf-8")


def load_backup(database, args):
    print(f"{backup.load(database, Path(args.file).read_text(encoding='utf-8'))} notes")


def serve(database, args):
    database.close()
    server.serve(args.db, args.port)


def build_parser():
    parser = argparse.ArgumentParser(prog="notebox", description="Shared notebooks for Thistledown Nurseries.")
    parser.add_argument("--db", metavar="FILE", default="notebox.db", help="the database (default: notebox.db)")
    parser.add_argument("--now", metavar="TIME", help="act as if it were this time, in UTC (default: now)")
    commands = parser.add_subparsers(dest="command", metavar="COMMAND", required=True)

    def command(name, run, help_text):
        parser = commands.add_parser(name, help=help_text, description=help_text)
        parser.set_defaults(run=run)
        return parser

    sub = command("add-person", add_person, "add a person")
    sub.add_argument("name")
    sub = command("add-member", add_member, "let a person into a notebook, or change their role there")
    sub.add_argument("notebook")
    sub.add_argument("name")
    sub.add_argument("role", choices=people.ROLES)
    sub = command("delete", delete_note, "delete a note")
    sub.add_argument("note", type=int, metavar="NOTE", help="the number of the note")
    sub.add_argument("--as", dest="person", metavar="PERSON", required=True, help="who does it")
    sub = command("restore", restore_note, "bring a deleted note back")
    sub.add_argument("note", type=int, metavar="NOTE", help="the number of the note, which the activity has")
    sub.add_argument("--as", dest="person", metavar="PERSON", required=True, help="who does it")
    sub = command("digest", print_digest, "print the weekly mail of a notebook")
    sub.add_argument("notebook")
    sub = command("export", export_notebook, "write a notebook as Markdown files")
    sub.add_argument("notebook")
    sub.add_argument("folder")
    command("remind", send_reminders, "print the reminders that are due, each once")
    sub = command("backup", write_backup, "write everything to a JSON file")
    sub.add_argument("file")
    sub = command("load", load_backup, "put a backup into an empty database")
    sub.add_argument("file")
    sub = command("serve", serve, "answer the API on localhost")
    sub.add_argument("--port", type=int, default=8420, help="the port (default: 8420)")
    return parser


def main(argv=None):
    args = build_parser().parse_args(argv)
    try:
        args.now = times.check(args.now, "--now") if args.now else times.now()
        database = db.connect(args.db)
        try:
            args.run(database, args)
        finally:
            database.close()
    except NoteboxError as error:
        print(f"notebox: {error}", file=sys.stderr)
        return 1
    return 0
