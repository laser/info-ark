"""Sequential acceptance tests. All requests use the local server."""
import base64
import ctypes
import datetime
import errno
import io
import json
from pathlib import Path
import socket
import subprocess
import tempfile
import threading
import time

from PIL import Image
import psutil
from tokenizers import Tokenizer
import workstation as w

OUT = w.ROOT/'benchmarks'
API = '/v1/chat/completions'


def isolated():
    with socket.socket() as s:
        s.settimeout(2)
        if s.connect_ex(('192.0.2.1',443)) not in (errno.EPERM,errno.EACCES):
            raise RuntimeError('Network sandbox did not explicitly reject external TCP')


def request(a, content, **options):
    messages = [{'role':'system','content':w.PROMPT}]
    messages += content if isinstance(content,list) else [{'role':'user','content':content}]
    params = dict(model=a,messages=messages,temperature=0,max_tokens=768)
    if a in ('oss','muse'):
        params['reasoning_effort']='low'
    elif a=='qwen':
        params['chat_template_kwargs']={'enable_thinking':False}
    params.update(options)
    return params


def answer(a, content, **options):
    data=w.api(API,request(a,content,**options))
    return data['choices'][0]['message'].get('content') or ''


def image_test(a):
    buf=io.BytesIO()
    Image.new('RGB',(512,320),(0,0,255)).save(buf,format='PNG')
    uri='data:image/png;base64,'+base64.b64encode(buf.getvalue()).decode()
    parts=[dict(type='text',text='What color fills this image? One word.'),
           dict(type='image_url',image_url=dict(url=uri))]
    return answer(a,[dict(role='user',content=parts)])


def tool_test(a):
    with tempfile.TemporaryDirectory(dir=w.CACHE) as folder:
        path=Path(folder)/'note.txt'
        path.write_text('LANTERN-73')
        tool=dict(type='function',function=dict(name='read_note',description='Read note.txt',
                  parameters={'type':'object','properties':{'filename':{'type':'string'}},'required':['filename']}))
        data=request(a,'Call read_note with filename note.txt and return the stored code.',tools=[tool])
        msg=w.api(API,data)['choices'][0]['message']
        call=msg['tool_calls'][0]
        if call['function']['name']!='read_note' or json.loads(call['function']['arguments'])!={'filename':'note.txt'}:
            raise ValueError('Unexpected tool call')
        data['messages'] += [msg,dict(role='tool',tool_call_id=call['id'],content=path.read_text())]
        return w.api(API,data)['choices'][0]['message']['content']


def pi_test(a,agent):
    with tempfile.TemporaryDirectory(dir=w.CACHE) as folder:
        path=Path(folder)/'note.txt'
        path.write_text('MAPLE-849')
        prompt='Use the read tool to read note.txt and output its contents only.' if agent else 'Reply with only PINE-23.'
        args=w.pi(a,agent,prompt)
        if agent:
            args[args.index('--tools')+1]='read'
        proc=subprocess.run(args,cwd=folder,capture_output=True,text=True,timeout=240)
        if proc.returncode:
            raise RuntimeError((proc.stderr or proc.stdout)[-500:])
        return proc.stdout.strip()


def tests(a):
    yield 'conversation',lambda:answer(a,'Say hello in English.'),lambda s:'hello' in s.lower()
    yield 'multi-turn',lambda:answer(a,[dict(role='user',content='Remember the word kelp.'),
        dict(role='assistant',content='Understood.'),dict(role='user',content='Which word did I give you?')]),lambda s:'kelp' in s.lower()
    yield 'instructions',lambda:answer(a,'Reply only with the word OAK in uppercase.'),lambda s:s.strip()=='OAK'
    yield 'math',lambda:answer(a,'What is 37 times 19 minus 8? Give only the result.'),lambda s:'695' in s
    yield 'knowledge',lambda:answer(a,'What is the capital of Japan?'),lambda s:'tokyo' in s.lower()
    yield 'code',lambda:answer(a,'Write just a single Python statement defining square = lambda x: x * x. No fences.'),code_ok
    yield 'json',lambda:answer(a,'Return a JSON object with integer field n equal to 17. Use raw JSON without Markdown or code fences.',response_format={'type':'json_object'}),lambda s:json.loads(s)=={'n':17}
    yield 'tool',lambda:tool_test(a),lambda s:'LANTERN-73' in s
    if a!='oss':
        yield 'image',lambda:image_test(a),lambda s:'blue' in s.lower()
    yield 'pi_chat',lambda:pi_test(a,False),lambda s:'PINE-23' in s
    yield 'pi_read',lambda:pi_test(a,True),lambda s:'MAPLE-849' in s


