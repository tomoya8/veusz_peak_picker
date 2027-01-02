"""Veusz グラフ上のクリック付近にあるピークを検出するプラグイン。

Veusz の Preferences > Plugins > Tools plugins から登録してください。
"""
# Copyright (C) 2026 Tomoya Konishi
# SPDX-License-Identifier: GPL-2.0-or-later

import numpy as np

from veusz.plugins import field, toolsplugin


__version__ = "1.2.0"


_peak_picker_menu_lock_timer = None
_peak_picker_menu_lock_actions = []


class _FilteredDatasetField(field.Field):
    """名前条件に合う数値 1D データセットを選ぶ編集可能な欄。"""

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
            if self.show_peak_names:
                for dataset_name, dataset in doc.data.items():
                    if (
                        not dataset_name.startswith("peak_")
                        or not dataset_name.endswith("_x")
                    ):
                        continue
                    base_name = dataset_name[len("peak_"):-2]
                    if not base_name:
                        continue
                    y_dataset_name = "peak_" + base_name + "_y"
                    if y_dataset_name not in doc.data:
                        continue
                    try:
                        x_values = np.asarray(dataset.data)
                        y_values = np.asarray(doc.data[y_dataset_name].data)
                    except (AttributeError, TypeError, ValueError):
                        continue
                    if (
                        x_values.ndim == 1
                        and y_values.ndim == 1
                        and np.issubdtype(x_values.dtype, np.number)
                        and np.issubdtype(y_values.dtype, np.number)
                        and x_values.size == y_values.size
                    ):
                        names.append(base_name)
            else:
                for name, dataset in doc.data.items():
                    if name.startswith("peak_"):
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
    """クリック位置に近い極大値または極小値を検出する。"""

    menu = ("Analysis", "ピークピッカー")
    name = "近傍ピークを検出 (v%s)" % __version__
    author = ""
    description_short = "クリック付近のピークを検出します"
    description_full = (
        "検索半径内で、クリック位置に最も近い極大値または極小値を"
        "検出します。\n"
        "ノイズを抑えるため、波形を平滑化します。\n"
        "新規または既存のピーク名を指定してください。ピーク名は必須で、"
        "英数字とアンダースコア\u00a0(_)\u00a0のみ使用できます。\n"
        "ピーク名は\u00a0peak_[ピーク名]_x\u00a0と"
        "\u00a0peak_[ピーク名]_y\u00a0データセットに対応します。"
        "既存のピーク名を指定すると、これらに座標を追加します。\n"
        "登録済みの同じピークを再度指定すると削除します。\n"
        "Apply\u00a0後にピークを続けてクリックできます。終了するには"
        "描画領域内のグラフ外をクリックしてください。"
    )

    def __init__(self):
        self._disable_menu_while_dialog_open()
        self.fields = [
            _FilteredDatasetField("x_dataset", "入力 X データセット", show_peak_names=False),
            _FilteredDatasetField("y_dataset", "入力 Y データセット", show_peak_names=False),
            _FilteredDatasetField(
                "output_name", "ピーク名", show_peak_names=True
            ),
            field.FieldFloat(
                "marker_offset_percent",
                descr="マーカーのオフセット (Y 軸範囲に対する %)",
                default=5.0,
            ),
            field.FieldFloat("radius", descr="X 方向の検索半径", default=1.0),
            field.FieldBool(
                "auto_smooth_width",
                descr="平滑化幅を自動計算",
                default=True,
            ),
            field.FieldInt(
                "smooth_points",
                descr="平滑化幅 (データ点数、奇数)",
                default=7,
                minval=3,
                maxval=101,
            ),
            field.FieldCombo(
                "polarity",
                descr="ピークの向き",
                items=("上向き", "下向き"),
                default="上向き",
            ),
        ]

    @staticmethod
    def _disable_menu_while_dialog_open():
        """ダイアログが閉じるまでピークピッカーメニューを無効化する。"""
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
                ("peak picker", "pick nearby peak", "ピークピッカー", "近傍ピークを検出")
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
                dialog.setWindowTitle("ピークピッカー v%s" % __version__)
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
        """指定したピークデータセットをプロッターが使っているか調べる。"""
        y_data = plotter.yData.val
        return plotter.xData.val == output_x and (
            y_data == output_y
            or y_data.startswith(output_y + "+")
            or y_data.startswith(output_y + "-")
        )

    @staticmethod
    def _marker_key_text(output_x, output_y):
        """出力データセット名から凡例ラベルを作る。"""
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
            return x_label.replace("_", " ")
        return (y_label or x_label).replace("_", " ")

    @staticmethod
    def _active_plugin_dialog():
        """開いているプラグインダイアログを返す。"""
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

        return dialog

    @staticmethod
    def _find_peak_index(x, y, clicked_x, radius, auto_smooth_width,
                         requested_smooth_points, polarity,
                         on_smoothing_width=None):
        """検索範囲内で最も近い顕著なピークのインデックスを返す。"""
        if x.ndim != 1 or y.ndim != 1 or x.size != y.size:
            raise toolsplugin.ToolsPluginException(
                "入力 X / Y データセットは 1D で、同じ長さである必要があります。"
            )
        if x.size < 3:
            raise toolsplugin.ToolsPluginException(
                "局所ピークの検出には、3 点以上のデータが必要です。"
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
        if polarity == "上向き":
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
            if polarity == "上向き":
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
                "X = %.6g ± %.6g の範囲に条件を満たす%sのピークがありません。"
                "検索半径を広げるか、平滑化幅を調整してください。"
                % (clicked_x, radius, polarity)
            )

        distance = np.abs(x[indices] - clicked_x)
        closest = indices[distance == distance.min()]
        return closest[
            np.argmax(smoothed[closest])
            if polarity == "上向き"
            else np.argmin(smoothed[closest])
        ]

    @staticmethod
    def _update_smoothing_width_control(plugin_dialog, smooth_points):
        """自動計算した平滑化幅をダイアログの数値欄に表示する。"""
        if plugin_dialog is None:
            return
        from veusz import qtall as qt

        control = plugin_dialog.findChild(qt.QSpinBox)
        if control is not None:
            control.setValue(smooth_points)

    @staticmethod
    def _resolve_output_pair(ifc, fields):
        """必須のピーク名から出力X / Yデータセット名を決める。"""
        output_name = fields["output_name"]
        output_x, output_y, existing = (
            PeakPicker._validate_output_dataset_names(
                ifc.document,
                output_name,
            )
        )
        has_existing_pair = PeakPicker._validate_resolved_output_pair(
            output_x, output_y, existing
        )
        return output_x, output_y, has_existing_pair

    @staticmethod
    def _validate_resolved_output_pair(output_x, output_y, existing):
        """既存データセットの組が揃っているか検証する。"""
        has_peak_x = output_x in existing
        has_peak_y = output_y in existing
        if has_peak_x != has_peak_y:
            raise toolsplugin.ToolsPluginException(
                "出力データセットの片方だけが存在します。不足するデータセットを"
                "追加するか、別の出力名を指定してください。"
            )
        return has_peak_x

    @staticmethod
    def _validate_output_dataset_names(document, output_name):
        """指定された1つの名前から出力データセット名を作成する。"""
        output_name = output_name.strip()
        if not output_name:
            raise toolsplugin.ToolsPluginException("ピーク名を入力してください。")
        if not all(char.isalnum() or char == "_" for char in output_name):
            raise toolsplugin.ToolsPluginException(
                "出力名に使える文字は英数字とアンダースコア (_) のみです。"
            )
        existing = set(document.data)
        output_base = "peak_" + output_name
        output_x = output_base + "_x"
        output_y = output_base + "_y"

        return output_x, output_y, existing

    @staticmethod
    def _toggle_output_point(ifc, output_x, output_y, has_existing_pair,
                             peak_x_value, peak_y_value):
        """座標を追加または削除した出力配列と削除の有無を返す。"""
        if has_existing_pair:
            old_x = np.asarray(ifc.GetData(output_x)[0], dtype=float)
            old_y = np.asarray(ifc.GetData(output_y)[0], dtype=float)
            if old_x.ndim != 1 or old_y.ndim != 1 or old_x.size != old_y.size:
                raise toolsplugin.ToolsPluginException(
                    "出力 X / Y データセットは 1D で、同じ長さである必要があります。"
                )
            matches = (old_x == peak_x_value) & (old_y == peak_y_value)
            if np.any(matches):
                return old_x[~matches], old_y[~matches], True
            return (
                np.append(old_x, peak_x_value),
                np.append(old_y, peak_y_value),
                False,
            )
        return (
            np.asarray([peak_x_value]),
            np.asarray([peak_y_value]),
            False,
        )

    @staticmethod
    def _prepare_marker_plotter(graph, axes_at_click, y_axis_path,
                                output_x, output_y, polarity,
                                offset_percent):
        """グラフにマーカー用プロッターが必要な場合、その設定を返す。"""
        if any(
            PeakPicker._uses_peak_output(node, output_x, output_y)
            for node in graph.WalkWidgets(widgettype="xy")
        ):
            return None
        if offset_percent < 0:
            raise toolsplugin.ToolsPluginException(
                "マーカーのオフセットは 0 以上にしてください。"
            )

        y_axis_widget = next(
            (axis for axis in axes_at_click if axis.path == y_axis_path), None
        )
        if y_axis_widget is None:
            raise toolsplugin.ToolsPluginException(
                "マーカーのオフセット計算に使う表示中の Y 軸範囲を取得できません。"
            )
        y_min, y_max = y_axis_widget.getPlottedRange()
        offset = abs(float(y_max) - float(y_min)) * offset_percent / 100.0
        if polarity == "下向き":
            offset = -offset
        marker_y_data = output_y
        if offset:
            marker_y_data = "%s%+.12g" % (output_y, offset)

        marker_shape = PeakPicker._unused_marker(graph)
        if marker_shape is None:
            raise toolsplugin.ToolsPluginException(
                "このグラフでは使用可能なマーカー形状がありません。"
            )
        return marker_shape, marker_y_data

    @staticmethod
    def _add_marker_plotter(graph, marker_settings, output_x, output_y,
                            x_axis, y_axis):
        """出力データセット用のマーカー専用プロッターを作成する。"""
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
                "ピークを検出する前に、入力 X / Y データセットを両方選択してください。"
            )
        missing = [name for name in (x_dataset, y_dataset)
                   if name not in ifc.document.data]
        if missing:
            raise toolsplugin.ToolsPluginException(
                "入力データセットが存在しません: %s。" % ", ".join(missing)
            )

        radius = float(fields["radius"])
        if radius < 0:
            raise toolsplugin.ToolsPluginException("検索半径は 0 以上にしてください。")

        plugin_dialog = self._active_plugin_dialog()
        output_x, output_y, _ = self._resolve_output_pair(
            ifc, fields
        )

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
                "このドキュメントを表示している Veusz ウィンドウが見つかりません。"
            )

        from veusz import widgets

        plot_window = windows[-1].plot
        if plugin_dialog is not None:
            plugin_dialog.setEnabled(False)
        try:
            while True:
                clicked_axes = plot_window.getClick()
                position = plot_window.grabpos
                scale = plot_window.painthelper.cgscale
                graph = plot_window.painthelper.pointInWidgetBounds(
                    position.x() / scale, position.y() / scale, widgets.Graph
                )
                if graph is None:
                    break
                try:
                    self._apply_click(
                        ifc, fields, plot_window, graph, clicked_axes, plugin_dialog,
                        output_x, output_y, x_dataset, y_dataset, radius,
                    )
                except toolsplugin.ToolsPluginException as exc:
                    from veusz import qtall as qt

                    qt.QMessageBox.warning(plugin_dialog, "ピークピッカー", str(exc))
                    continue
                # The outer tools operation suspends updates until it finishes.
                # Release it briefly so each picked marker can be rendered.
                ifc.document.enableUpdates()
                ifc.document.suspendUpdates()
        finally:
            if plugin_dialog is not None:
                plugin_dialog.setEnabled(True)

    def _apply_click(self, ifc, fields, plot_window, graph, clicked_axes,
                     plugin_dialog, output_x, output_y, x_dataset, y_dataset,
                     radius):
        axes_at_click = (
            plot_window.axesForPoint(plot_window.winpos)
            if plot_window.winpos is not None
            else {}
        )

        if plot_window.painthelper.cgscale != 1:
            from veusz import widgets

            clicked_axes = [
                (axis.path, axes_at_click[axis])
                for plotter in graph.children
                if isinstance(plotter, widgets.GenericPlotter)
                for axis in graph.getAxes(
                    (plotter.settings.xAxis, plotter.settings.yAxis)
                )
                if axis in axes_at_click
            ]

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
            raise toolsplugin.ToolsPluginException("水平軸のあるグラフ内をクリックしてください。")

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
            raise toolsplugin.ToolsPluginException("クリックされたグラフを特定できません。")

        has_existing_pair = self._validate_resolved_output_pair(
            output_x, output_y, ifc.document.data
        )
        peak_x, peak_y, removed = self._toggle_output_point(
            ifc,
            output_x,
            output_y,
            has_existing_pair,
            x[peak_index],
            y[peak_index],
        )
        marker_settings = None
        if not removed:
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
        if not removed:
            ifc.document._peak_picker_output_state = (output_x, output_y)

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
    """最後に追加したピーク座標を取り消す。"""

    menu = ("Analysis", "最後のピークを取り消す")
    name = "最後のピークを取り消す"
    author = ""
    description_short = "最後に追加したピークを取り消します"
    description_full = (
        "peak_x / peak_y データセットから最後の点を削除します。"
        "これらのデータセットを参照するマーカーも自動更新されます。"
    )
    has_parameters = False

    def __init__(self):
        self.fields = []

    def apply(self, ifc, fields):
        output_state = getattr(ifc.document, "_peak_picker_output_state", None)
        if output_state is None:
            output_x, output_y = "peak_x", "peak_y"
        else:
            output_x, output_y = output_state
        datasets = set(ifc.GetDatasets())
        if output_x not in datasets or output_y not in datasets:
            raise toolsplugin.ToolsPluginException(
                "取り消せるピーク出力データセットがありません。"
            )

        peak_x = np.asarray(ifc.GetData(output_x)[0], dtype=float)
        peak_y = np.asarray(ifc.GetData(output_y)[0], dtype=float)
        if peak_x.ndim != 1 or peak_y.ndim != 1 or peak_x.size != peak_y.size:
            raise toolsplugin.ToolsPluginException(
                "ピーク出力データセットは 1D で、同じ長さである必要があります。"
            )
        if peak_x.size == 0:
            raise toolsplugin.ToolsPluginException("取り消せるピークがありません。")

        remaining_x = peak_x[:-1]
        remaining_y = peak_y[:-1]
        ifc.SetData(output_x, remaining_x)
        ifc.SetData(output_y, remaining_y)


toolsplugin.toolspluginregistry.extend((PeakPicker, UndoPeakPick))
