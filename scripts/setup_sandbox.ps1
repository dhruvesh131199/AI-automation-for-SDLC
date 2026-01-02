<#
This script creates a sandbox copy of the existing `testCSharpProject` (one level up from this repo)
and installs the sample prompts into both the original project and the sandbox.

Run from PowerShell while in the project (or just execute the script):
    cd 'C:\Users\talak\Desktop\DevAug360\kickstart\scripts'
    .\setup_sandbox.ps1

It will create `testCSharpProject-sandbox` next to the original and copy prompt files into a `prompts/` folder.
#>

$scriptsDir = Split-Path -Parent $MyInvocation.MyCommand.Definition
$kickstartDir = Split-Path -Parent $scriptsDir
$rootDir = Split-Path -Parent $kickstartDir

$orig = Join-Path $rootDir 'testCSharpProject'
$sandbox = Join-Path $rootDir 'testCSharpProject-sandbox'

Write-Host "Kickstart: $kickstartDir"
Write-Host "Root:     $rootDir"

if (-not (Test-Path $orig)) {
    Write-Warning "Original project not found at: $orig"
    Write-Warning "Please ensure testCSharpProject exists next to the kickstart folder."
    exit 1
}

if (Test-Path $sandbox) {
    Write-Host "Sandbox already exists at $sandbox — removing and recreating."
    Remove-Item -Recurse -Force $sandbox
}

Write-Host "Copying $orig to $sandbox (this may take a moment)..."
Copy-Item -Recurse -Force -Path $orig -Destination $sandbox

# Create prompts folders and copy prompts from kickstart/sample_prompts
$samplePrompts = Join-Path $kickstartDir 'sample_prompts'
$targetPromptsOrig = Join-Path $orig 'prompts'
$targetPromptsSandbox = Join-Path $sandbox 'prompts'

New-Item -ItemType Directory -Force -Path $targetPromptsOrig | Out-Null
New-Item -ItemType Directory -Force -Path $targetPromptsSandbox | Out-Null

Get-ChildItem -Path $samplePrompts -File | ForEach-Object {
    Copy-Item -Path $_.FullName -Destination $targetPromptsOrig -Force
    Copy-Item -Path $_.FullName -Destination $targetPromptsSandbox -Force
}

Write-Host "Sandbox and prompts prepared."
Write-Host "Original project: $orig"
Write-Host "Sandbox copy:     $sandbox"
Write-Host "Prompts installed into: $targetPromptsOrig and $targetPromptsSandbox"

Write-Host "To run a dry-run chunker against the sandbox, set TARGET_REPO_PATH to the sandbox path in PowerShell and run the chunker or start Streamlit with that env var."
