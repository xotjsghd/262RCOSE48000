# MathToon frontend

Next.js 16 (App Router), React 19, Tailwind CSS 4. To install and run it, see the
[root README](../README.md#frontend).

## Screens

The student screens and login are in `src/app/page.tsx`; the admin dashboard is
`src/app/AdminPanel.tsx`. API details: [docs/API.md](../docs/API.md).

| Screen | API (`/api/v1`) |
|---|---|
| Login as `demo_student` or `admin` (seed passwords) | `POST /auth/login` |
| Unit → genre → episode list, with finished episodes marked | `GET /catalog`, `GET /episodes`, `GET /me/progress` |
| Viewer: one cut at a time, answer boxes in Pi's bubble, scene chosen by `next` | `GET /episodes/{id}`, `POST /episodes/{id}/plays`, `POST /plays/{id}/questions/{qid}/attempts`, `POST /plays/{id}/complete` |
| Admin: generate and wait for the job, list by status, publish | `POST /admin/generation-jobs`, `GET /admin/generation-jobs/{id}`, `GET /admin/episodes`, `POST /admin/episodes/{id}/publish` |

## Rendering

- Background: a color gradient per background ID.
- Characters: 🧙 (Pi) and 🔥 (Root) with their name and expression. No image files yet; the planned
  paths are in [DECISIONS.md §6](../docs/DECISIONS.md#6-assets).
- `props`: a row of emoji above the characters.
- `diagrams`: fraction bars.

## Known gaps

- No ← → keys or swipe for moving between cuts (§9).
- No character or background images.
- Admin sees only pass/fail for checks, and cannot preview branch scenes, edit the JSON, or
  reject (§10).
- The login lives only in page memory, so refreshing the page logs out.
