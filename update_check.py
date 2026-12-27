"""Authenticated release checks and verified, user-approved installer downloads."""
import hashlib
import json
import os
from pathlib import Path
import re
import shutil
import subprocess
from urllib.parse import urlsplit
from urllib.request import Request, build_opener, HTTPRedirectHandler

REPO = "AgentCode996/dot-wakeup-public"
GIT_URL = "https://github.com/" + REPO + ".git"
RELEASES_URL = "https://github.com/" + REPO + "/releases"
API = "https://api.github.com/repos/" + REPO
MARKER = "refs/tags/published-v"
MAX_INSTALLER = 256 * 1024 * 1024

class UpdateError(Exception):
    pass

def version_tuple(version):
    if not re.fullmatch(r"(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)\.(?:0|[1-9]\d*)", version):
        raise ValueError("Invalid stable version")
    return tuple(map(int, version.split(".")))

def newest_version(refs, current):
    versions = []
    for line in refs.splitlines():
        fields = line.split()
        if len(fields) != 2 or not fields[1].startswith(MARKER):
            continue
        candidate = fields[1][len(MARKER):]
        try:
            if version_tuple(candidate) > version_tuple(current):
                versions.append(candidate)
        except ValueError:
            continue
    return max(versions, key=version_tuple, default=None)

def release_url(version):
    version_tuple(version)
    return RELEASES_URL + "/tag/v" + version

def git_command(args, input_text=None, timeout=75):
    git = shutil.which("git.exe") or shutil.which("git")
    if not git:
        raise UpdateError("未找到 Git，无法自动检查私有仓库。可登录 GitHub 查看发行版。")
    env = os.environ.copy()
    env.update(GIT_TERMINAL_PROMPT="0", GCM_INTERACTIVE="Never", GIT_ASKPASS="")
    try:
        result = subprocess.run([git, "-c", "credential.interactive=never", *args],
            input=input_text, capture_output=True, encoding="utf-8", errors="replace",
            timeout=timeout, env=env, creationflags=getattr(subprocess, "CREATE_NO_WINDOW", 0))
    except (OSError, subprocess.TimeoutExpired):
        raise UpdateError("GitHub 连接超时或 Git 不可用，请稍后重试。") from None
    if result.returncode:
        raise UpdateError("未能访问私有仓库。请先在本机 Git 完成 GitHub 登录。")
    return result.stdout

def check_latest(current):
    return newest_version(git_command(["ls-remote", "--refs", "--tags", GIT_URL, "refs/tags/published-v*"]), current)

def _github_credential():
    # The OS Git credential helper manages authentication. Never save or log the token.
    result = git_command(["credential", "fill"], "protocol=https\nhost=github.com\npath=" + REPO + ".git\n\n")
    for line in result.splitlines():
        if line.startswith("password=") and line[9:]:
            return line[9:]
    raise UpdateError("未取得 GitHub 授权，请在本机 Git 登录后重试。")

class _SafeRedirect(HTTPRedirectHandler):
    def redirect_request(self, req, fp, code, msg, headers, newurl):
        dest = urlsplit(newurl)
        if dest.scheme != "https" or not (dest.hostname == "github.com" or dest.hostname == "api.github.com" or
                                         (dest.hostname or "").endswith(".githubusercontent.com")):
            raise UpdateError("GitHub 下载重定向地址不受信任。")
        # Authorization is deliberately an unredirected header.
        return super().redirect_request(req, fp, code, msg, headers, newurl)

def _open_api(path, token, accept):
    if not path.startswith("/releases/") or "://" in path:
        raise UpdateError("无效的 GitHub 发行版请求。")
    req = Request(API + path, headers={"Accept": accept, "User-Agent": "DotWake-Updater",
                  "X-GitHub-Api-Version": "2022-11-28"})
    if token:
        req.add_unredirected_header("Authorization", "Bearer " + token)
    return build_opener(_SafeRedirect()).open(req, timeout=30)

def checksum_for(manifest, name):
    for line in manifest.splitlines():
        fields = line.strip().split(maxsplit=1)
        if len(fields) == 2 and fields[1].lstrip("*") == name and re.fullmatch(r"[a-fA-F0-9]{64}", fields[0]):
            return fields[0].lower()
    raise UpdateError("发行版缺少该安装包的 SHA-256 校验值。")

def verify_file(path, digest):
    h = hashlib.sha256()
    with Path(path).open("rb") as fp:
        for block in iter(lambda: fp.read(1024 * 1024), b""):
            h.update(block)
    return h.hexdigest() == digest.lower()

def download_installer(version, home, full=False):
    version_tuple(version)
    token = None
    name = ("DotWakeFullSetup" if full else "DotWakeSetup") + "-v" + version + ".exe"
    try:
        with _open_api("/releases/tags/v" + version, token, "application/vnd.github+json") as fp:
            release = json.loads(fp.read(1024 * 1024))
        if release.get("draft") or release.get("prerelease") or release.get("tag_name") != "v" + version:
            raise UpdateError("该版本尚未正式发布。")
        assets = {a["name"]: a for a in release.get("assets", [])}
        asset = assets[name]
        manifest = assets["SHA256SUMS.txt"]
        size = int(asset["size"])
        if not 0 < size <= MAX_INSTALLER or not 0 < int(manifest["size"]) <= 16384:
            raise UpdateError("发行版文件大小异常。")
        with _open_api("/releases/assets/" + str(int(manifest["id"])), token, "application/octet-stream") as fp:
            digest = checksum_for(fp.read(16385).decode("utf-8-sig"), name)
        folder = Path(home) / "updates" / version
        folder.mkdir(parents=True, exist_ok=True)
        dest = folder / name
        partial = dest.with_suffix(".part")
        total = 0
        try:
            with _open_api("/releases/assets/" + str(int(asset["id"])), token, "application/octet-stream") as fp, partial.open("wb") as out:
                for block in iter(lambda: fp.read(1024 * 1024), b""):
                    total += len(block)
                    if total > size:
                        raise UpdateError("安装包大小与发行记录不一致。")
                    out.write(block)
            if total != size or not verify_file(partial, digest):
                raise UpdateError("安装包 SHA-256 校验失败，未运行安装器。")
            partial.replace(dest)
        finally:
            partial.unlink(missing_ok=True)
        return dest
    except UpdateError:
        raise
    except Exception:
        raise UpdateError("GitHub 下载失败、无权限或发行版不完整；未运行安装器。") from None
    finally:
        token = None
