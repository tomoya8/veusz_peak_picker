"""Pick the nearest local peak to a click in a Veusz graph.

Load this file from Veusz's Preferences > Plugins > Tools plugins.
"""
# Copyright (C) 2026 Tomoya Konishi
# SPDX-License-Identifier: GPL-2.0-or-later

import numpy as np

from veusz.plugins import field, toolsplugin


__version__ = "0.1.0"


_peak_picker_menu_lock_timer = None
_peak_picker_menu_lock_actions = []


class _FilteredDatasetField(field.Field):
    """Editable selector for numeric 1D datasets matching a name filter."""

    def __init__(self, name, descr, show_peak_names):
        super().__init__(name, descr=descr)
        self.show_peak_names = show_peak_names

    def makeControl(self, doc, currentwidget):
        from veusz import qtall as qt

        label = qt.QLabel(self.descr)
        combo = qt.QComboBox()
        combo.setEditable(True)

        def update_items():
            current_text = combo.currentText()
            names = []
            for name, dataset in doc.data.items():
                is_peak_name = name.startswith("peak_")
                if is_peak_name != self.show_peak_names:
                    continue
                try:
                    values = np.asarray(dataset.data)
                except (AttributeError, TypeError, ValueError):
                    continue
                if values.ndim == 1 and np.issubdtype(values.dtype, np.number):
                    names.append(name)
            names.sort()
            combo.blockSignals(True)
            combo.clear()
            combo.addItem("")
            combo.addItems(names)
            combo.setEditText(current_text)
            combo.blockSignals(False)

        combo._peak_picker_field_name = self.name
        update_items()
        doc.signalModified.connect(update_items)

        def disconnect_update(*_args):
            try:
                doc.signalModified.disconnect(update_items)
            except (RuntimeError, TypeError):
                pass

        combo.destroyed.connect(disconnect_update)
        return label, combo

    def setControlVal(self, controls, val):
        controls[1].setEditText(val)

    def getControlResults(self, controls):
        return controls[1].currentText()


