# Veusz Peak Picker

**バージョン / Version: 1.0.0**

## 概要 / Overview

Veusz Peak Picker は、グラフ上のクリック位置の近くにある最大値または最小値を検出する Veusz プラグインです。検出したピークの X / Y 座標をデータセットに追加し、グラフ上にマーカーで表示できます。

Veusz Peak Picker is a Veusz plugin that finds a local maximum or minimum near a click on a graph. It appends the peak's X / Y coordinates to datasets and can mark the detected peak on the graph.

動作確認済み Veusz バージョン / Verified with Veusz: **4.2.1**

![Peak Picker example with detected Anatase and Rutile peaks marked on the TiO₂ XRD plot](screenshots/peak-picker-example.svg)

*TiO₂ XRD example: detected Anatase and Rutile peak positions are marked on the plot.*

![Peak Picker dialog](screenshots/peak-picker-dialog.png)

*Peak Picker dialog with its default settings.*

## 使い方 / Usage

`peak_picker.py` は Veusz の Tools プラグインです。**Tools → Analysis → Peak picker** を実行し、入力 X / Y データセットと検索半径を指定してから、グラフ上をクリックしてください。入力 X / Y のプルダウンには、`peak_` で始まらない数値の 1D データセットだけが表示されます。X / Y は同じ長さである必要があります。

`peak_picker.py` is a Veusz Tools plugin. Choose **Tools → Analysis → Peak picker**, select the input X and Y datasets, set the search radius, and click the graph. The input X and Y dropdowns list only numeric 1D datasets whose names do not start with `peak_`. X and Y must have the same length.

Peak Picker のダイアログが開いている間は、二重起動を防ぐため **Peak picker** メニューが無効になります。ダイアログを閉じると、メニューは再び有効になります。

While the Peak Picker dialog is open, the **Peak picker** menu item is disabled so you cannot open a second Peak Picker dialog. It becomes available again when you close the dialog.

プラグインは波形を平滑化し、推定ノイズレベルの 3 倍未満の突出度しかない候補を除外して、クリック位置に最も近いピークを選びます。同じ距離の候補が複数ある場合は、より高い最大値またはより深い最小値を選びます。日本語版ではピークの向きを「上向き / 下向き」から選べます。

The plugin smooths the trace and discards candidates with prominence below three times the estimated noise level. It then selects the qualifying peak closest to the click. If two or more candidates are equally close, it chooses the taller maximum or the deeper minimum. Choose **Maximum** or **Minimum** to set the peak polarity.

平滑化幅はデータ点数で指定する奇数です。幅を大きくするとノイズを除きやすくなり、小さくすると細いピークを保ちやすくなります。**Auto-calculate smoothing width** は既定でオンです。オンにすると、検索範囲内の有効データ点数の平方根を基に、3～31 点の奇数幅を自動計算します。この場合、手動の幅指定は使われません。

The smoothing width is an odd number of data points. Use a larger width to smooth out more noise, or a smaller width to preserve narrow peaks. **Auto-calculate smoothing width** is enabled by default. When enabled, the plugin estimates the width from the square root of the number of valid data points in the search interval, then adjusts it to an odd value between 3 and 31 points. The manual width setting is ignored while automatic calculation is enabled.

検索半径は、対数軸の場合も含め、X データの単位で指定します。両隣の点を持たない先頭と末尾のデータ点はピーク候補にしません。入力 X / Y のいずれかが未指定、クリック位置に水平軸座標がない、または検索範囲内に条件を満たすピークがない場合はエラーになります。

The search radius is measured in X data units, including when the X axis is logarithmic. The first and last data points are not considered because they do not have two neighbors. The plugin reports an error if either input dataset is blank, the click has no horizontal-axis coordinate, or no qualifying peak is found within the search radius.

## 出力データとマーカー / Output data and markers

検出した座標は指定した出力データセットに追加されます。出力欄には X / Y 別々ではなく、`NAME` のみを指定します。`NAME` に使えるのは英数字とアンダースコア (`_`) のみです。それ以外の文字を含む場合はエラーを表示して処理を中止します。出力データセット名は `peak_NAME_x` と `peak_NAME_y` になり、既存の対応するデータセットを選ぶとそこへ追記します。プルダウンには、既存の数値 1D データセットの組に対応する `NAME` が表示されます。出力名を空欄にした場合は、ダイアログ内で最初に Apply を押したときに、既存名と重ならないデータセットの組を作成します。同じダイアログで続けて Apply を押すと、その組に追記します。ダイアログを閉じて開き直すと、新しい組を作成します。

The detected coordinates are appended to the selected output datasets. Enter only `NAME` in the output field; it may contain only letters, numbers, and underscores (`_`). Other characters cause an error and stop processing. The plugin uses `peak_NAME_x` and `peak_NAME_y`. The dropdown lists `NAME` values for existing pairs of numeric 1D datasets. Selecting an existing name appends coordinates to that pair. If the output name is blank, the first **Apply** click creates a uniquely named pair that does not overwrite existing datasets. Further **Apply** clicks in the same dialog append to that pair. Closing and reopening the dialog starts a new pair.

