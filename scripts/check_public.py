"""Check publication candidates without inspecting ignored local credentials."""
from pathlib import Path
import re,subprocess,sys

ROOT=Path(__file__).resolve().parents[1]
FORBIDDEN_SUFFIXES={'.dpapi','.har','.pcap','.pcapng','.apk','.zip','.log','.png','.jpg','.jpeg'}
FORBIDDEN_PARTS={'private','work','outputs','dist','.venv','node_modules'}
PATTERNS={
    'JWT':re.compile(r'\beyJ[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}\.[A-Za-z0-9_-]{12,}'),
    'private key':re.compile(r'-----BEGIN (?:RSA |EC |OPENSSH )?PRIVATE KEY-----'),
    'GitHub token':re.compile(r'\b(?:gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{30,})'),
    'personal Windows path':re.compile(r'[A-Za-z]:[\\/]+Users[\\/]+(?!Public\b)[^\\/\s]+',re.I),
    'literal bearer token':re.compile(r'\bBearer\s+[A-Za-z0-9_.-]{24,}',re.I),
}

def candidate_paths(root=ROOT):
    result=subprocess.run(['git','ls-files','--cached','--others','--exclude-standard','-z'],cwd=root,capture_output=True)
    if result.returncode==0:
        return [root/path for path in result.stdout.decode('utf-8').split('\0') if path]
    return [p for p in root.rglob('*') if p.is_file() and not any(x in FORBIDDEN_PARTS|{'.git','__pycache__'} for x in p.relative_to(root).parts)]

def audit(paths,root=ROOT):
    findings=[]
    for path in paths:
        rel=path.relative_to(root)
        if path.is_symlink() or any(p in FORBIDDEN_PARTS for p in rel.parts) or path.suffix.lower() in FORBIDDEN_SUFFIXES:
            findings.append((rel.as_posix(),'runtime/binary file'));continue
        raw=path.read_bytes()
        try:text=raw.decode('utf-8')
        except UnicodeDecodeError:findings.append((rel.as_posix(),'non-UTF-8 file'));continue
        for label,pattern in PATTERNS.items():
            if pattern.search(text):findings.append((rel.as_posix(),label))
    return findings

if __name__=='__main__':
    paths=candidate_paths();findings=audit(paths)
    for name,label in findings:print(f'{name}: {label}')
    if findings:raise SystemExit(1)
    print(f'Publication checks passed for {len(paths)} candidate files. No matching common secret patterns; manual review remains required.')
