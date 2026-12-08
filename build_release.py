"""Build the fixed-name GitHub Release asset; run in the source repository."""
import argparse, hashlib, json, re, zipfile
from pathlib import Path
from update_helper import INSTALL, ROOT, ASSET, version, valid_repo, valid_greasyfork

def build(root=ROOT,repo="",greasyfork="",output=None):
    if repo and not valid_repo(repo): raise ValueError("Invalid GitHub owner/repo")
    if greasyfork and not valid_greasyfork(greasyfork): raise ValueError("Invalid Greasy Fork URL")
    metadata=json.loads((root/"version.json").read_text(encoding="utf-8"))
    v=metadata["version"]; version(v)
    script=(root/"YT-Clip-Monkey.user.js").read_text(encoding="utf-8")
    m=re.search(r"^//\s*@version\s+(\S+)",script,re.M)
    if not m or version(m.group(1))!=version(v): raise ValueError("Userscript and helper versions differ")
    if output is None: output=root/"dist"/ASSET
    output.parent.mkdir(exist_ok=True,parents=True)
    settings=json.dumps({"repository":repo,"greasyfork_url":greasyfork,"check_on_start":True},indent=2)+"\n"
    with zipfile.ZipFile(output,"w",zipfile.ZIP_DEFLATED) as z:
        for name in INSTALL:
            if name=="release-config.json": z.writestr(name,settings)
            else: z.write(root/name,name)
    print(f"Tag: v{v}\nAsset: {output}\nSHA256: {hashlib.sha256(output.read_bytes()).hexdigest()}")
    return output

if __name__=="__main__":
    p=argparse.ArgumentParser();p.add_argument("--repo",default="");p.add_argument("--greasyfork",default="")
    args=p.parse_args();build(repo=args.repo,greasyfork=args.greasyfork)
