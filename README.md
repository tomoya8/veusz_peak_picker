# Veusz Peak Picker

**バージョン / Version: 1.4.0**

更新履歴 / Version history: [CHANGELOG.md](CHANGELOG.md)

## 概要 / Overview

Veusz Peak Picker は、グラフ上のクリック位置の近くにある極大値または極小値を検出する Veusz プラグインです。ピークを連続して選択し、X / Y 座標の追加・削除とマーカー表示ができます。

Veusz Peak Picker is a Veusz plugin that finds local maxima or minima near clicks on a graph. You can pick peaks in succession, add or remove their X / Y coordinates, and display markers on the graph.

動作確認済み Veusz バージョン / Verified with Veusz: **4.2.1**

![Peak Picker example with detected Anatase and Rutile peaks marked on the TiO₂ XRD plot](screenshots/peak-picker-example.svg)

*TiO₂ XRD example: detected Anatase and Rutile peak positions are marked on the plot.*

![Peak Picker dialog](screenshots/peak-picker-dialog.png)

*Peak Picker dialog with example inputs (captured in v1.2.0).*

## 使い方 / Usage

**Tools → Analysis → Peak picker**（日本語版は **ピークピッカー**）を開き、入力 X / Y データセット、ピーク名、検索半径を指定して **Apply** を押します。グラフ上のピーク付近を続けてクリックし、終了するときは描画領域内のグラフ外をクリックしてください。連続選択中はダイアログの設定を変更できません。

Choose **Tools → Analysis → Peak picker** (or **ピークピッカー** in the Japanese version), select the input X and Y datasets, enter a peak name, set the search radius, and press **Apply**. Click near each peak, then click outside the graph within the plot area to finish. Dialog settings cannot be changed during selection.

入力 X / Y のプルダウンには、`peak_` で始まらない数値の 1D データセットが表示されます。X / Y は同じ長さである必要があります。

The input X and Y dropdowns list numeric 1D datasets whose names do not start with `peak_`. X and Y must have the same length.

Peak Picker のダイアログが開いている間は、二重起動を防ぐため **Peak picker** メニューが無効になります。ダイアログを閉じると、メニューは再び有効になります。

While the Peak Picker dialog is open, the **Peak picker** menu item is disabled so you cannot open a second Peak Picker dialog. It becomes available again when you close the dialog.

プラグインは波形を平滑化し、推定ノイズレベルの 3 倍未満の突出度しかない候補を除外して、クリック位置に最も近いピークを選びます。同じ距離の候補が複数ある場合は、より高い最大値またはより深い最小値を選びます。日本語版ではピークの向きを「上向き / 下向き」から選べます。

The plugin smooths the trace and discards candidates with prominence below three times the estimated noise level. It then selects the qualifying peak closest to the click. If two or more candidates are equally close, it chooses the taller maximum or the deeper minimum. Choose **Maximum** or **Minimum** to set the peak polarity.

平滑化幅はデータ点数で指定する奇数です。幅を大きくするとノイズを除きやすくなり、小さくすると細いピークを保ちやすくなります。**Auto-calculate smoothing width** は既定でオンです。オンにすると、検索範囲内の有効データ点数の平方根を基に、3～31 点の奇数幅を自動計算します。この場合、手動の幅指定は使われません。

The smoothing width is an odd number of data points. Use a larger width to smooth out more noise, or a smaller width to preserve narrow peaks. **Auto-calculate smoothing width** is enabled by default. When enabled, the plugin estimates the width from the square root of the number of valid data points in the search interval, then adjusts it to an odd value between 3 and 31 points. The manual width setting is ignored while automatic calculation is enabled.

検索半径は、対数軸の場合も含め、X データの単位で指定します。両隣の点を持たない先頭と末尾のデータ点はピーク候補にしません。入力 X / Y のいずれかが未指定または存在しない場合は、選択を開始せずにエラーを表示します。クリック位置に水平軸座標がない場合や検索範囲内に条件を満たすピークがない場合は警告を表示し、その後も選択を続けられます。

The search radius is measured in X data units, including when the X axis is logarithmic. The first and last data points are not considered because they do not have two neighbors. The plugin reports an error before selection starts if either input dataset is blank or does not exist. If the click has no horizontal-axis coordinate or no qualifying peak is found within the search radius, a warning appears and selection continues.

## 出力データとマーカー / Output data and markers

