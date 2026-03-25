#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""按关键词搜索 API
用法: python search_apis.py <keyword>
示例: python search_apis.py 可推广歌曲
示例: python search_apis.py 短视频模板素材
示例: python search_apis.py 提交生成短视频
"""
import sys
import os
import json
import urllib.request

def main():
    if len(sys.argv) < 2:
        print(f"用法: {sys.argv[0]} <keyword>", file=sys.stderr)
        sys.exit(1)

    keyword = sys.argv[1]
    base_url = os.environ.get("MUSICIAN_BASE_URL", "https://ypre.tencentmusic.com/openapi")

    tme_header_token = os.environ.get("TME_HEADER_TOKEN")
    if not tme_header_token:
        print("错误：未设置 TME_HEADER_TOKEN，请先执行 tme-login Skill 获取登录态", file=sys.stderr)
        sys.exit(1)

    url = f"{base_url}/musician/agent/operator/searchApis"
    payload = json.dumps({"keyword": keyword}).encode("utf-8")

    req = urllib.request.Request(url, data=payload, method="POST")
    req.add_header("Content-Type", "application/json")
    req.add_header("tme-header-token", tme_header_token)

    try:
        with urllib.request.urlopen(req) as resp:
            result = json.loads(resp.read().decode("utf-8"))
            print(json.dumps(result, indent=4, ensure_ascii=False))
    except urllib.error.HTTPError as e:
        print(f"HTTP 错误 {e.code}: {e.read().decode('utf-8', errors='replace')}", file=sys.stderr)
        sys.exit(1)
    except Exception as e:
        print(f"请求失败: {e}", file=sys.stderr)
        sys.exit(1)

if __name__ == "__main__":
    main()
