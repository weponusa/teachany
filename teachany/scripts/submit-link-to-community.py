#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""
submit-link-to-community.py — 把已发布的在线课件链接免审直推到 TeachAny 社区
============================================================================

适用对象：**没有仓库写权限的普通用户**。
管理员/维护者（有 GH_TOKEN 或 SSH）请直接走 `hang_tree.py publish`，不要用本脚本。

流程：制作完成课件 → 发布为公开在线链接 → 本脚本提交 → 服务端 probe 返回 HTTP 200 即直接写库
（同 commit 更新 registry.json + community/index.json + 对应知识树 JSON，无需 PR 与人工审核）。

用法
----
    # 手动填字段
    python3 submit-link-to-community.py \\
        --url https://workbuddy.link/p/xxxx \\
        --name "细胞的有丝分裂" --node-id bio-h-cell-division --subject biology --grade 10

    # 从课件目录的 manifest.json 自动带出元信息（推荐，做完课件直接跑）
    python3 submit-link-to-community.py \\
        --course-dir ./community/<course-id> \\
        --url https://workbuddy.link/p/xxxx

    # 只看将要提交什么，不发请求（无需 TEACHANY_UPLOAD_CONFIRMED）
    python3 submit-link-to-community.py --course-dir <dir> --url <url> --dry-run

环境变量
--------
    TEACHANY_SUBMIT_API   投稿接口地址，默认 https://teachany-community.pages.dev/api/submit-link

退出码
------
    0 提交成功（或已重复入库）  1 失败  2 参数不足  3 未确认上传（Phase 3.5b）
