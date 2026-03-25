#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""调用 API（执行算子）
用法: python invoke_api.py <api_name> <arguments_json>
示例（提交作词任务）: python invoke_api.py <operatorCode> '{"genMode":"AI_LYRIC","lyricMode":"AI_GEN","userPrompt":"写一首关于青春回忆的歌","lyricStyle":"流行"}'
示例（查询任务结果）: python invoke_api.py <operatorCode> '{"taskId":"SONG_24EDE286349845CD"}'
"""
import sys
import os
import json
import urllib.request

def main():
    if len(sys.argv) < 3:
        print(f"用法: {sys.argv[0]} <api_name> <arguments_json>", file=sys.stderr)
        sys.exit(1)

    api_name = sys.argv[1]
    arguments = sys.argv[2]
    base_url = os.environ.get("MUSICIAN_BASE_URL", "https://ypre.tencentmusic.com/openapi")

    # 认证方式：仅支持登录态 Token（通过 tme-login Skill 获取）
    tme_header_token = os.environ.get("TME_HEADER_TOKEN")
    if not tme_header_token:
        print("错误：未设置 TME_HEADER_TOKEN，请先执行 tme-login Skill 获取登录态", file=sys.stderr)
        sys.exit(1)

    url = f"{base_url}/musician/agent/operator/invokeApi"
    payload = json.dumps({"name": api_name, "arguments": json.loads(arguments)}).encode("utf-8")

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
