#!/usr/bin/env python3
"""Deliver exactly one tested optical image. No public release, no replacement of prior assets."""
import hashlib
import http.client
import json
import os
import re
import subprocess
from pathlib import Path
from urllib.parse import quote, urlsplit

REPO = "caeragasv3893-prog/Vetra-OS"

def verify(condition, message):
    if not condition:
        raise RuntimeError(message)

class GitHub:
    def __init__(self):
        self.token = os.environ["GH_TOKEN"]
    def request(self, method, path, *, data=None, asset=None, missing=False):
        headers = {"Authorization": "Bearer " + self.token, "User-Agent": "Vetra-private-build",
                   "Accept": "application/vnd.github+json", "X-GitHub-Api-Version": "2022-11-28"}
        stream = None
        if asset:
            stream = asset.open("rb")
            headers.update({"Content-Type": "application/octet-stream", "Content-Length": str(asset.stat().st_size)})
        elif data is not None:
            data = json.dumps(data).encode()
            headers["Content-Type"] = "application/json"
        conn = http.client.HTTPSConnection("uploads.github.com" if asset else "api.github.com", timeout=240)
        try:
            conn.request(method, "/repos/" + REPO + path, stream if stream else data, headers)
            r = conn.getresponse(); body = r.read(8 * 1024 * 1024)
            if r.status == 404 and missing: return None
            verify(200 <= r.status < 300, f"GitHub returned HTTP {r.status} for {method} {path}; no fallback to publishing.")
            return json.loads(body) if body else None
        finally:
            if stream: stream.close()
            conn.close()

def safe_draft(obj, tag, sha, caption):
    verify(obj.get("draft") is True and obj.get("tag_name") == tag and obj.get("target_commitish") == sha and
           (obj.get("author") or {}).get("login") == "github-actions[bot]" and caption in (obj.get("body") or ""),
           "Conflicting release or checksum; existing assets have not been overwritten.")

def deliver(api, *, sha, image, digest):
    call = api.request
    meta = call("GET", "")
    verify(meta.get("private") is True and meta.get("visibility") == "private" and meta.get("full_name") == REPO,
           "Refusing to store a build outside the expected private repository.")
    tag = "vetra-mac-" + sha; size = image.stat().st_size
    cap = f"SHA-256: `{digest}`  \nBytes: `{size}`"
    ref = call("GET","/git/ref/tags/" + tag, missing=True)
    verify(not ref or (ref.get("object",{}).get("type") == "commit" and ref["object"].get("sha") == sha), "Tag already belongs to another object.")
    page = 1; release = None
    while True:
        batch = call("GET", f"/releases?per_page=100&page={page}")
        matches = [r for r in batch if r.get("tag_name") == tag]
        if matches:
            verify(len(matches) == 1, "Multiple releases for this tag."); release = matches[0]; break
        if len(batch) < 100: break
        page += 1
    if release is None:
        release = call("POST", "/releases", data={"tag_name": tag, "target_commitish": sha, "draft": True,
                   "name": "Vetra OS · ISO de teste · " + sha[:10],
                   "body": "Imagem Live que passou o arranque Live e a instalação/arranque BIOS e UEFI nesta revisão.\n\n"
                           f"Commit: `{sha}`  \nISO: `{image.name}`  \n{cap}\n"})
    rid = int(release["id"])
    safe_draft(call("GET",f"/releases/{rid}"),tag,sha,cap)
    # No release edit/publish or commit/tag replacement endpoint exists in this script.
    assets = call("GET",f"/releases/{rid}/assets?per_page=100")
    verify(len(assets) <= 1, "Unexpected assets in this draft; nothing was overwritten.")
    if assets:
        a = assets[0]
        verify(a.get("name") == image.name, "Unexpected asset name in this draft.")
        if a.get("state") == "starter" and a.get("size") == 0:
            # GitHub may leave this empty placeholder after an interrupted upload.
            # Only clear this worker's same-checksum, unpublished, never-uploaded stub.
            verify((a.get("uploader") or {}).get("login") == "github-actions[bot]", "Unowned placeholder; refusing cleanup.")
            safe_draft(call("GET",f"/releases/{rid}"),tag,sha,cap)
            call("DELETE",f"/releases/assets/{int(a['id'])}"); assets = []
    if not assets:
        call("POST", f"/releases/{rid}/assets?name={quote(image.name,safe='')}", asset=image)
    final = call("GET",f"/releases/{rid}")
    safe_draft(final,tag,sha,cap)
    after = call("GET",f"/releases/{rid}/assets?per_page=100")
    verify(len(after) == 1 and after[0].get("name") == image.name and after[0].get("size") == size and
           after[0].get("state") == "uploaded" and after[0].get("digest") == "sha256:"+digest,
           "The uploaded asset did not verify; the release remains a draft.")
    # Drafts may have an untagged HTML URL rather than the nominated tag.
    # Report only urls actually present on the verified private resources.
    html = final.get("html_url") or ""; view = urlsplit(html)
    verify(view.scheme == "https" and view.netloc == "github.com" and
           view.path.startswith("/" + REPO + "/releases/") and ".." not in view.path and
           not view.query and not view.fragment and not any(ord(ch)<32 for ch in html),
           "Draft exists but GitHub did not return its private-repository page.")
    aid = after[0].get("id"); asset_api = after[0].get("url")
    verify(type(aid) is int and aid > 0 and asset_api == f"https://api.github.com/repos/{REPO}/releases/assets/{aid}",
           "Draft exists but GitHub did not return the expected verified asset identity.")
    print("Private draft verified:", html, "(release ID:", str(rid) + ")", flush=True)
    print("Authenticated asset API:", asset_api, "(asset ID:", str(aid) + ")", flush=True)
    print("Releases > Draft:", image.name, "SHA-256", digest, flush=True)

def main():
    env=os.environ; sha=env["GITHUB_SHA"]
    verify(env.get("GITHUB_REPOSITORY")==REPO and env.get("GITHUB_REF")=="refs/heads/vetra-mac" and
           env.get("GITHUB_EVENT_NAME") in ("push","workflow_dispatch") and re.fullmatch(r"[a-f0-9]{40}",sha),
           "Not the approved private build route.")
    verify(subprocess.check_output(["git","rev-parse","HEAD"],text=True).strip()==sha,"Checkout does not match workflow SHA.")
    version=Path("live/VERSION").read_text().strip()
    verify(bool(re.fullmatch(r"\d+\.\d+\.\d+",version)),"Unexpected version.")
    image=Path("out",f"Vetra-OS-{version}-Live-amd64.iso")
    verify(image.is_file() and not image.is_symlink() and 0<image.stat().st_size<2**31,"ISO missing or outside release asset size limits.")
    with image.open("rb") as f: digest=hashlib.file_digest(f,"sha256").hexdigest()
    verify(Path(str(image)+".sha256").read_text().strip()==f"{digest}  {image.name}","ISO checksum mismatch.")
    deliver(GitHub(),sha=sha,image=image,digest=digest)
if __name__=="__main__":
    main()
