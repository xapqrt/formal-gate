
import re
class P:
    def __init__(self, s): self.s=s; self.i=0
    def ws(self):
        while self.i < len(self.s) and self.s[self.i] in ' \t\n\r': self.i+=1
    def parse(self):
        self.ws(); v=self.val(); self.ws()
        if self.i != len(self.s): raise ValueError('trailing')
        return v
    def val(self):
        self.ws()
        c=self.s[self.i] if self.i < len(self.s) else ''
        if c=='{': return self.obj()
        if c=='[': return self.arr()
        if c=='"': return self.str_()
        if c in '-0123456789': return self.num()
        for lit,py in (('true',True),('false',False),('null',None)):
            if self.s.startswith(lit,self.i): self.i+=len(lit); return py
        raise ValueError('bad token')
    def obj(self):
        self.i+=1; d={}
        self.ws()
        if self.i < len(self.s) and self.s[self.i]=='}': self.i+=1; return d
        while True:
            self.ws(); k=self.str_(); self.ws()
            if self.i >= len(self.s) or self.s[self.i]!=':': raise ValueError('expect colon')
            self.i+=1; d[k]=self.val(); self.ws()
            if self.i < len(self.s) and self.s[self.i]==',': self.i+=1; continue
            if self.i < len(self.s) and self.s[self.i]=='}': self.i+=1; return d
            raise ValueError('expect comma or brace')
    def arr(self):
        self.i+=1; a=[]
        self.ws()
        if self.i < len(self.s) and self.s[self.i]==']': self.i+=1; return a
        while True:
            a.append(self.val()); self.ws()
            if self.i < len(self.s) and self.s[self.i]==',': self.i+=1; continue
            if self.i < len(self.s) and self.s[self.i]==']': self.i+=1; return a
            raise ValueError('expect comma or bracket')
    def str_(self):
        self.i+=1; out=''
        while True:
            if self.i >= len(self.s): raise ValueError('unterminated string')
            c=self.s[self.i]
            if c=='"': self.i+=1; return out
            if c=='\\':
                if self.i+1 >= len(self.s): raise ValueError('bad escape')
                self.i+=2; out+=self.s[self.i-1]; continue
            out+=c; self.i+=1
    def num(self):
        m=re.match(r'-?[0-9]+(\.[0-9]+)?', self.s[self.i:])
        if not m: raise ValueError('bad num')
        self.i+=m.end(); t=m.group(0)
        return float(t) if '.' in t else int(t)

def serialize(v):
    if v is True: return 'true'
    if v is False: return 'false'
    if v is None: return 'null'
    if isinstance(v,(int,float)): return str(v)
    if isinstance(v,str): return '"'+v.replace('\\','\\\\').replace('"','\\"')+'"'
    if isinstance(v,list): return '['+','.join(serialize(x) for x in v)+']'
    if isinstance(v,dict): return '{'+','.join(serialize(k)+':'+serialize(x) for k,x in v.items())+'}'
    raise TypeError(type(v))
