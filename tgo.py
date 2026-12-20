"""Agent CLI with verified Edenred initiation and guarded OTP submission."""
import argparse, hashlib, json, sys, urllib.error
from contextlib import contextmanager
from datetime import datetime, timezone
from pathlib import Path
from client import Client, ApiError, SESSION, crypt
from discovery import TgoClient

ROOT=Path(__file__).resolve().parent
LEDGER=ROOT/'private'/'cart-operation.dpapi'

def write_private(path,data):
    path.parent.mkdir(parents=True,exist_ok=True)
    temporary=path.with_suffix('.tmp')
    temporary.write_bytes(crypt(json.dumps(data,ensure_ascii=False).encode()))
    temporary.replace(path)

def read_ledger():
    return json.loads(crypt(LEDGER.read_bytes(),True)) if LEDGER.exists() else {}

@contextmanager
def operation_lock():
    # Serialize both session renewal and cart writes across future agent processes.
    import msvcrt
    ROOT.joinpath('private').mkdir(parents=True,exist_ok=True)
    with ROOT.joinpath('private','operation.lock').open('a+b') as handle:
        handle.seek(0,2)
        if handle.tell()==0:handle.write(b'0');handle.flush()
        handle.seek(0)
        try:msvcrt.locking(handle.fileno(),msvcrt.LK_NBLCK,1)
        except OSError:raise ValueError('Another agent command is running; wait for it to finish') from None
        try:yield
        finally:
            handle.seek(0);msvcrt.locking(handle.fileno(),msvcrt.LK_UNLCK,1)

def products(cart):
    return [p for g in cart.get('groupedProducts') or [] for p in g.get('products') or []]

def fingerprint(cart):
    keys=('itemId','productId','contentId','listingId','quantity','salePrice','price','modifierProducts')
    snapshot=[{k:p[k] for k in keys if k in p} for p in products(cart)]
    snapshot.sort(key=lambda p:json.dumps(p,sort_keys=True))
    return hashlib.sha256(json.dumps({'count':cart.get('totalProductCount'),'items':snapshot},sort_keys=True).encode()).hexdigest()

def cart_summary(cart):
    return {'quantity':cart.get('totalProductCount'),'total':cart.get('totalPrice'),'currency':'TRY',
            'products':[{k:p.get(k) for k in ('itemId','productId','contentId','name','title','description','quantity','salePrice') if p.get(k) is not None} for p in products(cart)],
            'fees':cart.get('summary') or (cart.get('channelSummary') or {}).get('promotions') or []}

def water_search(client,query):
    address=client.home_address();discovery=TgoClient();discovery.common_headers.update(client.headers)
    return discovery.search(address['lat'],address['lon'],address['cityCode'],query)

def current_water_product(client,store_id,content_id):
    result=water_search(client,'damacana')
    store=next((s for s in result['stores'] if str(s.get('id'))==str(store_id)),None)
    if store is None or store.get('storeStatus',{}).get('status')!='OPEN':
        raise ValueError('Selected water store is unavailable')
    choices=[p for g in result['search'].get('items',[]) for p in g.get('products',[])
             if str(p.get('storeId'))==str(store_id) and p.get('contentId')==content_id]
    if len(choices)!=1:raise ValueError('Water selection is missing or ambiguous')
    return choices[0]

def add_owned(client,kind,add,water_product=None):
    previous=read_ledger()
    if previous.get('phase') in ('pending','added','cleanup_pending'):
        raise ValueError('An existing recorded operation needs reconciliation first')
    if client.cart(kind).get('totalProductCount'):
        raise ValueError('Cart already contains products; preserve it and ask how to proceed')
    record={'kind':kind,'phase':'pending','startedAt':datetime.now(timezone.utc).isoformat()}
    if water_product:record['waterProduct']={k:water_product[k] for k in ('campaignId','contentId','listingId','merchantId','storeId')}
    write_private(LEDGER,record)
    add()  # A failure/timeout leaves pending state. Never blindly replay.
    cart=client.cart(kind)
    if not cart.get('totalProductCount'):raise ValueError('No addition verified; reconcile pending operation')
    record.update({'phase':'added','fingerprint':fingerprint(cart),'itemIds':[p['itemId'] for p in products(cart) if p.get('itemId')]})
    write_private(LEDGER,record)
    return {'operationRecorded':True,'cart':cart_summary(cart),'paymentSubmitted':False}

