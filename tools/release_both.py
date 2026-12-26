#!/usr/bin/env python3
# -*- coding: utf-8 -*-
"""一键发版：给两个仓库打同名 tag，一次产出 macOS + Windows 两平台的包。

背景：
    以前 macOS 在 tuanzi-desk-pet 仓库、Windows 在 tuanzi-desktop-pet 仓库，
    各自发各自的 Release。要发一版得：
      - 改两个仓库的 version.json（还得手改 MSI/MSIX 里散落的版本号）
      - 分别打 tag、分别推
    漏一处就出现「标签说 1.12.0、装完却是 1.11.0」。

现在：
    两边版本号统一到 version.json，打一次这个脚本，
    两个仓库各推一个同名 tag：
      - tuanzi-desk-pet      的 v1.12.0 → macOS 构建 + **统一 Release**（含 Windows 产物）
      - tuanzi-desktop-pet   的 v1.12.0 → Windows 独立构建 + 自己仓库的 Release
                               （Windows 客户端的更新检查查的是这个仓库，
                                 所以这个 Release 必须是完整的）

    macOS 仓库的 Release 是「统一发布页」：mac 和 win 的包都在，
    用户只去一个地方下载。Windows 仓库的 Release 保持独立，
    客户端的更新检查才能继续工作。

用法：
    python tools/release_both.py              # 检查 + 打 tag + 推送
    python tools/release_both.py --check      # 只检查，不打 tag
    python tools/release_both.py --dry-run    # 演练：显示要做什么但不执行
    python tools/release_both.py --watch      # 推完之后盯着构建

前提：
    - 两个仓库都已把代码推到远端
    - 本机已装 gh（已登录），git 可用
    - 两边 version.json 的版本号已经一致（脚本会检查）
"""
from __future__ import annotations

import argparse
import json
import os
import re
import subprocess
import sys
import time

MAC_REPO = "davidchen312/tuanzi-desk-pet"        # macOS + 统一发布页
WIN_REPO = "davidchen312/tuanzi-desktop-pet"     # Windows
LOCAL_MAC = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LOCAL_WIN = os.path.join(os.path.expanduser("~"), "Downloads",
                         "tuanzi-desktop-pet-git")


def run(cmd, cwd=None, check=True, quiet=False):
    p = subprocess.run(cmd, cwd=cwd, capture_output=True, text=True)
    if check and p.returncode != 0:
        if not quiet:
            print("命令失败: %s" % " ".join(cmd))
            print(p.stdout[-800:])
            print(p.stderr[-800:], file=sys.stderr)
        return p.returncode, p.stdout, p.stderr
    return p.returncode, p.stdout, p.stderr


def gh_json(args):
    rc, out, err = run(["gh", "api"] + args, quiet=True)
    if rc != 0:
        return None
    try:
        return json.loads(out)
    except Exception:
        return None


def repo_version(repo):
    """远端仓库 version.json 里的版本号。"""
    data = gh_json(["repos/%s/contents/version.json" % repo])
    if not data:
        return None
    try:
        import base64
        raw = base64.b64decode(data["content"]).decode("utf-8")
        return json.loads(raw).get("version")
    except Exception:
        return None


def local_version(root):
    p = os.path.join(root, "version.json")
    if not os.path.isfile(p):
        return None
    try:
        with open(p, encoding="utf-8") as f:
            return json.load(f).get("version")
    except Exception:
        return None


def check_workflows(root):
    """本地工作流自检 —— 改过工作流后先跑一遍，别等 CI 报错。"""
    script = os.path.join(root, "tools", "check_workflows.py")
    if not os.path.isfile(script):
        return True, ""
    rc, out, err = run([sys.executable, script], cwd=root, check=False)
    return rc == 0, (out + err)


def sync_version(root, write=True):
    """用仓库自带的 sync_version.py 把版本号对齐。"""
    script = os.path.join(root, "tools", "sync_version.py")
    if not os.path.isfile(script):
        return True, ""
    args = [sys.executable, script] + (["--write"] if write else [])
    rc, out, err = run(args, cwd=root, check=False)
    return rc == 0, (out + err)


def tag_exists(repo, tag):
    data = gh_json(["repos/%s/git/refs/tags/%s" % (repo, tag)])
    return bool(data)