"""

import argparse
import json
import os
import sys
import urllib.error
import urllib.request

DEFAULT_API = "https://teachany-community.pages.dev/api/submit-link"
TIMEOUT = 60

# 与 teachany-courseware/registry.json 和 teachany-community/functions/_lib/tree-map.js 对齐为完整学科名
SUBJECT_ALIASES = {
    "math": "math", "mathematics": "math", "数学": "math",
    "chn": "chinese", "chinese": "chinese", "语文": "chinese", "中文": "chinese",
    "eng": "english", "english": "english", "英语": "english",
    "phy": "physics", "physics": "physics", "物理": "physics",
    "chem": "chemistry", "chemistry": "chemistry", "化学": "chemistry",
    "bio": "biology", "biology": "biology", "生物": "biology",
    "hist": "history", "history": "history", "历史": "history",
    "geo": "geography", "geography": "geography", "地理": "geography",
    "pol": "politics", "politics": "politics", "政治": "politics", "道德与法治": "politics",
    "sci": "science", "science": "science", "科学": "science",
    "psych": "psychology", "psychology": "psychology", "心理": "psychology",
    "it": "info-tech", "cs": "info-tech", "info-tech": "info-tech", "信息科技": "info-tech", "信息技术": "info-tech",
}


def die(msg, code=1):
    print(f"❌ {msg}", file=sys.stderr)
    sys.exit(code)


def load_manifest(course_dir):
    path = os.path.join(os.path.expanduser(course_dir), "manifest.json")
    if not os.path.isfile(path):
        die(f"manifest.json 不存在：{path}")
    with open(path, encoding="utf-8") as f:
        return json.load(f)


def norm_subject(raw):
    if not raw:
        return ""
    raw = str(raw).strip()
    return SUBJECT_ALIASES.get(raw, SUBJECT_ALIASES.get(raw.lower(), raw.lower()))


def build_payload(args):
    payload = {
        "url": (args.url or "").strip(),
        "name": (args.name or "").strip(),
        "node_id": (args.node_id or "").strip(),
        "subject": norm_subject(args.subject),
        "grade": args.grade,
        "author": (args.author or "").strip(),
        "description": (args.description or "").strip(),
        "tags": [t.strip() for t in (args.tags or "").replace("，", ",").split(",") if t.strip()],
    }

    if args.course_dir:
        m = load_manifest(args.course_dir)
        payload["name"] = payload["name"] or m.get("name") or m.get("title") or ""
        payload["node_id"] = payload["node_id"] or m.get("node_id") or m.get("nodeId") or ""
        payload["subject"] = payload["subject"] or norm_subject(m.get("subject") or "")
        if not payload["grade"]:
            payload["grade"] = m.get("grade") or 0
        payload["author"] = payload["author"] or m.get("author") or ""
        payload["description"] = payload["description"] or m.get("description") or ""
        if not payload["tags"]:
            tags = m.get("tags") or []
            payload["tags"] = [t for t in tags if t]

    missing = [k for k in ("url", "name", "node_id", "subject") if not payload[k]]
    return payload, missing


def main():
    p = argparse.ArgumentParser(description="免审直推在线课件链接到 TeachAny 社区")
    p.add_argument("--url", help="课件在线链接（http/https，公网可访问）")
    p.add_argument("--course-dir", help="课件目录，自动读取 manifest.json 补齐元信息")
    p.add_argument("--name", help="课件名称")
    p.add_argument("--node-id", dest="node_id", help="知识点 ID，如 bio-h-cell-division")
    p.add_argument("--subject", help="学科：math/chinese/english/physics/chemistry/biology/history/geography/politics/science/info-tech")
    p.add_argument("--grade", type=int, default=0, help="年级 1-12，0 表示不限")
    p.add_argument("--author", help="作者署名")
    p.add_argument("--description", help="一句话简介")
    p.add_argument("--tags", help="标签，英文逗号分隔")
    p.add_argument("--message", help="（兼容旧参数，免审直推不使用）")
    p.add_argument("--api", default=os.environ.get("TEACHANY_SUBMIT_API", DEFAULT_API))
    p.add_argument("--dry-run", action="store_true", help="只打印将要提交的内容，不发送请求")
    args = p.parse_args()

    if not args.url and not args.course_dir:
        die("至少提供 --url；或用 --course-dir 指定课件目录", 2)

    payload, missing = build_payload(args)

    # --dry-run 不触发网络提交，无需 TEACHANY_UPLOAD_CONFIRMED 闸门
    if args.dry_run:
        print("将要提交（dry-run，不会发送请求）：")
        print(json.dumps(payload, ensure_ascii=False, indent=2))
        if missing:
            print(f"\n⚠️ 缺少必填字段：{', '.join(missing)}")
        sys.exit(0 if not missing else 2)

    # Phase 3.5b 闸门：实际提交前必须先问过用户是否投稿，禁止静默提交
    if os.environ.get("TEACHANY_UPLOAD_CONFIRMED") != "1":
        die(
            "未确认投稿（Phase 3.5b）。先问用户「是否投稿到社区」，同意后：\n"
            "  export TEACHANY_UPLOAD_CONFIRMED=1\n"
            "再重跑本脚本。",
            3,
        )

    if missing:
        die(f"缺少必填字段：{', '.join(missing)}（可用 --course-dir 从 manifest 自动补齐）", 2)

    req = urllib.request.Request(
        args.api,
        data=json.dumps(payload, ensure_ascii=False).encode("utf-8"),
        headers={"Content-Type": "application/json", "User-Agent": "TeachAny-Skill/7.23"},
        method="POST",
    )

    try:
        with urllib.request.urlopen(req, timeout=TIMEOUT) as resp:
            data = json.loads(resp.read().decode("utf-8"))
    except urllib.error.HTTPError as e:
        body = e.read().decode("utf-8", "ignore")
        try:
            data = json.loads(body)
        except Exception:
            die(f"接口返回 HTTP {e.code}：{body[:300]}")
        if e.code == 409 and data.get("code") == "DUPLICATE":
            print(f"ℹ️  该链接此前已入库（course_id={data.get('course_id', '')}），无需重复提交。")
            sys.exit(0)
        print(
            f"❌ 投稿失败：{data.get('message', body[:300])}（code={data.get('code')}）",
            file=sys.stderr,
        )
        sys.exit(1)
    except Exception as e:
        die(f"无法连接投稿接口：{e}")

    if not data.get("ok"):
        die(data.get("message", "投稿失败"))

    print("✅ 投稿已免审直推入库")
    print(f"   课件编号：{data.get('course_id', '')}")
    print(f"   课件名称：{data.get('name', payload['name'])}")
    print(f"   挂载节点：{data.get('node_id', payload['node_id'])}（学科：{data.get('subject', payload['subject'])}）")
    print(f"   知识树  ：{data.get('tree', '')}" + ("（已挂现有节点）" if data.get("attached_to_existing_node") else "（挂入用户投稿域）"))
    print(f"   连通状态：HTTP {data.get('link_status', 200)}")
    if data.get("commit"):
        print(f"   提交哈希：{data['commit']}")
    print(f"   说明    ：{data.get('message', '站点约 3–6 分钟后刷新即可在 TeachAny 上看到。')}")


if __name__ == "__main__":
    main()
