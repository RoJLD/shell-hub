# shell-hub: go to a folder, for PowerShell (5.1 and 7).
# Load it from $PROFILE with:  Invoke-Expression (& hub go --init pwsh | Out-String)
# Ctrl+O opens yazi here, or in the folder zoxide knows by the words typed on the line.
# The cd is placed on the line, never run.
function Invoke-HubGo {
    $line = $null
    $cursor = $null
    [Microsoft.PowerShell.PSConsoleReadLine]::GetBufferState([ref]$line, [ref]$cursor)
    # The line goes through the environment and the answer comes back in UTF-8, as for Ctrl+G.
    $encoding = [Console]::OutputEncoding
    $query = $env:HUB_QUERY
    $picked = $null
    $code = 1
    try {
        [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
        $env:HUB_QUERY = $line
        $picked = & hub go --shell pwsh
        $code = $LASTEXITCODE
    }
    finally {
        $env:HUB_QUERY = $query
        [Console]::OutputEncoding = $encoding
    }
    # Messages may have been written below the prompt: draw a new one where the cursor now is.
    try {
        [Microsoft.PowerShell.PSConsoleReadLine]::InvokePrompt($null, [Console]::CursorTop)
    }
    catch {
        [Microsoft.PowerShell.PSConsoleReadLine]::InvokePrompt()
    }
    if ($code -eq 0 -and $picked) {
        [Microsoft.PowerShell.PSConsoleReadLine]::RevertLine()
        [Microsoft.PowerShell.PSConsoleReadLine]::Insert(($picked -join "`n"))
    }
}
Set-PSReadLineKeyHandler -Chord 'Ctrl+o' -BriefDescription 'HubGo' -Description 'Go to a folder with yazi and zoxide' -ScriptBlock { Invoke-HubGo }
