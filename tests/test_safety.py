import io,json,sys,tempfile,unittest,urllib.error
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import tgo
from client import Client,ApiError

def cart(quantity=1,price=100):
    return {'totalProductCount':quantity,'totalPrice':price,'groupedProducts':[{'products':[{'itemId':'owned-1','productId':12,'quantity':quantity,'salePrice':price}]}] if quantity else []}

class CartOwnershipTests(unittest.TestCase):
    def setUp(self):
        self.temp=tempfile.TemporaryDirectory();self.addCleanup(self.temp.cleanup)
        self.path=Path(self.temp.name)/'operation.dpapi'
        self.patches=[patch.object(tgo,'LEDGER',self.path),patch.object(tgo,'crypt',lambda raw,decrypt=False:raw)]
        for p in self.patches:p.start();self.addCleanup(p.stop)

    def test_existing_cart_is_preserved(self):
        client=Mock();client.cart.return_value=cart();add=Mock()
        with self.assertRaises(ValueError):tgo.add_owned(client,'food',add)
        add.assert_not_called();self.assertFalse(self.path.exists())

    def test_null_groups_in_empty_server_cart(self):
        self.assertEqual(tgo.cart_summary({'totalProductCount':0,'groupedProducts':None,'channelSummary':None})['products'],[])

    def test_network_failure_records_pending_and_blocks_replay(self):
        client=Mock();client.cart.return_value=cart(0)
        with self.assertRaises(TimeoutError):tgo.add_owned(client,'food',Mock(side_effect=TimeoutError()))
        self.assertEqual(tgo.read_ledger()['phase'],'pending')
        add=Mock()
        with self.assertRaises(ValueError):tgo.add_owned(client,'food',add)
        add.assert_not_called()

    def test_user_changes_block_cleanup(self):
        original=cart();tgo.write_private(self.path,{'phase':'added','kind':'food','itemIds':['owned-1'],'fingerprint':tgo.fingerprint(original)})
        client=Mock();client.cart.return_value=cart(2)
        with self.assertRaises(ValueError):tgo.cleanup_owned(client)
        client.remove_food.assert_not_called()

    def test_cleanup_uses_only_recorded_item_ids(self):
        original=cart();tgo.write_private(self.path,{'phase':'added','kind':'food','itemIds':['owned-1'],'fingerprint':tgo.fingerprint(original)})
        client=Mock();client.cart.side_effect=[original,cart(0)]
        self.assertTrue(tgo.cleanup_owned(client)['testCartRestored'])
        client.remove_food.assert_called_once_with('owned-1')
        self.assertEqual(tgo.read_ledger()['phase'],'cleaned')

    def test_cleanup_failure_stays_pending(self):
        original=cart();tgo.write_private(self.path,{'phase':'added','kind':'food','itemIds':['owned-1'],'fingerprint':tgo.fingerprint(original)})
        client=Mock();client.cart.return_value=original;client.remove_food.side_effect=TimeoutError()
        with self.assertRaises(TimeoutError):tgo.cleanup_owned(client)
        self.assertEqual(tgo.read_ledger()['phase'],'cleanup_pending')

class SessionTests(unittest.TestCase):
    def client(self):
        c=Client.__new__(Client);c.headers={'authorization':'Bearer test'};c.session={'renewalVerified':True,'userId':7};return c

    def expired(self):return urllib.error.HTTPError('https://example.invalid',401,'Expired',{},io.BytesIO(b'{}'))

    def test_expired_read_renews_and_retries_once(self):
        c=self.client();response=Mock();response.read.return_value=b'{"id":7}';response.__enter__=Mock(return_value=response);response.__exit__=Mock(return_value=False)
        with patch('client.urllib.request.urlopen',side_effect=[self.expired(),response]) as request,patch.object(c,'renew_session') as renew:
            self.assertEqual(c.request('member','user')['id'],7)
            renew.assert_called_once();self.assertEqual(request.call_count,2)

    def test_expired_mutation_is_not_replayed(self):
        c=self.client()
        with patch('client.urllib.request.urlopen',side_effect=self.expired()) as request,patch.object(c,'renew_session') as renew:
            with self.assertRaises(ApiError):c.request('food','carts/items',method='POST',body={})
            renew.assert_called_once();self.assertEqual(request.call_count,1)

    def test_different_account_token_is_not_saved(self):
        c=self.client();original=c.headers['authorization']
        with patch.object(c,'request',side_effect=[{'accessToken':'other-account','tokenType':'Bearer'},{'id':8}]),patch.object(c,'save_session') as save:
            with self.assertRaises(RuntimeError):c.renew_session()
            self.assertEqual(c.headers['authorization'],original);save.assert_not_called()

    def test_home_address_must_be_unambiguous(self):
        c=self.client();home={'addressTitle':'ev','neighborhoodName':'Example District'}
        with patch.object(c,'addresses',return_value=[home,home]):
            with self.assertRaises(ValueError):c.home_address()

    def test_preflight_reads_total_after_shipping(self):
        c=self.client();c.cart=Mock(side_effect=[cart(price=100),cart(price=125)])
        c.set_shipping=Mock();c.saved_cards=Mock(return_value={'creditCards':[{'creditCardId':9,'creditCardName':'Saved','cvvRequired':False}]})
        c.request=Mock(return_value={'lastUsedCreditCardId':9});c.session_status=Mock(return_value={})
        self.assertEqual(c.checkout_preflight('food')['total'],125)

if __name__=='__main__':unittest.main()
