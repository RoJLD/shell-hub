# shell-hub for PowerShell (5.1 and 7).
# Load it from $PROFILE with:  Invoke-Expression (& hub shell-init pwsh | Out-String)
# Ctrl+G opens the picker; what is typed on the line is the search.
# The chosen command is placed on the line, never run.
function Invoke-HubPick {
    $line = $null
    $cursor = $null
    [Microsoft.PowerShell.PSConsoleReadLine]::GetBufferState([ref]$line, [ref]$cursor)
    $picked = & hub pick --shell pwsh "--query=$line"
    if ($LASTEXITCODE -eq 0 -and $picked) {
        [Microsoft.PowerShell.PSConsoleReadLine]::RevertLine()
        [Microsoft.PowerShell.PSConsoleReadLine]::Insert(($picked -join "`n"))
    }
    else {
        [Microsoft.PowerShell.PSConsoleReadLine]::InvokePrompt()
    }
}
Set-PSReadLineKeyHandler -Chord 'Ctrl+g' -BriefDescription 'HubPick' -Description 'Pick a shell-hub recipe' -ScriptBlock { Invoke-HubPick }
