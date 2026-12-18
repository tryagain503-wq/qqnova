$ErrorActionPreference = "Stop"

$python = Get-Command python -ErrorAction Stop
$venvPython = Join-Path $PSScriptRoot ".venv\Scripts\python.exe"
$requirements = Join-Path $PSScriptRoot "requirements.txt"
$app = Join-Path $PSScriptRoot "local_hr_app.py"

if (-not $env:MARATHON_MYANMAR_ROOT) {
    $defaultRoot = Join-Path $env:USERPROFILE "Marathonmyanmar Dropbox\Zin Min Htet\Marathon Myanmar"
    if (Test-Path -LiteralPath (Join-Path $defaultRoot "CV")) {
        $env:MARATHON_MYANMAR_ROOT = $defaultRoot
    } else {
        $env:MARATHON_MYANMAR_ROOT = Read-Host "Enter the path to the Marathon Myanmar folder"
    }
}
if (-not (Test-Path -LiteralPath (Join-Path $env:MARATHON_MYANMAR_ROOT "CV"))) {
    throw "The selected folder does not contain a CV folder."
}

if (-not (Test-Path -LiteralPath $venvPython)) {
    & $python.Source -m venv (Join-Path $PSScriptRoot ".venv")
    if ($LASTEXITCODE -ne 0) { throw "Could not create the local Python environment." }
}

& $venvPython -m pip install -r $requirements
if ($LASTEXITCODE -ne 0) { throw "Could not install the app requirements." }

& $venvPython -m streamlit run $app --server.address 127.0.0.1