class PeakPicker(toolsplugin.ToolsPlugin):
    """Find the closest local maximum or minimum to a graph click."""

    menu = ("Analysis", "Peak picker")
    name = "Pick nearby peak (v%s)" % __version__
    author = ""
    description_short = "Find the nearest local peak to a click"
    description_full = (
        "Click near a peak to find the nearest local max or min.\n"
        "The search radius limits where the plugin looks.\n"
        "The trace is smoothed to reduce noise.\n"
        "Peak coordinates are added to the output datasets.\n"
        "Output names must start with peak_ (added automatically if omitted).\n"
        "Leave both output fields blank to create a new pair.\n"
        "Selected datasets receive appended peaks.\n"
        "Copyright\u00a0(C)\u00a02026\u00a0Tomoya\u00a0Konishi."
    )

    def __init__(self):
        self._disable_menu_while_dialog_open()
        self.fields = [
            _FilteredDatasetField("x_dataset", "X dataset", show_peak_names=False),
            _FilteredDatasetField("y_dataset", "Y dataset", show_peak_names=False),
            _FilteredDatasetField(
                "output_x", "Output X dataset (peak_[name]_x)", show_peak_names=True
            ),
            _FilteredDatasetField(
                "output_y", "Output Y dataset (peak_[name]_y)", show_peak_names=True
            ),
            field.FieldFloat(
                "marker_offset_percent",
                descr="Marker offset (% of Y-axis range)",
                default=5.0,
            ),
            field.FieldFloat("radius", descr="Search radius in x units", default=1.0),
            field.FieldBool(
                "auto_smooth_width",
                descr="Auto-calculate smoothing width",
                default=True,
            ),
            field.FieldInt(
                "smooth_points",
                descr="Smoothing width (odd points)",
                default=7,
                minval=3,
                maxval=101,
            ),
            field.FieldCombo(
                "polarity",
                descr="Peak polarity",
                items=("Maximum", "Minimum"),
                default="Maximum",
            ),
        ]

    @staticmethod
    def _disable_menu_while_dialog_open():
        """Disable the Peak Picker menu until its dialog is closed."""
        from veusz import qtall as qt
        from veusz.windows.mainwindow import MainWindow

        global _peak_picker_menu_lock_timer, _peak_picker_menu_lock_actions

        app = qt.QApplication.instance()
        if app is None:
            return

        actions = [
            action
            for window in MainWindow.windows
            for action in window.findChildren(qt.QAction)
            if action.text().replace("…", "").replace("...", "").strip().lower().startswith(
                ("peak picker", "pick nearby peak")
            )
        ]
        if not actions:
            return
        for action in actions:
            action.setEnabled(False)
        for action in actions:
            if action not in _peak_picker_menu_lock_actions:
                _peak_picker_menu_lock_actions.append(action)
        if (
            _peak_picker_menu_lock_timer is not None
            and _peak_picker_menu_lock_timer.isActive()
        ):
            return

        timer = qt.QTimer(app)
        timer.setInterval(50)
        dialog_was_visible = [False]

        def check_dialog_visibility():
            global _peak_picker_menu_lock_actions

            dialogs = [
                widget
                for widget in app.topLevelWidgets()
                if PeakPicker._is_peak_picker_dialog(
                    widget, qt, visible_only=True
                )
            ]
            visible = bool(dialogs)
            for dialog in dialogs:
                dialog.setWindowTitle("Peak Picker v%s" % __version__)
                if dialog.width() != 460:
                    dialog.setFixedWidth(460)
                description = dialog.findChild(qt.QLabel, "descriptionLabel")
                if description is not None:
                    layout_changed = False
                    if not description.wordWrap():
                        description.setWordWrap(True)
                        description.updateGeometry()
                        layout_changed = True
                    if layout_changed and dialog.layout() is not None:
                        dialog.layout().invalidate()
                        dialog.layout().activate()
                    label_width = description.contentsRect().width()
                    label_height = (
                        description.heightForWidth(label_width)
                        if label_width > 0
                        else -1
                    )
                    if label_height > description.height():
                        description.setMinimumHeight(label_height + 6)
                        if dialog.layout() is not None:
                            dialog.layout().activate()
                        layout_changed = True
                    if layout_changed:
                        dialog.adjustSize()
                    required_height = max(
                        dialog.minimumHeight(),
                        dialog.minimumSizeHint().height(),
                        dialog.sizeHint().height(),
                    )
                    if dialog.height() < required_height:
                        dialog.setMinimumHeight(required_height)
                        dialog.resize(460, required_height)
            if visible:
                dialog_was_visible[0] = True
            elif dialog_was_visible[0]:
                timer.stop()
                for action in _peak_picker_menu_lock_actions:
                    try:
                        action.setEnabled(True)
                    except RuntimeError:
                        pass
                _peak_picker_menu_lock_actions = []

        timer.timeout.connect(check_dialog_visibility)
        _peak_picker_menu_lock_timer = timer
        timer.start()

    @staticmethod
    def _is_peak_picker_dialog(widget, qt, visible_only=False):
        if (
            not isinstance(widget, qt.QDialog)
            or widget.objectName() != "WorkerPluginDialog"
            or (visible_only and not widget.isVisible())
        ):
            return False
        title = " ".join(widget.windowTitle().lower().split())
        if "peak picker" in title:
            return True
        description = widget.findChild(qt.QLabel, "descriptionLabel")
        return (
            description is not None
            and " ".join(description.text().split())
            == " ".join(PeakPicker.description_full.split())
        )

    @staticmethod
    def _unused_name(existing, base):
        if base not in existing:
            return base
        suffix = 2
        while "%s_%d" % (base, suffix) in existing:
            suffix += 1
        return "%s_%d" % (base, suffix)

    @staticmethod
    def _unused_output_pair(existing):
        """Return unique peak X/Y names with axis suffixes preserved."""
        number = 1
        while True:
            base = "peak" if number == 1 else "peak_%d" % number
            output_x = base + "_x"
            output_y = base + "_y"
            if output_x not in existing and output_y not in existing:
                return output_x, output_y
            number += 1

    @staticmethod
    def _unused_marker(graph):
        # Use Veusz's own marker list so the chosen value is valid in the
        # installed version. Skip "none" because it would hide peak points.
        from veusz import utils

        used = {
            node.marker.val
            for node in graph.WalkWidgets(widgettype="xy")
            if node.marker.val != "none"
        }
        return next(
            (marker for marker in utils.MarkerCodes if marker != "none" and marker not in used),
            None,
        )

    @staticmethod
    def _uses_peak_output(plotter, output_x, output_y):
        """Return whether a plotter uses these peak datasets, offset or not."""
        y_data = plotter.yData.val
        return plotter.xData.val == output_x and (
            y_data == output_y
            or y_data.startswith(output_y + "+")
            or y_data.startswith(output_y + "-")
        )

    @staticmethod
    def _marker_key_text(output_x, output_y):
        """Build a concise legend label from the output dataset pair."""
        def clean_name(name):
            if name.startswith("peak_"):
                name = name[len("peak_"):]
            while True:
                suffix = next(
                    (
                        suffix
                        for suffix in ("_x", "_y", "_data")
                        if name.lower().endswith(suffix)
                    ),
                    None,
                )
                if suffix is None:
                    break
                name = name[:-len(suffix)]
            return name

        x_label = clean_name(output_x)
        y_label = clean_name(output_y)
        if x_label and x_label == y_label:
            return x_label
        return y_label or x_label

    @staticmethod
    def _active_plugin_dialog():
        """Return the open plugin dialog, if Veusz exposes it as active."""
        from veusz import qtall as qt

        app = qt.QApplication.instance()
        if app is None:
            return None
        candidates = []
        focus_widget = app.focusWidget()
        if focus_widget is not None:
            candidates.append(focus_widget.window())
        candidates.extend((app.activeModalWidget(), app.activeWindow()))
        candidates.extend(app.topLevelWidgets())

        dialog = next(
            (
                widget
                for widget in candidates
                if isinstance(widget, qt.QDialog)
                and widget.objectName() == "WorkerPluginDialog"
                and widget.isVisible()
            ),
            None,
        )
        if dialog is None:
            return None

        # Apply keeps the dialog open, but closing it must end the output pair's
        # lifetime even if Veusz later reuses the same QDialog object.
        if not getattr(dialog, "_peak_picker_cleanup_connected", False):
            def clear_output_state(*_args, target=dialog):
                try:
                    delattr(target, "_peak_picker_output_state")
                except AttributeError:
                    pass
                try:
                    delattr(target, "_peak_picker_output_auto")
                except AttributeError:
                    pass

            dialog.finished.connect(clear_output_state)
            dialog._peak_picker_cleanup_connected = True
        return dialog

    @staticmethod
    def _find_peak_index(x, y, clicked_x, radius, auto_smooth_width,
                         requested_smooth_points, polarity,
                         on_smoothing_width=None):
        """Return the index of the nearest prominent peak in the search range."""
        if x.ndim != 1 or y.ndim != 1 or x.size != y.size:
            raise toolsplugin.ToolsPluginException(
                "X and Y datasets must be 1D and have equal lengths."
            )
        if x.size < 3:
            raise toolsplugin.ToolsPluginException(
                "At least three data points are needed to detect a local peak."
            )

        valid = np.isfinite(x) & np.isfinite(y)
        if auto_smooth_width:
            points_in_search = np.count_nonzero(
                valid & (np.abs(x - clicked_x) <= radius)
            )
            smooth_points = int(round(np.sqrt(points_in_search)))
            smooth_points = min(31, max(3, smooth_points))
            if smooth_points % 2 == 0:
                smooth_points = min(31, smooth_points + 1)
        else:
            smooth_points = int(requested_smooth_points)
        if smooth_points % 2 == 0:
            smooth_points += 1
        smooth_points = min(smooth_points, x.size if x.size % 2 else x.size - 1)
        if auto_smooth_width and on_smoothing_width is not None:
            on_smoothing_width(smooth_points)

        half_window = smooth_points // 2
        offsets = np.arange(-half_window, half_window + 1, dtype=float)
        sigma = max(1.0, smooth_points / 4.0)
        weights = np.exp(-0.5 * (offsets / sigma) ** 2)
        weights /= weights.sum()

        # Smooth valid samples and normalize around missing values.
        valid_float = valid.astype(float)
        weight_sum = np.convolve(valid_float, weights, mode="same")
        smoothed = np.convolve(np.where(valid, y, 0.0), weights, mode="same")
        smoothed = np.divide(
            smoothed,
            weight_sum,
            out=np.full_like(smoothed, np.nan),
            where=weight_sum > 0,
        )

        residual = y[valid] - smoothed[valid]
        residual_median = np.median(residual)
        noise_sigma = 1.4826 * np.median(np.abs(residual - residual_median))
        minimum_prominence = 3.0 * noise_sigma

        local = valid[1:-1] & valid[:-2] & valid[2:]
        if polarity == "Maximum":
            extrema = (
                (smoothed[1:-1] >= smoothed[:-2])
                & (smoothed[1:-1] >= smoothed[2:])
                & ((smoothed[1:-1] > smoothed[:-2])
                   | (smoothed[1:-1] > smoothed[2:]))
            )
        else:
            extrema = (
                (smoothed[1:-1] <= smoothed[:-2])
                & (smoothed[1:-1] <= smoothed[2:])
                & ((smoothed[1:-1] < smoothed[:-2])
                   | (smoothed[1:-1] < smoothed[2:]))
            )

        indices = np.flatnonzero(local & extrema) + 1
        indices = indices[np.abs(x[indices] - clicked_x) <= radius]
        prominence_radius = max(3, smooth_points)
        prominent_indices = []
        for index in indices:
            left = smoothed[max(0, index - prominence_radius):index + 1]
            right = smoothed[index:min(x.size, index + prominence_radius + 1)]
            if polarity == "Maximum":
                prominence = min(
                    smoothed[index] - np.min(left),
                    smoothed[index] - np.min(right),
                )
            else:
                prominence = min(
                    np.max(left) - smoothed[index],
                    np.max(right) - smoothed[index],
                )
            if prominence >= minimum_prominence:
                prominent_indices.append(index)

        indices = np.asarray(prominent_indices, dtype=int)
        if indices.size == 0:
            raise toolsplugin.ToolsPluginException(
                "No prominent %s found within x = %.6g ± %.6g. "
                "Try a wider search radius or smoothing width."
                % (polarity.lower(), clicked_x, radius)
            )

        distance = np.abs(x[indices] - clicked_x)
        closest = indices[distance == distance.min()]
        return closest[
            np.argmax(smoothed[closest])
            if polarity == "Maximum"
            else np.argmin(smoothed[closest])
        ]

    @staticmethod
    def _update_smoothing_width_control(plugin_dialog, smooth_points):
        """Show the automatically selected width in the dialog's integer field."""
        if plugin_dialog is None:
            return
        from veusz import qtall as qt

        control = plugin_dialog.findChild(qt.QSpinBox)
        if control is not None:
            control.setValue(smooth_points)

    @staticmethod
    def _resolve_output_pair(ifc, fields, plugin_dialog):
        """Choose output dataset names and whether they were auto-created."""
        requested_x = fields["output_x"].strip()
        requested_y = fields["output_y"].strip()
        output_x, output_y, existing = (
            PeakPicker._validate_output_dataset_names(
                ifc.document,
                fields["output_x"],
                fields["output_y"],
            )
        )
        output_x, output_y, auto_output = PeakPicker._resolve_dialog_output_pair(
            ifc.document, plugin_dialog, existing, output_x, output_y
        )
        has_existing_pair = PeakPicker._validate_resolved_output_pair(
            plugin_dialog, output_x, output_y, existing
        )
        if has_existing_pair is None:
            return None
        if (output_x, output_y) != (requested_x, requested_y):
            if not PeakPicker._confirm_output_pair(
                plugin_dialog, output_x, output_y
            ):
                return None
            if auto_output and plugin_dialog is not None:
                plugin_dialog._peak_picker_output_state = (
                    ifc.document,
                    output_x,
                    output_y,
                )
                plugin_dialog._peak_picker_output_auto = True
        return output_x, output_y, auto_output, has_existing_pair

    @staticmethod
    def _resolve_dialog_output_pair(document, plugin_dialog, existing,
                                    output_x, output_y):
        """Reuse or allocate a pair for the current plugin dialog."""
        auto_output = not output_x and not output_y
        dialog_state = (
            getattr(plugin_dialog, "_peak_picker_output_state", None)
            if plugin_dialog is not None
            else None
        )
        if auto_output:
            if (
                dialog_state is not None
                and dialog_state[0] is document
                and all(name in existing for name in dialog_state[1:])
            ):
                output_x, output_y = dialog_state[1:]
            else:
                output_x, output_y = PeakPicker._unused_output_pair(existing)
        else:
            auto_output = bool(
                dialog_state is not None
                and dialog_state[0] is document
                and dialog_state[1:] == (output_x, output_y)
                and getattr(plugin_dialog, "_peak_picker_output_auto", False)
            )
        return output_x, output_y, auto_output

    @staticmethod
    def _validate_resolved_output_pair(plugin_dialog, output_x, output_y,
                                       existing):
        """Check matching X/Y stems and existing dataset pairs."""
        if output_x[:-2] != output_y[:-2]:
            from veusz import qtall as qt

            qt.QMessageBox.critical(
                plugin_dialog,
                "Invalid output dataset names",
                "Output X and Y dataset names must have the same base before "
                "_x and _y.\nX: %s\nY: %s" % (output_x, output_y),
            )
            return None
        has_peak_x = output_x in existing
        has_peak_y = output_y in existing
        if has_peak_x != has_peak_y:
            raise toolsplugin.ToolsPluginException(
                "Only one output dataset exists. Choose a new name pair or "
                "provide both existing datasets."
            )
        return has_peak_x

    @staticmethod
    def _validate_output_dataset_names(document, output_x, output_y):
        """Normalize and validate a user-specified output dataset pair."""
        existing = set(document.data)
        output_x = output_x.strip()
        output_y = output_y.strip()
        if not output_x and not output_y:
            return output_x, output_y, existing

        def normalize(name, axis_suffix):
            if not name.startswith("peak_"):
                name = "peak_" + name
            if name.endswith(("_x", "_y")):
                name = name[:-2]
            return name + axis_suffix

        if output_x:
            output_x = normalize(output_x, "_x")
        if output_y:
            output_y = normalize(output_y, "_y")
        if not output_x:
            output_x = output_y[:-2] + "_x"
        if not output_y:
            output_y = output_x[:-2] + "_y"

        return output_x, output_y, existing

    @staticmethod
    def _confirm_output_pair(plugin_dialog, output_x, output_y):
        """Ask before replacing user-entered output names with normalized names."""
        from veusz import qtall as qt

        button_enum = getattr(
            qt.QMessageBox, "StandardButton", qt.QMessageBox
        )
        yes_button = button_enum.Yes
        no_button = button_enum.No
        answer = qt.QMessageBox.question(
            plugin_dialog,
            "Confirm output datasets",
            "Use these output dataset names?\nX: %s\nY: %s"
            % (output_x, output_y),
            yes_button | no_button,
            no_button,
        )
        if answer != yes_button:
            return False
        if plugin_dialog is not None:
            for combo in plugin_dialog.findChildren(qt.QComboBox):
                field_name = getattr(combo, "_peak_picker_field_name", None)
                if field_name == "output_x":
                    combo.setEditText(output_x)
                elif field_name == "output_y":
                    combo.setEditText(output_y)
        return True

    @staticmethod
    def _append_output_point(ifc, output_x, output_y, has_existing_pair,
                             peak_x_value, peak_y_value):
        """Return updated output arrays after appending one coordinate."""
        if has_existing_pair:
            old_x = np.asarray(ifc.GetData(output_x)[0], dtype=float)
            old_y = np.asarray(ifc.GetData(output_y)[0], dtype=float)
            if old_x.ndim != 1 or old_y.ndim != 1 or old_x.size != old_y.size:
                raise toolsplugin.ToolsPluginException(
                    "Output X and Y datasets must be 1D datasets with equal lengths."
                )
            return (
                np.append(old_x, peak_x_value),
                np.append(old_y, peak_y_value),
            )
        return (
            np.asarray([peak_x_value]),
            np.asarray([peak_y_value]),
        )

    @staticmethod
    def _prepare_marker_plotter(graph, axes_at_click, y_axis_path,
                                output_x, output_y, polarity,
                                offset_percent):
        """Return marker settings when the graph needs a marker plotter."""
        if any(
            PeakPicker._uses_peak_output(node, output_x, output_y)
            for node in graph.WalkWidgets(widgettype="xy")
        ):
            return None
        if offset_percent < 0:
            raise toolsplugin.ToolsPluginException(
                "Marker offset must be zero or greater."
            )

        y_axis_widget = next(
            (axis for axis in axes_at_click if axis.path == y_axis_path), None
        )
        if y_axis_widget is None:
            raise toolsplugin.ToolsPluginException(
                "Could not determine the visible Y-axis range for the marker offset."
            )
        y_min, y_max = y_axis_widget.getPlottedRange()
        offset = abs(float(y_max) - float(y_min)) * offset_percent / 100.0
        if polarity == "Minimum":
            offset = -offset
        marker_y_data = output_y
        if offset:
            marker_y_data = "%s%+.12g" % (output_y, offset)

        marker_shape = PeakPicker._unused_marker(graph)
        if marker_shape is None:
            raise toolsplugin.ToolsPluginException(
                "Every marker shape is already used in this graph."
            )
        return marker_shape, marker_y_data

    @staticmethod
    def _add_marker_plotter(graph, marker_settings, output_x, output_y,
                            x_axis, y_axis):
        """Create the marker-only plotter for an output dataset pair."""
        marker_shape, marker_y_data = marker_settings
        marker_name = PeakPicker._unused_name(
            {child.name for child in graph.children}, "xy_" + output_y
        )
        graph.Add(
            "xy",
            name=marker_name,
            xData=output_x,
            yData=marker_y_data,
            key=PeakPicker._marker_key_text(output_x, output_y),
            xAxis=x_axis,
            yAxis=y_axis,
            marker=marker_shape,
            markerSize="5pt",
            PlotLine__hide=True,
            MarkerFill__color="auto",
        )

    def apply(self, ifc, fields):
        x_dataset = fields["x_dataset"].strip()
        y_dataset = fields["y_dataset"].strip()
        if not x_dataset or not y_dataset:
            raise toolsplugin.ToolsPluginException(
                "Select both input X and Y datasets before picking a peak."
            )

        radius = float(fields["radius"])
        if radius < 0:
            raise toolsplugin.ToolsPluginException("Search radius must be zero or greater.")

        plugin_dialog = self._active_plugin_dialog()
        output_pair = self._resolve_output_pair(ifc, fields, plugin_dialog)
        if output_pair is None:
            return
        output_x, output_y, auto_output, has_existing_pair = output_pair

        # GetClick is part of Veusz's embedded interface, not the
        # CommandInterface supplied to Tools plugins. Use the active GUI
        # window's plot view, which implements the same click-to-axis mapping.
        from veusz.windows.mainwindow import MainWindow

        windows = [
            window
            for window in MainWindow.windows
            if window.document is ifc.document and window.isVisible()
        ]
        if not windows:
            raise toolsplugin.ToolsPluginException(
                "Could not find the open Veusz window for this document."
            )

        plot_window = windows[-1].plot
        clicked_axes = plot_window.getClick()
        axes_at_click = (
            plot_window.axesForPoint(plot_window.winpos)
            if plot_window.winpos is not None
            else {}
        )

        # Some zoomed or secondary-axis views do not return all axes through
        # getClick(). Re-evaluate the recorded mouse position in plot coords.
        has_horizontal_axis = any(
            ifc.Root.fromPath(axis_path).direction.val == "horizontal"
            for axis_path, _ in clicked_axes
        )
        if not has_horizontal_axis and axes_at_click:
            clicked_axes = [
                (axis.path, value) for axis, value in axes_at_click.items()
            ]

        clicked_x = None
        clicked_axis_path = None
        clicked_y_axis_path = None
        clicked_x_axis = "x"
        clicked_y_axis = "y"
        for axis_path, value in clicked_axes:
            axis_node = ifc.Root.fromPath(axis_path)
            axis_name = axis_node.name
            direction = axis_node.direction.val
            if direction == "horizontal":
                clicked_x = float(value)
                clicked_axis_path = axis_path
                clicked_x_axis = axis_name
            elif direction == "vertical":
                clicked_y_axis = axis_name
                clicked_y_axis_path = axis_path
        if clicked_y_axis_path is None:
            vertical_axes = [
                axis
                for axis in axes_at_click
                if ifc.Root.fromPath(axis.path).direction.val == "vertical"
            ]
            y_axis_widget = next(
                (
                    axis
                    for axis in vertical_axes
                    if axis.name == clicked_y_axis
                ),
                vertical_axes[0] if vertical_axes else None,
            )
            if y_axis_widget is not None:
                clicked_y_axis = y_axis_widget.name
                clicked_y_axis_path = y_axis_widget.path
        if clicked_x is None:
            raise toolsplugin.ToolsPluginException("Click inside a graph with a horizontal axis.")

        xdata = ifc.GetData(x_dataset)[0]
        ydata = ifc.GetData(y_dataset)[0]
        x = np.asarray(xdata, dtype=float)
        y = np.asarray(ydata, dtype=float)
        peak_index = self._find_peak_index(
            x,
            y,
            clicked_x,
            radius,
            fields["auto_smooth_width"],
            fields["smooth_points"],
            fields["polarity"],
            lambda width: self._update_smoothing_width_control(
                plugin_dialog, width
            ),
        )

        axis_node = ifc.Root.fromPath(clicked_axis_path)
        graph = axis_node.parent
        if graph.widgettype != "graph":
            raise toolsplugin.ToolsPluginException("Could not identify the graph that was clicked.")

        peak_x, peak_y = self._append_output_point(
            ifc,
            output_x,
            output_y,
            has_existing_pair,
            x[peak_index],
            y[peak_index],
        )
        marker_settings = self._prepare_marker_plotter(
            graph,
            axes_at_click,
            clicked_y_axis_path,
            output_x,
            output_y,
            fields["polarity"],
            float(fields.get("marker_offset_percent", 5.0)),
        )

        ifc.SetData(output_x, peak_x)
        ifc.SetData(output_y, peak_y)
        ifc.document._peak_picker_output_state = (
            (output_x, output_y),
            auto_output,
        )
        if plugin_dialog is not None and auto_output:
            # Store state on the live Qt dialog: Veusz may construct a fresh
            # ToolsPlugin instance for every Apply click.
            plugin_dialog._peak_picker_output_state = (
                ifc.document,
                output_x,
                output_y,
            )
            plugin_dialog._peak_picker_output_auto = True
        elif plugin_dialog is not None:
            for attr in ("_peak_picker_output_state", "_peak_picker_output_auto"):
                try:
                    delattr(plugin_dialog, attr)
                except AttributeError:
                    pass

        if marker_settings is not None:
            self._add_marker_plotter(
                graph,
                marker_settings,
                output_x,
                output_y,
                clicked_x_axis,
                clicked_y_axis,
            )


