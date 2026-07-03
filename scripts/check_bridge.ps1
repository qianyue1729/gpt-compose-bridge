# GPT-Compose Bridge structure self-check
$ErrorActionPreference = "Stop"
$root = Split-Path -Parent (Split-Path -Parent $MyInvocation.MyCommand.Path)
$fail = 0

function Require-File($relPath) {
    $full = Join-Path $root $relPath
    if (Test-Path $full) {
        Write-Host "[OK]   $relPath"
        return $true
    }
    Write-Host "[FAIL] $relPath (missing)"
    $script:fail++
    return $false
}

function Require-Content($relPath, $pattern, $label) {
    $full = Join-Path $root $relPath
    if (-not (Test-Path $full)) { return }
    $text = Get-Content $full -Raw
    if ($text -match $pattern) {
        Write-Host "[OK]   $relPath — $label"
    } else {
        Write-Host "[FAIL] $relPath — $label"
        $script:fail++
    }
}

Write-Host "GPT-Compose Bridge structure check"
Write-Host "Root: $root"
Write-Host ""

Write-Host "Required files:"
$null = Require-File ".cursor/rules/gpt-compose-bridge.mdc"
$null = Require-File ".cursor/skills/gpt-compose-bridge/SKILL.md"
$null = Require-File ".cursor/skills/gpt-compose-bridge/templates/GPT_HANDOFF.md"
$null = Require-File ".cursor/skills/gpt-compose-bridge/templates/GPT_REPLY_EXPECTED.md"
$null = Require-File ".cursor/skills/gpt-compose-bridge/templates/COMPOSE_RESULT.md"

Write-Host ""
Write-Host "Content checks:"
Require-Content ".cursor/rules/gpt-compose-bridge.mdc" "alwaysApply:\s*true" "alwaysApply: true"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "name:\s*gpt-compose-bridge" "SKILL name frontmatter"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "Mode A:" "Mode A defined"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "Mode B:" "Mode B defined"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "Mode C:" "Mode C defined"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "GPT_HANDOFF\.md" "GPT_HANDOFF template reference"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "GPT_REPLY_EXPECTED\.md" "GPT_REPLY_EXPECTED template reference"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "COMPOSE_RESULT\.md" "COMPOSE_RESULT template reference"

Write-Host ""
if ($fail -eq 0) {
    Write-Host "All checks passed."
    exit 0
} else {
    Write-Host "$fail check(s) failed."
    exit 1
}
