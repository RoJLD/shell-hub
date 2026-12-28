# shell-hub: what the button of `hub wave` and the Windows Terminal key of `hub keys` run in their new PowerShell.
# The picker opens at once; the chosen command is placed on the first line, never run.
& {
    # Once is enough: without this, Wave would open the picker again each time it restores this terminal.
    if (Get-Command wsh -ErrorAction SilentlyContinue) {
        & wsh setmeta -b this 'cmd:initscript.pwsh=null' 2>&1 | Out-Null
    }
    $encoding = [Console]::OutputEncoding
    $picked = $null
    $code = 1
    try {
        [Console]::OutputEncoding = New-Object System.Text.UTF8Encoding $false
        $picked = & hub pick --shell pwsh
        $code = $LASTEXITCODE
    }
    finally {
        [Console]::OutputEncoding = $encoding
    }
    if ($code -eq 0 -and $picked) {
        # There is no line to write on yet: PSReadLine calls this once it waits for the first key.
        # The action sees neither our variables nor a -MessageData: only a global one reaches it.
        $global:HubPicked = $picked -join "`n"
        Register-EngineEvent -SourceIdentifier PowerShell.OnIdle -MaxTriggerCount 1 -Action {
            [Microsoft.PowerShell.PSConsoleReadLine]::Insert([string]$global:HubPicked)
            Remove-Variable -Name HubPicked -Scope Global
        } | Out-Null
    }
}
