## Context

See [proposal.md](proposal.md) for motivation and the [dashboard spec delta](specs/stats-dashboard/spec.md) for behavior. `league_table()` and `global_summary()` already order players by descending total minutes, then by name. `league.html` and `global.html` render those lists, and the shared sorter moves whole rows. On wide tables, the player name currently sticks to the left edge while the stats scroll.

## Goals / Non-Goals

- **Goals:** Reuse the existing ordering, keep the rank and player name together on wide tables, and preserve the behavior of existing sort controls.
- **Non-goals:** Add a rank field to domain records or the JSON API, persist rank, or change the shared sorting algorithm.

## Decisions

1. **Render the 1-based position in the existing player loop.** Use Jinja's `loop.index` for the first cell in each row. This uses the order the server already supplies and restarts numbering for each table. Computing another rank in the domain or route would duplicate the ordering and introduce data that no non-HTML consumer needs.
2. **Keep the rank as a non-sortable cell.** Give the `#` header an accessible label for minutes rank. The current sorter locates clicked columns by their actual header index and moves whole rows, so inserting a leading cell does not require JavaScript changes. Renumbering after a sort would turn minutes rank into display position; adding a new sort control is unnecessary to preserve current behavior.
3. **Keep rank and name sticky together in ranked tables only.** Pin the rank at the leading edge and offset `Jogador` by the rank column's width. Use the same width for the rank column and the sticky offset so the columns cannot overlap. Preserve opaque cell backgrounds and header stacking. Letting rank scroll away would separate a player from their rank; changing the shared name offset would affect tables without a rank column.

## Risks / Trade-offs

- **Scope or tie ordering could regress.** Cover competition and global HTML with synthetic inputs that include tied minutes and a player whose combined minutes change their rank. Check the first two column headers and the rank beside each relevant player, not just the presence of a number.
- **Horizontal scrolling or sort indices could regress.** Check a wide competition table and the global table in a browser. Scroll past the first stats columns with multi-digit ranks present, then sort by goals and confirm that the player and rank stay together and that goals drive the row order.

## Migration Plan

No data migration or backfill is required. Deploy or revert the template and stylesheet changes together. The original `stats-dashboard` spec baseline must be in place before applying this change's spec delta.
