"""Live verified Edenred preparation; final payment/OTP remains unverified."""
import json,base64
import datetime,urllib.request,urllib.parse,urllib.error,re
from html.parser import HTMLParser
from pathlib import Path
from client import Client,crypt

ROOT=Path(__file__).resolve().parent
CONTEXT=ROOT/'private'/'native-food-context.dpapi'
SUPPORTED='MULTINET;SODEXO;EDENRED;SETCARD;ON_DELIVERY'
POD='CARD;CASH;SODEXO_CARD;SODEXO_CODE;MULTINET_CARD;MULTINET_CODE;EDENRED_CARD;EDENRED_CODE;SETCARD_CARD;SETCARD_CODE;METROPOL_CARD;METROPOL_CODE;TOKENFLEX_MOBILE;TOKENFLEX_CODE;IWALLET_CODE;IWALLET_CARD;PAYEKART_CARD;PAYEKART_CODE'

def food_client(base):
    if not CONTEXT.exists():raise ValueError('Verified native food context is missing; capture it from the same account')
    current=Client();current.headers=json.loads(crypt(CONTEXT.read_bytes(),True))
    # Do not regenerate a native payment token through the grocery renewal flow.
    current.session={}
    expected=base.request('member','user',{'appName':'TrendyolGo','channelId':3})['id']
    actual=current.request('member','user',{'appName':'TrendyolGo','channelId':4})['id']
    if actual!=expected:raise ValueError('Native payment context belongs to a different account')
    return current

def edenred_prepare(base):
    from tgo import read_ledger
    record=read_ledger()
    if record.get('phase')=='pending' and record.get('paymentStatus') in ('awaiting_otp','response_received_requires_inspection','otp_in_flight','otp_response_requires_order_verification'):
        raise ValueError('An Edenred payment challenge is pending; do not replace its context')
    c=food_client(base);a=c.home_address();address_id=a.get('id',a.get('addressId'))
    params={'cartContext':'payment','latitude':a['lat'],'longitude':a['lon'],
            'cityId':a['cityCode'],'districtId':a['districtId'],'addressId':address_id,
            'isFetchingFromCart':'false','shouldResetSmallBasketFee':'false',
            'appName':'TrendyolGo','channelId':4}
    cart=c.request('food','carts',params)
    if not cart.get('totalProductCount'):raise ValueError('Food cart is empty')
    c.set_shipping('food')
    card=c.request('food_cards','food-card/EDENRED')
    if not card.get('cardKey'):raise ValueError('Saved Edenred card is unavailable')
    body={'paymentType':'payWithMealCard','data':{'method':'EDENRED',
          'cardHashId':card['cardHashKey'],'binCode':card['bincode'],
          'savedCardId':int(card['cardKey']),'savedCard':True}}
    c.headers.update({'x-supported-payment-options':SUPPORTED,'x-supported-payment-pod-options':POD})
    features=c.headers.get('x-features','').split(';')
    if 'PICKUP_FEE_ENABLED' not in features:features.append('PICKUP_FEE_ENABLED')
    c.headers['x-features']=';'.join(features)
    result=c.request('https://payment.tgoapps.com/','v3/payment/options',method='POST',body=body)
    prices=result.get('prices',{});payment=result.get('payment',{})
    return {'provider':'EDENRED','savedCardAvailable':True,'paymentReady':payment.get('paymentReady',False),
            'total':prices.get('totalPrice'),'deliveryFee':prices.get('deliveryPrice'),
            'currency':'TRY','quantity':cart.get('totalProductCount'),
            'preparationVerified':True,'directApiPaymentVerified':False,'paymentSubmitted':False}

def challenge_form(html):
    class Form(HTMLParser):
        def __init__(self):super().__init__();self.action=None;self.inputs=[];self.method=None
        def handle_starttag(self,tag,attrs):
            a=dict(attrs)
            if tag=='form':self.action=a.get('action');self.method=a.get('method','').lower()
            if tag=='input':self.inputs.append(a.get('name'))
    form=Form();form.feed(html);url=urllib.parse.urlsplit(form.action or '')
    prefix='/checkout-paymentintegration-integrationgateway-service/callbacks/mealcard/EDENRED/payments/'
    if url.scheme!='https' or url.hostname!='api.tgoapis.com' or not url.path.startswith(prefix) or form.method!='post' or form.inputs!=['otpCode']:
        raise ValueError('Unrecognized Edenred challenge; do not send the code')
    return form.action