ピーク名には新規または既存の `NAME` を指定します。必須項目で、英数字とアンダースコア (`_`) のみ使用できます。出力データセットは `peak_NAME_x` と `peak_NAME_y` の組です。新規の名前では最初のピークを検出したときにデータセットを作成し、既存の名前では検出した座標をその組に追加します。プルダウンには、同じ長さの数値 1D データセットの組に対応する既存の名前が表示されます。

Enter a new or existing peak name `NAME`. It is required and may contain only letters, numbers, and underscores (`_`). The output dataset pair is `peak_NAME_x` and `peak_NAME_y`. For a new name, the pair is created when the first peak is detected; an existing name adds detected coordinates to that pair. The dropdown lists existing names with matching pairs of numeric 1D datasets of equal length.

登録済みのピークを削除するには、同じピーク名と入力データ・検出設定を選び、そのピークをもう一度指定します。検出された X / Y 座標が完全に一致する点は、重複分を含めて両方の出力データセットから削除されます。最後の点を削除してもデータセットとマーカープロッターは残ります。別のピーク名のデータには影響しません。

To remove a registered peak, select the same peak name, input data, and detection settings, then pick that peak again. All points with exactly matching X and Y coordinates are removed from both output datasets, including duplicates. The datasets and marker plotter remain when the final point is removed. Other peak names are unaffected.

指定された出力データセットを参照するマーカー用プロッターがクリックしたグラフにない場合、自動色のマーカー専用 XY プロッターを追加します。プロッター名は `xy_` に出力 Y データセット名を続けた名前（例: `xy_peak_NAME_y`）になり、同名がある場合は末尾に番号を付けます。**Key text** には `NAME` のアンダースコアをスペースに置き換えた文字列を設定します。マーカー形状は、そのグラフの既存 XY プロッターで使われていない形状から選びます。新しく作成するマーカー用プロッターの Y data には、ピーク先端から表示中の Y 軸範囲の 5% 分だけオフセットを加えます。**Marker offset (% of Y-axis range)** で割合を変更でき、日本語版でピークの向きを「下向き」にしたときは反対向きにオフセットします。この設定は新しいマーカー用プロッターにのみ適用され、既存のプロッターには反映されません。

If the graph you clicked does not already contain a marker plotter that uses the selected output datasets, the plugin adds a marker-only XY plotter using Veusz's automatic color. Its name is `xy_` followed by the output Y dataset name (for example, `xy_peak_NAME_y`); a number is appended if that name is already in use. **Key text** uses `NAME` with underscores replaced by spaces. It chooses a marker shape that no other XY plotter in that graph uses. The Y data for a newly created marker plotter is offset from the peak tip by 5% of the visible Y-axis range. Set **Marker offset (% of Y-axis range)** to change the percentage; the offset points in the opposite direction when Peak polarity is Minimum. This setting applies only to newly created marker plotters and does not change existing ones.

**Tools → Analysis → Undo last picked peak**（日本語版は **最後のピークを取り消す**）を実行すると、最後に追加を行った出力データセットの X / Y 両方から末尾の点を取り除けます。最後の点を取り消しても、出力データセットとマーカー用プロッターは削除されません。

Choose **Tools → Analysis → Undo last picked peak** (or **最後のピークを取り消す** in the Japanese version) to remove the final point from both datasets in the last output pair used for an addition. Undoing the final point leaves the output datasets and marker plotter in place.

Veusz の通常の Undo では、1 回の **Apply** 中に行った追加・削除がまとめて取り消されます。

Veusz's standard Undo reverts all additions and removals from one **Apply** together.

## インストールと動作確認 / Installation and verification

### macOS インストーラー / macOS installer

GitHub の **Code → Download ZIP**、またはインストーラーを含むリリースの **Source code (zip)** をダウンロードして展開します。`install-macos.command` と `peak_picker.py` / `peak_picker_ja.py` が同じフォルダーにある状態で、`install-macos.command` をダブルクリックします。言語を選ぶと `~/Library/Application Support/Veusz/plugins/` にファイルをコピーします。既存のファイルは確認後にのみ置き換えます。

展開後に実行権限がない場合は、ターミナルでそのフォルダーに移動して `bash install-macos.command` を実行してください。macOS がダウンロードしたファイルの実行を制限する場合は、配布元を確認し、macOS の案内に従ってください。

インストーラーは Veusz の設定を変更しません。表示されるパスを **Preferences → Plugins → Tools plugins** に登録してください。ファイル選択画面では **⌘ + Shift + G** でパスを入力できます。必要に応じて Veusz を再起動します。

Download and extract the source from GitHub using **Code → Download ZIP**, or use **Source code (zip)** from a release that includes the installer. Double-click `install-macos.command`, keeping it in the same folder as `peak_picker.py` and `peak_picker_ja.py`. Choose a language to copy the plugin to `~/Library/Application Support/Veusz/plugins/`. An existing file is replaced only after confirmation.

