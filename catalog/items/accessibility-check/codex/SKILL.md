---
name: accessibility-check
description: Use when checking new or changed screens, forms, dialogs or custom controls of a web UI for keyboard, screen reader and visual accessibility problems. Do not use for general browser flow testing (e2e-check), for component design without an accessibility question (react-patterns) or to certify WCAG conformance.
---
# Accessibility check

Scope: {{scope}}. Check the screens changed in this scope, and shared components they render.
Fix only if asked; otherwise report.

## 1. Structure and names

- Native elements first: `button` for actions, `a href` for navigation, `select`, `input`,
  `dialog`. A clickable `div` needs role, focus and key handling; replace it.
- Every control has an accessible name that says what it does. Icon-only buttons need one; the
  visible text should be part of the name.
- ARIA does not add behavior. A custom widget must implement the keys its role implies.
- Images: meaningful `alt`; decorative ones `alt=""`; a linked image names the destination.
- The page has a `lang` attribute, a title, sensible headings and landmarks.

## 2. Keyboard and focus

- Every action works without a pointer, in an order matching the layout, with no trap.
- Focus is always visible and not hidden behind sticky headers or overlays. Do not remove the
  outline without a replacement. Avoid positive `tabindex`.
- Dialog: focus moves inside on open, stays there while modal, Escape closes it, and focus
  returns to the trigger. Check what `showModal()` or the component library already does.
- Client-side route change: update the title and move focus to the new content (or follow the
  framework's announcer). Deleted or replaced content must not drop focus to the page start.

## 3. Visual

- Text contrast at least 4.5:1; large text (18pt, or 14pt bold; about 24px and 18.7px) 3:1.
- Control boundaries, states, focus indicators and meaningful icons: 3:1 against adjacent colors.
- Check hover, error, placeholder and dark theme. Inactive controls are exempt.
- Color is not the only signal for errors, status or links in text.
- Pointer targets are at least 24 by 24 CSS px (WCAG 2.2 AA), unless an exception applies, such
  as enough spacing around a small target or a link inside a sentence.
- Honor `prefers-reduced-motion` for non-essential movement.

## 4. Forms and updates

- Each field has a programmatic label; a placeholder is not a label. Related radios and
  checkboxes are grouped with `fieldset` and `legend`.
- Errors are text, name the field, and are linked with `aria-describedby`; set `aria-invalid`.
  After a failed submit, move focus to the first error or an error summary.
- Announce results that do not take focus (saved, result count, loading) with `role="status"`;
  use `role="alert"` only for urgent messages. Keep the live region mounted and change its text.

## 5. How to verify

- Start the app and walk each changed flow with the keyboard only: Tab, Shift+Tab, Enter, Space,
  Escape, arrows in composite widgets.
- Inspect names and roles in the browser's accessibility tree. Compute contrast from the real
  colors; do not judge by eye.
- Run `eslint-plugin-jsx-a11y` or axe if the project already has them. Ask before installing.
- Automated tools find only part of the problems. A clean run does not show the screen is
  accessible. Without a browser or screen reader, say which checks were only read from code.

## 6. Report

For each finding:

- `file:line`
- who is affected (keyboard, screen reader, low vision, motion sensitivity and so on) and how
- the fix, with the WCAG criterion if you are sure of it

Put blockers (a task cannot be completed) first. List what was checked, how, and what was not.
Do not claim WCAG conformance.
