param(
    [Parameter(Mandatory = $true)]
    [ValidateSet('dk', 'duck', 'f13', 'feud', 'smb', 'snake', 'waldo', 'wheel')]
    [string]$Game,
    [ValidateSet('176', 'mmc3')]
    [string]$Mapper = '176',
    [switch]$NoRebuild,
    [switch]$PrepareOnly
)

$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$totalSteps = 3
Write-Output "=== Subgame Launcher: $Game ($Mapper) ==="

try {
    Write-Output "[1/$totalSteps] Resolving ROM..."
    $playDir = if ($Mapper -eq 'mmc3') { Join-Path $taskRoot "play\compat\nes" } else { Join-Path $taskRoot "play\nes" }
    $romStem = if ($Mapper -eq 'mmc3') { "$Game-compat" } else { "$Game" }
    if ($NoRebuild) {
        $pattern = '^' + [regex]::Escape($romStem) + '-b(\d+)$'
        $numbered = Get-ChildItem -LiteralPath $playDir -Filter "$romStem-b*.nes" -ErrorAction SilentlyContinue |
            Where-Object { $_.BaseName -match $pattern } |
            Sort-Object { [int][regex]::Match($_.BaseName, $pattern).Groups[1].Value } |
            Select-Object -Last 1
        $playRom = if ($numbered) { $numbered.FullName } else { Join-Path $playDir "$romStem.nes" }
    } else {
        $playRom = Join-Path $playDir "$romStem.nes"
    }
    $needBuild = !$NoRebuild -or !(Test-Path -LiteralPath $playRom)
    if ($Mapper -eq 'mmc3') {
        if ($needBuild) {
            Write-Output "      - Building $Game (MMC3) into $playDir..."
            $playRom = Join-Path $playDir "$romStem.nes"
            & python (Join-Path $PSScriptRoot 'build_mmc3.py') --game $Game --out-dir $playDir
            if ($LASTEXITCODE -ne 0) { throw "MMC3 subgame build failed for $Game; Mesen was not opened." }
            $buildNum = (& python -c "import sys; sys.path.insert(0, r'$PSScriptRoot'); import build_history; print(build_history.get_subgame_build_number(build_history.HISTORY_FILE, '$Game'))") | Select-Object -Last 1
            $numberedRom = Join-Path $playDir "$romStem-b$buildNum.nes"
            Get-ChildItem -LiteralPath $playDir -Filter "$romStem-b*.nes" -ErrorAction SilentlyContinue | Remove-Item -Force
            Move-Item -LiteralPath $playRom -Destination $numberedRom -Force
            $playRom = $numberedRom
            $bpsDir = Join-Path $taskRoot "play\compat\bps"
            $unnumberedBps = Join-Path $bpsDir "$romStem.bps"
            $numberedBps = Join-Path $bpsDir "$romStem-b$buildNum.bps"
            if (Test-Path -LiteralPath $unnumberedBps) {
                Get-ChildItem -LiteralPath $bpsDir -Filter "$romStem-b*.bps" -ErrorAction SilentlyContinue | Remove-Item -Force
                Move-Item -LiteralPath $unnumberedBps -Destination $numberedBps -Force
            }
            $romAction = 'Built'
        } else {
            $romAction = 'Using existing'
        }
        if (!(Test-Path -LiteralPath $playRom)) { throw "ROM missing: $playRom" }
    } else {
        switch ($Game) {
            'f13' {
                $buildScript = Join-Path $PSScriptRoot 'f13_build.py'
                $builtRom = Join-Path $taskRoot 'build\f13_barba.nes'
            }
            'waldo' {
                $buildScript = Join-Path $PSScriptRoot 'build_waldo.py'
                $builtRom = Join-Path $taskRoot 'build\waldo_barba.nes'
            }
            default {
                $buildScript = Join-Path $PSScriptRoot "pack_$Game.py"
                $builtRom = Join-Path $taskRoot "build\subgames\$Game.nes"
            }
        }

        if ($needBuild) {
            Write-Output "      - Building $Game via $(Split-Path -Leaf $buildScript)..."
            & python $buildScript
            if ($LASTEXITCODE -ne 0) { throw "Subgame build failed for $Game; Mesen was not opened." }
            $buildNum = (& python -c "import sys; sys.path.insert(0, r'$PSScriptRoot'); import build_history; print(build_history.get_subgame_build_number(build_history.HISTORY_FILE, '$Game'))") | Select-Object -Last 1
            $playRom = Join-Path $playDir "$romStem-b$buildNum.nes"
            if (!(Test-Path -LiteralPath $builtRom)) { throw "ROM missing: $builtRom" }
            New-Item -ItemType Directory -Force -Path $playDir | Out-Null
            Get-ChildItem -LiteralPath $playDir -Filter "$romStem-b*.nes" -ErrorAction SilentlyContinue | Remove-Item -Force
            Get-ChildItem -LiteralPath $playDir -Filter "$romStem.nes" -ErrorAction SilentlyContinue | Remove-Item -Force
            Copy-Item -LiteralPath $builtRom -Destination $playRom -Force
            $bpsDir = Join-Path $taskRoot "play\bps"
            New-Item -ItemType Directory -Force -Path $bpsDir | Out-Null
            Get-ChildItem -LiteralPath $bpsDir -Filter "$romStem-b*.bps" -ErrorAction SilentlyContinue | Remove-Item -Force
            Get-ChildItem -LiteralPath $bpsDir -Filter "$romStem.bps" -ErrorAction SilentlyContinue | Remove-Item -Force
            $bpsOut = Join-Path $bpsDir "$romStem-b$buildNum.bps"
            $bpsBaseName = if ($Game -eq 'snake') { 'z2' } else { $Game }
            & python -c "import pathlib, sys; sys.path.insert(0, r'$PSScriptRoot'); import bps; base = pathlib.Path(r'$taskRoot\roms\$bpsBaseName.nes').read_bytes(); target = pathlib.Path(r'$playRom').read_bytes(); pathlib.Path(r'$bpsOut').write_bytes(bps.encode(base, target))"
            if ($LASTEXITCODE -ne 0) { throw "BPS generation failed for $Game." }
            $romAction = 'Built'
        } else {
            if (!(Test-Path -LiteralPath $playRom)) { throw "ROM missing: $playRom" }
            $romAction = 'Using existing'
        }
    }
    Write-Output "      [PASS] $romAction $(Split-Path -Leaf $playRom) ($playRom)"

    Write-Output "[2/$totalSteps] Preparing Mesen play profile..."
    $taskMesen = (& python (Join-Path $PSScriptRoot 'prepare_player.py')) | Select-Object -Last 1
    if ($LASTEXITCODE -ne 0) { throw 'Mesen setup failed.' }
    Write-Output "      [PASS] Play profile ready ($taskMesen)"

    if ($PrepareOnly) {
        Write-Output "[$totalSteps/$totalSteps] Launch Mesen..."
        Write-Output "      [SKIP] -PrepareOnly set; $playRom prepared without opening Mesen."
        Write-Output 'RESULT: PASS'
        return
    }

    Write-Output "[$totalSteps/$totalSteps] Launching Mesen..."
    Start-Process -FilePath $taskMesen -ArgumentList ('"' + $playRom + '"') -WorkingDirectory (Split-Path -Parent $taskMesen) -WindowStyle Normal
    Write-Output "      [PASS] Opened $(Split-Path -Leaf $playRom) in Mesen"
    Write-Output 'RESULT: PASS'
} catch {
    Write-Output "      [FAIL] $($_.Exception.Message)"
    Write-Output 'RESULT: FAIL'
    throw
}
