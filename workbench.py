"""MC-ModFactory desktop workbench, served only on IPv4 loopback."""
import argparse
import json
import secrets
import threading
import webbrowser
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from core.studio import Studio, ROOT, pretty, require

WEB = ROOT/'ui'
PAGES = {'/forge.svg':('forge.svg','image/svg+xml'), '/shell.css':('shell.css','text/css'),
         '/wizard.js':('wizard.js','text/javascript'), '/wizard.css':('wizard.css','text/css'),
         '/autopilot.js':('autopilot.js','text/javascript'), '/command.js':('command.js','text/javascript'),
         '/renderer.js':('renderer.js','text/javascript'),
         '/preview_ik.js':('preview_ik.js','text/javascript'), '/preview_skin.js':('preview_skin.js','text/javascript'),
         '/physics.js':('physics.js','text/javascript'), '/mesh.js':('mesh.js','text/javascript'), '/mesh.css':('mesh.css','text/css'), '/production.js':('production.js','text/javascript'), '/production.css':('production.css','text/css'),
         '/home.js':('home.js','text/javascript'), '/home.css':('home.css','text/css'),
         '/ai.js':('ai.js','text/javascript'), '/ai.css':('ai.css','text/css'), '/relay.js':('relay.js','text/javascript'), '/hero.css':('hero.css','text/css'), '/hero.js':('hero.js','text/javascript'), '/actions.js':('actions.js','text/javascript'), '/arts.css':('arts.css','text/css'), '/arts.js':('arts.js','text/javascript'), '/combat.js':('combat.js','text/javascript'), '/studio.js':('studio.js','text/javascript'), '/viewport.js':('viewport.js','text/javascript'),
         '/studio.css':('studio.css','text/css'), '/': ('index.html','text/html'), '/gear.js':('gear.js','text/javascript'), '/app.js':('app.js','text/javascript'),
         '/style.css':('style.css','text/css'),'/logo.svg':('logo.svg','image/svg+xml')}


class Handler(BaseHTTPRequestHandler):
    def log_message(self,*args):
        pass

    def respond(self,code,data,kind='application/json'):
        self.send_response(code)
        self.send_header('Content-Type',kind+'; charset=utf-8')
        self.send_header('Cache-Control','no-store')
        self.send_header('X-Content-Type-Options','nosniff')
        self.send_header('Content-Security-Policy',"default-src 'self'; img-src 'self' data:; style-src 'self' 'unsafe-inline'; frame-ancestors 'none'; object-src 'none'; base-uri 'none'; form-action 'none'")
        self.send_header('Content-Length',str(len(data)))
        self.end_headers()
        self.wfile.write(data)

    def local(self):
        return self.headers.get('Host')==self.server.host

    def do_GET(self):
        if not self.local() or self.path not in PAGES:
            return self.respond(404,b'{}')
        path, kind = PAGES[self.path]
        body = (WEB/path).read_bytes()
        if self.path=='/':
            body = body.replace(b'__TOKEN__',self.server.key.encode())
        self.respond(200,body,kind)

    def do_POST(self):
        if (not self.local() or self.path!='/api' or self.headers.get('Origin')!='http://'+self.server.host
                or self.headers.get('X-Factory')!=self.server.key
                or self.headers.get_content_type()!='application/json'):
            return self.respond(403,b'{}')
        try:
            size = int(self.headers.get('Content-Length',0))
            require(0<size<=48*1024*1024,'请求过大')
            q = json.loads(self.rfile.read(size))
            converting = q['action'] in ('mesh_preview','mesh_current')
            require(size<=12*1024*1024 or converting,'请求过大')
            if q['action']=='quit':
                require(not self.server.studio.autopilot.busy(),'请先停止自动制作或等待完成')
                require(self.server.studio.status().get('state')!='running','请先等待构建完成')
                result = True
                threading.Thread(target=self.server.shutdown,daemon=True).start()
            elif q['action']=='wizard_icons':
                from core.wizard import template_icons
                result = template_icons()
            elif q['action'] in ('wizard_preview','wizard_create'):
                from core.wizard import dispatch
                with self.server.studio.lock:
                    result = dispatch(self.server.studio,q)
            elif q['action']=='physics_frame':
                require(size <= 2*1024*1024, '物理预览帧过大')
                result = self.server.live.frame(q)
            elif q['action']=='physics_release':
                self.server.live.release(q.get('session'))
                result = True
            else:
                result = self.server.studio.dispatch(q)
            if converting and 'view' in result['report']:
                view = result['report']['view']
                if view['simulation'] and view['simulation']['engine']=='bullet':
                    view['session'] = self.server.live.register(view['simulation'])
            if converting or q['action']=='physics_frame':
                from core.mesh import encoded
                raw = encoded(dict(value=result))
            else:
                raw = pretty(dict(value=result))
        except Exception as exc:
            return self.respond(400,pretty(dict(error=str(exc) or '请检查输入')))
        self.respond(200,raw)


class LocalServer(ThreadingHTTPServer):
    def server_close(self):
        if hasattr(self, 'studio'):
            self.studio.autopilot.shutdown()
        if hasattr(self, 'live'):
            self.live.close()
        super().server_close()


def server(port=0,root=ROOT):
    from core.live_preview import PreviewPool
    http = LocalServer(('127.0.0.1',port),Handler)
    http.host = f'127.0.0.1:{http.server_port}'
    http.key = secrets.token_hex(32)
    http.studio = Studio(root)
    http.live = PreviewPool()
    return http


if __name__=='__main__':
    ap = argparse.ArgumentParser()
    ap.add_argument('--port',type=int,default=0)
    ap.add_argument('--no-browser',action='store_true')
    args = ap.parse_args()
    with server(args.port) as http:
        url = 'http://'+http.host+'/'
        print('MC-ModFactory V3.0   '+url+'\n请保留此窗口，退出请在工作台中点击电源按钮或按 Ctrl+C。',flush=True)
        if not args.no_browser:
            webbrowser.open(url)
        try:
            http.serve_forever()
        except KeyboardInterrupt:
            pass
