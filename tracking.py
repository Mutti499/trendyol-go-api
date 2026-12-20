"""Read-only order tracking. Protocol references are documented in TRACKING.md."""
import copy,datetime,html,json,math,re,threading,time,unicodedata
import urllib.error,urllib.parse,urllib.request
from client import ApiError

UTC=datetime.timezone.utc
LOCAL=datetime.timezone(datetime.timedelta(hours=3))
ORDER_BASE='https://api.tgoapis.com/web-checkout-apicheckout-santral/'
NATIVE_BASE='https://api.tgoapis.com/meal-mmcheckout-sfxorders-santral/'
TRACKING_BASE='https://api.tgoapis.com/delivery-orange-externalgateway-service'
TERMINAL={'DELIVERED','COMPLETED','CANCELLED','CANCELED','REJECTED','RETURNED','REFUNDED','FAILED'}
ACTIVE={'CREATED','WAITING','RECEIVED','ORDER_RECEIVED','PREPARING','CONFIRMED','APPROVED','READY','IN_PROGRESS',
        'ON_THE_WAY','IN_DELIVERY','OUT_FOR_DELIVERY','SHIPPED','ASSIGNED','ON_PICKUP','AT_PICKUP','ON_DELIVERY','AT_DELIVERY','PICKED_UP','ACCEPTED',
        'WAITING_REASSIGN','STACKED','WAITING_FOR_SINGLE_MISSION','WAITING_FOR_BUNDLE_MISSION','WAITING_FOR_MATCHING'}
# Tracking completion is independent of order completion: NO_COURIER must not cancel a food order.
DELIVERY_FINAL={'DELIVERED','ADMIN_FINISHED','NO_COURIER','UNASSIGNABLE','SELLER_CANCELLED','SYSTEM_CANCELLED','ADMIN_CANCELLED'}
PHASES={
    'CREATED':'received','RECEIVED':'received','ORDER_RECEIVED':'received','ACCEPTED':'received',
    'CONFIRMED':'received','APPROVED':'received','PREPARING':'preparing','READY':'ready',
    'ASSIGNED':'courier_assigned','ON_PICKUP':'courier_to_store','AT_PICKUP':'courier_at_store',
    'ON_DELIVERY':'on_the_way','ON_THE_WAY':'on_the_way','OUT_FOR_DELIVERY':'on_the_way',
    'IN_DELIVERY':'on_the_way','AT_DELIVERY':'courier_at_address','DELIVERED':'delivered',
    'CANCELLED':'cancelled','CANCELED':'cancelled','REJECTED':'rejected',
}
MONTHS={m:i+1 for i,m in enumerate(('ocak','subat','mart','nisan','mayis','haziran','temmuz','agustos','eylul','ekim','kasim','aralik'))}

def _text(value):return value[:240] if isinstance(value,str) else None
def _label(value):
    return ' '.join(html.unescape(re.sub(r'<[^>]*>',' ',value)).split())[:240] if isinstance(value,str) else None
def _iso(value):return value.isoformat() if value else None
def _code(value):return value.strip().upper() if isinstance(value,str) else 'UNKNOWN'

def timestamp(value):
    if isinstance(value,bool):return None
    if isinstance(value,(int,float)) and math.isfinite(value):
        try:return datetime.datetime.fromtimestamp(value/1000 if abs(value)>100000000000 else value,UTC)
        except (ValueError,OSError,OverflowError):return None
    if not isinstance(value,str):return None
    try:
        result=datetime.datetime.fromisoformat(value.replace('Z','+00:00'))
        return result if result.tzinfo else result.replace(tzinfo=LOCAL)
    except ValueError:pass
    text=''.join(c for c in unicodedata.normalize('NFKD',value.lower().replace('ı','i')) if not unicodedata.combining(c))
    match=re.fullmatch(r'\s*(\d{1,2})\s+([a-z]+)\s+(\d{4})\s*[/\-]\s*(\d{1,2}):(\d{2})\s*',text)
    if not match or match[2] not in MONTHS:return None
    try:return datetime.datetime(int(match[3]),MONTHS[match[2]],int(match[1]),int(match[4]),int(match[5]),tzinfo=LOCAL)
    except ValueError:return None

