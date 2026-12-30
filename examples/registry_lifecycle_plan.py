"""Independently declare synthetic two-server logical ownership."""
import json
def plan():
    events=[]
    def add(op,**kw):events.append({"op":op,**kw})
    def refresh(name):
        for j in range(2):add("refresh",id=f"{name}-s{j}",server=f"s{j}")
    for j in range(2):add("acquire",lease=f"live-s{j}",server=f"s{j}",owner="live")
    for i in range(1,26):
        for j in range(2):add("acquire",lease=f"task-{i}-s{j}",server=f"s{j}",owner=f"task-{i}")
        for j in range(2):add("release",lease=f"task-{i}-s{j}")
        if i in (1,25):refresh(f"after-{i}")
    for j in range(2):add("release",lease=f"live-s{j}")
    refresh("after-live-release")
    return {"schema":"registry-lifecycle-plan-v1","events":events}
if __name__=="__main__":print(json.dumps(plan(),sort_keys=True,separators=(",",":")))
