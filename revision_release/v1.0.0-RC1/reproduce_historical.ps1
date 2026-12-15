$ErrorActionPreference='Stop'
$root=$PSScriptRoot
$replayRoot=Join-Path (Split-Path -Parent $root) ('r1a_attempt3_replay_'+[DateTime]::UtcNow.ToString('yyyyMMdd_HHmmss'))
if (Test-Path -LiteralPath $replayRoot) { throw 'Replay destination already exists' }
docker load -i (Join-Path $root 'images/attempt3-images.tar')
if ($LASTEXITCODE -ne 0) { throw 'Image load failed' }
New-Item -ItemType Directory -Path $replayRoot | Out-Null
foreach ($folder in @('src','tests','public','evaluator','upstream')) {
    Copy-Item -LiteralPath (Join-Path $root $folder) -Destination (Join-Path $replayRoot $folder) -Recurse
}
foreach ($file in @('CHECKER_SPECIFICATION.md','RECOVERY_PROTOCOL.md','EXECUTION_PLAN.md')) {
    Copy-Item -LiteralPath (Join-Path $root $file) -Destination $replayRoot
}
New-Item -ItemType Directory -Path (Join-Path $replayRoot 'evidence') | Out-Null
foreach ($file in @('bash-image-inspect.json','checker-image-inspect.json','upstream-tree.json')) {
    Copy-Item -LiteralPath (Join-Path $root "evidence/$file") -Destination (Join-Path $replayRoot 'evidence')
}
$driver='sha256:df98f09782e03787893fc873d1aef08ef10bda3fdeeac750f6b49a8f5dbf759a'
foreach ($gate in @('c1','c2')) {
    docker run --rm --network none --mount 'type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock' --mount "type=bind,source=$replayRoot,target=/work" $driver /work/src/checker_gates.py $gate
    if ($LASTEXITCODE -ne 0) { throw "Checker gate failed: $gate" }
}
$public=Join-Path $replayRoot 'public'
docker run --rm --network none --mount "type=bind,source=$public,target=/public" $driver /public/planner.py
if ($LASTEXITCODE -ne 0) { throw 'Public planner failed' }
foreach ($script in @('nominal_gate.py','recovery_run.py')) {
    docker run --rm --network none --mount 'type=bind,source=/var/run/docker.sock,target=/var/run/docker.sock' --mount "type=bind,source=$replayRoot,target=/work" $driver "/work/src/$script"
    if ($LASTEXITCODE -ne 0) { throw "Execution failed: $script" }
}
docker run --rm --network none --mount "type=bind,source=$replayRoot,target=/work" $driver /work/tests/audit_results.py
if ($LASTEXITCODE -ne 0) { throw 'Independent audit failed' }
$analysis=(Get-Content -Raw (Join-Path $root 'evidence/analysis-image-inspect.json') | ConvertFrom-Json)[0].Id
docker run --rm --network none --mount "type=bind,source=$replayRoot,target=/work" $analysis /work/src/analyze.py
if ($LASTEXITCODE -ne 0) { throw 'Analysis failed' }
"Fresh bounded execution complete: $replayRoot"