def cleanup_owned(client):
    record=read_ledger()
    if record.get('phase')!='added':raise ValueError('No verified owned addition available for automatic cleanup')
    kind=record['kind'];cart=client.cart(kind)
    if fingerprint(cart)!=record['fingerprint']:
        raise ValueError('Cart changed after agent addition; preserve it and reconcile manually')
    if kind=='food' and not record.get('itemIds'):raise ValueError('Missing owned item IDs')
    record['phase']='cleanup_pending';write_private(LEDGER,record)
    if kind=='food':
        for item_id in record['itemIds']:client.remove_food(item_id)
    else:client.remove_water(record['waterProduct'])
    after=client.cart(kind)
    if after.get('totalProductCount'):raise ValueError('Cleanup outcome incomplete; do not blindly retry')
    record['phase']='cleaned';write_private(LEDGER,record)
    return {'testCartRestored':True,'kind':kind,'remainingQuantity':0}

def parser():
    p=argparse.ArgumentParser(description='Trendyol Go agent tools; payment requires a concrete user order')
    p.add_argument('--output',type=Path,help='Save result JSON to this explicit path')
    sub=p.add_subparsers(dest='command',required=True)
    sub.add_parser('demo',help='Show synthetic tracking stages without credentials or network')
    sub.add_parser('setup-status',help='Show offline setup guidance without reading credentials')
    sub.add_parser('doctor').add_argument('--live',action='store_true')
    sub.add_parser('session-status');sub.add_parser('renew-session')
    sub.add_parser('import-session').add_argument('--outline-file',type=Path,required=True)
    sub.add_parser('import-food-context').add_argument('--outline-file',type=Path,required=True)
    sub.add_parser('select-address').add_argument('--address-id',required=True)
    sub.add_parser('edenred-status')
    sub.add_parser('edenred-prepare')
    sub.add_parser('edenred-begin').add_argument('--approved-total',type=float,required=True)
    sub.add_parser('edenred-otp')
    sub.add_parser('edenred-reconcile-failure')
    search=sub.add_parser('food-search');search.add_argument('--query',required=True);search.add_argument('--page',type=int,default=1)
    sub.add_parser('orders').add_argument('--page',type=int,default=1)
    sub.add_parser('track').add_argument('--order-id')
    panel=sub.add_parser('tracking-serve');panel.add_argument('--host',default='127.0.0.1');panel.add_argument('--port',type=int,default=8765)
    sub.add_parser('restaurants')
    menu=sub.add_parser('menu');menu.add_argument('--restaurant-id',type=int,required=True)
    options=sub.add_parser('product-options')
    for name in ('restaurant-id','product-id','category-id'):options.add_argument('--'+name,type=int,required=True)
    options.add_argument('--section-ids',required=True)
    water=sub.add_parser('water-search');water.add_argument('--query',default='damacana')
    for command in ('cart','cards','checkout-prepare'):
        sub.add_parser(command).add_argument('--kind',choices=('food','water'),required=True)
    food=sub.add_parser('food-add')
    food.add_argument('--restaurant-id',type=int,required=True);food.add_argument('--product-id',type=int,required=True)
    food.add_argument('--quantity',type=int,default=1);food.add_argument('--modifiers-file',type=Path)
    water=sub.add_parser('water-add')
    water.add_argument('--store-id',required=True);water.add_argument('--content-id',type=int,required=True)
    water.add_argument('--quantity',type=int,required=True)
    sub.add_parser('cleanup-owned');sub.add_parser('operation-status')
    return p

