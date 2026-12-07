$ErrorActionPreference='Stop'
$TestRoot=Join-Path ([System.IO.Path]::GetTempPath()) ('e2e-cli-test-'+[guid]::NewGuid().ToString('N'))
New-Item -ItemType Directory -Path $TestRoot | Out-Null
foreach($Name in @('kaggle.ps1','kernel.py','config.json')) {
    Copy-Item -LiteralPath (Join-Path $PSScriptRoot $Name) -Destination (Join-Path $TestRoot $Name)
}
$Config=Get-Content (Join-Path $TestRoot 'config.json') -Raw | ConvertFrom-Json
$Config.owner='test-owner'
$Config.selected_model='Gemma9B'
$Config | ConvertTo-Json -Depth 10 | Set-Content (Join-Path $TestRoot 'config.json') -Encoding utf8
$global:E2ETestArguments=@()
function global:kaggle {
    $global:E2ETestArguments=@($args)
    if ($args[0] -eq 'kernels' -and $args[1] -eq 'output') {
        $Target=$args[([array]::IndexOf($args,'-p')+1)]
        $State=Join-Path $Target 'run_state/Gemma9B'
        New-Item -ItemType Directory -Path (Join-Path $State 'records') -Force | Out-Null
        '{"signature":"test-signature","model_key":"Gemma9B"}' | Set-Content (Join-Path $State 'run.json')
        '{}' | Set-Content (Join-Path $State 'records/P000001.json')
    }
    $global:LASTEXITCODE=0
}
try {
    & (Join-Path $TestRoot 'kaggle.ps1') -Action Push
    if (($global:E2ETestArguments -join ' ') -notmatch '^kernels push -p .+ --accelerator NvidiaTeslaT4$') { throw 'Push CLI argument forwarding failed' }
    $Metadata=Get-Content (Join-Path $TestRoot 'staging/kernels/Gemma9B/kernel-metadata.json') -Raw | ConvertFrom-Json
    if($Metadata.id -ne 'test-owner/exp-a-e2e-gemma9b') { throw 'selected_model was not used' }
    if(-not $Metadata.is_private -or $Metadata.dataset_sources.Count -ne 1) { throw 'Invalid metadata' }
    $Source=Get-Content (Join-Path $TestRoot 'staging/kernels/Gemma9B/kernel.py') -Raw
    if($Source -notmatch '"gpu_workers":2') { throw 'Two-worker configuration not passed to kernel' }
    $Payload=Join-Path $TestRoot 'staging/input-dataset/payload'
    New-Item -ItemType Directory -Path $Payload -Force | Out-Null
    'original input' | Set-Content (Join-Path $Payload 'papers.jsonl')
    foreach($Name in @('pipeline.py','decoder.py','span_fix.py')) {
        "test $Name" | Set-Content (Join-Path $TestRoot $Name)
    }
    & (Join-Path $TestRoot 'kaggle.ps1') -Action SyncCode
    foreach($Name in @('pipeline.py','decoder.py','span_fix.py')) {
        if((Get-FileHash (Join-Path $Payload $Name)).Hash -ne (Get-FileHash (Join-Path $TestRoot $Name)).Hash) { throw 'SyncCode copy failed' }
    }
    if((Get-Content (Join-Path $Payload 'papers.jsonl') -Raw).Trim() -ne 'original input') { throw 'SyncCode changed source input' }
    & (Join-Path $TestRoot 'kaggle.ps1') -Action Download
    $DownloadedTo=$global:E2ETestArguments[([array]::IndexOf($global:E2ETestArguments,'-p')+1)]
    if((Split-Path $DownloadedTo -Leaf).Length -gt 12) { throw 'Download folder identifier is too long for nested Windows draft paths' }
    if(-not(Test-Path (Join-Path $TestRoot 'resume_dataset/run_state/Gemma9B/records/P000001.json'))) { throw 'Download checkpoint merge failed' }
    if(-not(Test-Path (Join-Path $TestRoot 'resume_dataset/dataset-metadata.json'))) { throw 'Resume metadata missing after Download' }
    & (Join-Path $TestRoot 'kaggle.ps1') -Action Status -Model Qwen14B
    if (($global:E2ETestArguments -join ' ') -ne 'kernels status test-owner/exp-a-e2e-qwen14b') { throw 'Model override failed' }
    & (Join-Path $TestRoot 'kaggle.ps1') -Action CreateInput
    if (($global:E2ETestArguments -join ' ') -notmatch '^datasets create -p .+ --dir-mode zip$') { throw 'Dataset arguments failed' }
    $Blocked=$false
    try { & (Join-Path $TestRoot 'kaggle.ps1') -Action Prepare } catch {
        if($_.Exception.Message -notmatch 'Missing input/') { throw }
        $Blocked=$true
    }
    if(-not $Blocked) { throw 'Missing input guard failed' }
    Write-Output 'PASS: model, two workers, override, private metadata, CLI arguments, SyncCode, missing-input guard. No real Kaggle call.'
    Write-Output "Test artifacts: $TestRoot"
} finally {
    Remove-Item Function:\kaggle
    Remove-Variable E2ETestArguments -Scope Global
}
