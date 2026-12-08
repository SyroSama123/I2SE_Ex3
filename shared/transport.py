"""Newline-delimited JSON RPC; contract payloads remain unchanged."""
import json, socket, subprocess, sys
from shared.common import ROOT
class Client:
    def __init__(self, port=None, script='allocation_algorithm.allocator_server', host='127.0.0.1', script_args=()):
        self.process=None
        if port is None:
            self.process=subprocess.Popen([sys.executable,'-u','-m',script,*script_args],stdout=subprocess.PIPE,text=True,cwd=ROOT)
            port=int(self.process.stdout.readline())
        self.sock=socket.create_connection((host,port),timeout=15)
        self.stream=self.sock.makefile('rwb')
    def call(self,op,payload=None):
        self.stream.write((json.dumps({'op':op,'payload':payload})+'\n').encode()); self.stream.flush()
        line=self.stream.readline()
        if not line: raise ConnectionError('Component disconnected')
        result=json.loads(line)
        if 'error' in result: raise RuntimeError(result['error'])
        return result['result']
    def close(self):
        self.stream.close(); self.sock.close()
        if self.process:
            self.process.wait(timeout=5)

def serve(handler,port=0):
    with socket.socket() as server:
        server.bind(('127.0.0.1',port)); server.listen(1); print(server.getsockname()[1],flush=True)
        conn,_=server.accept()
        with conn,conn.makefile('rwb') as stream:
            for line in stream:
                try:
                    msg=json.loads(line); result={'result':handler(msg['op'],msg['payload'])}
                except Exception as exc: result={'error':str(exc)}
                stream.write((json.dumps(result)+'\n').encode()); stream.flush()
