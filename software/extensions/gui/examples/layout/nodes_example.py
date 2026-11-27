"""
Layout Nodes Example
====================

The layout family from `extensions/gui/src/lib/objects/layout.py`:

  - Grid         cells addressed by row/column, like a page
  - Stack        children in a column or a row, with fixed or flexible sizes
  - Tabs         one child visible at a time
  - Collapsible  a header that folds its child away

Every node is a widget, so they nest in any combination. This example builds one page:

    page (grid)
    ├── Stack "side" (vertical)
    │   ├── Collapsible "Drive"   → Grid with sliders
    │   ├── Collapsible "Status"  → Grid with numbers
    │   └── Grid with buttons (takes the remaining space)
    └── Tabs "main"
        ├── "Overview"  → Grid
        ├── "Split"     → Stack (horizontal) of two Grids
        └── "Nested"    → Tabs inside Tabs

Run from the `software/` directory:
    python -m extensions.gui.examples.layout.nodes_example
"""

import math
import time

from core.utils.network.network import getHostIP
from extensions.gui.src.gui import GUI, Category, Page
from extensions.gui.src.lib.objects.layout import Grid, Stack, Tabs, Collapsible
from extensions.gui.src.lib.objects.python.buttons import Button
from extensions.gui.src.lib.objects.python.number import DigitalNumberWidget
from extensions.gui.src.lib.objects.python.sliders import SliderWidget
from extensions.gui.src.lib.objects.python.text import TextWidget


