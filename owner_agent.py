"""Private operator CLI. No web routes, arbitrary prompts, keys or ledger writes."""
import argparse
import http.client
import json
import re
import subprocess
import time
from typing import Literal, TypedDict
from ledger import Sample, close, digest, encode

PIN='5ea4adf35f094decad5b86cbe541de156a61ed4ffbc8c31a28c2b7b50578fdf2'
MODEL='openrouter/free'
GEMINI='gemini-3.1-flash-lite'
GEMINI_ROUTE='/v1beta/models/'+GEMINI+':generateContent'
OPENROUTER_ENABLED=False
HOST='sprite.internal'
ROUTE='/api/v1/chat/completions'

class Choice(TypedDict):
    category: Literal['inventory_purchase','needs_review']
    evidence: str
    scope_digest: str

class DiscoveryMismatch(ValueError):
    pass

class GatewayStatus(ValueError):
    pass

def require(ok):
    if not ok:
        raise ValueError('Review held')

def unique(items):
    obj=dict(items)
    require(len(items)==len(obj))
    return obj

def parse(raw):
    require(isinstance(raw,(str,bytes)) and len(raw)<=32768)
    return json.loads(raw,object_pairs_hook=unique)

def evidence():
    rows,receipt=Sample().receive()
    require(receipt['sha256']==PIN and receipt['origin']=='synthetic')
    case=close(rows,'Mallow Pier','2026-10')
    require(case['issues']==['Unknown supplier label'] and not case['complete'])
    p=case['proposal']
    invoice=next(x['row'] for x in case['rows'] if x['row']['id']==p['evidence'])
    require(invoice['source']=='invoice' and invoice['amount']>0)
    # Local what-if validation only. This does not persist or approve a rule.
    check=close(rows,case['store'],case['period'],p)
    require(check['complete'] and check['gap']==0 and check['cogs']==1200000
            and check['operating_profit']==850009)
    return p

def payload(p):
    key={'evidence':p['evidence'],'scope_digest':digest(p)}
    prompt=('Classify a fictional ice cream shop supplier invoice. '
            'Choose inventory_purchase only for likely ingredients, otherwise needs_review. '
            'Return only JSON with category and the two exact fields in echo. '
            'No financial calculations or other keys. '+
            encode({'label':p['scope']['label'],'echo':key}))
    return {'model':MODEL,'messages':[{'role':'user','content':prompt}],
            'max_tokens':256,'response_format':{'type':'json_object'},
            'provider':{'allow_fallbacks':False},'stream':False}

def gemini_payload(p):
    prompt=payload(p)['messages'][0]['content']
    schema={'type':'object','properties':{
        'category':{'type':'string','enum':['inventory_purchase','needs_review']},
        'evidence':{'type':'string'},'scope_digest':{'type':'string'}},
        'required':['category','evidence','scope_digest'],'additionalProperties':False}
    return {'contents':[{'role':'user','parts':[{'text':prompt}]}],
            'generationConfig':{'maxOutputTokens':512,'candidateCount':1,
            'responseMimeType':'application/json','responseJsonSchema':schema}}

def gemini_text(body):
    require(not body.get('promptFeedback',{}).get('blockReason'))
    require(body.get('modelVersion',GEMINI)==GEMINI)
    c=body['candidates'][0]
    require(c['finishReason']=='STOP' and c['content']['role']=='model')
    parts=c['content']['parts']
    require(isinstance(parts,list) and len(parts)==1)
    part=parts[0]
    require(set(part)<= {'text','thoughtSignature'} and isinstance(part['text'],str))
    return part['text']

def validate(body,p,gemini=False)->Choice:
    if gemini:
        return checked_choice(gemini_text(body),p)
    require('error' not in body and len(body['choices'])==1)
    c=body['choices'][0]
    require(c['finish_reason']=='stop' and c['message']['role']=='assistant')
    require(not any(c['message'].get(k) for k in ('tool_calls','function_call','refusal')))
    return checked_choice(c['message']['content'],p)

def checked_choice(text,p):
    choice=parse(text)
    require(isinstance(choice,dict) and set(choice)=={'category','evidence','scope_digest'})
    require(choice['category'] in ('inventory_purchase','needs_review'))
    require(choice['evidence']==p['evidence'] and choice['scope_digest']==digest(p))
    return choice

