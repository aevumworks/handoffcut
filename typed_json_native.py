"""Local SQLite ORM qualification using two independently mapped columns."""
import json
from importlib.metadata import version
from sqlalchemy import JSON, String, create_engine, event, select
from sqlalchemy.orm import DeclarativeBase, Mapped, mapped_column, Session
from typed_json_column import TypedJSON
from a2a_value_receipt import differences


class Base(DeclarativeBase):
    pass

class Standard(Base):
    __tablename__ = "standard"
    id: Mapped[int] = mapped_column(primary_key=True)
    note: Mapped[str] = mapped_column(String)
    payload: Mapped[dict] = mapped_column(JSON)

class Strict(Base):
    __tablename__ = "strict"
    id: Mapped[int] = mapped_column(primary_key=True)
    note: Mapped[str] = mapped_column(String)
    payload: Mapped[dict] = mapped_column(TypedJSON())

TRANSITIONS = [(1, True), (0, False), (True, 1), (False, 0),
               (2, True), (True, False), (1, 2), (True, "true"),
               (True, True), (1, 1.0), (None, False), (None, None)]

def wrap(v, shape):
    return {"flag":v} if shape == "flat" else {"items":[{"flag": v}], "fixed": ["x", 123]}

def run():
    engine = create_engine("sqlite:///:memory:")
    Base.metadata.create_all(engine)
    updates = []
    @event.listens_for(engine, "before_cursor_execute")
    def sql(conn, cursor, statement, parameters, context, executemany):
        if statement.lstrip().upper().startswith("UPDATE"):
            updates.append(statement)
    rows = []
    try:
        for shape in ("flat", "nested"):
            for method in ("assign", "merge"):
                for a,b in TRANSITIONS:
                    for Model in (Standard, Strict):
                        i = len(rows)
                        before, wanted = wrap(a,shape),wrap(b,shape)
                        with Session(engine) as session, session.begin():
                            session.add(Model(id=i, note="keep me", payload=before))
                        updates.clear()
                        with Session(engine) as session, session.begin():
                            if method == "assign":
                                session.get(Model,i).payload = wanted
                            else:
                                session.merge(Model(id=i,note="keep me",payload=wanted))
                        emitted = len(updates)
                        with Session(engine) as session:
                            row = session.get(Model,i)
                            actual = row.payload
                            assert row.note == "keep me"
                            # Verify normal JSON path query still works.
                            expr = Model.payload["flag"] if shape == "flat" else Model.payload["items"][0]["flag"]
                            if type(b) is str:
                                assert session.scalar(select(Model.id).where(Model.id==i,expr.as_string()==b)) == i
                        rows.append(dict(column=Model.__tablename__,shape=shape,method=method,
                                         before=before,wanted=wanted,actual=actual,updates=emitted,
                                         accepted=not differences(wanted,actual)))
    finally:
        engine.dispose()
    return dict(sqlalchemy=version("sqlalchemy"),rows=rows)

if __name__ == "__main__":
    d = run()
    print(json.dumps({"sqlalchemy": d["sqlalchemy"]}, sort_keys=True))
    for row in d["rows"]:
        print(json.dumps(row,sort_keys=True,separators=(",",":")))