def main():
    host = getHostIP()
    app = GUI(id='gui', host=host, run_js=True)

    category = Category(id='nodes', name='Layout Nodes', icon='N')
    app.addCategory(category)
    page = Page(id='main', name='Nodes')
    category.addPage(page, position=1)

    # =========================================================================
    # Left: a vertical stack with two collapsibles and a grid of buttons
    # =========================================================================
    side = Stack('side', direction='vertical', gap=6)
    page.add(side, row=1, column=1, width=14, height=18)

    # --- Collapsible with a grid of sliders (fixed height) ---
    drive_grid = Grid('drive_grid', rows=4, columns=10, border_width=0)
    speed = SliderWidget(widget_id='speed', title='Speed', min_value=0, max_value=100, increment=1, value=50,
                         color=[0.3, 0.5, 0.7], continuousUpdates=True)
    gain = SliderWidget(widget_id='gain', title='Gain', min_value=0, max_value=10, increment=0.1, value=2.5,
                        color=[0.5, 0.3, 0.6], continuousUpdates=True)
    drive_grid.add(speed, row=1, column=1, width=10, height=2)
    drive_grid.add(gain, row=3, column=1, width=10, height=2)
    side.add(Collapsible('drive', title='Drive', child=drive_grid), size=160)

    speed.callbacks.value_changed.register(lambda value, *a, **kw: print(f'[nodes] Speed = {value}'))

    # --- Collapsible with numbers, starts collapsed ---
    status_grid = Grid('status_grid', rows=2, columns=10, border_width=0)
    angle = DigitalNumberWidget(widget_id='angle', title='Angle', value=0.0, min_value=-180, max_value=180,
                                increment=0.1, unit='deg', title_position='top')
    rate = DigitalNumberWidget(widget_id='rate', title='Rate', value=0.0, min_value=-9, max_value=9,
                               increment=0.01, unit='rad/s', title_position='top')
    status_grid.add(angle, row=1, column=1, width=5, height=2)
    status_grid.add(rate, row=1, column=6, width=5, height=2)
    status = Collapsible('status', title='Status', child=status_grid, collapsed=True)
    side.add(status, size=110)

    # --- A grid that takes whatever space is left ---
    actions = Grid('actions', rows=4, columns=6)
    for i, (name, color) in enumerate([('Start', [0.15, 0.45, 0.2]), ('Stop', [0.5, 0.15, 0.15]),
                                       ('Reset', [0.4, 0.35, 0.1])]):
        button = Button(widget_id=f'action_{name.lower()}', text=name, color=color)
        actions.add(button, row=1, column=1 + i * 2, width=2, height=1)
        button.callbacks.click.register(lambda *a, n=name, **kw: print(f'[nodes] Action: {n}'))

    toggle_status = Button(widget_id='toggle_status', text='Open / close Status', color=[0.2, 0.35, 0.55])
    actions.add(toggle_status, row=2, column=1, width=6, height=1)
    toggle_status.callbacks.click.register(lambda *a, **kw: status.collapse(not status.config.collapsed))
    side.add(actions, grow=1)

    # =========================================================================
    # Right: tabs holding a grid, a horizontal stack and another set of tabs
    # =========================================================================
    main_tabs = Tabs('main_tabs')
    page.add(main_tabs, row=1, column=16, width=30, height=18)

    # --- Tab 1: a plain grid ---
    overview = Grid('overview', rows=8, columns=12, border_width=0)
    overview.add(TextWidget(widget_id='overview_text', text='A grid inside a tab.\nPlacement works as on a page.',
                            font_size=11, horizontal_alignment='left', vertical_alignment='top'),
                 row=1, column=1, width=8, height=2)
    overview_btn = Button(widget_id='overview_btn', text='In a tab', color=[0.3, 0.3, 0.5])
    overview.add(overview_btn, row=3, column=1, width=3, height=2)
    overview_btn.callbacks.click.register(lambda *a, **kw: print('[nodes] Button in tab clicked'))
    goto_split = Button(widget_id='goto_split', text='Go to Split', color=[0.2, 0.35, 0.55])
    overview.add(goto_split, row=3, column=4, width=3, height=2)
    main_tabs.add(overview, title='Overview')

    # --- Tab 2: a horizontal stack, left part fixed, right part flexible ---
    split = Stack('split', direction='horizontal', gap=6, padding=6)
    left = Grid('split_left', rows=6, columns=4)
    left_btn = Button(widget_id='left_btn', text='Fixed 220 px', color=[0.5, 0.3, 0.2])
    left.add(left_btn, row=1, column=1, width=4, height=2)
    left_btn.callbacks.click.register(lambda *a, **kw: print('[nodes] Button in horizontal stack clicked'))
    right = Grid('split_right', rows=6, columns=8)
    right.add(TextWidget(widget_id='right_text', text='This side takes the rest of the width.', font_size=11),
              row=1, column=1, width=8, height=2)
    split.add(left, size=220)
    split.add(right, grow=1)
    main_tabs.add(split, title='Split')
    goto_split.callbacks.click.register(lambda *a, **kw: main_tabs.select(split))

    # --- Tab 3: tabs inside tabs ---
    inner_tabs = Tabs('inner_tabs', bar_position='bottom')
    for letter in ('A', 'B'):
        inner = Grid(f'inner_{letter.lower()}', rows=6, columns=10, border_width=0)
        inner_btn = Button(widget_id=f'inner_btn_{letter.lower()}', text=f'Deep {letter}', color=[0.2, 0.45, 0.4])
        inner.add(inner_btn, row=1, column=1, width=3, height=2)
        inner_btn.callbacks.click.register(lambda *a, n=letter, **kw: print(f'[nodes] Deep button {n} clicked'))
        inner_tabs.add(inner, title=f'Inner {letter}')
    main_tabs.add(inner_tabs, title='Nested')

    # --- Start ---------------------------------------------------------------
    app.start()

    # Add a child while the GUI is running
    time.sleep(8)
    late = Button(widget_id='late', text='Added at runtime', color=[0.45, 0.4, 0.15])
    actions.add(late, row=3, column=1, width=6, height=1)
    late.callbacks.click.register(lambda *a, **kw: print('[nodes] Runtime button clicked'))
    extra = Grid('extra', rows=2, columns=6)
    extra.add(TextWidget(widget_id='extra_text', text='Stack child added at runtime', font_size=10),
              row=1, column=1, width=6, height=2)
    side.add(extra, size=70)

    t0 = time.time()
    while True:
        t = time.time() - t0
        angle.value = round(120 * math.sin(0.5 * t), 1)
        rate.value = round(2.5 * math.cos(0.5 * t), 2)
        time.sleep(0.1)


if __name__ == '__main__':
    main()
