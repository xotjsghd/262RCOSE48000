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

- Student navigation: ← → keys, previous/next buttons, and horizontal touch swipes. Forward
  navigation stays blocked while the current cut has an unanswered blank. Arrow keys are ignored
  while typing in an input.
- Authentication tokens and roles persist in `sessionStorage` for the current browser tab. A
  refresh restores the student catalog/progress or the admin screen; logout and student API 401
  responses clear the stored session.
- `ComicPanel` is the reusable comic renderer in `src/app/ComicPanel.tsx`. It accepts a
  schema-shaped `cut`, answer state, resolved values, questions, optional answer feedback, and an
  optional `onNavigate` callback:

  ```tsx
  import ComicPanel, { type ComicCut } from "./ComicPanel";

  <ComicPanel
    cut={cut}
    answers={answers}
    updateAnswer={updateAnswer}
    resolved={resolved}
    questions={questions}
    onNavigate={(direction) => navigate(direction)}
  />;
  ```

  `ComicCut`, `ComicQuestion`, `ComicFractionValue`, `ComicFractionInputValue`, and
  `ComicPanelProps` are exported for other frontend previews. Admin previews can omit feedback and
  navigation props.
- All nine schema backgrounds use artwork from `public/assets/bg/{background-id}.png`, with
  gradients retained as fallbacks. Character sprites scale responsively up to 224 × 224 pixels and
  render without cards over the scene.
- Optional character artwork paths are
  `public/assets/chars/{hero|buddy}_{neutral|happy|surprised|confused}_stand.png`. Point poses use
  the same stand artwork. Missing images fall back to 🧙 (Pi) and 🏮 (Root).
- Props float gently; speech bubbles support normal, shout, and thought styles (answer blanks
  always use a normal bubble). SFX, cut entrances, sequential dialogue, and the five schema effects
  are animated. Correct and incorrect answers receive brief comic feedback; episode completion
  shows stars counted from `GET /me/progress`'s `completed_episodes`.

## Known gaps

- Admin sees only pass/fail for checks, and cannot preview branch scenes, edit the JSON, or
  reject (§10).
