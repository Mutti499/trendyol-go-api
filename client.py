"""Unofficial authenticated research client; own-account credentials required."""
import argparse, ctypes, json, urllib.request, urllib.parse, urllib.error, base64, datetime, sys
from pathlib import Path

SESSION=Path(__file__).parent/'private'/'session.dpapi'
API='https://api.tgoapis.com/'
SERVICES={
 'member':'localcommerce-member-zeususer-service/',
 'auth':'localcommerce-member-login-app-service/',
 'restaurants':'meal-mmrestaurant-sfxrestaurantsearch-santral/',
 'menu':'meal-mmrestaurant-sfxrestaurantdetail-santral/',
 'product':'meal-mmrestaurant-sfxpdp-santral/',
 'food':'meal-mmcheckout-sfxcarts-santral/',
 'water':'localcommerce-atlas-grocery-checkout-service/',
 'water_items':'grocery-mgcheckout-sfxcarts-santral/',
 'cards':'meal-mmcheckout-sfxpaymentcards-santral/',
 'food_cards':'meal-mmcheckout-sfxfoodcards-santral/',
 'bundle':'meal-mmcheckout-sfxorderbundle-santral/',
}
class ApiError(RuntimeError):
 def __init__(self,status,payload):
  super().__init__(f'HTTP {status}');self.status=status;self.payload=payload
class Blob(ctypes.Structure):
 _fields_=[('size',ctypes.c_ulong),('data',ctypes.POINTER(ctypes.c_ubyte))]
def crypt(raw,decrypt=False):
 buf=ctypes.create_string_buffer(raw); src=Blob(len(raw),ctypes.cast(buf,ctypes.POINTER(ctypes.c_ubyte))); dst=Blob()
 fn=ctypes.windll.crypt32.CryptUnprotectData if decrypt else ctypes.windll.crypt32.CryptProtectData
 if not fn(ctypes.byref(src),None,None,None,None,1,ctypes.byref(dst)):raise ctypes.WinError()
 try:return ctypes.string_at(dst.data,dst.size)
 finally:ctypes.windll.kernel32.LocalFree(dst.data)
def outline_headers(path):
 value=json.loads(Path(path).read_text(encoding='utf-8-sig'))
 if 'result' in value:value=json.loads(value['result']['content'][0]['text'])
 request=value.get('data',value)['request']
 excluded={'host','connection','accept-encoding','content-length','if-modified-since','if-none-match'}
 headers={k.lower():v for k,v in request['headers'].items() if k.lower() not in excluded}
 if not isinstance(headers.get('authorization'),str) or not headers['authorization']:
  raise ValueError('The authorized capture must include an authorization header')
 return headers

def import_session(outline_path):
 headers=outline_headers(outline_path)
 if SESSION.exists():raise ValueError('Session already exists; preserve it and review before replacing credentials')
 SESSION.parent.mkdir(parents=True,exist_ok=True)
 SESSION.write_bytes(crypt(json.dumps({'headers':headers,'session':{}}).encode()))

