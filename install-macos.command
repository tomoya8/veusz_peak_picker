#!/bin/bash
# Copyright (C) 2026 Tomoya Konishi
# SPDX-License-Identifier: GPL-2.0-or-later

set -eu

fail() {
    printf '%s\n' "$1" >&2
    if ! osascript - "$1" <<'APPLESCRIPT'
on run argv
    display alert "Peak Picker installer" message (item 1 of argv) as critical
end run
APPLESCRIPT
    then
        printf '%s\n' "Could not display the error dialog." >&2
    fi
    exit 1
}

if [[ -z "${HOME:-}" || "$HOME" != /* || ! -d "$HOME" ]]; then
    fail "ホームフォルダーを確認できません。 / Cannot determine the home folder."
fi

if ! source_dir=$(CDPATH= cd -- "$(dirname -- "$0")" && pwd -P); then
    fail "インストーラーの場所を確認できません。 / Cannot locate the installer."
fi

if ! language=$(osascript <<'APPLESCRIPT'
try
    set choice to button returned of (display dialog "インストールする言語を選んでください。 / Choose a language to install." with title "Peak Picker installer" buttons {"キャンセル / Cancel", "English", "日本語"} default button "日本語" cancel button "キャンセル / Cancel")
    return choice
on error number -128
    return "cancelled"
end try
APPLESCRIPT
); then
    fail "言語選択画面を表示できません。 / Could not show the language selection dialog."
fi

case "$language" in
    "日本語") plugin=peak_picker_ja.py ;;
    English) plugin=peak_picker.py ;;
    cancelled) exit 0 ;;
    *) fail "言語を選択できませんでした。 / No valid language was selected." ;;
esac

source_file="$source_dir/$plugin"
destination_dir="$HOME/Library/Application Support/Veusz/plugins"
destination="$destination_dir/$plugin"

if [[ ! -f "$source_file" ]]; then
    fail "プラグインが見つかりません: $source_file
インストーラーと両方のプラグインファイルを同じフォルダーに置いてください。

Plugin not found: $source_file
Keep the installer and both plugin files in the same folder."
fi

if ! mkdir -p "$destination_dir"; then
    fail "インストール先を作成できません: $destination_dir
Could not create the installation folder: $destination_dir"
fi

if [[ -L "$destination" || ( -e "$destination" && ! -f "$destination" ) ]]; then
    fail "インストール先が通常のファイルではありません: $destination
The destination is not a regular file: $destination"
fi

if [[ -f "$destination" && ! "$source_file" -ef "$destination" ]]; then
    if ! action=$(osascript - "$destination" <<'APPLESCRIPT'
on run argv
    try
        return button returned of (display dialog ("既存のファイルを置き換えますか？ / Replace the existing file?" & return & return & (item 1 of argv)) with title "Peak Picker installer" buttons {"キャンセル / Cancel", "置き換える / Replace"} default button "キャンセル / Cancel" cancel button "キャンセル / Cancel")
    on error number -128
        return "cancelled"
    end try
end run
APPLESCRIPT
    ); then
        fail "確認画面を表示できません。 / Could not show the confirmation dialog."
    fi
    case "$action" in
        "置き換える / Replace") ;;
        cancelled) exit 0 ;;
        *) fail "操作を確認できませんでした。 / No valid action was selected." ;;
    esac
fi

if [[ ! -f "$destination" || ! "$source_file" -ef "$destination" ]]; then
    if ! temp_file=$(mktemp "$destination_dir/.peak-picker.XXXXXXXX"); then
        fail "一時ファイルを作成できません。 / Could not create a temporary file."
    fi
    trap 'rm -f "$temp_file"' EXIT
    if ! cp "$source_file" "$temp_file" || ! chmod 644 "$temp_file" ||
       ! mv -f "$temp_file" "$destination"; then
        fail "プラグインをインストールできません: $destination
Could not install the plugin: $destination"
    fi
fi

if ! osascript - "$destination" <<'APPLESCRIPT'
on run argv
    set pluginPath to item 1 of argv
    set instructions to "インストールが完了しました。Veusz への登録は手動で行ってください。" & return & return & ¬
        "1. Veusz の Preferences → Plugins を開きます。" & return & ¬
        "2. Tools plugins に下記のファイルを追加します。" & return & ¬
        "3. 必要に応じて Veusz を再起動します。" & return & return & ¬
        "Installation complete. Register the plugin in Veusz:" & return & return & ¬
        "1. Open Preferences → Plugins." & return & ¬
        "2. Add the file below to Tools plugins." & return & ¬
        "3. Restart Veusz if needed." & return & return & pluginPath & return & return & ¬
        "ファイル選択画面では ⌘⇧G でパスを入力できます。" & return & ¬
        "In the file chooser, press ⌘⇧G to enter the path."
    set choice to button returned of (display dialog instructions with title "Peak Picker installer" buttons {"閉じる / Close", "パスをコピー / Copy path"} default button "閉じる / Close")
    if choice is "パスをコピー / Copy path" then
        set the clipboard to pluginPath
        display dialog (instructions & return & return & "パスをコピーしました。 / Path copied.") with title "Peak Picker installer" buttons {"閉じる / Close"} default button "閉じる / Close"
    end if
end run
APPLESCRIPT
then
    fail "登録方法を表示できません。プラグインのパス: $destination
Could not show registration instructions. Plugin path: $destination"
fi
