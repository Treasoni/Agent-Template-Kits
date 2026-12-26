---
name: atk-frontend-design
description: Plan, build, refine or review web UI. Use for page layouts, visual direction, component styling, responsive behavior, interaction states and accessibility in new or existing interfaces. Skip backend-only and nonvisual logic changes.
license: Apache-2.0. See LICENSE.txt and NOTICE.md for sources and adaptations.
---

# ATK Frontend Design

<!-- Adapted from Anthropic's frontend-design for staged work in existing projects. See NOTICE.md. -->

Identify the primary user, their next action and the content they need to see
first. Work in the requested mode. A planning or review request alone leaves
the project untouched. For a local fix, stay with the affected component and
its nearby states. Follow the host project's task and approval rules.

## Establish the visual context

- Start with the user's brief, supplied references and agreed decisions. Inspect
  a nearby page and the actual components, theme values and breakpoints if they
  exist. Carry those choices forward unless a redesign is requested. State any
  material conflict before changing a shared pattern.
- For a new direction, use the subject to choose a distinctive focal point.
  Decide what deserves contrast and what can recede. Give type, space, color
  and imagery specific jobs. Try swapping in an unrelated product name. If
  everything still fits, bring real content or a real action into the hierarchy.
- For a new page or substantial change, consult the relevant section of
  [page patterns](references/patterns.md). A page can mix purposes. Choose
  per surface, keeping shared navigation and controls consistent.

## Plan

Sketch the reading order, key action and narrow-screen behavior. Use a small
visual when it clarifies a choice. Tie each consequential decision to a user
need. Define observable checks for the main interaction and its failure path.
Keep the agreed direction and checks in the current brief for handoff.

## Build or refine

Use the approved direction, existing stack and reusable components. If working
from a direct implementation request, derive missing details from the project.
Build the main path with representative content before polishing. Include the
states the user can actually reach. Keep controls usable by keyboard and touch.
Avoid new libraries, fonts or a global theme change for a local styling task.

## Verify or review

Use [review checks](references/review.md) for an independent review or to
verify the affected behavior after implementation. Compare the result to the
brief and the surrounding product. Distinguish observed behavior from source
inferences. State what could not be tested.

When project handoff records exist, carry forward the decisions and checks
that another session will need. In ATK starter projects, use the existing task
in `docs/ai/progress.md` and reserve `docs/ai/decisions.md` for lasting choices
that span pages. Keep read-only planning and review output in the response or
the active brief.
