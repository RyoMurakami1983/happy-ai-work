#requires -Version 7.2
# Only local, previously folded Codex metadata. Never invoke a launcher from state.
param([long]$FromEpoch, [long]$UntilEpoch, [switch]$Explicit)

$bounded = $PSBoundParameters.ContainsKey('FromEpoch') -or $PSBoundParameters.ContainsKey('UntilEpoch')

$ErrorActionPreference = 'Stop'

function Read-LocalFile([string]$Base, [string[]]$Parts) {
    $path = $Base
    foreach ($part in $Parts) {
        $path = Join-Path $path $part
        $file = Get-Item -Force -LiteralPath $path
        if ($file.Attributes -band [IO.FileAttributes]::ReparsePoint) { throw 'link' }
    }
    if ($file.Length -gt 16MB) { throw 'size' }
    [IO.File]::ReadAllText($path, [Text.UTF8Encoding]::new($false, $true))
}

function Read-Observation {
    if ($env:TE_DISABLE -in '1','yes','true','on' -or $env:GIT_DIR -or $env:GIT_WORK_TREE) { throw 'disabled' }
    if ($bounded -and ($FromEpoch -le 0 -or $UntilEpoch -le $FromEpoch)) { throw 'period' }
    $checkout = $PWD.Path
    $top = git rev-parse --show-toplevel 2>$null
    if ($LASTEXITCODE -or [IO.Path]::GetFullPath($top) -cne $checkout) { throw 'root' }
    if (!$Explicit) {
        $enabled = @(git config --local --no-includes --get-all happy-improvement.tokenEconomizer 2>$null)
        if ($LASTEXITCODE -or $enabled.Count -ne 1 -or $enabled[0] -cne 'true') { throw 'not enabled' }
    }
    $origin = @(git config --local --no-includes --get-all remote.origin.url 2>$null)
    if ($LASTEXITCODE -or $origin.Count -ne 1 -or
        $origin[0] -notmatch '^(?:https://github\.com/|git@github\.com:|ssh://git@github\.com/)([a-z0-9-]+/[\w.-]+?)(?:\.git)?/?$') { throw 'origin' }
    $label = $Matches[1].ToLowerInvariant()
    # Same storage convention as TokenEconomizer paths.py (layout 2).
    $slug = ($label.Split('/')[1] -replace '[^a-z0-9]+','-').Trim('-')
    if (!$slug) { $slug = 'repo' }
    $slug = $slug.Substring(0,[Math]::Min(40,$slug.Length))
    $canonical = [Text.Encoding]::UTF8.GetBytes("github.com/$label")
    $suffix = [Convert]::ToHexString([Security.Cryptography.SHA1]::HashData($canonical)).Substring(0,10).ToLowerInvariant()
    $key = "$slug-$suffix"
    $root = Join-Path $HOME '.tokeneconomizer'
    if ($env:TOKENECONOMIZER_HOME -and $env:TOKENECONOMIZER_HOME -cne $root) { throw 'custom home' }
    $index = Read-LocalFile $HOME @('.tokeneconomizer','index.json') | ConvertFrom-Json -AsHashtable -NoEnumerate
    if ($index -isnot [Collections.IDictionary] -or $index.layout -isnot [long] -or $index.layout -ne 2 -or
        $index.checkouts[$checkout]['key'] -isnot [string] -or
        $index.checkouts[$checkout]['key'] -cne $key) { throw 'checkout' }

    $ids = [Collections.Generic.HashSet[string]]::new([StringComparer]::OrdinalIgnoreCase)
    $count = $measured = $requests = $undated = 0
    $data = Read-LocalFile $root @('repos',$key,'codex','ledger.jsonl')
    foreach ($line in $data -split '\r?\n') {
        if (!$line.Trim()) { continue }
        $row = ConvertFrom-Json -InputObject $line -AsHashtable -NoEnumerate
        if ($row -isnot [Collections.IDictionary] -or $row.host -isnot [string] -or $row.host -cne 'codex' -or
            $row.kind -isnot [string]) { throw 'scope' }
        # Judge charges have no repo label. Never count them as sessions or requests.
        if ($row.kind -ceq 'overhead') { continue }
        if ($row.kind -cne 'session' -or $row.repo -isnot [string] -or $row.repo -cne $label) { throw 'scope' }
        $id = $row.session_id
        if ($id -isnot [string] -or !$id.Trim() -or $id.Trim() -cne $id -or !$ids.Add($id)) { throw 'session' }
        $end = $row.ended
        if ($null -eq $end) {
            # A quiet desktop session can be folded later without a SessionEnd.
            $fold = $row.folded_at
            if (!$row.Contains('ended') -or ($fold -isnot [long] -and $fold -isnot [double]) -or
                ![double]::IsFinite($fold) -or $fold -le 0) { throw 'timestamp' }
            $undated++
            if ($bounded) { continue }
        } else {
            if (($end -isnot [long] -and $end -isnot [double]) -or
                ![double]::IsFinite($end) -or $end -le 0) { throw 'timestamp' }
            if ($bounded -and ($end -lt $FromEpoch -or $end -ge $UntilEpoch)) { continue }
        }
        $count++
        if ($null -eq $row.requests -or $row.error) { continue }
        if ($row.requests -isnot [long] -or $row.requests -lt 0 -or $row.requests -gt [long]::MaxValue - $requests) { throw 'requests' }
        $measured++
        $requests += $row.requests
    }
    if (!$count -and !$undated) { throw 'empty' }
    if (!$measured) { $requests = $null }
    @{status='ok'; undated=$undated; sessions=$count; measured=$measured; missing=($count-$measured); requests=$requests}
}

try {
    Read-Observation | ConvertTo-Json -Compress
} catch {
    '{"status":"unavailable"}'
}
