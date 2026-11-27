# The legacy look of the BILBOLab GUI

The original look of the GUI was written by hand in plain CSS and JS (`src/lib/styles/styles.css`,
`widget-styles.css`, `objects.css`, `cli_terminal.css` and the widget classes under `src/lib/objects/`).
It is kept in three ways:

1. **Still live.** The original stylesheets are unchanged. The newer "modern" look is a separate layer,
   `src/lib/styles/theme-modern.css`, whose rules only apply while `<html data-theme="modern">`.
   Open the GUI with `?theme=legacy` to get the original look back; `?theme=modern` returns to the new one.
   The choice is remembered per browser (localStorage key `bilbolab_gui_theme`).
2. **Git tag `gui-legacy-look`.** The last commit before the modern theme was added.
3. **Screenshots in this folder**, taken from the examples in `examples/` (layout, data_display, inputs, tables)
   on 2026-11-27.

## Working on the themes

- New widget styles go into the original stylesheets first (layout, legacy look). Add the modern variant to
  `theme-modern.css`, scoped with `:root[data-theme="modern"]`.
- Widgets set many colors inline from JS. `Widget.configureElement` also exposes the widget `color` as the CSS
  variable `--w-color`; the modern theme derives its tints from that instead of using the inline background.
- In the modern theme the empty grid cells are hidden. `Alt+G` shows them while laying out a page.
