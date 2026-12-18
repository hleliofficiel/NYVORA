# Tests for install.ps1's NyvoraHome/InstallDir separation guard (#124526).
#
# Run from a PowerShell prompt:
#
#   pwsh -NoProfile -ExecutionPolicy Bypass -File scripts/tests/test-install-ps1-store-guard.ps1
#
# Background: passing -NyvoraHome and -InstallDir as the same path (or a
# NyvoraHome nested inside -InstallDir) makes the pm tool store land at
# <InstallDir>\tools, INSIDE the checkout. Two failures follow: the
# repository stage's occupied-directory preflight refuses every retry after
# the first run populated the folder ("exists and is not a NYVORA git
# checkout"), and `git stash --include-untracked` would sweep the toolchain
# into the stash. The installer now refuses the combination up front, before
# any download, unless NYVORA_RUNTIME_DIR parks the store elsewhere.
#
# HOW THIS RUNS THE CODE: by executing install.ps1 as a real subprocess with
# crafted -NyvoraHome / -InstallDir arguments. -ShowResolvedPaths is a
# side-effect-free early exit that runs AFTER Initialize-ResolvedPaths, so
# the guard executes exactly as during an install. The refusal is a `throw`,
# which under -File exits the child non-zero before the JSON is printed; the
# accepted configurations print the resolved-path JSON with the requested
# paths intact. Nothing here parses install.ps1's source (AGENTS.md bans
# source-reading tests: they pass on broken code and fail on correct
# refactors).

$ErrorActionPreference = "Stop"
$repoRoot = Split-Path -Parent (Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path))
$installScript = Join-Path $repoRoot "scripts/install.ps1"

if (-not (Test-Path $installScript)) {
    throw "Could not locate install.ps1 at $installScript"
}

$failures = 0

function Assert-True {
    param([bool]$Condition, [Parameter(Mandatory = $true)][string]$Label)
    if (-not $Condition) {
        Write-Host "FAIL: $Label" -ForegroundColor Red
        $script:failures++
    } else {
        Write-Host "OK: $Label" -ForegroundColor Green
    }
}

# Run install.ps1 -ShowResolvedPaths with explicit -NyvoraHome/-InstallDir and
# capture (exit code, stdout, stderr). The call operator, not Start-Process:
# `&` inherits this process's environment on every host, and stderr is merged
# so Windows PowerShell 5.1's NativeCommandError records cannot fail the lane.
function Invoke-ResolvedPaths {
    param([string[]]$ExtraArgs = @())

    $psExe = (Get-Process -Id $PID).Path
    $outFile = [System.IO.Path]::GetTempFileName()
    $savedRuntimeDir = [Environment]::GetEnvironmentVariable('NYVORA_RUNTIME_DIR')
    $savedNyvoraHome = [Environment]::GetEnvironmentVariable('NYVORA_HOME')
    try {
        if ($null -eq $savedRuntimeDir) {
            Remove-Item Env:NYVORA_RUNTIME_DIR -ErrorAction SilentlyContinue
        } else {
            $env:NYVORA_RUNTIME_DIR = $savedRuntimeDir
        }
        if ($null -eq $savedNyvoraHome) {
            Remove-Item Env:NYVORA_HOME -ErrorAction SilentlyContinue
        } else {
            $env:NYVORA_HOME = $savedNyvoraHome
        }
        $callArgs = @('-NoProfile', '-ExecutionPolicy', 'Bypass', '-File', $installScript) + $ExtraArgs + @('-ShowResolvedPaths')
        $prevEAP = $ErrorActionPreference
        $ErrorActionPreference = 'Continue'
        $global:LASTEXITCODE = 0
        try {
            & $psExe @callArgs *> $outFile
        } finally {
            $ErrorActionPreference = $prevEAP
        }
        $exitCode = $LASTEXITCODE
        $raw = @(Get-Content -LiteralPath $outFile -ErrorAction SilentlyContinue)
        $stdout = ($raw | Where-Object { $_ -notlike '`[nyvora`]*' }) -join "`n"
        $stderr = ($raw | Where-Object { $_ -like '`[nyvora`]*' -or $_ -match 'NyvoraHome|install directory|tool store' }) -join "`n"
        # The host renders the thrown message wrapped at its console width (pwsh 7
        # behind a "     | " gutter, 5.1 even mid-word), so where a phrase breaks
        # depends on how long the temp paths in it are. Match messages against the
        # text with the gutters and all whitespace removed.
        $unwrapped = (($raw | ForEach-Object { $_ -replace '^\s*\|', '' }) -join '') -replace '\s', ''
        return @{ ExitCode = $exitCode; Stdout = $stdout; All = ($raw -join "`n"); Unwrapped = $unwrapped }
    } finally {
        if ($null -eq $savedRuntimeDir) {
            Remove-Item Env:NYVORA_RUNTIME_DIR -ErrorAction SilentlyContinue
        } else {
            $env:NYVORA_RUNTIME_DIR = $savedRuntimeDir
        }
        if ($null -eq $savedNyvoraHome) {
            Remove-Item Env:NYVORA_HOME -ErrorAction SilentlyContinue
        } else {
            $env:NYVORA_HOME = $savedNyvoraHome
        }
        Remove-Item -LiteralPath $outFile -Force -ErrorAction SilentlyContinue
    }
}

