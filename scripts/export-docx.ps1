<#
Rigenera i file .docx dai file .md nella root del progetto (via pandoc).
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

$pandocCmd = Get-Command pandoc -ErrorAction SilentlyContinue
if (-not $pandocCmd) {
    Write-Error "pandoc non trovato nel PATH. Installalo (es. 'winget install --id JohnMacFarlane.Pandoc') e riprova."
    exit 1
}

$excluded = @("CLAUDE.md")  # file di configurazione per Claude Code, non documentazione da condividere
$mdFiles = Get-ChildItem -Path $root -Filter "*.md" -File | Where-Object { $excluded -notcontains $_.Name }
if ($mdFiles.Count -eq 0) {
    Write-Host "Nessun file .md trovato in $root."
    exit 0
}

foreach ($md in $mdFiles) {
    $docx = Join-Path $root ($md.BaseName + ".docx")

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

Write-Host "Fatto: $($mdFiles.Count) file .docx generati in $root."
