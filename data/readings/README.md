# data/readings — daily reading sources

Each `2026-MM-DD.md` here is the source for that day's published files:
`docs/assets/readings/<date>.json` and `docs/readings/<date>.html`.

## Text and audio can disagree on these days (PJG-1129-HIST365-DRIFT)

On 2026-11-29 the confession wording from PJG-1128-CIT was published, text only, on six days. Those days' recorded audio still speaks the old lines:

| Date | Watch | Lines changed |
|---|---|---|
| 2026-06-10 | first | 1 |
| 2026-07-14 | wisdom | 1 |
| 2026-08-11 | peace | 2 (reflection paragraph and Watch Charge) |
| 2026-09-01 | first | 1 |
| 2026-09-13 | wisdom | 1 |
| 2026-09-18 | wisdom | 1 |

None of these days had a word-timing file (`<date>-words.json`) when the change shipped, so no read-along highlighting broke.

**Before anyone builds a `<date>-words.json` for one of these days:** either re-record that watch's audio first, or test the highlight timing on the changed lines before it ships. Timings built from the old audio will not match the new text on those lines.

Commit: 944b607606a.
