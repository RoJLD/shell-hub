# shell-hub: loaded by `hub sessions` in the PowerShell (5.1 or 7) of a session, after the user's profile.
# At each prompt it says the folder and the virtual environment, so that the session can be opened again there.
$global:HubSession = @{ Mark = $env:HUB_SESSION_MARK; Prompt = $function:prompt; ReadLine = $null; Runs = $false; Error = $null; Pause = [int]$env:HUB_SESSION_PAUSE }
if ($env:HUB_SESSION_VENV) {
    $activate = Join-Path $env:HUB_SESSION_VENV 'Scripts\Activate.ps1'
    # Read, not run as a file: a policy may refuse script files. It needs its own path, which a block does not have.
    if (Test-Path -LiteralPath $activate) {
        try { . $activate } catch { Write-Warning "$activate : $_" }
        $global:HubSession.Prompt = $function:prompt
    }
}
if ($env:HUB_SESSION_FOLDER) {
    # PowerShell says when it is gone.
    Set-Location -LiteralPath $env:HUB_SESSION_FOLDER
}
Remove-Item Env:HUB_SESSION_PAUSE, Env:HUB_SESSION_MARK, Env:HUB_SESSION_SCRIPT, Env:HUB_SESSION_VENV, Env:HUB_SESSION_FOLDER -ErrorAction SilentlyContinue
Remove-Variable activate -ErrorAction SilentlyContinue

function global:prompt {
    $ok = $?
    $code = $global:LASTEXITCODE
    $report = ''
    try {
        if ($global:HubSession.Runs) {
            $global:HubSession.Runs = $false
            # $? says that it failed, $LASTEXITCODE is that of the last program, maybe long ago. A new error that
            # does not speak of a program comes from PowerShell itself.
            $last = if ($global:Error.Count) { $global:Error[0] }
            $own = $last -and -not [object]::ReferenceEquals($last, $global:HubSession.Error) -and
                "$($last.FullyQualifiedErrorId)" -notmatch '^(NativeCommandError|ProgramExitedWithNonZeroCode)'
            $exit = if ($ok) { 0 } elseif ($code -and -not $own) { $code } else { 1 }
            # What the command wrote must be drawn first.
            if ($global:HubSession.Pause) { [Threading.Thread]::Sleep($global:HubSession.Pause) }
            [Console]::Write("$([char]27)]133;D;$exit;aid=$($global:HubSession.Mark)$([char]7)")
        }
        $folder = $executionContext.SessionState.Path.CurrentFileSystemLocation.ProviderPath
        $said = foreach ($text in $folder, "$env:VIRTUAL_ENV") {
            [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes($text))
        }
        $report = "$([char]27)]7733;$($global:HubSession.Mark);$($said -join ';')$([char]7)"
    }
    catch { }
    $global:LASTEXITCODE = $code
    # The prompt of the user may look at $?, which the lines above have set to true.
    if (-not $ok) { Write-Error 'hub' -ErrorAction Ignore }
    $drawn = & $global:HubSession.Prompt
    "$report$drawn"
}

# What was typed, said just before it runs.
if (-not $function:PSConsoleHostReadLine) { Import-Module PSReadLine -ErrorAction Ignore }
$global:HubSession.ReadLine = $function:PSConsoleHostReadLine
if ($global:HubSession.ReadLine) {
    function global:PSConsoleHostReadLine {
        $typed = & $global:HubSession.ReadLine
        try {
            if ("$typed".Trim()) {
                $global:HubSession.Error = if ($global:Error.Count) { $global:Error[0] }
                $global:HubSession.Runs = $true
                $text = [Convert]::ToBase64String([Text.Encoding]::UTF8.GetBytes("$typed"))
                if ($global:HubSession.Pause) { [Threading.Thread]::Sleep($global:HubSession.Pause) }
                [Console]::Write(("{0}]7734;{1};b;{2}{3}{0}]133;C;aid={1}{3}" -f
                    [char]27, $global:HubSession.Mark, $text, [char]7))
            }
        }
        catch { }
        $typed
    }
}
