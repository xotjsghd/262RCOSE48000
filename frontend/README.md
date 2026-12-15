# MathToon frontend

Next.js 16 (App Router), React 19, Tailwind CSS 4. To install and run it, see the
[root README](../README.md#frontend). API details: [docs/API.md](../docs/API.md).

## Screens

| Screen | File | API (`/api/v1`) |
|---|---|---|
| Login as `demo_student` or `admin` (seed passwords) | `page.tsx` | `POST /auth/login` |
| Character intro (Pi and Root), shown until the student presses "모험 시작!" once; the map can reopen it | `IntroScreen.tsx` | — |
| Learning path (home): one card per unit (two per row on a computer) with a picture cover, the adventure's name, a worked example in math symbols, and its five lessons in a row; XP, streak, star pieces, extra stories per unit | `PathMap.tsx`, `unitCovers.ts` | `GET /path`, `GET /episodes` |
| Comic lesson: one cut at a time, answer boxes in Pi's bubble, scene chosen by `next` | `page.tsx`, `ComicPanel.tsx` | `GET /episodes/{id}`, `POST /episodes/{id}/plays`, `POST /plays/{id}/questions/{qid}/attempts`, `POST /plays/{id}/complete` |
| Practice and challenge lessons (problems made by code) | `PracticeLesson.tsx` | `POST /lessons/{id}/practice`, `POST /practice/{id}/problems/{pid}/attempts`, `DELETE /practice/{id}`, `POST /practice/{id}/complete` |
| Lesson finished: XP, daily goal, streak, star piece when a unit is finished | `LessonDone.tsx` | — |
| Voice answer: the browser's Korean recognizer fills the answer boxes (no button without a recognizer) | `VoiceButton.tsx` | `POST /speech/parse` |
| Admin: generate and wait for the job, list by status, edit the JSON with check results, publish or reject | `AdminPanel.tsx` | `POST /admin/generation-jobs`, `GET /admin/generation-jobs/{id}`, `GET /admin/episodes`, `GET` and `PUT /admin/episodes/{id}`, `POST /admin/episodes/{id}/publish`, `POST /admin/episodes/{id}/reject` |

## Rendering

- The viewer fills the screen without page scroll: top bar, fixed-size comic, fixed-height
  bottom bar.
- Navigation: ← and → keys (Space also goes forward), previous/next buttons, horizontal touch
  swipes, and a tap on the comic (left third back, the rest forward; taps on answer boxes and
  buttons are left alone). Forward navigation stays blocked while the current cut has an unanswered blank.
  Keys are ignored while typing in an input.
- The login token and role are kept in `sessionStorage` for the current tab. The intro flag
  (`mathtoon_intro_seen:<username>`) and the mute setting (`mathtoon_muted`) are kept in
  `localStorage`.
- Math: fractions are drawn stacked (`MathText.tsx`), fraction bars are aligned on a common grid
  (`FractionBars.tsx`), the correct-answer picture is `WhyBar.tsx`, and the step-by-step solution
  is `SolutionSteps.tsx`.
- Sounds are short WebAudio tones (`sounds.ts`); there are no sound files.
- `ComicPanel` is the reusable comic renderer. It takes a schema-shaped `cut`, answer state,
  resolved values, and questions; feedback, navigation, the correct-answer picture (`why`) and an
  extra control after a blank (`blankAddon`) are optional:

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
  `ComicPanelProps` are exported.

## Assets

- Backgrounds: `public/assets/bg/{background-id}.png`, with gradients as fallbacks.
- Characters: `public/assets/chars/{hero|buddy}_{neutral|happy|surprised|confused}_stand.png`.
  The point pose uses the stand artwork. Missing images fall back to 🧙 (Pi) and 🏮 (Root).
- Props: Microsoft Fluent Emoji 3D (MIT) in `public/assets/props/<codepoints>.png`, listed in
  `src/app/propIcons.ts`. Other emoji are drawn as text.
- Effects: Kenney Particle Pack (CC0) in `public/assets/fx/`.
- License texts are next to the files (`LICENSE-fluent-emoji.txt`,
  `LICENSE-kenney-particle-pack.txt`).

## Known gaps

- The admin reviews the JSON and the check results only; there is no comic preview of the main
  or branch scenes.
