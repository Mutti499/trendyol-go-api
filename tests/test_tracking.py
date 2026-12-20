import copy,datetime,json,sys,threading,unittest,urllib.request,urllib.error,urllib.parse
from pathlib import Path
from unittest.mock import Mock
sys.path.insert(0,str(Path(__file__).resolve().parents[1]))
from client import ApiError
import tracking
from panel_server import make_server

NOW=datetime.datetime(2026,1,2,12,10,tzinfo=tracking.LOCAL)

def detail(status='ON_DELIVERY',estimate='12:20 - 12:30',date='2 Ocak 2026 / 12:00'):
    return {'summary':{'orderId':'synthetic-order','orderDate':date,'estimatedDeliveryTime':estimate,
                       'cargoTrackingDeeplink':'ty://?'+urllib.parse.urlencode({'WebUrl':'https://hizligonderitakip.tgoapps.com/?uuid=synthetic-uuid'})},
            'shipments':[{'summary':{'store':{'name':'Example Kitchen'}},'items':[{'status':{'status':status,'statusText':'Yolda'}}]}],
            'deliveryAddress':{'address':'PRIVATE ADDRESS','phone':'PRIVATE PHONE'},'paymentInfo':{'token':'PRIVATE TOKEN'}}

class EstimateTests(unittest.TestCase):
    def test_native_clock_window_produces_derived_range(self):
        result=tracking.normalize_order(detail(),now=NOW)
        self.assertEqual(result['estimate']['remainingMinutes'],{'min':10,'max':20})
        self.assertTrue(result['estimate']['countdownIsDerived'])

    def test_midnight_window_rolls_date(self):
        result=tracking.normalize_order(detail(estimate='00:10 - 00:20',date='2 Ocak 2026 / 23:50'),now=NOW)
        self.assertTrue(result['estimate']['windowStartAt'].startswith('2026-01-03T00:10'))

    def test_original_duration_is_not_remaining_time(self):
        sample={'summary':{'orderDate':'2 Ocak 2026 / 12:00'},'shipment':{'summary':{'eta':'20 - 30 dk'},'items':[{'status':{'status':'PREPARING'}}]}}
        result=tracking.normalize_order(sample,now=NOW)
        self.assertEqual(result['estimate']['kind'],'original_duration_or_text')
        self.assertIsNone(result['estimate']['remainingMinutes'])

    def test_terminal_order_never_counts_down_or_exposes_old_courier(self):
        metadata={'state':'DELIVERED','showTracking':True,'courierLocation':{'coordinates':[0,0]},'buyerLocation':{'coordinates':[0,.001]}}
        result=tracking.normalize_order(detail('DELIVERED'),metadata=metadata,now=NOW)
        self.assertIsNone(result['estimate']['remainingMinutes'])
        self.assertIsNone(result['tracking']['straightLineDistanceMeters'])
        self.assertFalse(result['tracking']['courierPositionAvailable'])

    def test_metadata_terminal_overrides_outdated_detail(self):
        result=tracking.normalize_order(detail(),metadata={'state':'DELIVERED'},now=NOW)
        self.assertEqual(result['status']['code'],'DELIVERED')
        self.assertFalse(result['status']['active'])

    def test_unknown_status_is_not_claimed_active(self):
        result=tracking.normalize_order(detail('NEW_UNDOCUMENTED_STATUS'),now=NOW)
        self.assertFalse(result['status']['known']);self.assertFalse(result['status']['active'])
        self.assertIsNone(result['estimate']['remainingMinutes'])

    def test_absolute_tracking_timestamps_override_order_window(self):
        metadata={'state':'ON_DELIVERY','estimatedDeliveryTimeMin':'2026-01-02T12:15:00+03:00','estimatedDeliveryTimeMax':'2026-01-02T12:18:00+03:00'}
        result=tracking.normalize_order(detail(),metadata=metadata,now=NOW)
        self.assertEqual(result['estimate']['remainingMinutes'],{'min':5,'max':8})
        self.assertEqual(result['estimate']['source'],'delivery_metadata')

    def test_distance_is_straight_line_not_driving_eta(self):
        metadata={'state':'ON_DELIVERY','showTracking':True,'courierLocation':{'coordinates':[0,0]},'buyerLocation':{'coordinates':[0,.001]}}
        result=tracking.normalize_order(detail(),metadata=metadata,now=NOW)
        self.assertEqual(result['tracking']['straightLineDistanceMeters'],110)
        self.assertIsNone(result['tracking']['roadDistanceMeters']);self.assertIsNone(result['tracking']['courierTravelMinutes'])
        self.assertNotIn('coordinates',json.dumps(result))

    def test_unknown_order_date_does_not_guess_today(self):
        result=tracking.normalize_order(detail(date='unknown'),now=NOW)
        self.assertIsNone(result['estimate']['remainingMinutes'])

    def test_overdue_window_is_explicit_not_imminent_arrival(self):
        now=NOW+datetime.timedelta(hours=1)
        result=tracking.normalize_order(detail(),now=now)
        self.assertTrue(result['estimate']['overdue'])

