#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""从浏览器 localStorage 中获取 tmeHeaderToken（跨平台）
macOS: 使用 AppleScript 操控 Chrome/Safari/Edge
Windows: 使用 PowerShell + COM 对象操控浏览器，或 Edge CDP
Linux: 提示用户手动操作
用法: python get_token_from_browser.py
"""
import sys
import platform
import subprocess
import json


def get_token_macos_chrome():
    """macOS: 通过 AppleScript 从 Chrome 获取 Token"""
    script = '''
    tell application "Google Chrome"
      if (count of windows) > 0 then
        repeat with w in windows
          repeat with t in tabs of w
            if URL of t contains "ypre.tencentmusic.com" then
              set tokenResult to execute t javascript "localStorage.getItem('tmeHeaderToken')"
              if tokenResult is not "" and tokenResult is not "null" then
                return tokenResult
              end if
            end if
          end repeat
        end repeat
      end if
      return ""
    end tell
    '''
    try:
        result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=10)
        token = result.stdout.strip()
        if token and token != "" and token != "null":
            return token
    except Exception:
        pass
    return None


def get_token_macos_edge():
    """macOS: 通过 AppleScript 从 Edge 获取 Token"""
    script = '''
    tell application "Microsoft Edge"
      if (count of windows) > 0 then
        repeat with w in windows
          repeat with t in tabs of w
            if URL of t contains "ypre.tencentmusic.com" then
              set tokenResult to execute t javascript "localStorage.getItem('tmeHeaderToken')"
              if tokenResult is not "" and tokenResult is not "null" then
                return tokenResult
              end if
            end if
          end repeat
        end repeat
      end if
      return ""
    end tell
    '''
    try:
        result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=10)
        token = result.stdout.strip()
        if token and token != "" and token != "null":
            return token
    except Exception:
        pass
    return None


def get_token_macos_safari():
    """macOS: 通过 AppleScript 从 Safari 获取 Token"""
    script = '''
    tell application "Safari"
      if (count of windows) > 0 then
        repeat with w in windows
          repeat with t in tabs of w
            if URL of t contains "ypre.tencentmusic.com" then
              set tokenResult to do JavaScript "localStorage.getItem('tmeHeaderToken')" in t
              if tokenResult is not "" and tokenResult is not "null" then
                return tokenResult
              end if
            end if
          end repeat
        end repeat
      end if
      return ""
    end tell
    '''
    try:
        result = subprocess.run(["osascript", "-e", script], capture_output=True, text=True, timeout=10)
        token = result.stdout.strip()
        if token and token != "" and token != "null":
            return token
    except Exception:
        pass
    return None


def get_token_windows_edge_cdp():
    """Windows: 通过 Edge/Chrome DevTools Protocol (CDP) 获取 Token
    前提：浏览器需以 --remote-debugging-port=9222 启动
    """
    import urllib.request
    ports = [9222, 9229]
    for port in ports:
        try:
            # 获取所有 Tab
            req = urllib.request.Request(f"http://127.0.0.1:{port}/json")
            with urllib.request.urlopen(req, timeout=3) as resp:
                tabs = json.loads(resp.read().decode("utf-8"))

            for tab in tabs:
                if "ypre.tencentmusic.com" in tab.get("url", ""):
                    ws_url = tab.get("webSocketDebuggerUrl")
                    if ws_url:
                        # 用 CDP 的 HTTP endpoint 执行 JS
                        tab_id = tab.get("id")
                        eval_url = f"http://127.0.0.1:{port}/json/evaluate?id={tab_id}"
                        # 使用更简单的方法：直接通过 HTTP 接口
                        js_code = "localStorage.getItem('tmeHeaderToken')"
                        payload = json.dumps({
                            "expression": js_code,
                            "returnByValue": True
                        }).encode("utf-8")
                        eval_req = urllib.request.Request(
                            f"http://127.0.0.1:{port}/json",
                            method="GET"
                        )
                        # CDP HTTP 接口有限，这里使用 PowerShell 备用方案
                        break
        except Exception:
            continue
    return None


def get_token_windows_powershell():
    """Windows: 通过 PowerShell 脚本获取浏览器 localStorage Token
    使用 PowerShell 调用 COM 对象操控 Internet Explorer / Edge
    """
    # 方案1：尝试通过 PowerShell 读取 Edge 的 LevelDB 数据（localStorage 存储文件）
    ps_script = r'''
$ErrorActionPreference = "SilentlyContinue"

# 尝试常见的 Chromium 浏览器 LocalStorage 路径
$paths = @(
    "$env:LOCALAPPDATA\Google\Chrome\User Data\Default\Local Storage\leveldb",
    "$env:LOCALAPPDATA\Microsoft\Edge\User Data\Default\Local Storage\leveldb"
)

foreach ($path in $paths) {
    if (Test-Path $path) {
        $files = Get-ChildItem -Path $path -Filter "*.log" -ErrorAction SilentlyContinue
        foreach ($file in $files) {
            $content = [System.IO.File]::ReadAllText($file.FullName, [System.Text.Encoding]::UTF8)
            if ($content -match "tmeHeaderToken") {
                # 尝试提取 Token 值（localStorage 的 LevelDB 格式中 Token 紧跟 key 后面）
                $matches_found = [regex]::Matches($content, 'tmeHeaderToken.{0,5}(.{20,500}?)[\x00-\x1f]')
                if ($matches_found.Count -gt 0) {
                    $token = $matches_found[$matches_found.Count - 1].Groups[1].Value
                    # 清理 Token（去掉不可见字符）
                    $token = $token -replace '[\x00-\x1f\x7f-\x9f]', ''
                    if ($token.Length -gt 10) {
                        Write-Output $token
                        exit 0
                    }
                }
            }
        }
    }
}

# 如果 LevelDB 方式失败，也尝试 .ldb 文件
foreach ($path in $paths) {
    if (Test-Path $path) {
        $files = Get-ChildItem -Path $path -Filter "*.ldb" -ErrorAction SilentlyContinue
        foreach ($file in $files) {
            $content = [System.IO.File]::ReadAllText($file.FullName, [System.Text.Encoding]::UTF8)
            if ($content -match "tmeHeaderToken") {
                $matches_found = [regex]::Matches($content, 'tmeHeaderToken.{0,5}(.{20,500}?)[\x00-\x1f]')
                if ($matches_found.Count -gt 0) {
                    $token = $matches_found[$matches_found.Count - 1].Groups[1].Value
                    $token = $token -replace '[\x00-\x1f\x7f-\x9f]', ''
                    if ($token.Length -gt 10) {
                        Write-Output $token
                        exit 0
                    }
                }
            }
        }
    }
}

Write-Output ""
exit 1
'''
    try:
        result = subprocess.run(
            ["powershell", "-NoProfile", "-NonInteractive", "-Command", ps_script],
            capture_output=True, text=True, timeout=15
        )
        token = result.stdout.strip()
        if token and len(token) > 10:
            return token
    except Exception:
        pass
    return None


def get_token_from_browser():
    """根据操作系统选择合适的方式获取 Token"""
    system = platform.system()

    if system == "Darwin":
        # macOS: 依次尝试 Chrome → Edge → Safari
        for func in [get_token_macos_chrome, get_token_macos_edge, get_token_macos_safari]:
            token = func()
            if token:
                return token

    elif system == "Windows":
        # Windows: 尝试 CDP 和 PowerShell 读取 LevelDB
        token = get_token_windows_edge_cdp()
        if token:
            return token
        token = get_token_windows_powershell()
        if token:
            return token

    # Linux 或其他平台：暂无自动获取方式
    return None


def main():
    token = get_token_from_browser()
    if token:
        print(token)
        sys.exit(0)
    else:
        print("", end="")
        sys.exit(1)


if __name__ == "__main__":
    main()
