# GitHub upload package

This project is ready to upload to a GitHub repository as source code.

## Important note

This system is **not** a pure static website.

It uses:

- `portal_server.py`
- upload endpoints
- delete endpoints
- refresh endpoints

That means:

- GitHub can store the code
- GitHub Pages **cannot** run the Python backend

## What GitHub can be used for

GitHub is suitable for:

- storing the project
- version control
- collaboration
- deployment to a Python host such as Render, Railway, Fly.io, or a VPS

## If you want only static viewing

You can upload the static files only, but these backend features will not work:

- upload source PDFs
- delete source PDFs
- refresh report data from the browser

## Suggested deployment structure

Upload this whole folder to GitHub:

- `app.js`
- `styles.css`
- `portal_clean.html`
- `portal_server.py`
- `run_epts_commission_system.py`
- `refresh_epts_html_system.py`
- `build_html_portal.py`
- `bootstrap_source_documents.py`
- `output/`
- `source_documents/`

## Run locally after cloning

```bash
python3 portal_server.py
```

Then open:

```text
http://localhost:8000/
```

## Bundle prepared for you

A zip bundle has been prepared in the selected folder so you can upload it to GitHub or extract it first and push the files.
