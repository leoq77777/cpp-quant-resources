# C++ at the trading firms

A static directory of public talks, posts, code, puzzles, and career notes from trading firms that hire for C++. Jane Street is included only as an OCaml contrast.

Independent list. Not affiliated with any of these firms. All resources are publicly available.

## Run locally

```bash
npm install
npm run dev
```

The dev server uses the GitHub Pages base path, so open http://127.0.0.1:5173/cpp-quant-resources/. Production build:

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

GitHub Pages serves this as a project site. `vite.config.ts` sets `base` to `/cpp-quant-resources/`. `.github/workflows/pages.yml` builds `dist` and deploys it with `actions/deploy-pages`.

On the public GitHub repo, set Settings → Pages → Build and deployment → Source to **GitHub Actions**. Pushes to `main` then publish `https://<user>.github.io/cpp-quant-resources/`.
