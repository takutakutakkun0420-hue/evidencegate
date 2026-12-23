from pair import cluster,experiment,current,write
import sys
from pathlib import Path

if __name__=="__main__":
    folder=Path(sys.argv[1])
    folder.mkdir()
    with cluster() as connect, connect("setup") as admin:
        admin.execute("CREATE TABLE orders(id integer PRIMARY KEY, total integer NOT NULL)")
        admin.execute("INSERT INTO orders VALUES(1,100),(2,200)")
        for label, mode in [("C","local"),("C2","separate")]:
            raw,outcome=experiment(connect,current,False,mode)
            write(folder,label+".json",raw)
            write(folder,label+"-outcome.json",outcome)
            print(raw["local_process"],[sum(s==504 for _,_,s in r) for r in (raw["baseline"],raw["during"],*outcome.values())])
