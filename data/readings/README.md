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

## Third Watch history block rewritten after its audio was baked (PJG-1129-HIST365)

On 2026-11-29 the "This Day in American History" block in the Third Watch was rewritten, text only, on the nine days below. Their recorded Third Watch audio and word timings (`<date>-words.json`) still speak the old block. The Scripture and reflections still highlight in time with the audio. The highlight drops out over the history paragraph only.

Citizen-watch read-along words aligned, before → after (measured on the live page logic, 2026-11-30):

| Date | Before | After |
|---|---|---|
| 2026-11-02 | 729/945 | 639/925 |
| 2026-11-03 | 862/1119 | 766/1104 |
| 2026-11-10 | 652/898 | 585/900 |
| 2026-11-13 | 720/941 | 637/920 |
| 2026-11-15 | 741/951 | 695/997 |
| 2026-11-16 | 819/1057 | 776/1092 |
| 2026-11-17 | 711/936 | 672/968 |
| 2026-11-21 | 832/1082 | 779/1098 |
| 2026-11-23 | 801/1007 | 730/1027 |

To restore full read-along on any of these days, re-record that day's Third Watch audio and rebuild its `-words.json`. 11-07 and 11-09 also got new blocks, but their audio never spoke a history block, so their alignment did not change. 11-30 and 12-05 were deliberately left unchanged for this reason.
