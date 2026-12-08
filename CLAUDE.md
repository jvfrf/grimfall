# Notes for Claude

- **Read `PROGRESS.md` first.** It records where implementation stands, what's next, known issues and decisions made while building.
- **Update `PROGRESS.md` at the end of every work session:** tick finished items, add new known issues and decisions, set "Next up", bump "Last updated", and add a line to the session log.
- The design source of truth is *Grimfall — Game Design Bible*. Don't change a design decision in code without noting it in PROGRESS.md and telling the user.
- `packages/core` must stay free of browser code; it will also run on the server. Game rules live in the core; the client (`packages/client`) only shows them and calls core functions, so the screens can't bend a rule.
- All content (items, relics, monsters, classes, builds) lives in `data/`, never hard-coded.
- After changing the core, run `npm test` and `npm run balance`.
- When copying files to the user's folder: write them to the staging area in one step, copy them in a separate later step (never in the same batch), then confirm the sizes in the folder match.
- Before overwriting files in the user's folder, check their modification times; if the user changed a file, merge rather than overwrite.
