# mdnotes

A small local web app for organizing your thoughts in plain Markdown files.
There is no database: every note is a `.md` file in a folder you choose, and
folders in the app are real folders on disk. Point it at a folder that Google
Drive for desktop syncs, and your notes are in Drive.

## Run it

Needs Python 3.8 or newer. Nothing to install.

```
python3 notes.py "PATH/TO/YOUR/NOTES"
```

It opens http://127.0.0.1:8765 in your browser. Stop it with Ctrl+C.
Without a path it uses `~/Notes`. `--port 9000` picks another port.

### Using Google Drive as the backend

1. Install **Google Drive for desktop** and sign in.
2. Make a folder called `Notes` in My Drive.
3. Start the app on that folder:
   - Mac: `python3 notes.py ~/Library/CloudStorage/GoogleDrive-YOUR_EMAIL/My\ Drive/Notes`
   - Windows: `py notes.py "G:\My Drive\Notes"`
   - Linux: use a synced folder from rclone or similar.

Drive keeps file versions, so you also get history. Dropbox, iCloud Drive,
OneDrive, Syncthing, or a git repo work the same way. The files also open fine
in Obsidian, VS Code, or any text editor.

## What it does

- Folder tree in the sidebar. Drag a note onto a folder to move it.
  Hover for rename (✎, type `Folder/Name` to move) and delete (🗑).
- Edit, Split, or Read view. Autosaves about a second after you stop typing.
- `[[Wiki links]]` between notes. A grey link means the note doesn't exist
  yet; click it to create it. Each note shows what links to it at the bottom.
- Tick task boxes (`- [ ]`) in the preview and it updates the file.
- **Today** makes or opens `Journal/YYYY-MM-DD.md`.
- Full-text search (Ctrl/Cmd+K). Ctrl/Cmd+S saves, Ctrl/Cmd+E toggles Read view.
- Deleted items go to a `.trash` folder inside your notes folder, never gone for good.
- If a file changed on disk while you had it open (say Drive synced an edit
  from another computer), it asks before overwriting.

## Safety

The server listens on 127.0.0.1 only, so other machines can't reach it, and
it refuses requests from other websites. Raw HTML in notes is shown as text,
not run.

## Files

- `notes.py` – the server (Python standard library only)
- `static/index.html` – the whole interface
- `static/marked.umd.js` – Markdown renderer ([marked](https://github.com/markedjs/marked) v18.4.2, MIT)