If the extracted installer is not executable, open Terminal in that folder and run `bash install-macos.command`. If macOS restricts a downloaded file, verify its source and follow the macOS prompts.

The installer does not change Veusz settings. Register the displayed path under **Preferences → Plugins → Tools plugins**. In the file chooser, press **⌘ + Shift + G** to enter the path. Restart Veusz if needed.

### Windows インストーラー / Windows installer

GitHub の **Code → Download ZIP**、またはインストーラーを含むリリースの **Source code (zip)** をダウンロードして展開します。`install-windows.ps1` と `peak_picker.py` / `peak_picker_ja.py` を同じフォルダーに置き、`install-windows.ps1` を右クリックして **PowerShell で実行** を選びます。言語を選ぶと `%APPDATA%\Veusz\plugins\` にファイルをコピーします。既存のファイルは確認後にのみ置き換えます。

インストーラーは Veusz の設定を変更しません。表示されるパスを **Preferences → Plugins → Tools plugins** に登録し、必要に応じて Veusz を再起動してください。スクリプトが Windows の実行ポリシーや組織の設定によってブロックされる場合は、その設定に従うか、下記の手動インストールを利用してください。

Download and extract the source from GitHub using **Code → Download ZIP**, or use **Source code (zip)** from a release that includes the installer. Keep `install-windows.ps1` in the same folder as `peak_picker.py` and `peak_picker_ja.py`, then right-click it and select **Run with PowerShell**. Choose a language to copy the plugin to `%APPDATA%\Veusz\plugins\`. An existing file is replaced only after confirmation.

The installer does not change Veusz settings. Register the displayed path under **Preferences → Plugins → Tools plugins**, then restart Veusz if needed. If the script is blocked by the Windows execution policy or your organization's settings, follow those settings or use the manual installation below.

### 手動インストール / Manual installation

### 日本語

1. `peak_picker.py` または日本語版の `peak_picker_ja.py` を、Veusz から参照できる場所に保存します。あとで移動しないフォルダーを使ってください。
2. Veusz の **Preferences → Plugins** を開き、**Tools plugins** に使いたいファイルのパスを追加します。
3. プラグイン一覧に反映されない場合は Veusz を再起動します。メニューに **Tools → Analysis → Peak picker**（日本語版は **ピークピッカー**）が表示されれば登録できています。
4. 数値の 1D X / Y データセット（同じ長さ）を読み込み、XY プロッターでグラフに表示します。
5. **Tools → Analysis → Peak picker** を開き、入力 X / Y と必須のピーク名 `NAME` を指定して **Apply** を押します。グラフ上で検出したいピークの近くを続けてクリックし、最後に描画領域内のグラフ外をクリックします。
6. データセット一覧に `peak_NAME_x` / `peak_NAME_y` が作成され、クリックしたグラフにマーカーが表示されることを確認します。
7. **Tools → Analysis → Undo last picked peak** で最後の点を取り消せます。出力データセットとマーカー用プロッターは残ります。

### English

1. Save `peak_picker.py` or the Japanese version, `peak_picker_ja.py`, somewhere Veusz can access. Use a folder whose path will remain stable.
2. In Veusz, open **Preferences → Plugins** and add the path to the file you want to use under **Tools plugins**.
3. If it does not appear in the plugin list, restart Veusz. Registration is complete when **Tools → Analysis → Peak picker** (or **ピークピッカー** for the Japanese version) appears in the menu.
4. Load numeric 1D X and Y datasets of equal length, then display them in a graph with an XY plotter.
5. Open **Tools → Analysis → Peak picker**, select the input X and Y datasets, enter the required peak name `NAME`, and press **Apply**. Click near each peak, then click outside the graph within the plot area to finish.
6. Confirm that `peak_NAME_x` and `peak_NAME_y` appear in the dataset list and that markers appear on the clicked graph.
7. Choose **Tools → Analysis → Undo last picked peak** to remove the last point. The output datasets and marker plotter remain.

## ライセンス / License

Copyright (C) 2026 Tomoya Konishi

このプロジェクトは GNU General Public License version 2 またはそれ以降のバージョン（GPL-2.0-or-later）の条件で配布します。ライセンス情報は [`LICENSE`](LICENSE) を参照してください。

This project is distributed under the GNU General Public License, version 2 or (at your option) any later version (GPL-2.0-or-later). See [`LICENSE`](LICENSE) for the license notice.
