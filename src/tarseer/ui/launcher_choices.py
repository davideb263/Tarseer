from __future__ import annotations

from pathlib import Path
from typing import Callable

from gi.repository import Adw, Gio, Gtk, Pango

from ..core import desktop
from ..core.models import ManagedApp
from .tasks import run_task


class LauncherChoices:
    """Fills a Program and an Icon Adw.ComboRow with what's in an install folder."""

    def __init__(self, exec_row: Adw.ComboRow, icon_row: Adw.ComboRow):
        self.exec_row = exec_row
        self.icon_row = icon_row
        self.install_dir: Path | None = None
        self.executables: list[str] = []
        self.icons: list[str | None] = []
        self._generation = 0
        self._checkmarks: dict[Gtk.ListItem, Gtk.Image] = {}
        # Icon paths can be long (resources/images/…): the row shows the file
        # name, the list a preview with the folder as subtitle (the model keeps
        # the whole path, so search still matches folders).
        self.icon_row.set_factory(self._icon_factory(in_list=False))
        self.icon_row.set_list_factory(self._icon_factory(in_list=True))
        self.icon_row.connect("notify::selected", self._update_checkmarks)

    def load(self, install_dir: Path, app: ManagedApp, done: Callable[[], None] | None = None) -> None:
        """Scan `install_dir` in a worker thread, then fill the rows and call
        `done` on the main loop. A newer load() supersedes a pending one."""
        self._generation += 1
        generation = self._generation
        hint = app.name

        def scan():
            return desktop.rank_executables(install_dir, hint), desktop.rank_icons(install_dir, hint)

        def on_success(result):
            if generation == self._generation:
                self._fill(install_dir, app, *result)
                if done:
                    done()

        def on_error(_error: Exception):  # unreadable folder: offer nothing
            on_success(([], []))

        run_task(scan, on_success=on_success, on_error=on_error)

    def _fill(self, install_dir: Path, app: ManagedApp, executables: list[str], icons: list[str]) -> None:
        self.install_dir = install_dir
        self.executables = executables
        if app.executable and app.executable not in self.executables:
            self.executables.insert(0, app.executable)
        if self.executables:
            self.exec_row.set_model(Gtk.StringList.new(self.executables))
            self.exec_row.set_selected(self.executables.index(app.executable) if app.executable else 0)
            self.exec_row.set_sensitive(True)
            self.exec_row.set_subtitle("")
        else:
            self.exec_row.set_model(Gtk.StringList.new([]))
            self.exec_row.set_sensitive(False)
            self.exec_row.set_subtitle(_("No programs found, so there is no app grid entry"))

        self.icons = [None, *icons]
        self.icon_row.set_model(Gtk.StringList.new([_("Generic icon"), *icons]))
        self.icon_row.set_selected(self.icons.index(app.icon) if app.icon in self.icons else 0)

    def _icon_factory(self, in_list: bool) -> Gtk.ListItemFactory:
        factory = Gtk.SignalListItemFactory()
        factory.connect("setup", self._setup_icon_item, in_list)
        factory.connect("bind", self._bind_icon_item, in_list)
        if in_list:
            factory.connect("unbind", lambda _f, item: self._checkmarks.pop(item, None))
        return factory

    def _setup_icon_item(self, _factory, item: Gtk.ListItem, in_list: bool) -> None:
        box = Gtk.Box(spacing=12 if in_list else 6)
        title = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE)
        if in_list:
            box.append(Gtk.Image(pixel_size=32))
            labels = Gtk.Box(orientation=Gtk.Orientation.VERTICAL, valign=Gtk.Align.CENTER, hexpand=True)
            title.set_max_width_chars(30)
            subtitle = Gtk.Label(xalign=0, ellipsize=Pango.EllipsizeMode.MIDDLE, max_width_chars=30)
            subtitle.add_css_class("caption")
            subtitle.add_css_class("dim-label")
            labels.append(title)
            labels.append(subtitle)
            box.append(labels)
            box.append(Gtk.Image(icon_name="object-select-symbolic"))
        else:
            box.append(title)
        item.set_child(box)

    def _bind_icon_item(self, _factory, item: Gtk.ListItem, in_list: bool) -> None:
        box = item.get_child()
        string = item.get_item()
        # Not by position: the row shows its value through a one-item list.
        icon = None if string == self.icon_row.get_model().get_item(0) else string.get_string()
        name = Path(icon).name if icon else string.get_string()
        if not in_list:
            box.get_first_child().set_label(name)
            return
        preview, labels, checkmark = box.get_first_child(), box.get_first_child().get_next_sibling(), box.get_last_child()
        title, subtitle = labels.get_first_child(), labels.get_last_child()
        title.set_label(name)
        folder = str(Path(icon).parent) if icon else "."
        subtitle.set_label(folder)
        subtitle.set_visible(folder != ".")
        if icon and self.install_dir:
            preview.set_from_gicon(Gio.FileIcon.new(Gio.File.new_for_path(str(self.install_dir / icon))))
        else:
            preview.set_from_icon_name("application-x-executable")
        self._checkmarks[item] = checkmark
        checkmark.set_opacity(1 if item.get_position() == self.icon_row.get_selected() else 0)

    def _update_checkmarks(self, *_args) -> None:
        selected = self.icon_row.get_selected()
        for item, checkmark in self._checkmarks.items():
            checkmark.set_opacity(1 if item.get_position() == selected else 0)

    def selection(self) -> tuple[str | None, str | None]:
        executable = self.executables[self.exec_row.get_selected()] if self.executables else None
        index = self.icon_row.get_selected()
        icon = self.icons[index] if 0 <= index < len(self.icons) else None
        return executable, icon

    def show_icon(self, image: Gtk.Image) -> None:
        """Preview the selected icon in `image`."""
        _executable, icon = self.selection()
        if icon and self.install_dir:
            image.set_from_gicon(Gio.FileIcon.new(Gio.File.new_for_path(str(self.install_dir / icon))))
        else:
            image.set_from_icon_name("application-x-executable")
