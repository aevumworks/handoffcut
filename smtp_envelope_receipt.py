"""Narrow receipt for a new SMTP envelope's explicit UTF8 option."""
import unicodedata

def preflight(sender,recipients,smtputf8,server_supports):
    """Validate explicit simple envelope addresses and per-transaction option.
    Not a message/body/header validator, address parser, or send authorization.
    """
    if type(smtputf8) is not bool or type(server_supports) is not bool or type(recipients) is not list or not 1<=len(recipients)<=100:
        raise ValueError("explicit envelope and negotiated option required")
    for address in [sender,*recipients]:
        if (type(address) is not str or not 1<=len(address)<=256 or address.count("@")!=1
            or any(c.isspace() or unicodedata.category(c).startswith("C") or c in '<>,;():"\\' for c in address)):
            raise ValueError("simple literal mailbox required")
        local,domain=address.split("@")
        if not local or not domain or not domain.isascii():raise ValueError("ASCII domain required")
    if len(set(recipients))!=len(recipients):raise ValueError("duplicate recipient")
    if smtputf8 and not server_supports:raise ValueError("SMTPUTF8 not negotiated")
    if not smtputf8 and any(not a.isascii() for a in [sender,*recipients]):
        raise ValueError("non-ASCII envelope requires explicit SMTPUTF8")
    return ("SMTPUTF8",) if smtputf8 else ()

def expected_commands(sender,recipients,smtputf8,server_supports):
    options=preflight(sender,recipients,smtputf8,server_supports)
    enc="utf8" if smtputf8 else "ascii"
    commands=[("mail FROM:<"+sender+">"+(" "+options[0] if options else "")+"\r\n").encode(enc)]
    commands.extend(("rcpt TO:<"+r+">\r\n").encode(enc) for r in recipients)
    commands.append(b"data\r\n")
    return commands

def review(sender,recipients,smtputf8,server_supports,wire):
    """Compare command-write boundaries of the local fixture; not raw TCP."""
    commands=expected_commands(sender,recipients,smtputf8,server_supports)
    return (type(wire) is list and len(wire)==len(commands)+1 and wire[:-1]==commands
            and type(wire[-1]) is bytes and wire[-1].endswith(b"\r\n.\r\n"))

def review_capture(approved,observed,pin):
    """Independent SMTP command-write trace, not message content or delivery."""
    import hashlib,json
    def unique(items):
        out={}
        for k,v in items:
            if k in out:raise ValueError("duplicate JSON key")
            out[k]=v
        return out
    def invalid(_):raise ValueError("nonfinite JSON")
    def parse(data,budget):
        if type(data) is not bytes or not 1<=len(data)<=budget:raise ValueError("JSON bounds")
        return json.loads(data.decode("utf8"),object_pairs_hook=unique,parse_constant=invalid)
    if type(approved) is not bytes or hashlib.sha256(approved).hexdigest()!=pin:raise ValueError("approved plan digest")
    plan=parse(approved,65536);capture=parse(observed,512*1024)
    if type(plan) is not dict or set(plan)!={"sender","recipients","smtputf8","server_supports"}:
        raise ValueError("explicit envelope plan")
    commands=expected_commands(**plan)
    if type(capture) is not dict or set(capture)!={"plan_sha256","commands_hex","data_write_observed"} or capture["plan_sha256"]!=pin:
        raise ValueError("capture identity")
    wire=capture["commands_hex"];body=capture["data_write_observed"]
    if type(wire) is not list or len(wire)>105 or type(body) is not bool:raise ValueError("capture roster")
    actual=[]
    for part in wire:
        if type(part) is not str or not 1<=len(part)<=4096:raise ValueError("command capture size")
        b=bytes.fromhex(part)
        if b.hex()!=part:raise ValueError("canonical hex command")
        actual.append(b)
    equal=commands==actual
    return {"matched":equal and body,"commands_match":equal,"data_write_observed":body,
            "expected_commands":len(commands),"observed_commands":len(actual),"approved_sha256":pin,
            "capture_sha256":hashlib.sha256(observed).hexdigest()}

def main():
    import argparse,json
    from pathlib import Path
    p=argparse.ArgumentParser(description=__doc__)
    p.add_argument("approved",type=Path);p.add_argument("observed",type=Path)
    p.add_argument("--require-approved-sha256",required=True);a=p.parse_args()
    try:
        with a.approved.open("rb") as f:approved=f.read(65537)
        with a.observed.open("rb") as f:observed=f.read(512*1024+1)
        result=review_capture(approved,observed,a.require_approved_sha256)
    except (ValueError,OSError,RecursionError):
        p.exit(2,"SMTP envelope evidence unavailable or ineligible\n")
    print(json.dumps(result,sort_keys=True));return int(not result["matched"])

if __name__=="__main__":
    raise SystemExit(main())
