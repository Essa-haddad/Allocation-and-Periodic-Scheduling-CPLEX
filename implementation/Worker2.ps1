param(
    [ValidateSet('verify','start','status','pause','resume','export')]
    [string]$Action = 'status',
    [string]$Python = 'python'
)
& $Python -B (Join-Path $PSScriptRoot 'campaign.py') $Action 2
exit $LASTEXITCODE