def edenred_begin(base,approved_total):
    from tgo import read_ledger,write_private,LEDGER,fingerprint
    record=read_ledger()
    if record.get('phase')!='added':raise ValueError('Payment needs a verified owned cart; reconcile the existing operation first')
    c=food_client(base);cart=c.cart('food')
    if fingerprint(cart)!=record.get('fingerprint'):raise ValueError('Cart changed since the agent addition')
    baseline=[o['id'] for o in base.order_summary()['orders']]
    prepared=edenred_prepare(base)
    if not prepared['paymentReady'] or prepared['total']!=approved_total:raise ValueError('Payment is not ready at the approved total')
    # A cart read after selection may replace payment context. Send immediately after preparation.
    record.update({'phase':'pending','paymentStatus':'request_in_flight','paymentChannel':'direct_api',
                   'paymentProvider':'EDENRED','approvedTotal':approved_total,'baselineOrderIds':baseline,
                   'requestStartedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'orderConfirmed':False})
    write_private(LEDGER,record)
    c.headers['x-features']=c.headers.get('x-features','')+';VAS_QUANTITY_ENABLED'
    result=c.request('https://payment.tgoapps.com/v2/','payment/pay',method='POST',allow_refresh=False,
                     body={'paymentOptions':[{'name':'payWithMealCard','cardNo':'','method':'EDENRED'}],
                           'callbackUrl':'https://tysuccess.com'})
    write_private(ROOT/'private'/'edenred-payment-response.dpapi',result)
    payload=result.get('json',result)
    challenge_form(payload.get('content',''))
    record['paymentStatus']='awaiting_otp';write_private(LEDGER,record)
    return {'provider':'EDENRED','total':approved_total,'currency':'TRY','otpRequired':True,
            'paymentInitiationVerified':True,'orderConfirmed':False}

def edenred_otp(code):
    from tgo import read_ledger,write_private,LEDGER
    if len(code)!=6 or not code.isascii() or not code.isdecimal():raise ValueError('Expected six digits')
    record=read_ledger()
    if record.get('otpSubmittedAt'):raise ValueError('OTP already submitted; verify the result before any retry')
    if record.get('paymentStatus') not in ('awaiting_otp','response_received_requires_inspection'):
        raise ValueError('No pending Edenred challenge')
    raw=json.loads(crypt((ROOT/'private'/'edenred-payment-response.dpapi').read_bytes(),True))
    action=challenge_form(raw.get('json',raw).get('content',''))
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    record.update({'otpSubmittedAt':datetime.datetime.now(datetime.timezone.utc).isoformat(),'paymentStatus':'otp_in_flight'})
    write_private(LEDGER,record)
    request=urllib.request.Request(action,data=urllib.parse.urlencode({'otpCode':code}).encode(),method='POST',
              headers={'Content-Type':'application/x-www-form-urlencoded','Origin':'https://api.tgoapis.com',
                       'User-Agent':'Mozilla/5.0 (Linux; Android 11) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36'})
    opener=urllib.request.build_opener(NoRedirect())
    try:response=opener.open(request,timeout=25)
    except urllib.error.HTTPError as error:response=error
    content=response.read().decode('utf-8','replace');location=response.headers.get('Location','')
    write_private(ROOT/'private'/'edenred-otp-response.dpapi',
                  {'httpStatus':response.status,'content':content.replace(code,'[OTP_REDACTED]'),
                   'location':location.replace(code,'[OTP_REDACTED]')})
    for stage in ('trendpay','complete'):
        action,fields=automatic_callback(content,stage)
        if stage=='trendpay' and fields['otpCode']!=code:raise ValueError('OTP callback value differs from the supplied code')
        record['paymentStatus']=stage+'_in_flight'
        record[stage+'SubmittedAt']=datetime.datetime.now(datetime.timezone.utc).isoformat();write_private(LEDGER,record)
        request=urllib.request.Request(action,data=urllib.parse.urlencode(fields).encode(),method='POST',
                headers={'Content-Type':'application/x-www-form-urlencoded','Origin':'https://api.tgoapis.com',
                         'User-Agent':'Mozilla/5.0 (Linux; Android 11) AppleWebKit/537.36 Chrome/120.0.0.0 Mobile Safari/537.36'})
        try:response=opener.open(request,timeout=25)
        except urllib.error.HTTPError as error:response=error
        content=response.read().decode('utf-8','replace');location=response.headers.get('Location','')
        write_private(ROOT/'private'/('edenred-'+stage+'-response.dpapi'),
                      {'httpStatus':response.status,'content':content.replace(code,'[OTP_REDACTED]'),
                       'location':location.replace(code,'[OTP_REDACTED]')})
    result=completion_result(location)
    write_private(ROOT/'private'/'edenred-payment-result.dpapi',result)
    payload=result.get('json',result);errors=payload.get('errors') or []
    if result.get('statusCode',payload.get('statusCode'))==400:
        record['paymentStatus']='payment_failed';write_private(LEDGER,record)
        return {'paymentSucceeded':False,'orderConfirmed':False,'errors':[{'title':e.get('title'),'message':e.get('message')} for e in errors]}
    record['paymentStatus']='completion_response_requires_order_verification';write_private(LEDGER,record)
    return {'httpStatus':response.status,'resultAvailable':True,'orderConfirmed':False,
            'nextStep':'Read orders and verify a new order against the recorded baseline'}

def automatic_callback(html,stage):
    class Fields(HTMLParser):
        def __init__(self):super().__init__();self.fields={}
        def handle_starttag(self,tag,attrs):
            attrs=dict(attrs)
            if tag=='input':self.fields[attrs.get('name')]=attrs.get('value','')
    fields=Fields();fields.feed(html)
    match=re.search(r"var\s+actionUrl\s*=\s*'([^']+)'",html)
    if not match:raise ValueError('Missing expected payment callback; reconcile before retrying')
    action=urllib.parse.unquote(json.loads('"'+match[1]+'"'));url=urllib.parse.urlsplit(action)
    valid=url.scheme=='https' and url.port in (None,443) and url.username is None and url.password is None
    if stage=='trendpay':
        valid=valid and url.hostname=='api.tgoapis.com' and bool(re.fullmatch(r'/checkout-paymentcore-trendpay-service/callbacks/TGO_\d+/[0-9a-fA-F]+',url.path)) and set(fields.fields)=={'otpCode'}
    elif stage=='complete':
        valid=valid and url.hostname=='payment.trendyol.com' and bool(re.fullmatch(r'/v2/payment/[^/]+/complete',url.path)) and set(fields.fields)=={'mdStatus','success','paymentId'}
    else:valid=False
    if not valid:raise ValueError('Unrecognized payment callback; do not transmit its fields')
    return action,fields.fields

def completion_result(location):
    url=urllib.parse.urlsplit(location)
    if url.scheme!='https' or url.hostname!='tysuccess.com':raise ValueError('Unknown payment result destination')
    values=urllib.parse.parse_qs(url.fragment).get('payment-result')
    if not values:raise ValueError('Missing payment result; reconcile before retrying')
    try:result=json.loads(values[0])
    except json.JSONDecodeError:
        encoded=values[0].replace(' ','+');encoded+='='*(-len(encoded)%4)
        result=json.loads(base64.urlsafe_b64decode(encoded))
    if not isinstance(result,dict):raise ValueError('Invalid payment result')
    return result

def reconcile_failed_edenred(base):
    from tgo import read_ledger,write_private,LEDGER,fingerprint
    record=read_ledger()
    if record.get('phase')!='pending':raise ValueError('No pending failed payment to reconcile')
    result=json.loads(crypt((ROOT/'private'/'edenred-payment-result.dpapi').read_bytes(),True))
    payload=result.get('json',result);errors=payload.get('errors') or []
    if result.get('statusCode',payload.get('statusCode'))!=400 or not any(e.get('title')=='PAY_ERROR' and e.get('data',{}).get('success') is False for e in errors):
        raise ValueError('Payment result is not a definitive failure')
    orders=base.order_summary()['orders'];baseline=set(record.get('baselineOrderIds',[]))
    if any(o['id'] not in baseline for o in orders):raise ValueError('New order exists; investigate instead of retrying payment')
    cart=food_client(base).cart('food')
    if fingerprint(cart)!=record.get('fingerprint'):raise ValueError('Cart changed; preserve it')
    stamp=datetime.datetime.now(datetime.timezone.utc).strftime('%Y%m%dT%H%M%SZ')
    write_private(ROOT/'private'/('edenred-failed-'+stamp+'.dpapi'),{'ledger':record,'result':result})
    restored={k:v for k,v in record.items() if k in ('kind','startedAt','fingerprint','itemIds','waterProduct')}
    restored.update({'phase':'added','previousPaymentReconciled':'definitive_failure_no_new_order'})
    write_private(LEDGER,restored)
    return {'previousPaymentFailed':True,'newOrderFound':False,'ownedCartVerified':True}