def code_ok(s):
    import ast
    return ast.dump(ast.parse(s.strip()))==ast.dump(ast.parse('square=lambda x:x*x'))


def stream(a,prompt):
    data=request(a,prompt,stream=True,stream_options={'include_usage':True},max_tokens=384)
    start=time.monotonic()
    first=None
    usage={}
    reply=''
    done=False
    with w.api(API,data,timeout=1200,stream=True) as r:
        for line in r:
            if not line.startswith(b'data:'):
                continue
            if line[5:].strip()==b'[DONE]':
                done=True
                break
            obj=json.loads(line[5:])
            if obj.get('error'):
                raise ValueError(obj['error'])
            usage=obj.get('usage') or usage
            for choice in obj.get('choices',[]):
                delta=choice['delta']
                if delta.get('content') or delta.get('reasoning_content'):
                    first=first or time.monotonic()
                reply+=delta.get('content') or ''
    if not first or not done or not usage:
        raise ValueError(f'Incomplete stream. Done={done}, usage={usage}, answer={reply[:80]}')
    total=time.monotonic()-start
    return dict(ttft=round(first-start,3),seconds=round(total,3),usage=usage,answer=reply[:350],
                passed='BIRCH-719' in reply and '<|channel|>' not in reply)


def prompts(a):
    tokenizer=Tokenizer.from_file(str(w.ROOT/'models'/a/'tokenizer.json'))
    for n in [1024,4096,16384,32768]:
        prefix=f'Ledger ID {n}. The verification code is BIRCH-719.\n'
        text=''.join(f'Lot {i} contains {i%47} green and {i%61} red boxes.\n' for i in range(3000))
        ids=tokenizer.encode(text,add_special_tokens=False).ids
        yield n,prefix+tokenizer.decode(ids[:n-(720 if n==32768 else 256)])+'\nRepeat the verification code, then count from 1 through 40 in order.'


def monitor(stop,metrics):
    p=w.process()
    i=0
    # Darwin rusage_info_v2, UUID followed by 18 uint64 fields.
    libproc=ctypes.CDLL('/usr/lib/libproc.dylib')
    info=(ctypes.c_uint64*20)()
    while not stop.is_set():
        try:
            if libproc.proc_pid_rusage(p.pid,2,ctypes.byref(info))==0:
                metrics['peak_footprint_gib']=max(metrics.get('peak_footprint_gib',0),round(info[9]/2**30,2))
            rss=p.memory_info().rss
            metrics['peak_rss_gib']=max(metrics.get('peak_rss_gib',0),round(rss/2**30,2))
            metrics['peak_swap_mib']=max(metrics.get('peak_swap_mib',0),round(psutil.swap_memory().used/2**20,1))
            if i%5==0:
                pressure=int(subprocess.check_output(['sysctl','-n','kern.memorystatus_vm_pressure_level']))
                metrics['peak_pressure']=max(pressure,metrics.get('peak_pressure',0))
            i+=1
        except (psutil.Error,OSError,subprocess.SubprocessError) as exc:
            metrics['sampling_error']=str(exc)
            break
        stop.wait(.2)


def loaded(a):
    return any(m['id']==a and m['loaded'] for m in w.api('/v1/models/status')['models'])


