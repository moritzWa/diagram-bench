"""One unfinished frozen call; never restarts the batch automatically."""
import json
import defect_pilot50 as P

if __name__=='__main__':
    P.C.OUT=P.OUT;P.C.parse=P.parse_pilot;P.C.CALL_TIMEOUT=1000;P.C.FAIL_FAST=True
    plan=json.loads((P.OUT/'plan.json').read_text())
    job=next(j for j in plan['jobs'] if j['id']=='drawing0389__broad1')
    try:
        result=P.C.one(job)
        receipt=json.loads((P.OUT/'jobs'/job['id']/'receipt.json').read_text())
        usage=receipt.get('usage',{})
        ok=result=='ok' and usage.get('fail_fast') is True and usage.get('session_cleanup')=='deleted_after_archive'
        P.C.save(P.OUT/'canary_result.json',{'result':result,'ok':ok,'usage':usage})
        print('CANARY',result,'cleanup verified:',ok,flush=True)
        if not ok:raise SystemExit(1)
    except Exception as error:
        P.C.save(P.OUT/'canary_result.json',{'ok':False,'error':str(error)})
        raise
