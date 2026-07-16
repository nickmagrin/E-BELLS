<#
Rigenera le immagini PNG (una per pagina/diagramma) da ogni file .drawio nella root
del progetto, usando l'export da riga di comando di draw.io Desktop.
Tutte le immagini generate in precedenza per lo stesso file .drawio vengono eliminate
prima di rigenerarle da zero.
Le immagini generate sono ignorate da git (.gitignore, pattern *.drawio.*.png).

Uso (PowerShell):
    .\scripts\export-drawio-images.ps1

Uso (cmd / prompt DOS):
    powershell -ExecutionPolicy Bypass -File scripts\export-drawio-images.ps1

Richiede draw.io Desktop (https://www.drawio.com/) installato. Se draw.io.exe non e'
nel PATH, viene cercato in "C:\Program Files\draw.io\draw.io.exe" - modificare la
variabile $fallbackDrawioExe più sotto se installato altrove.
#>

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$fallbackDrawioExe = "C:\Program Files\draw.io\draw.io.exe"

function ConvertTo-Slug([string]$Text) {
    $normalized = $Text.Normalize([Text.NormalizationForm]::FormD)
    $sb = New-Object System.Text.StringBuilder
    foreach ($ch in $normalized.ToCharArray()) {
        $cat = [Globalization.CharUnicodeInfo]::GetUnicodeCategory($ch)
        if ($cat -ne [Globalization.UnicodeCategory]::NonSpacingMark) {
            [void]$sb.Append($ch)
        }
    }
    $slug = $sb.ToString().ToLowerInvariant()
    $slug = $slug -replace '[^a-z0-9]+', '-'
    return $slug.Trim('-')
}

$drawioCmd = Get-Command draw.io -ErrorAction SilentlyContinue
if (-not $drawioCmd) { $drawioCmd = Get-Command drawio -ErrorAction SilentlyContinue }
$drawioExe = if ($drawioCmd) { $drawioCmd.Source } else { $fallbackDrawioExe }

if (-not (Test-Path $drawioExe)) {
    Write-Error "draw.io Desktop non trovato (provato il PATH e '$fallbackDrawioExe'). Installalo da https://www.drawio.com/ oppure correggi `$fallbackDrawioExe in questo script."
    exit 1
}

$drawioFiles = Get-ChildItem -Path $root -Filter "*.drawio" -File
if ($drawioFiles.Count -eq 0) {
    Write-Host "Nessun file .drawio trovato in $root."
    exit 0
}

foreach ($dio in $drawioFiles) {
    $baseName = $dio.BaseName

    Get-ChildItem -Path $root -Filter "$baseName.drawio.*.png" -File -ErrorAction SilentlyContinue |
        ForEach-Object {
            Remove-Item $_.FullName -Force
            Write-Host "Rimosso $($_.Name)"
        }

    [xml]$xml = Get-Content $dio.FullName -Raw
    $pages = @($xml.mxfile.diagram)
    if ($pages.Count -eq 0) {
        Write-Warning "$($dio.Name): nessuna pagina trovata, salto."
        continue
    }

    for ($i = 0; $i -lt $pages.Count; $i++) {
        $pageName = $pages[$i].name
        if ([string]::IsNullOrWhiteSpace($pageName)) { $pageName = "pagina$($i + 1)" }
        $slug = ConvertTo-Slug $pageName
        $outFile = Join-Path $root "$baseName.drawio.$slug.png"

        if (Test-Path $outFile) { Remove-Item $outFile -Force }

        Write-Host "Esporto pagina $($i + 1)/$($pages.Count) '$pageName' -> $(Split-Path -Leaf $outFile)"
        # draw.io Desktop e' un'app Electron a istanza singola: se e' gia' in esecuzione,
        # questa chiamata puo' non propagare un exit code utile pur riuscendo nell'export.
        # Il segnale attendibile di successo e' la presenza del file di output.
        & $drawioExe -x -f png -p $i -o $outFile $dio.FullName 2>&1 | Out-Null
        if (-not (Test-Path $outFile)) {
            Write-Error "draw.io non ha generato $(Split-Path -Leaf $outFile) per la pagina $($i + 1) di $($dio.Name). Se draw.io Desktop e' aperto, provalo a chiudere e rilanciare lo script."
            exit 1
        }
    }
}

Write-Host "Fatto."