def clock_window(value,ordered_at):
    if not ordered_at or not isinstance(value,str):return None,None
    match=re.fullmatch(r'\s*(\d{1,2}):(\d{2})\s*[-–—]\s*(\d{1,2}):(\d{2})\s*',value)
    if not match:return None,None
    try:
        base=ordered_at.astimezone(LOCAL)
        start=base.replace(hour=int(match[1]),minute=int(match[2]),second=0,microsecond=0)
        if start<base:
            if base-start<datetime.timedelta(hours=12):return None,None
            start+=datetime.timedelta(days=1)
        end=start.replace(hour=int(match[3]),minute=int(match[4]))
        if end<start:end+=datetime.timedelta(days=1)
        return start,end
    except ValueError:return None,None

def tracking_uuid(detail):
    link=(detail.get('summary') or {}).get('cargoTrackingDeeplink')
    if not isinstance(link,str):return None
    outer=urllib.parse.urlsplit(link)
    if outer.scheme!='ty':return None
    urls=urllib.parse.parse_qs(outer.query).get('WebUrl',[])
    if len(urls)!=1:return None
    url=urllib.parse.urlsplit(urls[0])
    if url.scheme!='https' or url.hostname!='hizligonderitakip.tgoapps.com' or url.port not in (None,443) or url.username or url.password:return None
    values=urllib.parse.parse_qs(url.query).get('uuid',[])
    if len(values)!=1 or not re.fullmatch(r'[A-Za-z0-9_-]{8,160}',values[0]):return None
    return values[0]

def delivery_metadata(uuid):
    # No account authorization headers, redirects, analytics, calls or notes.
    if not isinstance(uuid,str) or not re.fullmatch(r'[A-Za-z0-9_-]{8,160}',uuid):raise ValueError('Invalid tracking identifier')
    class NoRedirect(urllib.request.HTTPRedirectHandler):
        def redirect_request(self,*args,**kwargs):return None
    url=TRACKING_BASE+'/api/v1/deliveries/live-tracking?'+urllib.parse.urlencode({'uuid':uuid})
    req=urllib.request.Request(url,headers={'Accept':'application/json','User-Agent':'TgoPanelResearch/1'},method='GET')
    with urllib.request.build_opener(NoRedirect()).open(req,timeout=15) as response:
        data=json.loads(response.read(2*1024*1024))
    payload=data.get('data') if isinstance(data,dict) else None
    if not isinstance(payload,dict):raise ValueError('Unexpected tracking response')
    return payload

def _coordinates(value):
    values=value.get('coordinates') if isinstance(value,dict) else None
    if not isinstance(values,list) or len(values)!=2:return None
    lon,lat=values
    if any(isinstance(v,bool) or not isinstance(v,(int,float)) or not math.isfinite(v) for v in values):return None
    return (lat,lon) if -90<=lat<=90 and -180<=lon<=180 else None

def straight_line_meters(a,b):
    a,b=_coordinates(a),_coordinates(b)
    if not a or not b:return None
    lat1,lat2=math.radians(a[0]),math.radians(b[0])
    dlat=lat2-lat1;dlon=math.radians(b[1]-a[1])
    hav=math.sin(dlat/2)**2+math.cos(lat1)*math.cos(lat2)*math.sin(dlon/2)**2
    return round(6371000*2*math.asin(min(1,math.sqrt(hav)))/10)*10


def status_steps(shipments):
    """Provider display steps, not a fabricated history of completed events."""
    result=[]
    for shipment_index,shipment in enumerate(shipments):
        for item_index,item in enumerate(shipment.get('items') or []):
            for step_index,step in enumerate((item.get('state') or {}).get('statuses') or []):
                if not isinstance(step,dict):continue
                result.append({'shipmentIndex':shipment_index,'itemIndex':item_index,'stepIndex':step_index,
                               'code':_code(step.get('status')),'label':_label(step.get('statusText'))})
    return result


