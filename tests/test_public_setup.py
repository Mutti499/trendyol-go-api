import argparse,importlib.util,json,sys,tempfile,unittest
from pathlib import Path
from unittest.mock import Mock,patch
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import client,tgo

class AddressTests(unittest.TestCase):
    def setUp(self):
        self.client=client.Client.__new__(client.Client);self.client.session={}

    def test_single_address_has_no_personal_title_requirement(self):
        address={'id':1,'addressTitle':'Office','neighborhoodName':'Example District'}
        with patch.object(self.client,'addresses',return_value=[address]):
            self.assertEqual(self.client.home_address(),address)

    def test_multiple_addresses_require_selection(self):
        with patch.object(self.client,'addresses',return_value=[{'id':1},{'id':2}]):
            with self.assertRaises(ValueError):self.client.home_address()

    def test_selected_address_is_used(self):
        self.client.session['deliveryAddressId']='2'
        with patch.object(self.client,'addresses',return_value=[{'id':1},{'id':2}]):
            self.assertEqual(self.client.home_address()['id'],2)

    def test_missing_selected_address_does_not_fall_back(self):
        self.client.session['deliveryAddressId']='99'
        with patch.object(self.client,'addresses',return_value=[{'id':1}]):
            with self.assertRaises(ValueError):self.client.home_address()

class ImportTests(unittest.TestCase):
    def test_import_normalizes_headers_and_drops_transport_headers(self):
        outline={'data':{'request':{'headers':{'Authorization':'Bearer synthetic','Host':'example.invalid','Content-Length':'1'}}}}
        with tempfile.TemporaryDirectory() as d:
            path=Path(d)/'outline.json';path.write_text(json.dumps(outline),encoding='utf-8')
            self.assertEqual(client.outline_headers(path),{'authorization':'Bearer synthetic'})

    def test_existing_session_cannot_be_overwritten(self):
        with tempfile.TemporaryDirectory() as d:
            session=Path(d)/'session.dpapi';session.write_bytes(b'existing')
            with patch.object(client,'SESSION',session),patch.object(client,'outline_headers',return_value={'authorization':'Bearer synthetic'}):
                with self.assertRaises(ValueError):client.import_session('synthetic')
            self.assertEqual(session.read_bytes(),b'existing')

class PublicationTests(unittest.TestCase):
    def test_forced_runtime_file_and_secret_are_detected_without_echo(self):
        spec=importlib.util.spec_from_file_location('public_audit',Path(__file__).resolve().parents[1]/'scripts/check_public.py')
        module=importlib.util.module_from_spec(spec);spec.loader.exec_module(module)
        with tempfile.TemporaryDirectory() as d:
            root=Path(d);private=root/'private';private.mkdir();secret=private/'session.dpapi';secret.write_bytes(b'opaque')
            source=root/'example.txt';source.write_text('Bearer '+'x'*32,encoding='utf-8')
            findings=module.audit([secret,source],root)
            self.assertEqual({label for _,label in findings},{'runtime/binary file','literal bearer token'})

if __name__=='__main__':unittest.main()