class ReaderTests(unittest.TestCase):
    def test_order_preparing_and_courier_at_store_are_separate(self):
        sample=detail('PREPARING');sample['shipments'][0]['items'][0]['status']['statusText']='<font>Hazırlanıyor &amp; bekleniyor</font>'
        result=tracking.normalize_order(sample,metadata={'state':'AT_PICKUP'},now=NOW)
        self.assertEqual(result['status']['code'],'PREPARING')
        self.assertEqual(result['status']['label'],'Hazırlanıyor & bekleniyor')
        self.assertEqual(result['tracking']['deliveryState'],'AT_PICKUP')
        self.assertEqual(result['phase']['code'],'courier_at_store')

    def test_provider_steps_are_retained_without_inventing_completion_times(self):
        sample=detail('PREPARING')
        sample['shipments'][0]['items'][0]['state']={'statuses':[
            {'status':'RECEIVED','statusText':'Alındı','secret':'PRIVATE'},
            {'status':'PREPARING','statusText':'<b>Hazırlanıyor</b>'}]}
        result=tracking.normalize_order(sample,now=NOW)
        self.assertEqual([step['code'] for step in result['statusSteps']],['RECEIVED','PREPARING'])
        self.assertNotIn('PRIVATE',json.dumps(result))
        self.assertNotIn('completedAt',json.dumps(result))

    def test_courier_finalization_does_not_cancel_food_order(self):
        for state in ['NO_COURIER','UNASSIGNABLE','ADMIN_FINISHED','SELLER_CANCELLED','SYSTEM_CANCELLED','ADMIN_CANCELLED']:
            with self.subTest(state=state):
                result=tracking.normalize_order(detail('PREPARING'),metadata={'state':state,'showTracking':True},now=NOW)
                self.assertTrue(result['status']['active'])
                self.assertFalse(result['status']['terminal'])
                self.assertTrue(result['tracking']['deliveryFinalized'])
                self.assertIsNone(result['estimate']['remainingMinutes'])

    def test_event_replay_updates_location_eta_and_state_then_ends_tracking(self):
        metadata={'state':'ASSIGNED','showTracking':False,'buyerLocation':{'coordinates':[0,.001]}}
        events=[{'type':'DELIVERY_STATE','state':'ON_DELIVERY'},
                {'type':'TRACK','showTracking':True},
                {'type':'LOCATION','coordinate':{'coordinates':[0,0]}},
                {'type':'ETA_RECALCULATED','estimatedDeliveryTimeMin':'2026-01-02T12:15:00+03:00','estimatedDeliveryTimeMax':'2026-01-02T12:20:00+03:00'},
                {'type':'COURIER_APPROACHING_TO_BUYER','buyerCallCourierEnabled':True}]
        for event in events:metadata=tracking.apply_delivery_event(metadata,event)
        result=tracking.normalize_order(detail('PREPARING'),metadata=metadata,now=NOW)
        self.assertEqual(result['phase']['code'],'on_the_way')
        self.assertEqual(result['estimate']['remainingMinutes'],{'min':5,'max':10})
        self.assertEqual(result['tracking']['straightLineDistanceMeters'],110)
        self.assertTrue(result['tracking']['buyerCallCourierEnabled'])
        kicked=tracking.apply_delivery_event(metadata,{'type':'KICK_OUT'})
        self.assertNotIn('courierLocation',kicked)
        metadata=tracking.apply_delivery_event(metadata,{'type':'DELIVERY_STATE','state':'DELIVERED'})
        result=tracking.normalize_order(detail('PREPARING'),metadata=metadata,now=NOW)
        self.assertIsNone(result['estimate']['remainingMinutes'])
        self.assertFalse(result['tracking']['courierPositionAvailable'])

    def test_event_replay_ignores_unknown_or_invalid_coordinates(self):
        metadata={'state':'PREPARING'}
        self.assertEqual(tracking.apply_delivery_event(metadata,{'type':'UNKNOWN','state':'DELIVERED'}),metadata)
        self.assertEqual(tracking.apply_delivery_event(metadata,{'type':'LOCATION','coordinate':{'coordinates':[999,999]}}),metadata)

    def test_web_delivery_time_is_iso_timestamp(self):
        sample={'summary':{},'shipment':{'summary':{'deliveredDate':'2 Ocak 2026 - 12:45'},'items':[{'status':{'status':'DELIVERED'}}]}}
        self.assertEqual(tracking.normalize_order(sample,now=NOW)['deliveredAt'],'2026-01-02T12:45:00+03:00')

    def test_only_read_requests_and_no_sensitive_fields_in_result(self):
        client=Mock();client.request.side_effect=[{'orders':[{'id':'synthetic-order','status':{'status':'ON_DELIVERY'}}]},detail()]
        metadata=Mock(return_value={'state':'ON_DELIVERY','showTracking':False,'trackingUUID':'PRIVATE UUID','buyerId':123})
        result=tracking.fetch_snapshot(client,now=NOW,metadata_reader=metadata)
        self.assertEqual(result['activeCount'],1)
        serialized=json.dumps(result)
        for secret in ['PRIVATE','synthetic-uuid','deliveryAddress','trackingUUID','buyerId']:self.assertNotIn(secret,serialized)
        self.assertTrue(all('method' not in call.kwargs for call in client.request.call_args_list))

    def test_finished_orders_do_not_query_tracking_metadata(self):
        client=Mock();client.request.side_effect=[{'orders':[{'id':'synthetic-order','status':{'status':'DELIVERED'}}]},detail('DELIVERED')]
        metadata=Mock()
        self.assertEqual(tracking.fetch_snapshot(client,now=NOW,metadata_reader=metadata)['state'],'idle')
        metadata.assert_not_called()

    def test_foreign_tracking_link_is_not_followed(self):
        sample=detail();sample['summary']['cargoTrackingDeeplink']='ty://?'+urllib.parse.urlencode({'WebUrl':'https://example.invalid/?uuid=synthetic-uuid'})
        self.assertIsNone(tracking.tracking_uuid(sample))

    def test_web_fallback_remains_read_only(self):
        client=Mock();client.request.side_effect=[{'orders':[{'id':'x','status':{'status':'DELIVERED'}}]},ApiError(404,{}),{'summary':{},'shipment':{'items':[{'status':{'status':'DELIVERED'}}]}}]
        result=tracking.fetch_snapshot(client,now=NOW)
        self.assertEqual(result['orders'][0]['source'],'web')

