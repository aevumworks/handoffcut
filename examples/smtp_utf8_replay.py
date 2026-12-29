"""Actual stdlib smtplib.sendmail using a fictional socket; no network."""
import itertools,json,smtplib,sys
from smtp_envelope_receipt import preflight,review

class Wire:
    def __init__(self):self.lines=[]
    def sendall(self,data):self.lines.append(data)
    def close(self):pass
class Fixture(smtplib.SMTP):
    def __init__(self):
        super().__init__() # No host, no socket.connect
        self.sock=Wire();self.ehlo_resp=b"fictional";self.does_esmtp=True
        self.esmtp_features={"smtputf8":""}
    def getreply(self):
        return (354,b"continue") if self.sock.lines[-1]==b"data\r\n" else (250,b"ok")
BODY=b"Subject: Fixture\r\n\r\nNo message sent.\r\n"
ASCII="sender@example.invalid"
UTF8="é@example.invalid"
def replay(full=False):
    cases=[]
    for first,reset,second,kind,mode in itertools.product(
            (False,True),("none","rset","fresh"),(False,True),("ascii","sender","recipient","mixed_recipients"),("native","guarded")):
        fixture=Fixture()
        fixture.sendmail(ASCII,[UTF8 if first else ASCII],BODY,mail_options=("SMTPUTF8",) if first else ())
        if reset=="rset":fixture.rset()
        if reset=="fresh":fixture.close();fixture=Fixture()
        before=len(fixture.sock.lines)
        sender= UTF8 if kind=="sender" else ASCII
        recipients=([ASCII,UTF8] if kind=="mixed_recipients" else [UTF8 if kind=="recipient" else "recipient@example.invalid"])
        try:
            opts=preflight(sender,recipients,second,True) if mode=="guarded" else (("SMTPUTF8",) if second else ())
            fixture.sendmail(sender,recipients,BODY,mail_options=opts)
            state="completed"
        except (ValueError,UnicodeError,smtplib.SMTPNotSupportedError):state="rejected"
        wire=fixture.sock.lines[before:]
        allowed=second or kind=="ascii"
        matched=review(sender,recipients,second,True,wire) if allowed and state=="completed" else False
        cases.append({"prior_utf8":first,"boundary":reset,"current_utf8":second,"address_kind":kind,"mode":mode,
            "state":state,"allowed_by_policy":allowed,"command_writes":len(wire),"nonascii_command":any(not x.isascii() for x in wire if x.startswith((b"mail ",b"rcpt "))),
            "matched":matched})
        fixture.close()
    assert all(r["matched"] for r in cases if r["mode"]=="guarded" and r["allowed_by_policy"])
    assert all(r["state"]=="rejected" and r["command_writes"]==0 for r in cases if r["mode"]=="guarded" and not r["allowed_by_policy"])
    summary={}
    for mode in ("native","guarded"):
        subset=[r for r in cases if r["mode"]==mode]
        summary[mode]={"cases":len(subset),"approved_completed":sum(r["matched"] for r in subset),
          "unapproved_completed":sum(not r["allowed_by_policy"] and r["state"]=="completed" for r in subset),
          "unapproved_partial":sum(not r["allowed_by_policy"] and r["state"]=="rejected" and r["command_writes"]>0 for r in subset),
          "unapproved_zero_writes":sum(not r["allowed_by_policy"] and r["command_writes"]==0 for r in subset)}
    result={"python":sys.version.split()[0],"summary":summary,
            "leak_examples":[r for r in cases if r["mode"]=="native" and not r["allowed_by_policy"] and r["state"]=="completed"]}
    if full:result["cases"]=cases
    return result
if __name__=="__main__":print(json.dumps(replay("--full" in sys.argv),sort_keys=True,indent=2))
