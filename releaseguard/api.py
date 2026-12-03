"""Local operator API. Launch with python -m uvicorn releaseguard.api:app."""

import asyncio
import json
import logging
import os
from contextlib import asynccontextmanager

import yaml
from fastapi import FastAPI, Header, HTTPException, Request
from fastapi.responses import JSONResponse, PlainTextResponse, StreamingResponse
from fastapi.staticfiles import StaticFiles
from pydantic import BaseModel, ConfigDict, Field

from .model import BASE, validate
from .store import Conflict, Store, TERMINAL


class Input(BaseModel):
    model_config = ConfigDict(extra="forbid", strict=True)


class Fleet(Input):
    size: int = Field(ge=1, le=10000)
    seed: int = Field(ge=0, le=2147483647)


class Deployment(Input):
    fleet: int
    config: dict
    strategy: str = "canary"
    fault: str = "none"
    stages: list[dict] | None = None


class Document(Input):
    source: str = Field(max_length=8192)
    fleet: int


class StrictLoader(yaml.SafeLoader):
    def construct_mapping(self, node, deep=False):
        keys = [k.value for k, _ in node.value]
        if len(set(keys)) != len(keys):
            raise ValueError("duplicate configuration key")
        return super().construct_mapping(node, deep)


def create_app(path):
    store = Store(path)

    def advance():
        with store.connection() as db:
            ids = [
                r[0]
                for r in db.execute(
                    "SELECT id FROM runs WHERE state IN ('running','paused','verifying')"
                )
            ]
        for rid in ids:
            state = store.step(rid)
            logging.getLogger("uvicorn.error").info(
                json.dumps(dict(run=rid, state=state))
            )

    @asynccontextmanager
    async def lifespan(app):
        async def loop():
            while True:
                await asyncio.to_thread(advance)
                await asyncio.sleep(0.35)

        task = asyncio.create_task(loop())
        try:
            yield
        finally:
            task.cancel()
            await asyncio.gather(task, return_exceptions=True)

    app = FastAPI(title="ReleaseGuard", version="0.1.0", lifespan=lifespan)

    @app.exception_handler(ValueError)
    async def invalid(request, exc):
        return JSONResponse(
            {"detail": str(exc)}, status_code=409 if isinstance(exc, Conflict) else 422
        )

    @app.exception_handler(KeyError)
    async def missing(request, exc):
        return JSONResponse({"detail": "unknown resource"}, status_code=404)

    @app.middleware("http")
    async def origin_guard(request: Request, call_next):
        origin = request.headers.get("origin")
        if (
            request.method == "POST"
            and origin
            and origin.rstrip("/") != str(request.base_url).rstrip("/")
        ):
            return JSONResponse(
                {"detail": "cross-origin write rejected"}, status_code=403
            )
        return await call_next(request)

    @app.post("/v1/fleets", status_code=201)
    def add_fleet(body: Fleet):
        return {"id": store.new_fleet(body.size, body.seed)}

    @app.get("/v1/fleets")
    def fleets():
        with store.connection() as db:
            return [
                dict(r) for r in db.execute("SELECT * FROM fleets ORDER BY id DESC")
            ]

    @app.get("/v1/fleets/{fid}")
    def profiles(fid: int):
        with store.connection() as db:
            rows = [
                dict(r)
                for r in db.execute(
                    """SELECT profile,revision,count(*) AS endpoints
                    FROM endpoints WHERE fleet=? GROUP BY profile,revision""",
                    (fid,),
                )
            ]
            if not rows:
                raise KeyError(fid)
            return rows

    @app.post("/v1/validations")
    def validation(body: Document):
        profile_rows = profiles(body.fleet)
        try:
            for token in yaml.scan(body.source):
                if isinstance(
                    token, (yaml.AliasToken, yaml.AnchorToken, yaml.TagToken)
                ):
                    raise ValueError(
                        "aliases, anchors and explicit tags are unsupported"
                    )
            config = yaml.load(body.source, Loader=StrictLoader)
        except (yaml.YAMLError, RecursionError) as exc:
            raise ValueError("invalid YAML or JSON document") from exc
        errors = validate(config, {r["profile"] for r in profile_rows})
        return dict(
            valid=not errors,
            errors=errors,
            config=config if not errors else None,
            diff={k: [BASE[k], v] for k, v in config.items() if BASE[k] != v}
            if not errors
            else {},
        )

    @app.post("/v1/deployments", status_code=202)
    def deploy(body: Deployment, idempotency_key: str = Header(max_length=128)):
        return {
            "id": store.launch(
                body.fleet,
                body.config,
                body.strategy,
                body.fault,
                idempotency_key,
                body.stages,
            )
        }

    @app.get("/v1/deployments")
    def deployments():
        with store.connection() as db:
            return [
                dict(r)
                for r in db.execute(
                    "SELECT id,fleet,state,tick,exposed FROM runs ORDER BY id DESC"
                )
            ]

    @app.get("/v1/deployments/{rid}")
    def report(rid: int):
        return store.report(rid)

    @app.get("/v1/deployments/{rid}/incident")
    def incident(rid: int):
        result = store.report(rid)
        if not result["rollback_started"]:
            raise HTTPException(404, "no incident")
        return result

    @app.post("/v1/deployments/{rid}/rollback", status_code=202)
    def rollback(rid: int):
        store.rollback(rid)
        return {"id": rid}

    @app.get("/v1/deployments/{rid}/events")
    async def events(rid: int, last_event_id: int = Header(default=-1)):
        store.report(rid)

        async def stream():
            cursor = last_event_id
            while True:
                snapshot = await asyncio.to_thread(store.report, rid)
                for event in snapshot["events"]:
                    if event["seq"] > cursor:
                        cursor = event["seq"]
                        yield f"id: {cursor}\ndata: {json.dumps(event)}\n\n"
                if snapshot["state"] in TERMINAL:
                    break
                await asyncio.sleep(0.3)

        return StreamingResponse(stream(), media_type="text/event-stream")

    @app.get("/metrics", response_class=PlainTextResponse)
    def metrics():
        with store.connection() as db:
            return "".join(
                f'releaseguard_runs{{state="{s}"}} {n}\n'
                for s, n in db.execute("SELECT state,count(*) FROM runs GROUP BY state")
            )

    app.mount("/", StaticFiles(directory="site", html=True), name="console")
    return app


app = create_app(os.getenv("RELEASEGUARD_DB", "releaseguard.sqlite"))