$base = Join-Path ([System.IO.Path]::GetTempPath()) ("nyvora-store-guard-" + [guid]::NewGuid())
$home1 = Join-Path $base 'home1'
$dir1 = Join-Path $base 'checkout1'
$insideHome = Join-Path $base 'checkout2'      # NyvoraHome nested inside InstallDir
$insideDir = Join-Path $base 'checkout2'       # the InstallDir that contains it

try {
    # 1. Same path for both: refused, before any download.
    $r = Invoke-ResolvedPaths @('-NyvoraHome', $home1, '-InstallDir', $home1)
    Assert-True ($r.ExitCode -ne 0) 'same NyvoraHome and InstallDir is refused (non-zero exit)'
    Assert-True ($r.Unwrapped -match ('tool store would land inside the checkout' -replace '\s', '')) 'refusal names the tool-store cause'

    # 2. NyvoraHome nested inside InstallDir: refused for the same reason.
    $r = Invoke-ResolvedPaths @('-NyvoraHome', $insideHome, '-InstallDir', $insideDir)
    Assert-True ($r.ExitCode -ne 0) 'NyvoraHome inside InstallDir is refused (non-zero exit)'

    # 3. Distinct paths: accepted, and the caller's paths survive verbatim.
    $r = Invoke-ResolvedPaths @('-NyvoraHome', $home1, '-InstallDir', $dir1)
    Assert-True ($r.ExitCode -eq 0) "distinct paths are accepted (exit $($r.ExitCode))"
    $paths = $null
    try { $paths = $r.Stdout | ConvertFrom-Json } catch { $paths = $null }
    Assert-True ($null -ne $paths) 'accepted run prints the resolved-path JSON'
    if ($paths) {
        Assert-True ("$($paths.nyvora_home)" -eq $home1) 'nyvora_home echoes the requested -NyvoraHome'
        Assert-True ("$($paths.install_dir)" -eq $dir1) 'install_dir echoes the requested -InstallDir'
    }

    # 4. NYVORA_RUNTIME_DIR outside the checkout lifts the refusal: the store
    #    no longer lands inside InstallDir, so the configuration is legitimate.
    $storeElsewhere = Join-Path $base 'store'
    $saved = $env:NYVORA_RUNTIME_DIR
    try {
        $env:NYVORA_RUNTIME_DIR = $storeElsewhere
        $r = Invoke-ResolvedPaths @('-NyvoraHome', $home1, '-InstallDir', $home1)
        Assert-True ($r.ExitCode -eq 0) "NYVORA_RUNTIME_DIR outside lifts the refusal (exit $($r.ExitCode))"
    } finally {
        if ($null -eq $saved) {
            Remove-Item Env:NYVORA_RUNTIME_DIR -ErrorAction SilentlyContinue
        } else {
            $env:NYVORA_RUNTIME_DIR = $saved
        }
    }

    # 5. Default derivation never trips the guard: InstallDir defaults to
    #    <NyvoraHome>\nyvora-agent, which is a child, not a parent.
    $r = Invoke-ResolvedPaths @('-NyvoraHome', $home1)
    Assert-True ($r.ExitCode -eq 0) "default -InstallDir under -NyvoraHome stays accepted (exit $($r.ExitCode))"
    $paths = $null
    try { $paths = $r.Stdout | ConvertFrom-Json } catch { $paths = $null }
    if ($paths) {
        Assert-True ("$($paths.install_dir)" -eq (Join-Path $home1 'nyvora-agent')) 'default install_dir derives under nyvora_home'
    }
} finally {
    Remove-Item -LiteralPath $base -Recurse -Force -ErrorAction SilentlyContinue
}

if ($failures -gt 0) {
    Write-Host "$failures assertion(s) failed." -ForegroundColor Red
    exit 1
}
Write-Host 'NyvoraHome/InstallDir separation guard tests passed.' -ForegroundColor Green
exit 0
