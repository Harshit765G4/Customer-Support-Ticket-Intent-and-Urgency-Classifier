$ErrorActionPreference = 'Stop'

Write-Host 'Checking Node.js version...'
$nodeVersionText = (node --version).Trim()
$nodeVersion = [version]($nodeVersionText.TrimStart('v'))
if (-not (($nodeVersion.Major -eq 20 -and $nodeVersion -ge [version]'20.19.0') -or ($nodeVersion.Major -eq 22 -and $nodeVersion -ge [version]'22.12.0') -or $nodeVersion.Major -gt 22)) {
    throw "Vite 8 requires Node.js 20.19+ or 22.12+. Detected $nodeVersionText."
}

Push-Location (Join-Path $PSScriptRoot 'frontend')
try {
    if (-not (Test-Path '.env')) {
        Copy-Item '.env.example' '.env'
    }
    npm install
    npm run build
}
finally {
    Pop-Location
}

Write-Host 'Frontend dependencies installed and production build completed.'