def measure(a,result):
    def save():
        (OUT/(a+'.json')).write_text(json.dumps(result,indent=2)+'\n')
    before=time.monotonic()
    w.api(f'/v1/models/{a}/load',{})
    result['load_s']=round(time.monotonic()-before,3)
    result['loaded']=loaded(a)
    print(a,'loaded',result['load_s'],flush=True)
    try:
        result['first_request']=stream(a,'Repeat the text BIRCH-719 exactly.')
        for name,fn,validate in tests(a):
            case={}
            try:
                reply=fn()
                case['reply']=reply[:350]
                case['passed']=validate(reply) and '<|channel|>' not in reply
            except Exception as exc:
                case.update(passed=False,error=str(exc)[:700])
            result['tests'][name]=case
            print(a,name,case,flush=True)
            save()
        for n,prompt in prompts(a):
            try:
                row=stream(a,prompt)
            except Exception as exc:
                row=dict(error=str(exc)[:700],passed=False)
            result['contexts'][str(n)]=row
            print(a,n,row,flush=True)
            save()
    finally:
        w.api(f'/v1/models/{a}/unload',{})
        for _ in range(120):
            if not loaded(a):
                break
            time.sleep(.5)
        result['unloaded']=not loaded(a)
        save()


def report():
    lines=['# Offline measurements','','Load is a fresh server load. Context runs are warm, in increasing order. RSS is sampled server memory. Swap and pressure are system-wide.','','|Model|Load s|Peak RSS GiB|Peak footprint GiB|Peak swap MiB|Pressure|Passed checks|','|---|---:|---:|---:|---:|---:|---|']
    rows=['','|Model|Target|Actual prompt|TTFT s|Prompt tok/s|Output tok/s|Recall|','|---|---:|---:|---:|---:|---:|---|']
    for a in w.MODELS:
        path=OUT/(a+'.json')
        if not path.exists():
            continue
        d=json.loads(path.read_text())
        passed=', '.join(k for k,v in d['tests'].items() if v['passed'])
        lines.append('|'+a+'|'+'|'.join(str(d.get(k,'—')) for k in ['load_s','peak_rss_gib','peak_footprint_gib','peak_swap_mib','peak_pressure'])+'|'+passed+'|')
        for n,row in d['contexts'].items():
            u=row.get('usage',{})
            rows.append(f"|{a}|{n}|{u.get('prompt_tokens')}|{row.get('ttft')}|{u.get('prompt_tokens_per_second')}|{u.get('generation_tokens_per_second')}|{row['passed']}|")
    (OUT/'results.md').write_text('\n'.join(lines+rows)+'\n')


def run(selected=None):
    isolated()
    failed=[]
    for a in selected or w.MODELS:
        if not w.complete(a):
            failed.append(a)
            continue
        result=dict(timestamp=datetime.datetime.now().astimezone().isoformat(),tests={},contexts={},
                    disk_bytes=sum(p.stat().st_size for p in (w.ROOT/'models'/a).iterdir() if p.is_file()),
                    external_tcp_denied=True,initial_swap_mib=psutil.swap_memory().used/2**20)
        fresh=None
        try:
            w.stop()
            # Keep the normal cache intact and prevent cross-run prefix hits.
            fresh=tempfile.TemporaryDirectory(dir=w.CACHE)
            ids=w.start(fresh.name)
            result['server_ids']=ids
            if a not in ids:
                raise ValueError('Model absent from API')
            stop=threading.Event()
            sampler=threading.Thread(target=monitor,args=(stop,result),daemon=True)
            sampler.start()
            try:
                measure(a,result)
            finally:
                stop.set()
                sampler.join()
        except Exception as exc:
            result['error']=str(exc)
            print(a,exc,flush=True)
        finally:
            if fresh:
                w.stop()
                fresh.cleanup()
        (OUT/(a+'.json')).write_text(json.dumps(result,indent=2)+'\n')
        report()
        if ('error' in result or not result.get('first_request',{}).get('passed') or not result.get('unloaded') or not result.get('loaded')
            or not all(v['passed'] for v in [*result['tests'].values(),*result['contexts'].values()])):
            failed.append(a)
    if failed:
        raise SystemExit('Review incomplete or failed checks: '+', '.join(failed))
