# shell-hub for PowerShell (5.1 and 7).
# Load it from $PROFILE with:  Invoke-Expression (& hub shell-init pwsh | Out-String)
# Ctrl+G opens the picker; what is typed on the line is the search.
# The chosen command is placed on the line, never run.
function Invoke-HubPick {
    $line = $null
    $cursor = $null
    [Microsoft.PowerShell.PSConsoleReadLine]::GetBufferState([ref]$line, [ref]$cursor)
    # The line goes through the environment: Windows PowerShell 5.1 breaks an argument that holds double quotes.
    # hub writes UTF-8; without this a console on another code page garbles the accents of the command.
    $encoding = [Console]::OutputEncoding
    $query = $env:HUB_QUERY
    $picked = $null
    $code = 1
    try {
        [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
        $env:HUB_QUERY = $line
        $picked = & hub pick --shell pwsh
        $code = $LASTEXITCODE
    }
    finally {
        $env:HUB_QUERY = $query
        [Console]::OutputEncoding = $encoding
    }
    if ($code -eq 0 -and $picked) {
        [Microsoft.PowerShell.PSConsoleReadLine]::RevertLine()
        [Microsoft.PowerShell.PSConsoleReadLine]::Insert(($picked -join "`n"))
    }
    else {
        [Microsoft.PowerShell.PSConsoleReadLine]::InvokePrompt()
    }
}
Set-PSReadLineKeyHandler -Chord 'Ctrl+g' -BriefDescription 'HubPick' -Description 'Pick a shell-hub recipe' -ScriptBlock { Invoke-HubPick }
