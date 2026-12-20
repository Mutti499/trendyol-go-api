import json,subprocess,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import onboarding,tgo


class OnboardingTests(unittest.TestCase):
    def test_setup_checks_presence_without_reading_credentials(self):
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory);(root/'private').mkdir()
            (root/'private'/'session.dpapi').write_bytes(b'not valid credentials')
            with patch.object(Path,'read_bytes',side_effect=AssertionError('Do not decrypt for setup')):
                result=onboarding.setup_status(root)
            self.assertTrue(result['sessionFilePresent'])
            self.assertFalse(result['authenticationVerified'])
            self.assertFalse(result['credentialsRead'])

    def test_demo_requires_neither_account_nor_lock_and_finishes(self):
        with patch.object(tgo,'Client',side_effect=AssertionError('No account access')):
            result=tgo.run(tgo.parser().parse_args(['demo']))
        self.assertTrue(result['synthetic'])
        self.assertFalse(result['orderPlaced'])
        self.assertEqual(result['frames'][-1]['status']['code'],'DELIVERED')
        self.assertIsNone(result['frames'][-1]['estimate']['remainingMinutes'])

    def test_cli_demo_on_clean_copy_does_not_create_private_directory(self):
        import shutil
        source=Path(__file__).resolve().parents[1]
        with tempfile.TemporaryDirectory() as directory:
            root=Path(directory)
            for name in ('tgo.py','client.py','discovery.py','tracking.py','onboarding.py'):
                shutil.copyfile(source/name,root/name)
            for command in ('demo','setup-status'):
                process=subprocess.run([sys.executable,'-B',str(root/'tgo.py'),command],capture_output=True,text=True)
                self.assertEqual(process.returncode,0,process.stderr)
                self.assertFalse(json.loads(process.stdout)['networkUsed'])
            self.assertFalse((root/'private').exists())
