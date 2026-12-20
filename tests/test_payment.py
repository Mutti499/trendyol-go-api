import json,sys,unittest,base64
from pathlib import Path
from unittest.mock import patch,Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
import payment,tgo
import urllib.parse

FORM='<form method="post" action="https://api.tgoapis.com/checkout-paymentintegration-integrationgateway-service/callbacks/mealcard/EDENRED/payments/test"><input name="otpCode"></form>'

class PaymentTests(unittest.TestCase):
    def test_pending_challenge_blocks_preparation_before_network(self):
        with patch.object(tgo,'read_ledger',return_value={'phase':'pending','paymentStatus':'awaiting_otp'}),patch.object(payment,'food_client') as client:
            with self.assertRaises(ValueError):payment.edenred_prepare(Mock())
            client.assert_not_called()

    def test_foreign_callback_is_rejected(self):
        with self.assertRaises(ValueError):payment.challenge_form(FORM.replace('api.tgoapis.com','example.invalid'))

    def test_extra_sensitive_fields_are_rejected(self):
        with self.assertRaises(ValueError):payment.challenge_form(FORM.replace('</form>','<input name="cardNo"></form>'))

    def test_duplicate_otp_is_blocked_before_network(self):
        with patch.object(tgo,'read_ledger',return_value={'otpSubmittedAt':'already'}),patch.object(payment.urllib.request,'build_opener') as opener:
            with self.assertRaises(ValueError):payment.edenred_otp('123456')
            opener.assert_not_called()

    def test_code_echo_is_not_saved_and_redirect_is_not_followed(self):
        first='<input name="otpCode" value="123456"><script>var actionUrl = \'https://api.tgoapis.com/checkout-paymentcore-trendpay-service/callbacks/TGO_42/abcdef\';</script>'
        second='<input name="mdStatus" value="null"><input name="success" value="true"><input name="paymentId" value="42"><script>var actionUrl = \'https://payment.trendyol.com/v2/payment/test/complete\';</script>'
        final='https://tysuccess.com/#'+urllib.parse.urlencode({'payment-result':json.dumps({'statusCode':200,'json':{'success':True,'orderParentId':42}})})
        replies=[]
        for status,content,location in [(200,first,''),(200,second,''),(302,'echo 123456',final)]:
            reply=Mock();reply.status=status;reply.read.return_value=content.encode();reply.headers={'Location':location};replies.append(reply)
        opener=Mock();opener.open.side_effect=replies
        ledger={'paymentStatus':'awaiting_otp'}
        with patch.object(tgo,'read_ledger',return_value=ledger),patch.object(tgo,'write_private') as save,patch.object(Path,'read_bytes',return_value=json.dumps({'json':{'content':FORM}}).encode()),patch.object(payment,'crypt',lambda raw,decrypt=False:raw),patch.object(payment.urllib.request,'build_opener',return_value=opener) as build:
            result=payment.edenred_otp('123456')
            for call in save.call_args_list:self.assertNotIn('123456',json.dumps(call.args[1]))
            self.assertFalse(result['orderConfirmed'])
            self.assertEqual(opener.open.call_count,3)
            self.assertIsInstance(build.call_args.args[0],payment.urllib.request.HTTPRedirectHandler)
            self.assertIsNone(build.call_args.args[0].redirect_request(None,None,None,None,None,None))

    def test_automatic_callback_cannot_forward_otp_to_another_host(self):
        html='<input name="otpCode" value="123456"><script>var actionUrl = \'https://example.invalid/checkout-paymentcore-trendpay-service/callbacks/TGO_42/abcdef\';</script>'
        with self.assertRaises(ValueError):payment.automatic_callback(html,'trendpay')

    def test_native_base64_result_is_decoded(self):
        expected={'statusCode':400,'json':{'errors':[{'title':'PAY_ERROR','message':'expired'}]}}
        encoded=base64.b64encode(json.dumps(expected).encode()).decode()
        location='https://tysuccess.com/#'+urllib.parse.urlencode({'payment-result':encoded})
        self.assertEqual(payment.completion_result(location),expected)

if __name__=='__main__':unittest.main()
