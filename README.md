# Real-Time Collaborative Text Editor

🔗 **Live Demo:** [web-production-cf803.up.railway.app](https://web-production-cf803.up.railway.app)

A Google-Docs-style rich text editor where multiple users can open the
same document and see each other's edits — including bold, italics,
headings, and lists — appear **instantly**, without refreshing the page.
Built with Python (Flask + Flask-SocketIO) on the backend, HTML/CSS on
the frontend, and MySQL for persistent storage.

## Features
- User registration & login (passwords securely hashed)
- Dashboard to create and manage multiple documents
- Real-time collaborative editing via **WebSockets** (Socket.IO)
- Rich-text formatting toolbar — bold, italic, underline, headings, lists
- Auto-save to MySQL a moment after you stop typing
- Clean, modern, recruiter-friendly UI

## Tech Stack
| Layer     | Technology                          |
|-----------|--------------------------------------|
| Frontend  | HTML5, CSS3 (Inter font, gradients)  |
| Backend   | Python, Flask, Flask-SocketIO        |
| Real-time | WebSockets (Socket.IO)               |
| Database  | MySQL                                |

## Folder Structure
```
RealTime-Collaborative-Editor/
├── python/          # Flask app & backend logic
│   ├── app.py
│   ├── db.py
│   └── requirements.txt
├── html/            # All page templates
│   ├── login.html
│   ├── register.html
│   ├── dashboard.html
│   └── editor.html
├── css/             # Stylesheet
│   └── style.css
├── sql/             # Database schema
│   └── schema.sql
└── README.md
```

## How Real-Time Sync Works
1. Opening a document joins a Socket.IO "room" named after that document's ID.
2. Every edit (typing or formatting) emits a `text_change` event with the
   editor's current HTML content.
3. The server instantly re-broadcasts that content to everyone else in the room.
4. 1.5 seconds after you stop typing, the content is auto-saved to MySQL.

> **Note:** for simplicity, a remote update replaces the whole editor content
> rather than merging character-by-character (no Operational Transform / CRDT).
> This is a common, well-known simplification — a great thing to mention in an
> interview as a "next step" (see Future Improvements below).

## Setup Instructions

### 1. Set up the database
Open MySQL and run:
```bash
mysql -u root -p < sql/schema.sql
```

### 2. Install Python dependencies
```bash
cd python
pip install -r requirements.txt
```

### 3. Configure database credentials
Open `python/db.py` and update the `DB_CONFIG` dictionary with your
own MySQL username/password.

### 4. Run the app
```bash
python app.py
```
Visit **http://localhost:5000** in your browser — always through this
URL, not by double-clicking the HTML files directly (the CSS and
sockets only load correctly when served by Flask).

Open the same document link in two different browser tabs (or two
browsers) to see the real-time sync in action.

## Future Improvements
- Operational Transform / CRDT for true character-level merging
- Live cursor positions & user presence indicators
- Document sharing with specific users (table already scaffolded in `schema.sql`)
- Version history

## Author
Nashrah Fatma
