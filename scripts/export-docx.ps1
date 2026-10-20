<#
Rigenera i file .docx dai file .md nella cartella docs/ e nella root del progetto (via pandoc).
Ogni .docx preesistente con lo stesso nome viene eliminato prima di rigenerarlo.
I .docx generati sono ignorati da git (.gitignore) - vanno rigenerati a mano dopo
ogni modifica ai .md, eseguendo questo script.

Uso (PowerShell):
    .\scripts\export-docx.ps1

Uso (cmd / prompt DOS):
    powershell -ExecutionPolicy Bypass -File scripts\export-docx.ps1
#>

$ErrorActionPreference = "Stop"
$root = Split-Path -Parent $PSScriptRoot
$docsDir = Join-Path $root "docs"

$pandocCmd = Get-Command pandoc -ErrorAction SilentlyContinue
if (-not $pandocCmd) {
    Write-Error "pandoc non trovato nel PATH. Installalo (es. 'winget install --id JohnMacFarlane.Pandoc') e riprova."
    exit 1
}

$searchDirs = @($docsDir, $root) | Where-Object { Test-Path $_ }
$mdFiles = Get-ChildItem -Path $searchDirs -Filter "*.md" -File
if ($mdFiles.Count -eq 0) {
    Write-Host "Nessun file .md trovato in $docsDir o $root."
    exit 0
}

foreach ($md in $mdFiles) {
    $targetDir = $md.DirectoryName
    $docx = Join-Path $targetDir ($md.BaseName + ".docx")

    if (Test-Path $docx) {
        Remove-Item $docx -Force
        Write-Host "Rimosso $(Split-Path -Leaf $docx)"
    }

    Write-Host "Conversione $($md.Name) -> $(Split-Path -Leaf $docx) ..."
    & $pandocCmd.Source $md.FullName -o $docx
    if ($LASTEXITCODE -ne 0) {
        Write-Error "pandoc ha restituito un errore per $($md.Name) (exit code $LASTEXITCODE)"
        exit $LASTEXITCODE
    }
}

Write-Host "Fatto: $($mdFiles.Count) file .docx generati con successo."
