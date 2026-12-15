import sys


class TreeviewController:
    """Encapsulates multi-select anchor state and keyboard/mouse bindings for a Treeview."""

    def __init__(self, tree, on_delete_callback):
        self.tree = tree
        self.on_delete_callback = on_delete_callback
        self.anchor = None
        self._bind_events()

    def _bind_events(self):
        self.tree.bind("<ButtonRelease-1>", self.on_click_release, add="+")
        self.tree.bind("<Control-Button-1>", self.on_ctrl_click)
        self.tree.bind("<Up>", lambda e: self.move_up())
        self.tree.bind("<Down>", lambda e: self.move_down())
        self.tree.bind("<Home>", lambda e: self.move_home())
        self.tree.bind("<End>", lambda e: self.move_end())
        self.tree.bind("<Delete>", lambda e: self.on_delete_callback())
        self.tree.bind("<Control-a>", lambda e: self.select_all())
        if sys.platform == "darwin":
            self.tree.bind("<Command-a>", lambda e: self.select_all())
        self.tree.bind("<Shift-Home>", lambda e: self.shift_home())
        self.tree.bind("<Shift-End>", lambda e: self.shift_end())
        self.tree.bind("<Shift-Up>", lambda e: self.shift_up())
        self.tree.bind("<Shift-Down>", lambda e: self.shift_down())

    def on_click_release(self, event):
        if event.state & 0x0001:  # Shift held
            return
        item = self.tree.focus()
        if item:
            self.anchor = item

    def on_ctrl_click(self, event):
        item = self.tree.identify_row(event.y)
        if not item:
            return "break"

        selected = self.tree.selection()
        if item in selected:
            self.tree.selection_remove(item)
        else:
            self.tree.selection_add(item)

        self.tree.focus(item)
        self.anchor = item
        self.tree.see(item)
        return "break"

    def move_focus(self, target_index, extend=False):
        items = self.tree.get_children()
        if not items:
            return "break"

        target_index = max(0, min(target_index, len(items) - 1))
        target = items[target_index]

        if extend:
            if self.anchor not in items or self.anchor is None:
                self.anchor = target
            anchor_index = items.index(self.anchor)
            start = min(anchor_index, target_index)
            end = max(anchor_index, target_index)
            self.tree.selection_set(items[start : end + 1])
        else:
            self.tree.selection_set(target)
            self.anchor = target

        self.tree.focus(target)
        self.tree.see(target)
        return "break"

    def move_up(self):
        items = self.tree.get_children()
        if not items:
            return "break"
        focus = self.tree.focus()
        if focus not in items:
            return self.move_focus(0)
        return self.move_focus(items.index(focus) - 1)

    def move_down(self):
        items = self.tree.get_children()
        if not items:
            return "break"
        focus = self.tree.focus()
        if focus not in items:
            return self.move_focus(0)
        return self.move_focus(items.index(focus) + 1)

    def move_home(self):
        return self.move_focus(0)

    def move_end(self):
        items = self.tree.get_children()
        if not items:
            return "break"
        return self.move_focus(len(items) - 1)

    def shift_up(self):
        items = self.tree.get_children()
        if not items:
            return "break"
        focus = self.tree.focus()
        if focus not in items:
            return self.move_focus(0)
        return self.move_focus(items.index(focus) - 1, extend=True)

    def shift_down(self):
        items = self.tree.get_children()
        if not items:
            return "break"
        focus = self.tree.focus()
        if focus not in items:
            return self.move_focus(0)
        return self.move_focus(items.index(focus) + 1, extend=True)

    def shift_home(self):
        return self.move_focus(0, extend=True)

    def shift_end(self):
        items = self.tree.get_children()
        if not items:
            return "break"
        return self.move_focus(len(items) - 1, extend=True)

    def select_all(self):
        items = self.tree.get_children()
        if not items:
            return "break"
        self.tree.selection_set(items)
        self.tree.focus(items[0])
        self.tree.see(items[0])
        self.anchor = items[0]
        return "break"