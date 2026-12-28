"""Build the self-contained Windows x64 distribution on a Windows machine."""
from pathlib import Path
import hashlib
import io
import json
import os
import platform
import shutil
import subprocess
import sys
import tempfile
from urllib.request import Request, urlopen
from zipfile import ZipFile, ZIP_DEFLATED

ROOT=Path(__file__).resolve().parent
VERSION=json.loads((ROOT/'portable-version.json').read_text())['version']
UA='YT-Clip-Monkey-portable-build'
BINARIES=[
    ('yt-dlp/yt-dlp','latest','yt-dlp.exe',('yt-dlp.exe',)),
    ('denoland/deno','latest','deno-x86_64-pc-windows-msvc.zip',('deno.exe',)),
    ('FFmpeg-Builds/FFmpeg-Builds','latest','ffmpeg-master-latest-win64-gpl.zip',('ffmpeg.exe','ffprobe.exe')),
]

def get_url(url, token=None):
    if not url.startswith('https://'): raise ValueError('HTTPS required')
    headers={'User-Agent':UA}
    if token: headers['Authorization']='Bearer '+token
    return urlopen(Request(url,headers=headers),timeout=120)

def acquire(repo,tag,name,wanted,bin_dir,notices):
    suffix='latest' if tag=='latest' else 'tags/'+tag
    with get_url(f'https://api.github.com/repos/{repo}/releases/{suffix}',os.getenv('GITHUB_TOKEN')) as response:
        meta=json.load(response)
    if meta.get('draft') or meta.get('prerelease'): raise RuntimeError('Expected stable vendor release')
    asset=next(a for a in meta['assets'] if a['name']==name)
    digest=asset.get('digest') or ''
    if not digest.startswith('sha256:') or len(digest)!=71:
        raise RuntimeError(f'{name}: missing vendor SHA256')
    url=asset['browser_download_url']
    if not url.startswith('https://github.com/'): raise RuntimeError('Unexpected binary download host')
    with tempfile.TemporaryDirectory() as tmp:
        archive=Path(tmp)/name
        hashobj=hashlib.sha256()
        count=0
        with get_url(url) as response, archive.open('wb') as f:
            while chunk:=response.read(1024*1024):
                count+=len(chunk)
                if count>500*1024*1024: raise RuntimeError('Unexpected binary size')
                hashobj.update(chunk);f.write(chunk)
        if count!=asset['size'] or hashobj.hexdigest()!=digest[7:].lower():
            raise RuntimeError(f'{name}: vendor checksum mismatch')
        if name.endswith('.exe'):
            shutil.copy2(archive,bin_dir/name)
        else:
            with ZipFile(archive) as z:
                for target in wanted:
                    match=[i for i in z.infolist() if not i.is_dir() and Path(i.filename).name==target]
                    if len(match)!=1: raise ValueError(f'Missing/ambiguous {target}')
                    with z.open(match[0]) as src, (bin_dir/target).open('wb') as dst: shutil.copyfileobj(src,dst)
                # Include vendor documentation and license files from the archive.
                for idx,item in enumerate(z.infolist()):
                    base=Path(item.filename).name
                    if not item.is_dir() and item.file_size<2*1024*1024 and any(k in base.lower() for k in ('license','licence','copying','readme','notice','source')):
                        (notices/f'{repo.split("/")[0]}-{idx}-{base}').write_bytes(z.read(item))
    # Save exact release metadata and source link for audit and redistribution review.
    source='https://github.com/'+repo+'/tree/'+meta['tag_name']
    entry={'repository':repo,'version':meta['tag_name'],'asset':name,'url':url,'sha256':digest[7:],
           'release_url':meta['html_url'],'source':source,'vendor_release_notes':meta.get('body','')}
    return entry

