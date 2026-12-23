"""Authored sensitivity checks on synthetic variants, never blind scores."""
from evidencegate import read,verify
from pilot import BASE,freeze_check

def scenarios():
    freeze_check()
    e=read(BASE/"examples/EG-005.json")
    p=read(BASE/"examples/plan.json")
    for name,changes in [
        ("4.99 pp",dict(old_5xx_bps=0,new_5xx_bps=499)),
        ("5.00 pp",dict(old_5xx_bps=0,new_5xx_bps=500)),
        ("7% with 320 ms wait",dict(old_5xx_bps=0,new_5xx_bps=700,db_lock_ms=320)),
        ("7% with 500 ms wait",dict(old_5xx_bps=0,new_5xx_bps=700,db_lock_ms=500)),
        ("2% to 45% amplifier",dict(old_5xx_bps=200,new_5xx_bps=4500)),
        ("Missing upstream",dict(external_p99_ms=None)),
        ("Healthy measured dependency, hidden second dependency",dict(external_p99_ms=12))]:
        result=verify(p,dict(e,**changes))
        yield name,result["decision"],result["reasons"]

if __name__=="__main__":
    for row in scenarios():
        print(*row)
