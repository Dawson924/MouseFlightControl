<#
.SYNOPSIS
    清空 Python 项目中的 __pycache__ 目录（以及可选的散落 .pyc/.pyo 文件）。
.DESCRIPTION
    递归扫描目标目录，删除所有 __pycache__ 目录；默认跳过 .venv/venv/env 等虚拟环境目录。
    支持 -WhatIf 预览将要删除的内容。
.EXAMPLE
    .\clear-pycache.ps1
.EXAMPLE
    .\clear-pycache.ps1 -Path .\modules -IncludePyc
.EXAMPLE
    .\clear-pycache.ps1 -WhatIf
#>
[CmdletBinding(SupportsShouldProcess = $true)]
param(
    [string]$Path = $PSScriptRoot,
    [switch]$IncludeVenv,
    [switch]$IncludePyc
)

$ErrorActionPreference = 'Stop'

if (-not $Path) { $Path = (Get-Location).Path }
$root = (Resolve-Path -LiteralPath $Path).Path

$skipDirs = @('.venv', 'venv', 'env', '.tox', 'node_modules')
$removedDirs = 0
$removedFiles = 0

function Remove-PyCache {
    param([Parameter(Mandatory = $true)][string]$Directory)

    foreach ($item in Get-ChildItem -LiteralPath $Directory -Force -ErrorAction SilentlyContinue) {
        # 跳过符号链接/联接点，避免循环或误删外部目录
        if ($item.Attributes -band [System.IO.FileAttributes]::ReparsePoint) { continue }

        if ($item.PSIsContainer) {
            if (-not $IncludeVenv -and $skipDirs -contains $item.Name) { continue }

            if ($item.Name -eq '__pycache__') {
                if ($PSCmdlet.ShouldProcess($item.FullName, 'Remove __pycache__ directory')) {
                    try {
                        Remove-Item -LiteralPath $item.FullName -Recurse -Force -ErrorAction Stop
                        $script:removedDirs++
                        Write-Verbose "已删除 $($item.FullName)"
                    } catch {
                        Write-Warning "无法删除 $($item.FullName): $($_.Exception.Message)"
                    }
                }
                continue
            }

            Remove-PyCache -Directory $item.FullName
        } elseif ($IncludePyc -and $item.Extension -in @('.pyc', '.pyo')) {
            if ($PSCmdlet.ShouldProcess($item.FullName, 'Remove bytecode file')) {
                try {
                    Remove-Item -LiteralPath $item.FullName -Force -ErrorAction Stop
                    $script:removedFiles++
                    Write-Verbose "已删除 $($item.FullName)"
                } catch {
                    Write-Warning "无法删除 $($item.FullName): $($_.Exception.Message)"
                }
            }
        }
    }
}

Write-Host "清理目录: $root"
Remove-PyCache -Directory $root
Write-Host "完成：删除 $removedDirs 个 __pycache__ 目录，$removedFiles 个 .pyc/.pyo 文件。"