def remote_tag_sha(repo, tag):
    """远端标签指向的 commit（取不到返回 None）。

    annotated tag 的 refs/tags/<tag> 指向的是 tag 对象，
    要再解一次才能拿到 commit。
    """
    data = gh_json(["repos/%s/git/refs/tags/%s" % (repo, tag)])
    if not data:
        return None
    sha = (data.get("object") or {}).get("sha")
    otype = (data.get("object") or {}).get("type")
    if not sha:
        return None
    if otype == "tag":
        inner = gh_json(["repos/%s/git/tags/%s" % (repo, sha)])
        if inner and inner.get("object"):
            return inner["object"].get("sha")
        return None
    return sha


def check_cross_ref(root, tag):
    """检查 macOS workflow 里的跨仓库引用指向本次要发的标签。

    build-macos.yml 用 `uses: <windows-repo>/.github/workflows/
    build-windows.yml@vX.Y.Z` 调 Windows 的构建流程。
    这个 @ref 写错了，跨仓库调用会在运行时才报「找不到 workflow」，
    而且报错信息很不直观 —— 所以发版前先查一遍。
    """
    path = os.path.join(root, ".github", "workflows", "build-macos.yml")
    try:
        with open(path, "r", encoding="utf-8") as f:
            content = f.read()
    except Exception as e:
        return False, "读不到 build-macos.yml: %s" % e
    import re as _re
    m = _re.search(r"tuanzi-desktop-pet/\.github/workflows/"
                   r"build-windows\.yml@([A-Za-z0-9._\-/]+)", content)
    if not m:
        return False, "build-macos.yml 里找不到跨仓库引用"
    cur = m.group(1)
    if cur == tag:
        return True, ""
    return False, ("build-macos.yml 里的跨仓库引用是 @%s，本次发的是 %s —— "
                   "需要改成 @%s（两平台必须发同一个版本的包）"
                   % (cur, tag, tag))


def push_tag(root, tag, message, dry=False):
    """在本地仓库打 tag 并推到远端。

    必须用 `git push` 推标签 —— 用 API 删了重建**不会触发 workflow 运行**，
    之前为这事白等了好几轮。
    """
    rc, out, err = run(["git", "rev-parse", "--verify", "HEAD"],
                       cwd=root, check=False)
    if rc != 0:
        return False, "本地仓库状态异常"
    rc, _, _ = run(["git", "tag", "-d", tag], cwd=root, check=False)
    rc, _, err = run(["git", "tag", "-a", tag, "-m", message],
                     cwd=root, check=False)
    if rc != 0:
        return False, "打标签失败: %s" % err.strip()[:120]
    if dry:
        return True, "（演练，未推送）"
    for attempt in range(6):
        rc, out, err = run(["git", "push", "--force", "origin", tag],
                           cwd=root, check=False)
        if rc == 0:
            return True, out.strip().splitlines()[-1] if out.strip() else "已推送"
        time.sleep(6)
    return False, "推送失败（网络？）: %s" % err.strip()[:160]


def rerun_workflow(repo, workflow, tag):
    """用 workflow_dispatch 重新触发一次构建。

    为什么不用 `gh run rerun`：
    那个命令重跑的是**原来那个 run 用的 workflow 文件版本** ——
    改了 workflow 也不生效（这次实战踩过：改了发布条件，
    rerun-failed-jobs 跑的还是旧定义，条件照样不对）。

    workflow_dispatch --ref <tag> 用的是 **tag 指向的提交**上的 workflow 文件，
    改过就能生效。而且 dispatch 时 github.ref = refs/tags/<tag>，
    publish job 的 startsWith(github.ref, 'refs/tags/v') 条件照样满足。
    """
    rc, out, err = run(["gh", "workflow", "run", workflow,
                        "--repo", repo, "--ref", tag], check=False)
    if rc != 0:
        return False, (err or out).strip()[:160]
    return True, "已用 workflow_dispatch 触发 %s@%s" % (workflow, tag)


def failed_jobs(repo, run_id):
    """这个 run 里失败/取消的 job 名。

    run 级别的结论只说「failure」，真正的原因藏在 job 里 ——
    比如 macOS arm64 的 runner 排队超时会 cancelled，
    而实际资产是好的（代码没变的话）。
    """
    data = gh_json(["repos/%s/actions/runs/%s/jobs" % (repo, run_id)])
    if not data:
        return []
    out = []
    for j in data.get("jobs", []):
        if j.get("conclusion") in ("failure", "cancelled", "timed_out"):
            out.append((j.get("name", "?"), j.get("conclusion")))
    return out


