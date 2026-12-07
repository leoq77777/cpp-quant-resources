# C++ at the trading firms

A static directory of public talks, posts, code, puzzles, and career notes from trading firms that hire for C++. Jane Street is included only as an OCaml contrast.

Independent list. Not affiliated with any of these firms. All resources are publicly available.

## Run locally

```bash
npm install
npm run dev
```

The app is at http://127.0.0.1:5173. Production build:

```bash
npm run build
npm run preview
```

## Data

`data/resources.json` is the catalog. Regenerate it with:

```bash
python3 scripts/build_resources.py
```

The script reads public sitemaps and pages, keeps the HTTP status, and drops anything that does not return a real page. Titles and blurbs come from those pages. Star counts come from the GitHub API. A view count is stored only when a YouTube page returned one. Key lessons are written in `scripts/build_resources.py` only for sources that were actually read.

## Deploy

The site is a Vite static build. On Vercel:

1. Import the repository.
2. Framework preset: Vite.
3. Build command: `npm run build`.
4. Output directory: `dist`.

No environment variables are required. GitHub Pages works the same way if the build output is published from `dist`.
