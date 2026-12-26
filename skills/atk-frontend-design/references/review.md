# Review a working interface

Select checks relevant to the request. Use the existing preview or test tools
when available and authorized. Avoid external submissions and live mutations
when testing. With source or a screenshot alone, report only what it supports.

## Check a user journey

1. Start with the intended task. At the initial viewport, identify the first
   thing the eye follows and the next usable action. Compare them with the
   brief. Check type hierarchy, alignment, spacing rhythm and media cropping
   against a neighboring screen.
2. Walk the main path, then recover from one plausible interruption. Try a
   long label, slow loading, an empty search or invalid input where relevant.
   Check that feedback is near its cause and a retry or back action preserves
   the user's place.
3. Inspect wide and narrow layouts and resize between them. Look for clipped
   controls, accidental horizontal scroll, overlap, illegible text and sticky
   elements obscuring content. Check zoom and the longest realistic values.
4. Use the keyboard through the changed flow. Check control names, visible
   focus, logical order, dialog dismissal and focus return. Inspect text and
   control contrast, status cues beyond color, touch targets and reduced
   motion. Measure before claiming a contrast threshold passes.

## Report or correct

Prioritize blockers and lost work, then usability and accessibility issues,
then visual refinements. For each finding, give the affected view and state,
the observed problem, user impact and smallest useful correction. Point to a
component or file when possible. Separate a preference from a defect.

For a review request, stop at findings and verification gaps. When implementing,
correct issues in scope and repeat the affected checks. Record the viewport,
interaction and observed result. A successful build alone cannot verify layout.