def watch(runs):
    """盯两个仓库的构建。runs = [(repo, run_id), ...]"""
    print("\n=== 盯着构建 ===")
    done = {}
    for _ in range(80):
        time.sleep(30)
        all_done = True
        for repo, rid in runs:
            if done.get(repo):
                continue
            data = gh_json(["repos/%s/actions/runs/%s" % (repo, rid)])
            if not data:
                continue
            status = data.get("status")
            concl = data.get("conclusion")
            if status == "completed":
                done[repo] = concl
                print("  %-32s %s" % (repo, concl))
                if concl and concl != "success":
                    for jn, jc in failed_jobs(repo, rid):
                        print("      ✗ %s (%s)" % (jn, jc))
            else:
                all_done = False
                print("  %-32s %s…" % (repo, status))
        if all_done and len(done) == len(runs):
            break
    return done


def latest_run(repo, tag):
    data = gh_json(["repos/%s/actions/runs?per_page=20" % repo])
    if not data:
        return None
    for r in data.get("workflow_runs", []):
        if r.get("head_branch") == tag or r.get("head_sha", "").startswith(tag):
            return r.get("id")
    return None


def main():
    ap = argparse.ArgumentParser(description="一键发版（macOS + Windows）")
    ap.add_argument("--check", action="store_true", help="只检查不执行")
    ap.add_argument("--dry-run", action="store_true", help="演练")
    ap.add_argument("--watch", action="store_true", help="推完后盯构建")
    ap.add_argument("--version", default="", help="指定版本号（默认读 version.json）")
    ap.add_argument("--retry", action="store_true",
                    help="CI 失败后重新触发（不推标签，只 workflow_dispatch）")
    args = ap.parse_args()

    # --retry：只重新触发构建，不走发版流程。
    # 用途：CI 失败了要重跑 —— 但**不能**用 gh run rerun，
    # 那个重跑的是旧 workflow 定义（改过 workflow 就不生效）。
    # 用 workflow_dispatch --ref <tag>，取的是 tag 上那份 workflow。
    if args.retry:
        ver = args.version or local_version(LOCAL_MAC)
        tag = "v%s" % ver
        print("=== 重新触发构建 ===")
        print("  标签: %s" % tag)
        for name, repo, wf in (("macOS", MAC_REPO, "build-macos.yml"),
                               ("Windows", WIN_REPO, "build-windows.yml")):
            good, out = rerun_workflow(repo, wf, tag)
            print("  %s %-8s %s" % ("✓" if good else "✗", name, out))
        if args.watch:
            time.sleep(20)
            runs = []
            for repo in (MAC_REPO, WIN_REPO):
                rid = latest_run(repo, tag)
                if rid:
                    runs.append((repo, rid))
            if runs:
                watch(runs)
        return 0

    print("=== 发版前检查 ===")
    ok = True

    # 1) 两个本地仓库都在
    for name, root in (("macOS", LOCAL_MAC), ("Windows", LOCAL_WIN)):
        if not os.path.isdir(os.path.join(root, ".git")):
            print("  ✗ %s 本地仓库不在 %s" % (name, root))
            ok = False
    if not ok:
        return 1

    # 2) 版本号一致
    ver = args.version or local_version(LOCAL_MAC)
    wver = local_version(LOCAL_WIN)
    print("  macOS 本地版本: %s" % ver)
    print("  Windows 本地版本: %s" % wver)
    if not ver:
        print("  ✗ 读不到 macOS 的 version.json")
        return 1
    if wver != ver:
        print("  ✗ 两个仓库版本号不一致（Windows 是 %s）" % wver)
        print("     先在 Windows 仓库改 version.json 并跑 tools/sync_version.py --write")
        ok = False

    # 3) 远端版本号
    for repo in (MAC_REPO, WIN_REPO):
        rv = repo_version(repo)
        flag = "✓" if rv == ver else "✗"
        print("  %s 远端 %-32s %s" % (flag, repo, rv))
        if rv != ver:
            print("     远端还没到 %s —— 先把代码推上去" % ver)
            ok = False

    # 4) 工作流自检
    for name, root in (("macOS", LOCAL_MAC), ("Windows", LOCAL_WIN)):
        good, msg = check_workflows(root)
        print("  %s %s 工作流自检" % ("✓" if good else "✗", name))
        if not good:
            print(msg[:600])
            ok = False

    # 5) 版本号对齐检查
    for name, root in (("macOS", LOCAL_MAC), ("Windows", LOCAL_WIN)):
        good, msg = sync_version(root, write=False)
        print("  %s %s 版本号对齐" % ("✓" if good else "✗", name))
        if not good:
            print(msg[-500:])
            ok = False

    # 6) 本地是否干净
    for name, root in (("macOS", LOCAL_MAC), ("Windows", LOCAL_WIN)):
        rc, out, _ = run(["git", "status", "--short"], cwd=root, check=False)
        dirty = [x for x in out.splitlines() if x.strip()]
        print("  %s %s 工作区%s" % ("✓" if not dirty else "✗", name,
                                     "干净" if not dirty else "有未提交改动"))
        if dirty:
            for d in dirty[:8]:
                print("     " + d)
            ok = False

    # 7) 标签是否已存在
    tag = "v%s" % ver
    # 同内容标签 GitHub 不会触发新 run —— 这种情况得改用 workflow_dispatch。
    # 记下来，等推完标签再补一次 dispatch。
    need_dispatch = []
    for repo in (MAC_REPO, WIN_REPO):
        if tag_exists(repo, tag):
            print("  ! %s 上已存在标签 %s（会覆盖重推）" % (repo, tag))
            local_sha = None
            rc, out, _ = run(["git", "rev-parse", "HEAD"],
                             cwd=(LOCAL_MAC if repo == MAC_REPO else LOCAL_WIN),
                             check=False)
            if rc == 0:
                local_sha = out.strip()
            remote_sha = remote_tag_sha(repo, tag)
            if remote_sha and local_sha and remote_sha == local_sha:
                print("     指向的提交跟本地一样 —— 重推**不会**触发新 run，"
                      "改用 workflow_dispatch 补一次")
                need_dispatch.append(repo)

    # 8) macOS workflow 里的跨仓库引用
    #    build-macos.yml 用 `uses: davidchen312/tuanzi-desktop-pet/.github/workflows/
    #    build-windows.yml@vX.Y.Z` 调 Windows 的构建流程。
    #    这个 @ref 必须存在，否则跨仓库调用直接解析失败 ——
    #    而且它必须跟本次发的版本一致（两平台发的得是同一个版本的包）。
    ref_ok, ref_msg = check_cross_ref(LOCAL_MAC, tag)
    print("  %s macOS 跨仓库引用 %s" % ("✓" if ref_ok else "✗", tag))
    if not ref_ok:
        print("     %s" % ref_msg)
        ok = False

    if not ok:
        print("\n检查没通过，先别发。")
        return 1
    if args.check:
        print("\n检查通过（--check，没做任何改动）。")
        return 0

    print("\n=== 打标签并推送 ===")
    msg = "Tuanzi Desk Pet %s：回声 + 伙伴关系" % ver
    # 顺序很重要：**Windows 先推**。
    # macOS 的 workflow 用 `@vX.Y.Z` 引用 Windows 仓库的 workflow，
    # 那个标签必须先存在，跨仓库调用才解析得到。
    # （反过来先推 macOS 的话，第一次跑会挂在「找不到 workflow」上。）
    for name, repo, root in (("Windows", WIN_REPO, LOCAL_WIN),
                             ("macOS", MAC_REPO, LOCAL_MAC)):
        good, out = push_tag(root, tag, msg, dry=args.dry_run)
        print("  %s %-8s %s → %s" % ("✓" if good else "✗", name, repo, out))
        if not good:
            return 1

    if args.dry_run:
        print("\n（演练结束，没真的推送）")
        return 0

    # 同内容标签不会触发新 run —— 这种仓库补一次 workflow_dispatch
    if need_dispatch:
        print("\n=== 补触发（标签内容没变，push 不会触发新 run）===")
        for repo in need_dispatch:
            wf = ("build-windows.yml" if repo == WIN_REPO
                  else "build-macos.yml")
            good, out = rerun_workflow(repo, wf, tag)
            print("  %s %-32s %s" % ("✓" if good else "✗", repo, out))

    print("\n标签 %s 已推到两个仓库。" % tag)
    print("macOS 仓库的 Release 会同时包含 mac 和 win 两平台的包；")
    print("Windows 仓库的 Release 保持独立（Windows 客户端的更新检查查它）。")

    if args.watch:
        time.sleep(20)
        runs = []
        for repo in (MAC_REPO, WIN_REPO):
            rid = latest_run(repo, tag)
            if rid:
                runs.append((repo, rid))
        if runs:
            watch(runs)
    return 0


if __name__ == "__main__":
    sys.exit(main())
