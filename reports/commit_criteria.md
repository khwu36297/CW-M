# Commit and gate criteria (owner review 2026-12-16)

A commit of design work after G6 is proposed only when every item is met, or listed as a condition in the G6 Design Review Report:

1. Datasheet verification complete for every IC, with document, page and table/figure cited.
2. ADF4351 register configuration matches the datasheet bit by bit.
3. KiCad ERC passes, or each remaining warning is reviewed and explained.
4. The netlist is checked against the specification, including **pin-to-pin against the datasheets** (ADF4351, PLL loop filter, RF output, power domains).
5. Simulations use real values in place of the important model assumptions.
6. The BOM and ES sourcing status are updated.
7. All regression tests pass.
8. Limitations and unresolved issues are fully reported.

**Not allowed without explicit owner approval after the G6 review:** PCB layout, fabrication files, and purchasing.

The G6 Design Review Report classifies every item as **PASS**, **PASS WITH CONDITIONS** or **BLOCKED**, with evidence references (datasheet, page, table or figure).
