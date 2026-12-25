# Frontend

The FastAPI app serves these directories at the site root or their matching URL
prefixes:

- `pages/` contains the HTML pages (`/`, `/test.html`, `/progress.html`, and
  `/settings.html`).
- `styles/` contains shared and page-specific CSS.
- `scripts/` contains the frontend behavior, including account settings actions.
- `assets/fonts/` contains locally bundled font files and their license/readme
  files.

When adding an HTML page, link its CSS and JavaScript through `/styles/` and
`/scripts/` so the URL continues to work independently of the page route.