class Client:
 def __init__(self):
  if not SESSION.is_file():raise ValueError('No account session. Run: python tgo.py setup-status. Import your own authorized capture before using account commands.')
  if sys.platform!='win32':raise ValueError('Account commands require Windows DPAPI. Use demo for offline evaluation.')
  stored=json.loads(crypt(SESSION.read_bytes(),True))
  self.headers=stored.get('headers',stored);self.session=stored.get('session',{})
 def save_session(self):
  SESSION.parent.mkdir(parents=True,exist_ok=True)
  temp=SESSION.with_suffix('.tmp')
  temp.write_bytes(crypt(json.dumps({'headers':self.headers,'session':self.session}).encode()))
  temp.replace(SESSION)
 def session_status(self):
  parts=self.headers.get('authorization','').split();token=parts[-1] if parts else '';expiry=None
  try:
   p=token.split('.')[1];expiry=json.loads(base64.urlsafe_b64decode(p+'='*(-len(p)%4))).get('exp')
  except (IndexError,ValueError):pass
  return {'expiresAt':datetime.datetime.fromtimestamp(expiry,datetime.timezone.utc).isoformat() if expiry else None,'expired':bool(expiry and expiry<=datetime.datetime.now(datetime.timezone.utc).timestamp()),'renewalRouteVerified':bool(self.session.get('renewalVerified'))}
 def renew_session(self):
  expected=self.session.get('userId')
  if expected is None:expected=self.request('member','user',{'appName':'TrendyolGo','channelId':3},allow_refresh=False)['id']
  response=self.request('auth','auth/token/regenerate',method='POST',allow_refresh=False)
  token=response.get('accessToken')
  if not isinstance(token,str) or not token:raise RuntimeError('Renewal response missing accessToken')
  old=self.headers['authorization']
  self.headers['authorization']=response.get('tokenType','Bearer')+' '+token
  try:
   user=self.request('member','user',{'appName':'TrendyolGo','channelId':3},allow_refresh=False)
   if user.get('id')!=expected:raise RuntimeError('Renewed session identity mismatch')
  except Exception:
   self.headers['authorization']=old;raise
  self.session.update({'userId':expected,'renewalVerified':True,'refreshToken':response.get('refreshToken'),'expiresIn':response.get('expiresIn')})
  self.save_session()
  return self.session_status()
 def request(self,service,path,params=None,method='GET',body=None,allow_refresh=True):
  url=(service if service.startswith('https://') else API+SERVICES[service])+path
  if params:url+=('&' if '?' in url else '?')+urllib.parse.urlencode(params)
  req=urllib.request.Request(url,headers=self.headers,method=method,data=None if body is None else json.dumps(body).encode())
  try:
   with urllib.request.urlopen(req,timeout=25) as response:
    raw=response.read()
    return json.loads(raw) if raw.strip() else {'httpStatus':response.status}
  except urllib.error.HTTPError as error:
   raw=error.read().decode('utf-8','replace')
   try:payload=json.loads(raw)
   except ValueError:payload={'message':raw[:300]}
   if error.code==401 and allow_refresh and self.session.get('renewalVerified'):
    self.renew_session()
    if method=='GET':return self.request(service,path,params,method,body,allow_refresh=False)
    payload={'message':'Session renewed; mutation was not replayed','originalError':payload}
   raise ApiError(error.code,payload) from None
 def addresses(self):return self.request('member','addresses')['addresses']
 def home_address(self):
  addresses=self.addresses();selected=self.session.get('deliveryAddressId')
  matches=addresses if selected is None else [a for a in addresses if str(a.get('id',a.get('addressId')))==str(selected)]
  if len(matches)!=1:raise ValueError('Select exactly one saved address with select-address before continuing')
  return matches[0]
 def location(self):
  a=self.home_address()
  return {'latitude':a['lat'],'longitude':a['lon']}
 def restaurants(self):return self.request('restaurants','restaurants/search',self.location())
 def food_search(self,query,page=1):
  return self.request('https://api.tgoapis.com/web-restaurant-apirestaurant-santral/',
                      'restaurants/in/search',dict(self.location(),searchQuery=query,pageSize=50,page=page))
 def order_summary(self,page=1):
  result=self.request('https://api.tgoapis.com/web-checkout-apicheckout-santral/',
                      'orders',{'page':page,'pageSize':10})
  return {'orders':[{'id':o.get('id'),'date':o.get('orderDate'),
                    'total':(o.get('price') or {}).get('totalPrice'),
                    'status':(o.get('status') or {}).get('status'),
                    'storeId':(o.get('store') or {}).get('id'),
                    'storeName':(o.get('store') or {}).get('name'),
                    'productName':(o.get('product') or {}).get('name')}
                   for o in result.get('orders',[])],'readOnly':True}
 def menu(self,restaurant_id):return self.request('menu',f'restaurants/{restaurant_id}',self.location())
 def cart(self,kind):
  if kind=='water':
   a=self.home_address()
   return self.request('water','carts',{'storeGroupType':'WATER','storeType':'WATER','cityId':a['cityCode'],'districtId':a['districtId'],'lat':a['lat'],'lon':a['lon'],'isFlashSale':'false','isDeliveryPriceProgressActive':'true'})
  return self.request(kind,'carts')
 def payment_options(self):return self.request('https://payment.tgoapps.com/','v3/payment/options')
 def saved_cards(self,kind='food'):
  return self.request('cards' if kind=='food' else 'water_items','credit-cards',{'source':'PAY'})
 def edenred_status(self):
  """Read saved meal card without returning card identifiers or numbers."""
  card=self.request('food_cards','food-card/EDENRED')
  return {'provider':'EDENRED','savedCardAvailable':bool(card.get('cardKey')),
          'directApiPaymentVerified':False,'paymentSubmitted':False}
 def set_shipping(self,kind):
  a=self.home_address();address_id=a.get('id',a.get('addressId'))
  if address_id is None:raise RuntimeError('Saved address ID missing')
  if kind=='food':
   return self.request('food','shipping',method='POST',body={'shippingAddressId':address_id,'invoiceAddressId':address_id})
  return self.request('food' if kind=='food' else 'water_items','shipping',method='POST',body={'deliveryAddressId':address_id,'invoiceAddressId':address_id,'latitude':a['lat'],'longitude':a['lon']})
 def food_bundle(self):return self.request('bundle','info',self.location())
 def water_contracts(self):
  a=self.home_address();address_id=a.get('id',a.get('addressId'))
  return self.request('water_items','carts/contracts',{'displayType':'WATER'},method='POST',body={'shippingAddressId':address_id,'invoiceAddressId':address_id})
 def checkout_preflight(self,kind):
  if kind not in ('food','water'):raise ValueError('Unknown cart kind')
  cart=self.cart(kind)
  if not cart.get('totalProductCount'):raise ValueError('Cart is empty')
  self.set_shipping(kind)
  cart=self.cart(kind)
  cards=self.saved_cards(kind).get('creditCards',[])
  user=self.request('member','user',{'appName':'TrendyolGo','channelId':3})
  selected=next((card for card in cards if card['creditCardId']==user.get('lastUsedCreditCardId')),None)
  if selected is None and len(cards)==1:selected=cards[0]
  if kind=='water':self.water_contracts()
  return {'kind':kind,'quantity':cart['totalProductCount'],'total':cart['totalPrice'],'currency':'TRY','savedCardAvailable':selected is not None,'selectedCardName':selected.get('creditCardName') if selected else None,'cvvRequired':selected.get('cvvRequired') if selected else None,'session':self.session_status(),'paymentSubmitted':False,'paymentExecution':'application_checkout','directApiPaymentVerified':False}
 def food_context(self):
  a=self.home_address()
  return {'latitude':a['lat'],'longitude':a['lon'],'cityId':a['cityCode'],'districtId':a['districtId']}
 def product_options(self,restaurant_id,product_id,category_id,section_ids,quantity=1):
  return self.request('product',f'restaurants/{restaurant_id}/products/{product_id}',self.location(),method='POST',body={'quantity':quantity,'components':[],'categoryId':category_id,'sectionIds':str(section_ids)})
 def coupons(self):return self.request('food','carts/coupons',self.food_context())
 def apply_coupon(self,coupon_id,force_apply=False):
  return self.request('food','carts/coupons',self.food_context(),method='POST',body={'couponId':str(coupon_id),'forceApply':force_apply})
 def remove_coupon(self):return self.request('food','carts/coupons',self.food_context(),method='DELETE')
 def checkout_summary(self):
  cart=self.cart('food');summary=cart.get('channelSummary',{})
  return {'quantity':cart.get('totalProductCount'),'productTotal':summary.get('totalProductPrice'),'deliveryFee':summary.get('currentShippingInfo',{}).get('fee'),'total':cart.get('totalPrice'),'lines':summary.get('promotions',[])}
 def add_food(self,restaurant_id,product_id,quantity=1,modifier_products=None):
  if isinstance(quantity,bool) or not isinstance(quantity,int) or quantity<1:raise ValueError('Quantity must be a positive integer')
  a=self.home_address()
  return self.request('food','carts/items',{'cityId':a['cityCode'],'districtId':a['districtId']},method='POST',body={'storeId':restaurant_id,'productId':product_id,'quantity':quantity,'latitude':a['lat'],'longitude':a['lon'],'cityId':a['cityCode'],'isFlashSale':False,'storePickup':False,'modifierProducts':modifier_products or []})
 def remove_food(self,item_id):
  a=self.home_address()
  return self.request('food','carts/items/'+urllib.parse.quote(str(item_id),safe=''),{**self.location(),'cityId':a['cityCode'],'districtId':a['districtId']},method='DELETE')
 def add_water(self,product,quantity):
  if isinstance(quantity,bool) or not isinstance(quantity,int) or quantity<1:raise ValueError('Quantity must be a positive integer')
  body={k:product[k] for k in ('campaignId','contentId','listingId','merchantId','storeId')}
  body['storeId']=str(body['storeId'])
  body.update({**self.location(),'quantity':quantity,'isFlashSale':False})
  return self.request('water_items','carts/item/v2?includeBasket=true',method='POST',body=body)
 def remove_water(self,product):
  query={k:product[k] for k in ('campaignId','contentId','listingId','storeId')}
  query['isFlashSale']='false'
  return self.request('water_items','carts/item/v2?includeBasket=true',query,method='DELETE')