def build():
    if sys.platform!='win32' or platform.machine().lower() not in ('amd64','x86_64'):
        raise RuntimeError('Build on 64-bit Windows. Cross-compiling is not supported.')
    os.chdir(ROOT)
    subprocess.run([sys.executable,'-m','PyInstaller','--noconfirm','--clean','--onedir',
        '--windowed','--name','YT-Clip-Monkey','--hidden-import','pystray._win32','--hidden-import','tkinter',
        '--add-data','YT-Clip-Monkey.user.js;.', '--add-data','portable-version.json;.',
        *[arg for name in ('server.py','portable_app.py','YT-Clip-Monkey.user.js','portable-version.json') for arg in ('--add-data',name+';baseline')],
        'portable_launcher.py'],check=True)
    dist=ROOT/'dist'/'YT-Clip-Monkey'
    bin_dir=dist/'bin';bin_dir.mkdir(exist_ok=True)
    notices=dist/'third-party';notices.mkdir(exist_ok=True)
    provenance=[acquire(*spec,bin_dir,notices) for spec in BINARIES]
    (notices/'vendor-manifest.json').write_text(json.dumps(provenance,indent=2),encoding='utf-8')
    (notices/'README.txt').write_text(
        'Vendor binaries: yt-dlp, Deno and FFmpeg. See vendor-manifest.json for exact release, checksums, source and notices.\n'
        'This preview build is intended for personal evaluation. Review upstream license and corresponding-source obligations before redistributing.\n',
        encoding='utf-8')
    shutil.copy2(ROOT/'PORTABLE.md',dist/'README.md')
    shutil.copy2(ROOT/'portable-version.json',dist/'version.json')
    # Frozen executable is a GUI app, so use subprocess.wait rather than shell launch.
    result=subprocess.run([str(dist/'YT-Clip-Monkey.exe'),'--smoke-test'],timeout=120)
    marker=dist/'data'/'smoke.ok'
    if result.returncode or not marker.is_file() or marker.read_text()!='PASS':
        log=dist/'data'/'helper.log'
        if log.exists(): print(log.read_text(encoding='utf-8',errors='replace'))
        raise RuntimeError('Frozen Windows smoke test failed')
    # Simulate a later app-only release using the same bundled launcher.
    import portable_update as updater
    with tempfile.TemporaryDirectory() as tmp:
        fixture=Path(tmp)
        for name in updater.FILES: shutil.copy2(ROOT/name,fixture/name)
        old=json.loads((fixture/"portable-version.json").read_text())
        test_version=VERSION.rsplit(".",1)[0]+"."+str(int(VERSION.rsplit(".",1)[1])+1)
        old["version"]=test_version
        (fixture/"portable-version.json").write_text(json.dumps(old),encoding="utf-8")
        js=fixture/"YT-Clip-Monkey.user.js"
        js.write_text(js.read_text(encoding="utf-8").replace("@version      "+VERSION,"@version      "+test_version),encoding="utf-8")
        (fixture/"portable-update.json").write_bytes(updater.make_manifest(fixture))
        store=updater.Store(dist,VERSION,ROOT)
        assert store.stage(VERSION,lambda name,limit:(fixture/name).read_bytes())==("ready",test_version)
        marker.unlink()
        result=subprocess.run([str(dist/'YT-Clip-Monkey.exe'),'--smoke-test'],timeout=120)
        state=store.state()
        if result.returncode or not marker.is_file() or state.get("active")!=test_version or state.get("trial"):
            log=dist/'data'/'helper.log'
            if log.exists(): print(log.read_text(encoding='utf-8',errors='replace'))
            raise RuntimeError('Frozen overlay update smoke test failed')
    shutil.rmtree(dist/'data')
    out=ROOT/'dist'/f'YT-Clip-Monkey-portable-v{VERSION}-windows-x64.zip'
    with ZipFile(out,'w',compression=ZIP_DEFLATED,compresslevel=6) as z:
        for file in sorted(dist.rglob('*')):
            if file.is_file(): z.write(file,Path('YT-Clip-Monkey')/file.relative_to(dist))
    digest=hashlib.file_digest(out.open('rb'),'sha256').hexdigest()
    (out.with_suffix('.zip.sha256')).write_text(f'{digest}  {out.name}\n')
    print(f'PASSED Windows frozen smoke test: {out} ({out.stat().st_size:,} bytes) SHA256 {digest}')

if __name__=='__main__': build()
