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

def review(sender,recipients,smtputf8,server_supports,wire):
    """Compare command-write boundaries of the local fixture; not raw TCP."""
    options=preflight(sender,recipients,smtputf8,server_supports)
    enc="utf8" if smtputf8 else "ascii"
    commands=[("mail FROM:<"+sender+">"+(" "+options[0] if options else "")+"\r\n").encode(enc)]
    commands.extend(("rcpt TO:<"+r+">\r\n").encode(enc) for r in recipients)
    commands.append(b"data\r\n")
    return (type(wire) is list and len(wire)==len(commands)+1 and wire[:-1]==commands
            and type(wire[-1]) is bytes and wire[-1].endswith(b"\r\n.\r\n"))
