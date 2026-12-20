"""Offline onboarding and synthetic demonstrations; never access an account."""
import datetime
import sys
from pathlib import Path

VERSION = '0.1.0-alpha.1'


def setup_status(root=None):
    root = Path(root) if root is not None else Path(__file__).resolve().parent
    windows = sys.platform == 'win32'
    session = (root / 'private' / 'session.dpapi').is_file()
    food = (root / 'private' / 'native-food-context.dpapi').is_file()
    steps = []
    if not windows:
        steps.append('Use Windows for encrypted credentials and account commands; demo and offline tests work without it.')
    if not session:
        steps.append('Import your own authorized capture: python tgo.py import-session --outline-file PATH')
    else:
        steps.append('Check session-status, then select-address if multiple saved addresses exist.')
    if not food:
        steps.append('For Edenred research, import your own same-account native food capture with import-food-context.')
    return {'version': VERSION, 'networkUsed': False, 'credentialsRead': False,
            'platformSupportedForAccountCommands': windows, 'sessionFilePresent': session,
            'foodContextFilePresent': food, 'authenticationVerified': False,
            'successfulEndToEndOrderVerified': False, 'nextSteps': steps}


def demo():
    from tracking import normalize_order, apply_delivery_event, LOCAL
    now = datetime.datetime(2026, 1, 2, 12, 10, tzinfo=LOCAL)
    detail = {'summary': {'orderId': 'demo-order', 'orderDate': '2 Ocak 2026 / 12:00',
                          'estimatedDeliveryTime': '12:20 - 12:30'},
              'shipments': [{'summary': {'store': {'name': 'Example Kitchen'}},
                             'items': [{'status': {'status': 'PREPARING', 'statusText': 'Preparing'}}]}]}
    metadata = {'state': 'PREPARING', 'showTracking': False}
    events = [{'type': 'DELIVERY_STATE', 'state': state}
              for state in ('PREPARING', 'ASSIGNED', 'AT_PICKUP', 'ON_DELIVERY', 'AT_DELIVERY', 'DELIVERED')]
    frames = []
    for event in events:
        metadata = apply_delivery_event(metadata, event)
        frames.append(normalize_order(detail, metadata=metadata, now=now, source='synthetic_demo'))
    return {'version': VERSION, 'synthetic': True, 'networkUsed': False,
            'orderPlaced': False, 'frames': frames}
