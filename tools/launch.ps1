param([switch]$NoRebuild, [switch]$TestPack, [switch]$PrepareOnly, [switch]$Compat,
      [ValidateSet('core','palaces','endgame','bosses','world','gem','items','busy','movement','spells','barrel','fireballs','dark_caves','lock','edges','saria','ngplus','overworld','town_npcs','gear','arcade_hub','arcade_rooms','false_walls','clouds','superdungeon','bossrush','sages')][string]$CheckpointSet = 'core')
$ErrorActionPreference = 'Stop'
$taskRoot = Split-Path -Parent $PSScriptRoot
$totalSteps = if ($TestPack) { 4 } else { 3 }
$modeLabel = if ($Compat) { 'compat/MMC3' } else { 'main' }
$banner = if ($TestPack) { "=== Barba Edition Test Pack (set: $CheckpointSet, $modeLabel) ===" } else { "=== Barba Edition ($modeLabel) ===" }
Write-Output $banner

try {
    Write-Output "[1/$totalSteps] Resolving ROM..."
    if ($Compat) {
        $compatDir = Join-Path $taskRoot 'play\compat\nes'
        $numbered = Get-ChildItem -LiteralPath $compatDir -Filter 'barba-z2-compat-b*.nes' -ErrorAction SilentlyContinue |
            Where-Object { $_.BaseName -match '^barba-z2-compat-b(\d+)$' } |
            Sort-Object { [int][regex]::Match($_.BaseName, '^barba-z2-compat-b(\d+)$').Groups[1].Value } |
            Select-Object -Last 1
        $taskRom = if ($numbered) { $numbered.FullName } else { Join-Path $compatDir 'barba-z2-compat.nes' }
        $romAction = 'Found'
    } else {
        $taskRom = Join-Path $taskRoot 'build\barba.nes'
        if (!$NoRebuild -or !(Test-Path -LiteralPath $taskRom)) {
            Write-Output '      - Building build\barba.nes via tools\build.py...'
            & python (Join-Path $PSScriptRoot 'build.py')
            if ($LASTEXITCODE -ne 0) { throw 'ROM build failed; Mesen was not opened.' }
            $romAction = 'Built'
        } else {
            $romAction = 'Using existing'
        }
    }
    if (!(Test-Path -LiteralPath $taskRom)) { throw "ROM missing: $taskRom" }
    Write-Output "      [PASS] $romAction $(Split-Path -Leaf $taskRom) ($taskRom)"

    if ($TestPack) {
        Write-Output "[2/$totalSteps] Generating & validating save states ($CheckpointSet)..."
        if ($Compat) {
            & python (Join-Path $PSScriptRoot 'prepare_test_player.py') --set $CheckpointSet --rom $taskRom
        } else {
            & python (Join-Path $PSScriptRoot 'prepare_test_player.py') --set $CheckpointSet
        }
        if ($LASTEXITCODE -ne 0) { throw 'Test pack setup failed.' }
        $taskPack = Get-Content -Raw -LiteralPath (Join-Path $taskRoot 'build\test-pack\current.json') | ConvertFrom-Json
        $taskRom = $taskPack.rom
        $profileSub = if ($Compat) { "roar\$CheckpointSet" } else { $CheckpointSet }
        $taskMesen = Join-Path $taskRoot "build\mesen-scenarios\$profileSub\Mesen.exe"
        Write-Output "      [PASS] $($taskPack.states.Count) checkpoints ready ($profileSub)"
        Write-Output "[3/$totalSteps] Isolated Mesen test profile..."
        Write-Output "      [PASS] Profile configured (F1-F$($taskPack.states.Count) mapped at $taskMesen)"
    } else {
        Write-Output "[2/$totalSteps] Preparing Mesen play profile..."
        $null = & python (Join-Path $PSScriptRoot 'prepare_player.py')
        if ($LASTEXITCODE -ne 0) { throw 'Mesen setup failed.' }
        $taskMesen = Join-Path $taskRoot '.tools\mesen-play\Mesen.exe'
        Write-Output "      [PASS] Play profile ready ($taskMesen)"
    }

    if ($PrepareOnly) {
        Write-Output "[$totalSteps/$totalSteps] Launch Mesen..."
        Write-Output '      [SKIP] -PrepareOnly set; Mesen not opened.'
        Write-Output 'RESULT: PASS'
        return
    }

    Write-Output "[$totalSteps/$totalSteps] Launching Mesen..."
    Start-Process -FilePath $taskMesen -ArgumentList ('"' + $taskRom + '"') -WorkingDirectory (Split-Path -Parent $taskMesen) -WindowStyle Normal
    Write-Output "      [PASS] Opened $(Split-Path -Leaf $taskRom) in Mesen at 4x"
    Write-Output 'RESULT: PASS'
    Write-Output 'Controls: Arrows move, X jumps, Z fires, Enter is Start, Space is Select.'
    if ($TestPack) {
        Write-Output "Checkpoints ($CheckpointSet):"
        foreach ($state in $taskPack.states) { Write-Output ("  F{0}: {1} - {2}" -f $state.slot,$state.name,$state.instructions) }
    }
} catch {
    Write-Output "      [FAIL] $($_.Exception.Message)"
    Write-Output 'RESULT: FAIL'
    throw
}