def apply_delivery_event(metadata,event):
    """Replay documented tracking message shapes; opening a live socket is not implemented."""
    result=copy.deepcopy(metadata)
    kind=event.get('type')
    if kind=='LOCATION' and _coordinates(event.get('coordinate')) is not None:
        result['courierLocation']=copy.deepcopy(event['coordinate'])
    elif kind=='DELIVERY_STATE' and isinstance(event.get('state'),str):result['state']=event['state']
    elif kind=='KICK_OUT':result.pop('courierLocation',None)
    elif kind=='TRACK' and isinstance(event.get('showTracking'),bool):result['showTracking']=event['showTracking']
    elif kind=='COURIER_APPROACHING_TO_BUYER' and isinstance(event.get('buyerCallCourierEnabled'),bool):
        # This message controls calling permissions; it does not supply a travel duration.
        result['buyerCallCourierEnabled']=event['buyerCallCourierEnabled']
    elif kind=='ETA_RECALCULATED':
        for key in ('estimatedDeliveryTimeMin','estimatedDeliveryTimeMax'):
            result[key]=event.get(key)
    return result

def normalize_order(detail,listing=None,metadata=None,now=None,source='native'):
    now=now or datetime.datetime.now(UTC);listing=listing or {};metadata=metadata or {}
    summary=detail.get('summary') or {};shipments=detail.get('shipments') or ([detail['shipment']] if detail.get('shipment') else [])
    statuses=[item.get('status') or {} for ship in shipments for item in ship.get('items') or []]
    candidate=next((s for s in statuses if _code(s.get('status')) not in TERMINAL),None) or (statuses[0] if statuses else listing.get('status') or {})
    status=_code(candidate.get('status'));delivery_state=_code(metadata.get('state'))
    # A terminal status always wins over a persisted showTracking flag or old GPS.
    terminal=status in TERMINAL or delivery_state in TERMINAL or metadata.get('isCancelled') is True
    if delivery_state in TERMINAL and status not in TERMINAL:status=delivery_state
    if metadata.get('isCancelled') is True:status='CANCELLED'
    active=not terminal and (status in ACTIVE or delivery_state in ACTIVE)
    delivery_final=delivery_state in DELIVERY_FINAL
    known=terminal or active
    ordered=timestamp(summary.get('orderDate') or listing.get('orderDate'))
    shipment_summary=(shipments[0].get('summary') or {}) if shipments else {}
    display=_text(summary.get('estimatedDeliveryTime') or shipment_summary.get('eta'))
    start=timestamp(metadata.get('estimatedDeliveryTimeMin'));end=timestamp(metadata.get('estimatedDeliveryTimeMax'))
    estimate_source=None;estimate_kind='unavailable'
    if start and end and end>=start:
        estimate_source='delivery_metadata';estimate_kind='arrival_window'
    else:
        start,end=clock_window(display,ordered)
        if start and end:estimate_source='order_detail';estimate_kind='arrival_window'
        elif display:estimate_source='order_detail';estimate_kind='original_duration_or_text'
    remaining=None;overdue=False
    if active and not delivery_final and start and end:
        remaining={'min':max(0,math.ceil((start-now).total_seconds()/60)),
                   'max':max(0,math.ceil((end-now).total_seconds()/60))}
        overdue=now>end
    show_live=active and not delivery_final and metadata.get('showTracking') is True
    distance=straight_line_meters(metadata.get('courierLocation'),metadata.get('buyerLocation')) if show_live else None
    store=shipment_summary.get('store') or listing.get('store') or {}
    return {'id':str(summary.get('orderId') or listing.get('id') or ''),
            'merchantName':_text(store.get('name')),
            'status':{'code':status,'label':_label(candidate.get('statusText')) if status==_code(candidate.get('status')) else None,'active':active,'terminal':terminal,'known':known},
            'phase':{'code':PHASES.get(status if terminal else delivery_state,PHASES.get(status,'unknown')),
                     'source':'delivery_metadata' if (not terminal and delivery_state in PHASES) or status!=_code(candidate.get('status')) else ('listing' if source=='listing' else 'order_detail'),
                     'derived':True},
            'statusSteps':status_steps(shipments),
            'orderedAt':_iso(ordered),'deliveredAt':_iso(timestamp(shipment_summary.get('deliveredDate'))),
            'estimate':{'kind':estimate_kind,'source':estimate_source,'display':display,
                        'windowStartAt':_iso(start),'windowEndAt':_iso(end),
                        'remainingMinutes':remaining,'overdue':overdue,
                        'countdownIsDerived':remaining is not None,'historical':terminal},
            'tracking':{'linkAvailable':tracking_uuid(detail) is not None,'metadataAvailable':bool(metadata),
                        'deliveryState':None if delivery_state=='UNKNOWN' else delivery_state,
                        'deliveryFinalized':delivery_final,
                        'buyerCallCourierEnabled':metadata.get('buyerCallCourierEnabled') if isinstance(metadata.get('buyerCallCourierEnabled'),bool) else None,
                        'courierPositionAvailable':show_live and _coordinates(metadata.get('courierLocation')) is not None,
                        'straightLineDistanceMeters':distance,'roadDistanceMeters':None,'courierTravelMinutes':None},
            'source':source}

