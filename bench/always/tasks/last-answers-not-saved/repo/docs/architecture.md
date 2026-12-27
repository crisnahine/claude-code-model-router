# How it fits together

    tablet  --lines-->  server.Tablet  -->  room.Room  -->  saving.Saver  -->  archive.FolderArchive

Everything runs in one process, in one thread and in one event loop. Only `FolderArchive` hands its writing to a thread,
because a file server can take its time.

- **Tablet** is one connection. It ends when the tablet goes away: the Wi-Fi in some halls is poor, and a tablet that
  comes back is a new connection. When the connection ends while the candidate is handing in, the task that waits for the
  saver is cancelled, since nobody is left to hear the answer.
- **Room** knows the paper and the candidates. When the time is up it closes the saver, and with it all sheets.
- **Saver** has the sheets in memory and sees to it that they get to the archive. The other parts count on what
  [saving.md](saving.md) promises. A candidate who reads "handed in" on the tablet goes home, and nobody asks again.
- **FolderArchive** has one file for each candidate, always the last sheet it was given.

If the server's computer dies in the middle of an exam, the invigilator starts another one, and the candidates go on from
the sheets in the archive. That is why a change mustn't wait long.
