# Notes

A simple Markdown notebook in your browser. Every note is a plain `.md` file in
a folder in your Google Drive, so you can also open, back up or edit them from
Drive itself, Drive for desktop, Obsidian, or any text editor.

There is no server and no database. The page talks to Google Drive directly
from your browser with your own Google sign-in. Nothing goes anywhere else.

Live site: https://bigweale.github.io/notes/

## Features

- **Live-preview writing:** one pane where Markdown renders as you type (headings, bold,
  lists, checkboxes, links, quotes, code). The raw syntax shows only on the line you're editing.
  **Read** switches to a clean read-only view.
- **Quick switcher (Ctrl/Cmd+K):** fuzzy-jump to any note by name, or type a new name and
  press Shift+Enter (or pick "Create") to make it. Type `Folder/Name` to create it in a folder.
- Folder tree, drag notes into folders, rename or move with ✎ (type `Folder/Name`)
- `[[Wiki links]]` between notes (click to open, grey = doesn't exist yet, click to create),
  plus "Linked from" at the bottom of the Read view
- Tick checkboxes right in the editor
- **Today** button: opens `Journal/YYYY-MM-DD.md`
- Full-text search across notes (Ctrl/Cmd+Shift+F)
- Theme button: auto (follows your system), light, dark
- Focus mode (Ctrl/Cmd+.) hides the sidebar and toolbar; Esc brings them back
- Autosave. Deleted notes go to the Google Drive trash
- If a note was changed on another device since you opened it, it asks before overwriting
- Unsaved text is kept in the browser if you get signed out mid-edit

### Keyboard shortcuts

| Keys | Does |
| --- | --- |
| Ctrl/Cmd+K | Jump to a note, or create one |
| Ctrl/Cmd+Shift+F | Search inside notes |
| Alt+N | New note |
| Alt+T | Today's journal note |
| Ctrl/Cmd+E | Switch Write / Read |
| Ctrl/Cmd+. | Focus mode |
| Ctrl/Cmd+B / I | Bold / italic |
| Ctrl/Cmd+F | Find in this note |
| Ctrl/Cmd+/ | Show all shortcuts |

## One-time Google setup (about 5 minutes)

Google needs to know this site is allowed to ask for access to your Drive.
You do this once, in your own Google Cloud account. It's free.

1. Go to https://console.cloud.google.com/ and create a project (any name, e.g. "Notes").
2. Open **APIs & Services → Library**, search for **Google Drive API**, and click **Enable**.
3. Open **Google Auth Platform** (left menu, or search for it) and click **Get started**:
   - App name: `Notes`. Support email: your Gmail.
   - Audience: **External**.
   - Contact email: your Gmail. Accept the policy and **Create**.
4. In **Google Auth Platform → Audience**, under **Test users**, click **Add users** and add your own Gmail address.
   Leave the app in "Testing". That's fine for personal use.
5. In **Google Auth Platform → Clients**, click **Create client**:
   - Application type: **Web application**
   - Authorized JavaScript origins: `https://bigweale.github.io`
   - No redirect URIs needed. Click **Create** and copy the **Client ID**
     (it ends in `.apps.googleusercontent.com`).
6. Open the site, paste the Client ID, pick a folder name (default `Notes`) and click **Sign in with Google**.
   Google will say the app isn't verified. That's expected for your own private app: click **Continue**.

The Client ID isn't a secret, and it's only stored in your browser. Each new browser
or device asks for it once.

Sign-ins last about an hour. When one runs out, the page asks you to click
**Sign in** again; your unsaved text is kept.

## Settings

The ⚙ button at the bottom of the sidebar switches to a different Drive folder,
or signs you out and clears this browser's setup.

## Running it locally instead

`local/` has a version that runs on your own computer with Python and stores
notes in any folder (for example one synced by Google Drive for desktop).
See `local/README.md`.

## Developing

The page is plain HTML with no build step, except the editor: `editor.bundle.js` is
built from `src/editor.js` (CodeMirror 6). After changing it, run
`npm install && npm run build` and commit the new bundle.

## Credits

Markdown rendering by [marked](https://github.com/markedjs/marked) (MIT, see `marked-LICENSE`).
Editor by [CodeMirror](https://codemirror.net/) (MIT, license at the end of `editor.bundle.js`).