def fetch_snapshot(client,order_id=None,now=None,metadata_reader=delivery_metadata):
    now=now or datetime.datetime.now(UTC)
    raw=client.request(ORDER_BASE,'orders',{'page':1,'pageSize':10})
    listed=raw.get('orders') or []
    if order_id is not None:
        if not re.fullmatch(r'[A-Za-z0-9_-]{1,80}',str(order_id)):raise ValueError('Invalid order ID')
        selected=[next((o for o in listed if str(o.get('id'))==str(order_id)),{'id':str(order_id)})]
    else:
        candidates=[o for o in listed if _code((o.get('status') or {}).get('status')) not in TERMINAL]
        selected=(candidates or listed[:1])[:3]
    orders=[];warnings=[]
    for listing in selected:
        ident=str(listing['id']);source='native'
        try:
            try:detail=client.request(NATIVE_BASE,'orders/detail',{'orderId':ident})
            except ApiError as e:
                if e.status not in (400,404):raise
                source='web';detail=client.request(ORDER_BASE,'orders/detail',{'orderId':ident})
            initial=normalize_order(detail,listing,now=now,source=source)
            metadata={};uuid=tracking_uuid(detail)
            if uuid and not initial['status']['terminal']:
                try:metadata=metadata_reader(uuid)
                except (ApiError,urllib.error.URLError,ValueError,TimeoutError,OSError):warnings.append('tracking_metadata_unavailable')
            orders.append(normalize_order(detail,listing,metadata,now,source))
        except (ApiError,urllib.error.URLError,ValueError,TimeoutError,OSError) as e:
            if isinstance(e,ApiError) and e.status in (401,403):raise
            warnings.append('order_detail_unavailable');orders.append(normalize_order({},listing,now=now,source='listing'))
    active=sum(o['status']['active'] for o in orders)
    uncertain=any(not o['status']['known'] for o in orders) or bool(warnings)
    return {'schemaVersion':1,'observedAt':now.isoformat(),'isStale':False,
            'state':'active' if active else ('unknown' if uncertain else 'idle'),
            'activeCount':active,'orders':orders,'warnings':sorted(set(warnings)),
            'coverage':{'ordersScanned':len(listed),'ordersDetailed':len(orders),'historyPage':1},
            'capabilities':{'orderStatus':any(o['status']['known'] for o in orders),
                            'arrivalWindow':any(o['estimate']['windowStartAt'] for o in orders),
                            'courierPosition':any(o['tracking']['courierPositionAvailable'] for o in orders),
                            'courierTravelMinutes':False,'activeDeliveryObserved':bool(active)}}

class SnapshotCache:
    def __init__(self,fetch,active_ttl=30,idle_ttl=300,clock=time.monotonic):
        self.fetch=fetch;self.active_ttl=active_ttl;self.idle_ttl=idle_ttl;self.clock=clock
        self.value=None;self.deadline=0;self.lock=threading.Lock()
    def get(self):
        with self.lock:
            if self.value is not None and self.clock()<self.deadline:return copy.deepcopy(self.value)
            try:
                self.value=self.fetch()
                self.deadline=self.clock()+(self.active_ttl if self.value['state']!='idle' else self.idle_ttl)
            except (ApiError,urllib.error.URLError,ValueError,RuntimeError,TimeoutError,OSError) as e:
                value=copy.deepcopy(self.value) if self.value else {'schemaVersion':1,'observedAt':None,'orders':[],'activeCount':None,'coverage':{},'capabilities':{}}
                value.update({'state':'unavailable','isStale':True,'warnings':['authentication_required' if isinstance(e,ApiError) and e.status in (401,403) else 'upstream_unavailable']})
                for order in value['orders']:
                    order['estimate']['remainingMinutes']=None;order['tracking']['straightLineDistanceMeters']=None;order['tracking']['courierPositionAvailable']=False
                self.value=value;self.deadline=self.clock()+self.active_ttl
            return copy.deepcopy(self.value)