def run(args):
    if args.command=='demo':
        from onboarding import demo
        return demo()
    if args.command=='setup-status':
        from onboarding import setup_status
        return setup_status(ROOT)
    if args.command=='doctor' and not args.live:
        return {'python':sys.version.split()[0],'platform':sys.platform,'sessionFilePresent':SESSION.exists(),
                'entrypoint':'tgo.py','paymentExecution':'api_edenred_experimental','directApiPaymentVerified':False}
    if args.command=='operation-status':
        record=read_ledger();return {k:record[k] for k in ('kind','phase','startedAt','paymentStatus','paymentProvider','approvedTotal','orderConfirmed') if k in record}
    if args.command=='import-session':
        from client import import_session
        import_session(args.outline_file)
        return {'sessionImported':True,'credentialsEncrypted':True}
    if args.command=='tracking-serve':
        from panel_server import serve
        from tracking import fetch_snapshot
        def fetch():
            with operation_lock():return fetch_snapshot(Client())
        return serve(fetch,args.host,args.port)
    client=Client()
    if args.command=='track':
        from tracking import fetch_snapshot
        return fetch_snapshot(client,args.order_id)
    if args.command=='import-food-context':
        from client import outline_headers
        from payment import CONTEXT
        if CONTEXT.exists():raise ValueError('Food context exists; preserve it and review before replacement')
        headers=outline_headers(args.outline_file)
        if headers.get('x-channelid')!='4':raise ValueError('Capture must belong to the native food channel')
        native=Client.__new__(Client);native.headers=headers;native.session={}
        expected=client.request('member','user',{'appName':'TrendyolGo','channelId':3})['id']
        actual=native.request('member','user',{'appName':'TrendyolGo','channelId':4})['id']
        if expected!=actual:raise ValueError('Food context belongs to a different account')
        write_private(CONTEXT,headers)
        return {'nativeFoodContextImported':True,'sameAccountVerified':True}
    if args.command=='select-address':
        matches=[a for a in client.addresses() if str(a.get('id',a.get('addressId')))==str(args.address_id)]
        if len(matches)!=1:raise ValueError('Address does not uniquely belong to this account')
        client.session['deliveryAddressId']=args.address_id;client.save_session()
        return {'savedAddressSelected':True}
    if args.command=='doctor':
        user=client.request('member','user',{'appName':'TrendyolGo','channelId':3})
        return {'authenticated':bool(user.get('id')),'savedHomeAvailable':bool(client.home_address()),
                'session':client.session_status(),'foodCart':cart_summary(client.cart('food')),
                'waterCart':cart_summary(client.cart('water')),'readOnly':True,'directApiPaymentVerified':False}
    if args.command=='session-status':return client.session_status()
    if args.command=='renew-session':return client.renew_session()
    if args.command=='edenred-status':return client.edenred_status()
    if args.command=='edenred-prepare':
        from payment import edenred_prepare
        return edenred_prepare(client)
    if args.command=='edenred-begin':
        from payment import edenred_begin
        return edenred_begin(client,args.approved_total)
    if args.command=='edenred-otp':
        from payment import edenred_otp
        print('Edenred SMS code (stdin; not stored):',file=sys.stderr,flush=True)
        return edenred_otp(sys.stdin.readline().strip())
    if args.command=='edenred-reconcile-failure':
        from payment import reconcile_failed_edenred
        return reconcile_failed_edenred(client)
    if args.command=='food-search':return client.food_search(args.query,args.page)
    if args.command=='orders':return client.order_summary(args.page)
    if args.command=='restaurants':return client.restaurants()
    if args.command=='menu':return client.menu(args.restaurant_id)
    if args.command=='product-options':return client.product_options(args.restaurant_id,args.product_id,args.category_id,args.section_ids)
    if args.command=='water-search':return water_search(client,args.query)
    if args.command=='cart':return cart_summary(client.cart(args.kind))
    if args.command=='cards':
        return {'cards':[{k:c.get(k) for k in ('creditCardId','creditCardName','cvvRequired','creditCardSourceType')} for c in client.saved_cards(args.kind).get('creditCards',[])]}
    if args.command=='checkout-prepare':return client.checkout_preflight(args.kind)
    if args.command=='cleanup-owned':return cleanup_owned(client)
    if args.command=='food-add':
        if args.quantity<1:raise ValueError('Quantity must be positive')
        modifiers=json.loads(args.modifiers_file.read_text(encoding='utf-8')) if args.modifiers_file else []
        if not isinstance(modifiers,list):raise ValueError('Modifier file must contain a JSON list')
        return add_owned(client,'food',lambda:client.add_food(args.restaurant_id,args.product_id,args.quantity,modifiers))
    if args.command=='water-add':
        if args.quantity<1:raise ValueError('Quantity must be positive')
        product=current_water_product(client,args.store_id,args.content_id)
        return add_owned(client,'water',lambda:client.add_water(product,args.quantity),product)
    raise ValueError('Unknown command')

def main():
    args=parser().parse_args()
    try:
        if args.command in ('tracking-serve','demo','setup-status') or (args.command=='doctor' and not args.live):result=run(args)
        else:
            with operation_lock():result=run(args)
        if args.output:
            args.output.parent.mkdir(parents=True,exist_ok=True)
            args.output.write_text(json.dumps(result,ensure_ascii=False,indent=2)+'\n',encoding='utf-8')
            print(json.dumps({'saved':str(args.output.resolve())}));return 0
        print(json.dumps(result,ensure_ascii=True,indent=2));return 0
    except ApiError as error:
        print(json.dumps({'error':'API_ERROR','status':error.status,'nextStep':'Reconcile cart/order state before retrying writes; use session-status for authentication.'}));return 1
    except (ValueError,RuntimeError,FileNotFoundError,urllib.error.URLError,OSError) as error:
        print(json.dumps({'error':type(error).__name__,'message':str(error)},ensure_ascii=True));return 1

if __name__=='__main__':raise SystemExit(main())