指定または自動作成された出力データセットを参照するマーカー用プロッターがクリックしたグラフにない場合、自動色のマーカー専用 XY プロッターを追加します。プロッター名は `xy_` に出力 Y データセット名を続けた名前（例: `xy_peak_y`）になり、同名がある場合は末尾に番号を付けます。**Key text** には `NAME` のアンダースコアをスペースに置き換えた文字列を設定します。マーカー形状は、そのグラフの既存 XY プロッターで使われていない形状から選びます。新しく作成するマーカー用プロッターの Y data には、ピーク先端から表示中の Y 軸範囲の 5% 分だけオフセットを加えます。**Marker offset (% of Y-axis range)** で割合を変更でき、日本語版でピークの向きを「下向き」にしたときは反対向きにオフセットします。この設定は新しいマーカー用プロッターにのみ適用され、既存のプロッターには反映されません。

If the graph you clicked does not already contain a marker plotter that uses the selected or automatically created output datasets, the plugin adds a marker-only XY plotter using Veusz's automatic color. Its name is `xy_` followed by the output Y dataset name (for example, `xy_peak_y`); a number is appended if that name is already in use. **Key text** uses `NAME` with underscores replaced by spaces. It chooses a marker shape that no other XY plotter in that graph uses. The Y data for a newly created marker plotter is offset from the peak tip by 5% of the visible Y-axis range. Set **Marker offset (% of Y-axis range)** to change the percentage; the offset points in the opposite direction when Peak polarity is Minimum. This setting applies only to newly created marker plotters and does not change existing ones.

**Tools → Analysis → Undo last picked peak** を実行すると、直前に追加した点を最新の出力データセットの X / Y 両方から取り除けます。出力欄を空欄にして自動作成したデータセットの場合、最後の点を取り消すとデータセットとマーカー用プロッターも削除されます。

Choose **Tools → Analysis → Undo last picked peak** to remove the most recently added point from both datasets in the most recent output pair. If the pair was created automatically because the output fields were blank, undoing its final point also deletes both datasets and the marker plotter.

## インストールと動作確認 / Installation and verification

### 日本語

1. `peak_picker.py` または日本語版の `peak_picker_ja.py` を、Veusz から参照できる場所に保存します。あとで移動しないフォルダーを使ってください。
2. Veusz の **Preferences → Plugins** を開き、**Tools plugins** に使いたいファイルのパスを追加します。
3. プラグイン一覧に反映されない場合は Veusz を再起動します。メニューに **Tools → Analysis → Peak picker** が表示されれば登録できています。
4. 数値の 1D X / Y データセット（同じ長さ）を読み込み、XY プロッターでグラフに表示します。
5. **Tools → Analysis → Peak picker** を開き、入力 X / Y を選びます。出力欄に `NAME` を指定するか、空欄のままにして、グラフ上で検出したいピークの近くをクリックして **Apply** を押します。
6. データセット一覧に `peak_NAME_x` / `peak_NAME_y`（出力欄が空欄の場合、同名があれば番号付き）が作成され、クリックしたグラフにマーカーが表示されることを確認します。続けて Apply すると同じ出力データセットに点が追加されます。
7. **Tools → Analysis → Undo last picked peak** で最後の点を取り消せます。自動作成された出力ペアの最後の点を取り消すと、そのデータセットとマーカー用プロッターも削除されます。

### English

1. Save `peak_picker.py` or the Japanese version, `peak_picker_ja.py`, somewhere Veusz can access. Use a folder whose path will remain stable.
2. In Veusz, open **Preferences → Plugins** and add the path to the file you want to use under **Tools plugins**.
3. If it does not appear in the plugin list, restart Veusz. Registration is complete when **Tools → Analysis → Peak picker** appears in the menu.
4. Load numeric 1D X and Y datasets of equal length, then display them in a graph with an XY plotter.
5. Open **Tools → Analysis → Peak picker** and select the input X and Y datasets. Enter `NAME` in the output field, or leave it blank, then click near a peak in the graph and press **Apply**.
6. Confirm that `peak_NAME_x` and `peak_NAME_y` (or numbered variants when the output name was blank and those names already exist) appear in the dataset list and that a marker appears on the clicked graph. Further Apply clicks append points to the same output datasets.
7. Choose **Tools → Analysis → Undo last picked peak** to remove the last point. Undoing the final point in an automatically created output pair also deletes those datasets and their marker plotter.

## ライセンス / License

Copyright (C) 2026 Tomoya Konishi

このプロジェクトは GNU General Public License version 2 またはそれ以降のバージョン（GPL-2.0-or-later）の条件で配布します。ライセンス情報は [`LICENSE`](LICENSE) を参照してください。

This project is distributed under the GNU General Public License, version 2 or (at your option) any later version (GPL-2.0-or-later). See [`LICENSE`](LICENSE) for the license notice.
