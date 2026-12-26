#!/usr/bin/env python3
"""把飞书多维表格「极客阿见应用站」同步成网站用的 apps.json。

凭证只从环境变量读，不写进代码：
  FEISHU_APP_ID / FEISHU_APP_SECRET  飞书开放平台自建应用凭证
  FEISHU_BASE_TOKEN                   多维表格 app_token（链接 /base/ 后面那段）
  FEISHU_TABLE_ID                     数据表 table_id（链接 table= 参数）

用法：python3 sync_feishu.py [--out apps.json] [--icons-dir icons]
图标附件会下载到 icons 目录，apps.json 里引用相对路径；没有图标时 icon 为空，
网站端用渐变首字图占位。
"""
import argparse
import json
import os
import re
import sys
import urllib.error
import urllib.request
from datetime import datetime, timezone, timedelta

API = "https://open.feishu.cn/open-apis"


def call(method, path, token=None, body=None):
    req = urllib.request.Request(API + path, method=method)
    req.add_header("Content-Type", "application/json; charset=utf-8")
    if token:
        req.add_header("Authorization", f"Bearer {token}")
    data = json.dumps(body).encode() if body is not None else None
    try:
        with urllib.request.urlopen(req, data=data, timeout=30) as resp:
            payload = json.loads(resp.read().decode())
    except urllib.error.HTTPError as e:
        # 飞书把业务错误码放在响应体里，读出来才知道真正原因
        try:
            payload = json.loads(e.read().decode())
        except Exception:
            raise RuntimeError(f"飞书 API HTTP {e.code} ({path})")
    if payload.get("code") != 0:
        raise RuntimeError(f"飞书 API 错误 {payload.get('code')}: {payload.get('msg')} ({path})")
    return payload.get("data", {})


def tenant_token(app_id, app_secret):
    # 这个接口的 token 在响应顶层，不在 data 里，不能走 call()
    req = urllib.request.Request(API + "/auth/v3/tenant_access_token/internal", method="POST")
    req.add_header("Content-Type", "application/json; charset=utf-8")
    body = json.dumps({"app_id": app_id, "app_secret": app_secret}).encode()
    with urllib.request.urlopen(req, data=body, timeout=30) as resp:
        payload = json.loads(resp.read().decode())
    if payload.get("code") != 0 or not payload.get("tenant_access_token"):
        raise RuntimeError(
            f"获取 tenant_access_token 失败: code={payload.get('code')} msg={payload.get('msg')}")
    return payload["tenant_access_token"]


def list_records(token, base_token, table_id):
    records, page_token = [], None
    while True:
        path = f"/bitable/v1/apps/{base_token}/tables/{table_id}/records?page_size=500"
        if page_token:
            path += f"&page_token={page_token}"
        data = call("GET", path, token)
        records.extend(data.get("items", []))
        if not data.get("has_more"):
            return records
        page_token = data.get("page_token")


def text_of(value):
    """文本字段可能是字符串，也可能是 [{text: ...}] 分段列表。"""
    if value is None:
        return ""
    if isinstance(value, str):
        return value.strip()
    if isinstance(value, list):
        return "".join(seg.get("text", "") if isinstance(seg, dict) else str(seg)
                       for seg in value).strip()
    return str(value).strip()


def link_of(value):
    """超链接字段可能是 {link, text} 或字符串。"""
    if isinstance(value, dict):
        return (value.get("link") or "").strip()
    return text_of(value)


def slugify(name, fallback):
    slug = re.sub(r"[^a-z0-9]+", "-", name.lower()).strip("-")
    return slug or fallback


def download_icon(token, attachment, dest_dir, slug):
    file_token = attachment.get("file_token")
    if not file_token:
        return ""
    ext = os.path.splitext(attachment.get("name", ""))[1].lower() or ".png"
    if ext not in {".png", ".jpg", ".jpeg", ".webp", ".gif"}:
        ext = ".png"
    os.makedirs(dest_dir, exist_ok=True)
    filename = f"{slug}{ext}"
    req = urllib.request.Request(f"{API}/drive/v1/medias/{file_token}/download")
    req.add_header("Authorization", f"Bearer {token}")
    with urllib.request.urlopen(req, timeout=60) as resp:
        content = resp.read()
    with open(os.path.join(dest_dir, filename), "wb") as f:
        f.write(content)
    return f"{os.path.basename(dest_dir)}/{filename}"


