# Copyright (C) 2026 Tomoya Konishi
# SPDX-License-Identifier: GPL-2.0-or-later

$ErrorActionPreference = 'Stop'

try {
    Add-Type -AssemblyName System.Windows.Forms
} catch {
    [Console]::Error.WriteLine("Could not load Windows Forms: $($_.Exception.Message)")
    exit 1
}

$title = 'Peak Picker installer'

try {
    $choice = [System.Windows.Forms.MessageBox]::Show(
        "インストールする言語を選んでください。`nはい: 日本語 / いいえ: English`n`nChoose a language to install.`nYes: Japanese / No: English",
        $title,
        [System.Windows.Forms.MessageBoxButtons]::YesNoCancel,
        [System.Windows.Forms.MessageBoxIcon]::Question,
        [System.Windows.Forms.MessageBoxDefaultButton]::Button3
    )
    switch ($choice) {
        ([System.Windows.Forms.DialogResult]::Yes) { $plugin = 'peak_picker_ja.py' }
        ([System.Windows.Forms.DialogResult]::No) { $plugin = 'peak_picker.py' }
        ([System.Windows.Forms.DialogResult]::Cancel) { exit 0 }
        default { throw 'No valid language was selected.' }
    }

    $source = Join-Path $PSScriptRoot $plugin
    if (-not (Test-Path -LiteralPath $source -PathType Leaf)) {
        throw "プラグインが見つかりません: $source`nインストーラーとプラグインファイルを同じフォルダーに置いてください。`n`nPlugin not found: $source`nKeep the installer and plugin files in the same folder."
    }

    $appData = [Environment]::GetEnvironmentVariable('APPDATA')
    if ([string]::IsNullOrWhiteSpace($appData) -or
        -not [System.IO.Path]::IsPathRooted($appData) -or
        -not (Test-Path -LiteralPath $appData -PathType Container)) {
        throw 'AppData フォルダーを確認できません。 / Cannot determine the AppData folder.'
    }

    $destinationDir = Join-Path $appData 'Veusz\plugins'
    $destination = Join-Path $destinationDir $plugin
    [void][System.IO.Directory]::CreateDirectory($destinationDir)

    $exists = Test-Path -LiteralPath $destination
    if ($exists) {
        $existing = Get-Item -LiteralPath $destination -Force
        if ($existing.PSIsContainer -or
            ($existing.Attributes -band [System.IO.FileAttributes]::ReparsePoint)) {
            throw "インストール先が通常のファイルではありません: $destination`nThe destination is not a regular file: $destination"
        }
    }

    $sameFile = [string]::Equals(
        [System.IO.Path]::GetFullPath($source),
        [System.IO.Path]::GetFullPath($destination),
        [System.StringComparison]::OrdinalIgnoreCase
    )
    if ($exists -and -not $sameFile) {
        $overwrite = [System.Windows.Forms.MessageBox]::Show(
            "既存のファイルを置き換えますか？`nReplace the existing file?`n`n$destination",
            $title,
            [System.Windows.Forms.MessageBoxButtons]::YesNo,
            [System.Windows.Forms.MessageBoxIcon]::Question,
            [System.Windows.Forms.MessageBoxDefaultButton]::Button2
        )
        if ($overwrite -ne [System.Windows.Forms.DialogResult]::Yes) {
            exit 0
        }
    }

    if (-not $sameFile) {
        $temporary = Join-Path $destinationDir ('.peak-picker-' + [guid]::NewGuid().ToString('N') + '.tmp')
        try {
            [System.IO.File]::Copy($source, $temporary)
            if ($exists) {
                # Preserve a null backup path instead of PowerShell's empty string.
                [System.IO.File]::Replace(
                    $temporary, $destination,
                    [System.Management.Automation.Language.NullString]::Value
                )
            } else {
                [System.IO.File]::Move($temporary, $destination)
            }
        } finally {
            if (Test-Path -LiteralPath $temporary) {
                Remove-Item -LiteralPath $temporary -Force
            }
        }
    }

    $instructions = @"
インストールが完了しました。Veusz への登録は手動で行ってください。

1. Veusz の Preferences → Plugins を開きます。
2. Tools plugins に下記のファイルを追加します。
3. 必要に応じて Veusz を再起動します。

Installation complete. Register the plugin in Veusz:

1. Open Preferences → Plugins.
2. Add the file below to Tools plugins.
3. Restart Veusz if needed.

$destination

パスをコピーしますか？ / Copy the path?
"@
    $copy = [System.Windows.Forms.MessageBox]::Show(
        $instructions,
        $title,
        [System.Windows.Forms.MessageBoxButtons]::YesNo,
        [System.Windows.Forms.MessageBoxIcon]::Information,
        [System.Windows.Forms.MessageBoxDefaultButton]::Button2
    )
    if ($copy -eq [System.Windows.Forms.DialogResult]::Yes) {
        try {
            [System.Windows.Forms.Clipboard]::SetText($destination)
            [void][System.Windows.Forms.MessageBox]::Show(
                'パスをコピーしました。 / Path copied.',
                $title
            )
        } catch {
            throw "インストールは完了しましたが、パスをコピーできませんでした: $destination`nInstallation succeeded, but the path could not be copied: $destination`n$($_.Exception.Message)"
        }
    }
} catch {
    $message = $_.Exception.Message
    [Console]::Error.WriteLine($message)
    [void][System.Windows.Forms.MessageBox]::Show(
        $message,
        $title,
        [System.Windows.Forms.MessageBoxButtons]::OK,
        [System.Windows.Forms.MessageBoxIcon]::Error
    )
    exit 1
}