class UndoPeakPick(toolsplugin.ToolsPlugin):
    """Remove the most recently appended peak coordinates."""

    menu = ("Analysis", "Undo last picked peak")
    name = "Undo last picked peak"
    author = ""
    description_short = "Remove the most recently picked peak"
    description_full = (
        "Remove the last point from the peak_x and peak_y datasets. "
        "Markers linked to those datasets update automatically."
    )
    has_parameters = False

    def __init__(self):
        self.fields = []

    def apply(self, ifc, fields):
        output_state = getattr(ifc.document, "_peak_picker_output_state", None)
        if output_state is None:
            (output_x, output_y), auto_output = ("peak_x", "peak_y"), False
        else:
            (output_x, output_y), auto_output = output_state
        datasets = set(ifc.GetDatasets())
        if output_x not in datasets or output_y not in datasets:
            raise toolsplugin.ToolsPluginException(
                "There are no peak output datasets to undo."
            )

        peak_x = np.asarray(ifc.GetData(output_x)[0], dtype=float)
        peak_y = np.asarray(ifc.GetData(output_y)[0], dtype=float)
        if peak_x.ndim != 1 or peak_y.ndim != 1 or peak_x.size != peak_y.size:
            raise toolsplugin.ToolsPluginException(
                "Peak output datasets must be 1D datasets with equal lengths."
            )
        if peak_x.size == 0:
            raise toolsplugin.ToolsPluginException("There are no picked peaks to undo.")

        remaining_x = peak_x[:-1]
        remaining_y = peak_y[:-1]
        if auto_output and remaining_x.size == 0:
            for node in list(ifc.Root.WalkWidgets(widgettype="xy")):
                if PeakPicker._uses_peak_output(node, output_x, output_y):
                    node.Remove()

            from veusz.document.operations import OperationDatasetDelete

            ifc.document.applyOperation(OperationDatasetDelete(output_x))
            ifc.document.applyOperation(OperationDatasetDelete(output_y))
            try:
                delattr(ifc.document, "_peak_picker_output_state")
            except AttributeError:
                pass
        else:
            ifc.SetData(output_x, remaining_x)
            ifc.SetData(output_y, remaining_y)


toolsplugin.toolspluginregistry.extend((PeakPicker, UndoPeakPick))