def record_to_app(token, record, icons_dir):
    fields = record.get("fields", {})
    name = text_of(fields.get("应用名称"))
    if not name:
        return None
    if fields.get("是否上架") is False:
        return None
    slug = slugify(name, record.get("record_id", "app"))
    icon = ""
    attachments = fields.get("图标") or []
    if isinstance(attachments, list) and attachments and icons_dir:
        try:
            icon = download_icon(token, attachments[0], icons_dir, slug)
        except Exception as e:  # 图标下载失败不挡整表同步，网站用占位图
            print(f"警告：{name} 图标下载失败：{e}", file=sys.stderr)
    updated = fields.get("更新时间")
    updated_iso = ""
    if isinstance(updated, (int, float)) and updated > 0:
        updated_iso = datetime.fromtimestamp(updated / 1000, tz=timezone(timedelta(hours=8))).date().isoformat()
    hot_raw = fields.get("热度")
    try:
        hot = int(float(hot_raw)) if hot_raw not in (None, "") else 0
    except (TypeError, ValueError):
        hot = 0
    if not 1 <= hot <= 10:
        hot = 0
    return {
        "id": slug,
        "name": name,
        "category": text_of(fields.get("类目")) or "未分类",
        "subtitle": text_of(fields.get("副标题")),
        "version": text_of(fields.get("版本")),
        "icon": icon,
        "description": text_of(fields.get("应用介绍")),
        "downloadUrl": link_of(fields.get("下载链接")),
        "tutorialUrl": link_of(fields.get("教程链接")),
        "tutorialType": text_of(fields.get("教程类型")),
        "tutorialText": text_of(fields.get("教程文字")),
        "videoTutorial": text_of(fields.get("视频教程编号")),
        "_video1": link_of(fields.get("视频教程1链接")),
        "_video2": link_of(fields.get("视频教程2链接")),
        "installMethods": [str(x).strip() for x in (fields.get("安装方式") or []) if str(x).strip()] if isinstance(fields.get("安装方式"), list) else ([text_of(fields.get("安装方式"))] if text_of(fields.get("安装方式")) else []),
        "hot": hot if isinstance(hot, (int, float)) else 0,
        "updatedAt": updated_iso,
    }


def main():
    parser = argparse.ArgumentParser()
    parser.add_argument("--out", default="apps.json")
    parser.add_argument("--icons-dir", default="icons")
    args = parser.parse_args()

    app_id = os.environ.get("FEISHU_APP_ID", "").strip()
    app_secret = os.environ.get("FEISHU_APP_SECRET", "").strip()
    base_token = os.environ.get("FEISHU_BASE_TOKEN", "").strip()
    table_id = os.environ.get("FEISHU_TABLE_ID", "").strip()
    missing = [k for k, v in [("FEISHU_APP_ID", app_id), ("FEISHU_APP_SECRET", app_secret),
                              ("FEISHU_BASE_TOKEN", base_token), ("FEISHU_TABLE_ID", table_id)] if not v]
    if missing:
        sys.exit(f"缺少环境变量：{', '.join(missing)}")

    token = tenant_token(app_id, app_secret)
    records = list_records(token, base_token, table_id)
    apps = [a for a in (record_to_app(token, r, args.icons_dir) for r in records) if a]
    apps.sort(key=lambda a: (a["hot"] if a["hot"] else 99, a["name"]))
    categories = sorted({a["category"] for a in apps})
    video_tutorials = {}
    for a in apps:
        if a.get("_video1") and "1" not in video_tutorials:
            video_tutorials["1"] = a["_video1"]
        if a.get("_video2") and "2" not in video_tutorials:
            video_tutorials["2"] = a["_video2"]
    for a in apps:
        a.pop("_video1", None)
        a.pop("_video2", None)
    messages = []
    msg_table = os.environ.get("FEISHU_MSG_TABLE_ID", "tbl6ytFQHkLFa1xI").strip()
    try:
        for r in list_records(token, base_token, msg_table):
            f = r.get("fields", {})
            if not f.get("是否展示"):
                continue
            name = text_of(f.get("昵称")).strip()
            content = text_of(f.get("留言内容")).strip()
            if name and content:
                ts = f.get("创建时间") or f.get("提交时间") or r.get("created_time")
                when = ""
                if isinstance(ts, (int, float)) and ts:
                    from datetime import timedelta
                    when = (datetime.fromtimestamp(ts / 1000, timezone.utc) + timedelta(hours=8)).strftime("%Y-%m-%d %H:%M")
                messages.append({"name": name, "content": content, "time": when})
    except Exception as e:
        print(f"留言板读取失败（不影响应用同步）：{e}")
    payload = {
        "updatedAt": datetime.now(timezone.utc).isoformat(),
        "categories": categories,
        "videoTutorials": video_tutorials,
        "apps": apps,
        "messages": messages,
    }
    with open(args.out, "w", encoding="utf-8") as f:
        json.dump(payload, f, ensure_ascii=False, indent=2)
    print(f"同步完成：{len(apps)} 款上架应用，{len(categories)} 个类目 -> {args.out}")


if __name__ == "__main__":
    main()