class CacheAndServerTests(unittest.TestCase):
    def test_refresh_failure_marks_old_data_stale_and_clears_countdown(self):
        snapshot={'schemaVersion':1,'state':'active','orders':[tracking.normalize_order(detail(),now=NOW)]}
        fetch=Mock(side_effect=[snapshot,ApiError(401,{})]);clock=Mock(side_effect=[0,31,31])
        cache=tracking.SnapshotCache(fetch,clock=clock)
        cache.get();result=cache.get()
        self.assertTrue(result['isStale']);self.assertEqual(result['warnings'],['authentication_required'])
        self.assertIsNone(result['orders'][0]['estimate']['remainingMinutes'])

    def test_lan_requires_authentication(self):
        with self.assertRaises(ValueError):make_server(Mock(),'0.0.0.0',0)

    def test_http_surface_is_read_only(self):
        cache=Mock();cache.get.return_value={'state':'idle','orders':[],'activeCount':0}
        server=make_server(cache,port=0);thread=threading.Thread(target=server.serve_forever,daemon=True);thread.start()
        self.addCleanup(server.server_close);self.addCleanup(server.shutdown)
        url=f'http://127.0.0.1:{server.server_port}'
        self.assertEqual(json.load(urllib.request.urlopen(url+'/api/orders'))['state'],'idle')
        request=urllib.request.Request(url+'/api/orders',data=b'{}',method='POST')
        with self.assertRaises(urllib.error.HTTPError) as error:urllib.request.urlopen(request)
        self.assertEqual(error.exception.code,405)

if __name__=='__main__':unittest.main()
