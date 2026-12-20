"""Build a public archive from an explicit reviewed source allowlist."""
from pathlib import Path
import hashlib,json,zipfile
from check_public import audit

ROOT=Path(__file__).resolve().parents[1]
FILES=(
    'README.md','AGENTS.md','CONTRIBUTING.md','SECURITY.md','LICENSE','THIRD_PARTY_NOTICES.md','.gitignore',
    '.github/workflows/tests.yml','.github/ISSUE_TEMPLATE/bug_report.md',
    'docs/API_FLOW.md','docs/PROVENANCE.md','docs/QUICKSTART.md','CHANGELOG.md','TRACKING.md','client.py','tgo.py','payment.py','discovery.py','tracking.py','panel_server.py','onboarding.py',
    'tests/test_safety.py','tests/test_payment.py','tests/test_public_setup.py','tests/test_tracking.py','tests/test_onboarding.py',
    'scripts/check_public.py','scripts/build_release.py',
)

def build():
    paths=[ROOT/name for name in FILES]
    findings=audit(paths,ROOT)
    if findings:raise ValueError('Publication audit failed; inspect filenames with scripts/check_public.py')
    manifest={'format':1,'kind':'experimental-research-source',
              'version':'0.1.0-alpha.1',
              'liveObservationsAsOf':'2026-10-08','successfulEndToEndOrderVerified':False,
              'trackingReadObservationsAsOf':'2026-10-23','activeTrackingTransitionsLiveVerified':False,
              'historicalLineByLineProvenanceVerified':False,
              'sourceAttribution':'THIRD_PARTY_NOTICES.md','provenanceRecord':'docs/PROVENANCE.md',
              'files':{name:hashlib.sha256((ROOT/name).read_bytes()).hexdigest() for name in FILES}}
    target=ROOT/'dist'/'trendyol-go-api-research.zip';target.parent.mkdir(exist_ok=True)
    with zipfile.ZipFile(target,'w',zipfile.ZIP_DEFLATED) as archive:
        for name in FILES:archive.write(ROOT/name,name)
        archive.writestr('release_manifest.json',json.dumps(manifest,indent=2)+'\n')
    with zipfile.ZipFile(target) as archive:
        assert set(archive.namelist())==set(FILES)|{'release_manifest.json'}
        for name,digest in manifest['files'].items():assert hashlib.sha256(archive.read(name)).hexdigest()==digest
    print(f'Public draft archive verified: {len(FILES)} source files plus a SHA-256 manifest.')
    print(target.name)
    return target

if __name__=='__main__':build()
