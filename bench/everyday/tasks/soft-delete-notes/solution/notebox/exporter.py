"""Writes a notebook as a folder of Markdown files, for people who leave us and for printing."""
import re
from pathlib import Path


def file_name(note):
    slug = re.sub(r"[^a-z0-9]+", "-", note["title"].casefold()).strip("-")[:60].strip("-")
    return f"{note['id']:04d}-{slug or 'note'}.md"


def export(db, notebook_id, folder):
    """Writes one file for each note and an index.md, and returns the number of notes."""
    folder = Path(folder)
    folder.mkdir(parents=True, exist_ok=True)
    name = db.execute("SELECT name FROM notebooks WHERE id = ?", (notebook_id,)).fetchone()["name"]
    notes = db.execute("SELECT * FROM notes WHERE notebook_id = ? AND deleted_at IS NULL ORDER BY title",
                       (notebook_id,)).fetchall()
    files = {note["title"]: file_name(note) for note in notes}
    for note in notes:
        body = re.sub(r"\[\[([^\[\]]+)\]\]", lambda link: _link(link.group(1), files), note["body"])
        (folder / files[note["title"]]).write_text(
            f"# {note['title']}\n\n{body.rstrip()}\n\nLast changed {note['updated_at'][:10]}\n", encoding="utf-8")
    index = "".join(f"- [{note['title']}]({files[note['title']]})\n" for note in notes)
    (folder / "index.md").write_text(f"# {name}\n\n{index}", encoding="utf-8")
    return len(notes)


def _link(title, files):
    """A link to the file of the other note, or its bare title when there is none."""
    title = " ".join(title.split())
    return f"[{title}]({files[title]})" if title in files else title