def discovery(pin,gemini=False):
    require(len(pin)<=240 and re.fullmatch(r'/v1/gateway/(?:[A-Za-z0-9_-]+/)*[A-Za-z0-9_-]+',pin)
            and pin!='/v1/gateway/list')
    proc=subprocess.run(['/.sprite/bin/sprite-env','connectors','find','gemini' if gemini else 'openrouter.ai'],
                        capture_output=True,check=True,timeout=4,stdin=subprocess.DEVNULL,
                        env={'PATH':'/usr/local/bin:/usr/bin:/bin'})
    found=parse(proc.stdout)
    if found['match']!='connected':
        raise DiscoveryMismatch()
    if found['connector']['gateway_base_url'] not in ('http://'+HOST+pin,'http://'+HOST+pin+'/'):
        raise DiscoveryMismatch()
    return pin+(GEMINI_ROUTE if gemini else ROUTE)

def post(path,request):
    # http.client does not follow redirects or use environment proxy settings.
    conn=http.client.HTTPConnection(HOST,timeout=12)
    try:
        conn.request('POST',path,encode(request).encode(),{'Content-Type':'application/json'})
        response=conn.getresponse()
        if response.status!=200:
            raise GatewayStatus(response.status)
        return parse(response.read(32769))
    finally:
        conn.close()

def run(pin,*,stub=None,gemini=False,no_billing=False):
    simulated=stub is not None
    out=dict(mode='simulated' if simulated else 'live-requested',status='held',
             model_calls=0,model_attempts=0,stub_calls=0,elapsed_ms=None,
             proposal=None,stage='fixture',model=GEMINI if gemini else MODEL,origin='synthetic')
    try:
        out['stage']='policy'
        require(simulated or (no_billing is True if gemini else OPENROUTER_ENABLED))
        out['stage']='fixture'
        p=evidence()
        request=gemini_payload(p) if gemini else payload(p)
        out.update(evidence=p['evidence'],scope_digest=digest(p),request_digest=digest(request))
        if simulated:
            out.update(stage='stub',stub_calls=1)
            body=stub(request)
        else:
            out['stage']='discovery'
            path=discovery(pin,gemini)
            out.update(stage='gateway',model_attempts=1)
            start=time.monotonic_ns()
            try:
                body=post(path,request)
            finally:
                out['elapsed_ms']=(time.monotonic_ns()-start)//1000000
        out['stage']='response'
        require(isinstance(body,dict) and 'error' not in body)
        envelopes=body.get('candidates' if gemini else 'choices')
        require(isinstance(envelopes,list) and len(envelopes)==1
                and isinstance(envelopes[0].get('content' if gemini else 'message'),dict))
        if not simulated:
            out.update(model_calls=1,mode='gateway-response')
        out.update(stage='validation',response_digest=digest(body))
        choice=validate(body,p,gemini)
        if choice['category']=='inventory_purchase':
            out.update(status='owner_review_required',proposal=p)
        out.update(stage='finished',choice=choice)
    except DiscoveryMismatch:
        out['diagnostic']='connector_not_connected_or_pin_mismatch'
    except GatewayStatus as exc:
        status=exc.args[0]
        out['diagnostic']='http_'+str(status) if type(status) is int and 100<=status<=599 else 'http_error'
    except (ValueError,TypeError,KeyError,IndexError,AttributeError,RecursionError,
            OSError,subprocess.SubprocessError,http.client.HTTPException) as exc:
        # Only fixed codes leave the operator boundary.
        codes={FileNotFoundError:'executable_missing',PermissionError:'permission_denied',
               subprocess.TimeoutExpired:'timeout',subprocess.CalledProcessError:'nonzero_exit',
               TimeoutError:'timeout',json.JSONDecodeError:'invalid_json'}
        out['diagnostic']=out['stage']+'_'+codes.get(type(exc),'invalid_or_unavailable')
    return out

def main():
    parser=argparse.ArgumentParser(allow_abbrev=False)
    parser.add_argument('--owner-live-free-once',action='store_true',required=True)
    parser.add_argument('--gateway-path',required=True)
    parser.add_argument('--gemini-no-billing-verified',action='store_true',required=True)
    args=parser.parse_args()
    result=run(args.gateway_path,gemini=True,no_billing=args.gemini_no_billing_verified)
    print(encode(result))
    return 0 if result['status']=='owner_review_required' else 2

if __name__=='__main__':
    raise SystemExit(main())
