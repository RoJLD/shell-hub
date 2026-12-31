# shell-hub: the folders in a pane beside, for PowerShell (5.1 and 7).
# Load it from $PROFILE with:  . "$HOME/.hub/shell/tree.ps1"
# Ctrl+T opens the pane, and closes it. It follows the folder you are in; Enter there places a cd or a path on an
# empty line, never run; when something is typed, Ctrl+T adds the path to it.
function Invoke-HubTree {
    $line = $null
    $cursor = $null
    [Microsoft.PowerShell.PSConsoleReadLine]::GetBufferState([ref]$line, [ref]$cursor)
    # The line goes through the environment and the answer comes back in UTF-8, as for Ctrl+G.
    $encoding = [Console]::OutputEncoding
    $query = $env:HUB_QUERY
    $text = $null
    $code = 1
    try {
        [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
        $env:HUB_QUERY = $line
        $text = & hub tree --shell pwsh --owner $PID
        $code = $LASTEXITCODE
    }
    finally {
        $env:HUB_QUERY = $query
        [Console]::OutputEncoding = $encoding
    }
    if ($code -ne 0) {
        # A message was written below the prompt: draw a new one where the cursor now is.
        try {
            [Microsoft.PowerShell.PSConsoleReadLine]::InvokePrompt($null, [Console]::CursorTop)
        }
        catch {
            [Microsoft.PowerShell.PSConsoleReadLine]::InvokePrompt()
        }
        return
    }
    if ($text) {
        [Microsoft.PowerShell.PSConsoleReadLine]::Insert($text)
        return
    }
    $hubHome = if ($env:HUB_HOME) { $env:HUB_HOME } elseif ($env:USERPROFILE) { "$env:USERPROFILE/.hub" } else { "$HOME/.hub" }
    $link = "$hubHome/tree/$PID"
    if ($global:HubTreeFollows -or -not [IO.Directory]::Exists($link)) { return }
    # PSReadLine raises this event when nothing is typed on the line, and never while a command runs. It raises it
    # without our data: what the action has to remember goes in a global variable.
    $global:HubTreeFollows = @{ Link = $link; At = '' }
    Register-EngineEvent -SourceIdentifier PowerShell.OnIdle -SupportEvent -Action {
        $told = $global:HubTreeFollows
        try {
            if (-not [IO.Directory]::Exists($told.Link)) {
                $global:HubTreeFollows = $null
                Unregister-Event -SubscriptionId $EventSubscriber.SubscriptionId -Force
                return
            }
            $at = (Get-Location -PSProvider FileSystem).ProviderPath
            if ($at -cne $told.At) {
                [IO.File]::WriteAllText("$($told.Link)/at", $at)
                $told.At = $at
            }
            # Elsewhere than on Windows, .NET holds this event back until the next key once a key has run a program:
            # the text would then come late, and in the way. Ctrl+T places it there.
            if ($env:OS -eq 'Windows_NT' -and [IO.File]::Exists("$($told.Link)/wanted")) {
                $wanted = [IO.File]::ReadAllLines("$($told.Link)/wanted")
                [IO.File]::Delete("$($told.Link)/wanted")
                [Microsoft.PowerShell.PSConsoleReadLine]::Insert($wanted[0])
            }
        }
        catch { }  # the pane was closing, or writing: the next time will do
    }
}
Set-PSReadLineKeyHandler -Chord 'Ctrl+t' -BriefDescription 'HubTree' -Description 'Show the folders in a pane beside' -ScriptBlock { Invoke-HubTree }
