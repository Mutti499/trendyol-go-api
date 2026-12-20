"""Local read-only JSON bridge for a home panel. No credentials in responses."""
import hmac,ipaddress,json,os,socket
from http.server import BaseHTTPRequestHandler,ThreadingHTTPServer
from tracking import SnapshotCache

PAGE='''<!doctype html><html lang="tr"><meta charset="utf-8"><meta name="viewport" content="width=device-width,initial-scale=1"><title>Sipariş takibi</title>
<style>body{font:18px system-ui;background:#101820;color:#edf2f7;max-width:760px;margin:60px auto;padding:20px}small{color:#a6bac8}article{background:#1b2b37;border-radius:16px;padding:24px;margin:20px 0}h1{font-size:32px}strong{font-size:24px}a{color:#9edcff}</style>
<h1>Sipariş takibi</h1><p id="state">Veri okunuyor…</p><section id="orders"></section><small id="updated"></small><p><a href="/api/orders">JSON verisini aç</a></p>
<script>
async function refresh(){try{let r=await fetch('/api/orders',{cache:'no-store'}),d=await r.json();
document.querySelector('#state').textContent=d.isStale?'Veri güncellenemedi · son bilinen durum':d.activeCount?d.activeCount+' aktif sipariş':'Aktif sipariş görünmüyor';
let root=document.querySelector('#orders');root.replaceChildren();
for(let o of d.orders||[]){let card=document.createElement('article'),h=document.createElement('strong'),s=document.createElement('p'),t=document.createElement('p');
h.textContent=o.merchantName||'Sipariş';s.textContent=o.status.label||o.status.code;
if(o.status.terminal)t.textContent='Tamamlanmış sipariş · canlı geri sayım yok';
else if(d.isStale)t.textContent='Tahmin güncel değil';
else if(o.estimate.remainingMinutes){let m=o.estimate.remainingMinutes;t.textContent=o.estimate.overdue?'Tahmini teslimat aralığı geçti':'Yaklaşık '+m.min+'–'+m.max+' dk kaldı';}
else t.textContent='Güncel varış tahmini mevcut değil';
card.append(h,s,t);let distance=o.tracking.straightLineDistanceMeters;if(distance!==null){let p=document.createElement('p');p.textContent='Kurye: yaklaşık '+distance+' m kuş uçuşu';card.append(p);}root.append(card);}
document.querySelector('#updated').textContent=d.observedAt?'Veri zamanı: '+new Date(d.observedAt).toLocaleString('tr-TR'):'Henüz veri alınamadı';
}catch{document.querySelector('#state').textContent='Takip servisine ulaşılamadı';}}
refresh();setInterval(refresh,30000);
</script></html>'''

def make_server(cache,host='127.0.0.1',port=8765,token=None):
    address=ipaddress.ip_address(host)
    if not address.is_loopback and (not token or len(token)<24):
        raise ValueError('LAN binding requires a PANEL_API_TOKEN with at least 24 characters')
    class Handler(BaseHTTPRequestHandler):
        def log_message(self,*args):pass
        def send_body(self,status,body,content_type='application/json; charset=utf-8'):
            self.send_response(status);self.send_header('Content-Type',content_type)
            self.send_header('Cache-Control','no-store');self.send_header('X-Content-Type-Options','nosniff')
            self.send_header('Content-Length',str(len(body)));self.end_headers();self.wfile.write(body)
        def do_GET(self):
            host_header=self.headers.get('Host','')
            try:
                from urllib.parse import urlsplit
                parsed=urlsplit('http://'+host_header);hostname=parsed.hostname
                if hostname!='localhost':ipaddress.ip_address(hostname)
            except (ValueError,TypeError):self.send_body(403,b'{"error":"invalid_host"}');return
            origin=self.headers.get('Origin')
            if origin and origin!='http://'+host_header:self.send_body(403,b'{"error":"cross_origin_not_allowed"}');return
            if token and not hmac.compare_digest(self.headers.get('Authorization','').encode(),('Bearer '+token).encode()):
                self.send_body(401,b'{"error":"authentication_required"}');return
            if self.path=='/health':self.send_body(200,b'{"status":"ok","readOnly":true}');return
            if self.path=='/':self.send_body(200,PAGE.encode(),'text/html; charset=utf-8');return
            if self.path!='/api/orders':self.send_body(404,b'{"error":"not_found"}');return
            data=cache.get();self.send_body(503 if data['state']=='unavailable' else 200,json.dumps(data,ensure_ascii=False).encode())
        def do_POST(self):self.send_body(405,b'{"error":"read_only"}')
        do_PUT=do_POST
        do_DELETE=do_POST
        do_PATCH=do_POST
    class Server(ThreadingHTTPServer):
        daemon_threads=True
        address_family=socket.AF_INET6 if address.version==6 else socket.AF_INET
    return Server((host,port),Handler)

def serve(fetch,host='127.0.0.1',port=8765):
    cache=SnapshotCache(fetch);server=make_server(cache,host,port,os.environ.get('PANEL_API_TOKEN'))
    print(json.dumps({'panelServer':'started','host':host,'port':server.server_address[1],
                      'endpoint':'/api/orders','readOnly':True}),flush=True)
    try:server.serve_forever()
    except KeyboardInterrupt:pass
    finally:server.server_close()
