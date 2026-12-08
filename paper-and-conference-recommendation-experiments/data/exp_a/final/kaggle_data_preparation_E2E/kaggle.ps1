param(
    [Parameter(Mandatory=$true)]
    [ValidateSet('Prepare','SyncCode','CreateInput','UpdateInput','Push','Status','Download','CreateResume','UpdateResume')]
    [string]$Action,
    [ValidateSet('Qwen4B','Qwen8B','Qwen14B','Llama8B','Gemma9B')][string]$Model,
    [string]$Message='E2E checkpoint update'
)
$ErrorActionPreference='Stop'
Set-StrictMode -Version Latest
$Root=$PSScriptRoot
$Final=Split-Path $Root -Parent
$Config=Get-Content (Join-Path $Root 'config.json') -Raw | ConvertFrom-Json
if (-not $Model) { $Model=$Config.selected_model }
if ($Model -notin @('Qwen4B','Qwen8B','Qwen14B','Llama8B','Gemma9B')) { throw 'Unknown selected_model in config.json.' }
if ($Config.gpu_workers -notin @(1,2)) { throw 'gpu_workers must be 1 or 2.' }
$Stage=Join-Path $Root 'staging'
$Data=Join-Path $Stage 'input-dataset'
$Kernel=Join-Path $Stage "kernels/$Model"
$Resume=Join-Path $Root 'resume_dataset'
$KernelId="$($Config.owner)/$($Config.kernel_slug_prefix)-$($Model.ToLowerInvariant())"
function Write-Json($Path,$Value) {
    $Parent=Split-Path $Path -Parent
    New-Item -ItemType Directory -Path $Parent -Force | Out-Null
    [System.IO.File]::WriteAllText($Path,($Value | ConvertTo-Json -Depth 40)+"`n",[System.Text.UTF8Encoding]::new($false))
}
function Invoke-Kaggle([string[]]$Arguments) {
    & kaggle @Arguments
    if ($LASTEXITCODE -ne 0) { throw "Kaggle command failed: $($Arguments -join ' ')" }
}
function Dataset-Metadata($Path,$Slug,$Title) {
    Write-Json (Join-Path $Path 'dataset-metadata.json') @{
        id="$($Config.owner)/$Slug"; title=$Title; licenses=@(@{name='other'})
    }
}
function Prepare-Kernel {
    New-Item -ItemType Directory -Path $Kernel -Force | Out-Null
    $Run=@{
        model=$Model; input_slug=$Config.input_slug; resume_slug=$Config.resume_slug
        use_resume=$Config.use_resume; session_seconds=$Config.session_seconds
        safety_seconds=$Config.safety_seconds; max_papers_per_session=$Config.max_papers_per_session
        gpu_workers=$Config.gpu_workers
    }
    $Json=$Run | ConvertTo-Json -Compress
    # JSON bool/null syntax is parsed by json.loads, never injected as Python literals.
    $Source=(Get-Content (Join-Path $Root 'kernel.py') -Raw).Replace('RUN_CONFIG = None',"RUN_CONFIG = json.loads('''$Json''')")
    [System.IO.File]::WriteAllText((Join-Path $Kernel 'kernel.py'),$Source,[System.Text.UTF8Encoding]::new($false))
    $Sources=@("$($Config.owner)/$($Config.input_slug)")
    if ($Config.use_resume) { $Sources+= "$($Config.owner)/$($Config.resume_slug)" }
    Write-Json (Join-Path $Kernel 'kernel-metadata.json') @{
        id=$KernelId; title="$($Config.kernel_slug_prefix)-$($Model.ToLowerInvariant())"; code_file='kernel.py'
        language='python'; kernel_type='script'; is_private=$true; enable_gpu=$true
        enable_internet=$true; machine_shape=$Config.machine_shape
        dataset_sources=$Sources; kernel_sources=@(); competition_sources=@(); model_sources=@()
    }
}
if ($Action -ne 'Prepare' -and $Config.owner -eq 'YOUR_KAGGLE_USERNAME') { throw 'Set owner in config.json first.' }
switch ($Action) {
    'Prepare' {
        foreach ($Name in @('queries/queries.jsonl','corpus/papers.jsonl')) {
            if (-not (Test-Path (Join-Path $Root "input/$Name"))) { throw "Missing input/$Name. Add both input files before Prepare." }
        }
        $Corpus=@{}
        foreach ($Name in @('corpus/papers.jsonl','queries/queries.jsonl')) {
            $Seen=@{}
            foreach ($Line in [System.IO.File]::ReadLines((Join-Path $Root "input/$Name"))) {
                if (-not $Line.Trim()) { continue }
                $Row=$Line | ConvertFrom-Json
                $Keys=@($Row.PSObject.Properties.Name | Sort-Object)
                if (($Keys -join ',') -ne 'abstract,paper_id,title') { throw "$Name must contain only paper_id/title/abstract." }
                if ($Row.paper_id -isnot [string] -or $Row.paper_id -cnotmatch '^P\d{6}$' -or $Seen.ContainsKey($Row.paper_id)) { throw "Invalid or duplicate ID in $Name" }
                foreach ($Field in @('title','abstract')) {
                    if ($Row.$Field -isnot [string] -or -not $Row.$Field.Trim()) { throw "Empty $Field for $($Row.paper_id)" }
                }
                $Seen[$Row.paper_id]=$true
                if ($Name -eq 'corpus/papers.jsonl') { $Corpus[$Row.paper_id]=$Row }
                elseif (-not $Corpus.ContainsKey($Row.paper_id) -or $Corpus[$Row.paper_id].title -cne $Row.title -or $Corpus[$Row.paper_id].abstract -cne $Row.abstract) { throw "Query source absent/differs: $($Row.paper_id)" }
            }
            if (-not $Seen.Count) { throw "Empty input: $Name" }
        }
        foreach ($Key in $Config.models) {
            foreach ($File in @('adapter_config.json','adapter_model.safetensors','training_metadata.json')) {
                if (-not (Test-Path (Join-Path $Final "adapter/$Key/$File"))) { throw "Missing adapter file: $Key/$File" }
            }
        }
        # Freeze a new stage; avoid accidentally mixing old and new artifacts.
        if (Test-Path (Join-Path $Data 'payload')) { throw 'Input staging exists. Preserve it; choose a new staging folder or remove it explicitly before preparing a new release.' }
        $Payload=Join-Path $Data 'payload'
        New-Item -ItemType Directory -Path $Payload -Force | Out-Null
        foreach ($Name in @('runtime','prompts','adapter')) {
            Copy-Item -LiteralPath (Join-Path $Final $Name) -Destination (Join-Path $Payload $Name) -Recurse -Force
        }
        foreach ($Name in @('config.json','requirements.txt')) {
            Copy-Item -LiteralPath (Join-Path $Final $Name) -Destination (Join-Path $Payload $Name)
        }
        foreach ($Name in @('pipeline.py','decoder.py','span_fix.py')) {
            Copy-Item -LiteralPath (Join-Path $Root $Name) -Destination (Join-Path $Payload $Name)
        }
        Copy-Item -LiteralPath (Join-Path $Root 'input/queries/queries.jsonl') -Destination (Join-Path $Payload 'queries.jsonl')
        Copy-Item -LiteralPath (Join-Path $Root 'input/corpus/papers.jsonl') -Destination (Join-Path $Payload 'papers.jsonl')
        Dataset-Metadata $Data $Config.input_slug 'Exp A E2E Input'
        Prepare-Kernel
        Write-Output "Prepared local dataset and $Model kernel. No upload performed."
    }
    'SyncCode' {
        $Payload=Join-Path $Data 'payload'
        if (-not (Test-Path $Payload)) { throw 'Run Prepare first.' }
        foreach ($Name in @('pipeline.py','decoder.py','span_fix.py')) {
            Copy-Item -LiteralPath (Join-Path $Root $Name) -Destination (Join-Path $Payload $Name) -Force
        }
        Prepare-Kernel
        Write-Output 'Updated staged runner/decoder only. Run UpdateInput and wait before Push.'
    }
    'CreateInput' { Invoke-Kaggle -Arguments @('datasets','create','-p',$Data,'--dir-mode','zip') }
    'UpdateInput' { Invoke-Kaggle -Arguments @('datasets','version','-p',$Data,'-m',$Message,'--dir-mode','zip') }
    'Push' {
        Prepare-Kernel
        Invoke-Kaggle -Arguments @('kernels','push','-p',$Kernel,'--accelerator',$Config.machine_shape)
    }
    'Status' { Invoke-Kaggle -Arguments @('kernels','status',$KernelId) }
    'Download' {
        # Deep worker/draft paths exceeded 260 characters with model + full GUID.
        # Model identity is already inside run_state/<model>; keep the local prefix short.
        $Target=Join-Path $Root ('downloads/'+[guid]::NewGuid().ToString('N').Substring(0,8))
        if(Test-Path $Target) { throw 'Download identifier collision; run Download again.' }
        New-Item -ItemType Directory -Path $Target -Force | Out-Null
        Invoke-Kaggle -Arguments @('kernels','output',$KernelId,'-p',$Target)
        $States=@(Get-ChildItem -LiteralPath $Target -Recurse -Filter 'run.json' | Where-Object { $_.Directory.Name -eq $Model })
        if ($States.Count -ne 1) { throw 'Expected one model run.json in output; nothing merged.' }
        $Source=$States[0].Directory.FullName
        $Dest=Join-Path $Resume "run_state/$Model"
        if (Test-Path (Join-Path $Dest 'run.json')) {
            $Old=Get-Content (Join-Path $Dest 'run.json') -Raw | ConvertFrom-Json
            $New=Get-Content (Join-Path $Source 'run.json') -Raw | ConvertFrom-Json
            if ($Old.signature -ne $New.signature) { throw 'Resume signature differs; downloaded backup preserved, merge refused.' }
        }
        New-Item -ItemType Directory -Path $Dest -Force | Out-Null
        # Merge records; preserve existing progress if an older output is downloaded.
        foreach ($File in Get-ChildItem -LiteralPath $Source -File -Recurse) {
            $Relative=$File.FullName.Substring($Source.Length+1)
            $Out=Join-Path $Dest $Relative
            if ($Relative -match '^(records|drafts)[\\/]') {
                if (Test-Path $Out) { continue }
            }
            New-Item -ItemType Directory -Path (Split-Path $Out -Parent) -Force | Out-Null
            Copy-Item -LiteralPath $File.FullName -Destination $Out -Force
        }
        Dataset-Metadata $Resume $Config.resume_slug 'Exp A E2E Resume'
        Write-Output "Saved output: $Target; merged checkpoint: $Dest. Publish resume dataset before next Push."
    }
    'CreateResume' { Invoke-Kaggle -Arguments @('datasets','create','-p',$Resume,'--dir-mode','zip') }
    'UpdateResume' { Invoke-Kaggle -Arguments @('datasets','version','-p',$Resume,'-m',$Message,'--dir-mode','zip') }
}
