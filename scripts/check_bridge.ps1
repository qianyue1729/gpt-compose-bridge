# GPT-Compose Bridge structure self-check (v1.3)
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

Write-Host "GPT-Compose Bridge structure check (v1.3)"
Write-Host "Root: $root"
Write-Host ""

Write-Host "Required files:"
$null = Require-File ".cursor/rules/gpt-compose-bridge.mdc"
$null = Require-File ".cursor/skills/gpt-compose-bridge/SKILL.md"
$null = Require-File ".cursor/skills/gpt-compose-bridge/templates/GPT_HANDOFF.md"
$null = Require-File ".cursor/skills/gpt-compose-bridge/templates/GPT_REPLY_EXPECTED.md"
$null = Require-File ".cursor/skills/gpt-compose-bridge/templates/COMPOSE_RESULT.md"
$null = Require-File "README.md"
$null = Require-File "scripts/check_bridge.ps1"

Write-Host ""
Write-Host "v1 core checks:"
Require-Content ".cursor/rules/gpt-compose-bridge.mdc" "alwaysApply:\s*true" "alwaysApply: true"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "name:\s*gpt-compose-bridge" "SKILL name frontmatter"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "Mode B:" "Mode B defined"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "Mode C:" "Mode C defined"

Write-Host ""
Write-Host "v1.2 Evidence + Anti-Anchoring checks:"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "Mode A1" "Mode A1 defined"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "Mode A2" "Mode A2 defined"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "Anti-Anchoring" "Anti-Anchoring rules"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/GPT_HANDOFF.md" "Not Yet Inspected" "Not Yet Inspected section"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/GPT_HANDOFF.md" "Unable To Collect" "Unable To Collect section"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/GPT_HANDOFF.md" "Compose Hypotheses" "Compose Hypotheses section"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/GPT_REPLY_EXPECTED.md" "Evidence Request" "Evidence Request mode"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/GPT_REPLY_EXPECTED.md" "Competing Diagnoses" "Competing Diagnoses section"
Require-Content "README.md" "v1\.2" "v1.2 documented in README"

Write-Host ""
Write-Host "v1.2 Relay-Safe checks:"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "Relay-Safe Copy/Paste" "Relay-Safe rules in SKILL"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/GPT_HANDOFF.md" "COMPOSE_TO_GPT" "COMPOSE_TO_GPT header"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/GPT_HANDOFF.md" "Copy/Paste Boundary" "Copy/Paste Boundary in HANDOFF"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/GPT_REPLY_EXPECTED.md" "GPT_TO_COMPOSE" "GPT_TO_COMPOSE header"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/GPT_REPLY_EXPECTED.md" "Copy/Paste Boundary" "Copy/Paste Boundary in REPLY"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/COMPOSE_RESULT.md" "COMPOSE_RESULT" "COMPOSE_RESULT header"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/COMPOSE_RESULT.md" "Copy/Paste Boundary" "Copy/Paste Boundary in RESULT"
Require-Content "README.md" "Relay-Safe Copy/Paste" "Relay workflow in README"

Write-Host ""
Write-Host "v1.3 Guided Execution checks:"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "Session Header" "Session Header in SKILL"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "Guided Micro-Step Execution" "Guided Execution rules"
Require-Content ".cursor/skills/gpt-compose-bridge/SKILL.md" "Pre-Relay Self-Check" "Pre-Relay Self-Check"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/GPT_HANDOFF.md" "Session Header" "Session Header in HANDOFF"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/GPT_REPLY_EXPECTED.md" "Session Header" "Session Header in REPLY"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/GPT_REPLY_EXPECTED.md" "micro-steps" "Micro-step plan format"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/COMPOSE_RESULT.md" "Per-Step Execution" "Per-step table in RESULT"
Require-Content ".cursor/skills/gpt-compose-bridge/templates/COMPOSE_RESULT.md" "Session Header" "Session Header in RESULT"
Require-Content "README.md" "v1\.3" "v1.3 documented in README"

Write-Host ""
if ($fail -eq 0) {
    Write-Host "All checks passed."
    exit 0
} else {
    Write-Host "$fail check(s) failed."
    exit 1
}
