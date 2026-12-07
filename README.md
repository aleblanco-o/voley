# Voley DE — Master Spec & Development Reference Hub

Minimalist, Flexoki-themed static reference hub for the German Volleyball Team App (NWVV / DVV / SAMS REST API v2), generated directly from [`research.md`](research.md) with zero external build dependencies.

- **Live Reference (GitHub Pages):** `https://aleblanco-o.github.io/voley/` *(configure Settings → Pages → Branch: `main` / Folder: `/docs`)*
- **Single Source of Truth:** [`research.md`](research.md) (248 base features + 6 v2.0 additions, 27 pain points, 2-lane prioritization model, 38-issue Phase 1 Master Plan, SAMS `hal+json` & RFC 5545 contracts, DSGVO safeguards, and 13 source groups).

## Local Preview & Rebuild

Whenever you edit `research.md`, regenerate the static site and run all zero-data-loss assertions:

```bash
python3 scripts/build_site.py
python3 scripts/build_site.py --check
python3 -m http.server 8765 -d docs
```
