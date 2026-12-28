# shell-hub: loaded by `hub sessions` in the PowerShell (5.1 or 7) of a session, after the user's profile.
# At each prompt it says the folder and the virtual environment, so that the session can be opened again there.
$global:HubSession = @{ Mark = $env:HUB_SESSION_MARK; Prompt = $function:prompt }
if ($env:HUB_SESSION_VENV) {
    $activate = Join-Path $env:HUB_SESSION_VENV 'Scripts\Activate.ps1'
    # Read, not run as a file: a policy may refuse script files. It needs its own path, which a block does not have.
    if (Test-Path -LiteralPath $activate) {
        try { . $activate } catch { Write-Warning "$activate : $_" }
        $global:HubSession.Prompt = $function:prompt
    }
}
if ($env:HUB_SESSION_FOLDER -and (Test-Path -LiteralPath $env:HUB_SESSION_FOLDER -PathType Container)) {
    Set-Location -LiteralPath $env:HUB_SESSION_FOLDER
}
Remove-Item Env:HUB_SESSION_MARK, Env:HUB_SESSION_SCRIPT, Env:HUB_SESSION_VENV, Env:HUB_SESSION_FOLDER -ErrorAction SilentlyContinue
Remove-Variable activate -ErrorAction SilentlyContinue

function global:prompt {
    $ok = $?
    $code = $global:LASTEXITCODE
    $report = ''
    try {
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
