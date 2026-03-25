#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""检查登录态并获取 Token 的完整流程（跨平台）
用法: python check_login.py
流程：打开浏览器 → 读取 Token → 验证 → 输出结果

输出:
  成功: 输出 Token 值（可通过 subprocess 捕获）
  失败: exit code 1，并输出提示信息到 stderr
"""
import sys
import os
import platform
import subprocess
import json
import time
import urllib.request


SCRIPT_DIR = os.path.dirname(os.path.abspath(__file__))
BASE_URL = os.environ.get("MUSICIAN_BASE_URL", "https://ypre.tencentmusic.com")


def open_browser():
    """跨平台打开浏览器"""
    url = "https://ypre.tencentmusic.com"
    system = platform.system()

    try:
        if system == "Darwin":
            subprocess.run(["open", url], check=False, capture_output=True)
        elif system == "Windows":
            os.startfile(url)
        else:
            # Linux
            subprocess.run(["xdg-open", url], check=False, capture_output=True)
    except Exception:
        print(f"⚠️ 无法自动打开浏览器，请手动访问 {url}", file=sys.stderr)

    # 等待页面加载
    time.sleep(3)


def get_token():
    """调用 get_token_from_browser.py 获取 Token"""
    py_script = os.path.join(SCRIPT_DIR, "get_token_from_browser.py")
    try:
        result = subprocess.run(
            [sys.executable, py_script],
            capture_output=True, text=True, timeout=30
        )
        return result.stdout.strip()
    except Exception:
        return ""


def verify_token(token):
    """验证 Token 有效性"""
    url = f"{BASE_URL}/v2/v2/account/userInfo"
    req = urllib.request.Request(url, method="GET")
    req.add_header("Content-Type", "application/json")
    req.add_header("tme-header-token", token)

    try:
        with urllib.request.urlopen(req, timeout=10) as resp:
            data = json.loads(resp.read().decode("utf-8"))
        if data.get("ret") == 0 or data.get("code") == 0 or data.get("success") is True:
            return True
        return False
    except Exception:
        return False


def main():
    # 先尝试直接从浏览器获取（可能浏览器已打开且已登录）
    token = get_token()

    if token:
        # 有 Token，验证有效性
        if verify_token(token):
            print(token)
            sys.exit(0)
        else:
            print("⚠️ 获取到 Token 但已失效，需要重新登录", file=sys.stderr)

    # Token 不存在或无效，打开浏览器
    print("🔑 正在打开浏览器，请在 ypre.tencentmusic.com 登录...", file=sys.stderr)
    open_browser()

    # 再次尝试获取
    token = get_token()

    if token:
        if verify_token(token):
            print(token)
            sys.exit(0)

    # 仍然失败
    print("❌ 未能获取登录态，请在浏览器中完成登录后重试", file=sys.stderr)
    sys.exit(1)


if __name__ == "__main__":
    main()
