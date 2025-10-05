"""
app.py - Flask application entrypoint for Deforestation Tracker

Responsibilities:
- Create & configure Flask app
- Register API blueprints (routes)
- Initialize services (GEE client, in-memory DSA if services absent)
- Provide simple CLI run behavior for development

Drop this into the project root and run:
    python app.py

Dependencies (development):
    pip install flask flask-cors python-dotenv

Notes:
- This file expects package modules like `services.query_service` etc.
  If they are not present yet, app uses lightweight fallback implementations
  so you can run and iterate on the frontend/API immediately.
"""

import os
import logging
from datetime import datetime
from flask import Flask, jsonify, current_app
from flask_cors import CORS
from dotenv import load_dotenv

# Load .env if present
load_dotenv()

LOG_LEVEL = os.getenv("LOG_LEVEL", "INFO").upper()
HOST = os.getenv("HOST", "0.0.0.0")
PORT = int(os.getenv("PORT", 5000))
DEBUG = os.getenv("DEBUG", "true").lower() in ("1", "true", "yes")

logging.basicConfig(level=LOG_LEVEL)
logger = logging.getLogger("deforestation-tracker")


def create_app(config_overrides: dict = None):
    """
    Application factory.
    config_overrides: optional dict to override configuration (useful in tests)
    """
    app = Flask(__name__, static_folder="static", template_folder="templates")
    CORS(app)

    # Basic configuration - extend as needed
    app.config.update(
        {
            "JSONIFY_PRETTYPRINT_REGULAR": False,
            "GEE_PROJECT": os.getenv("GEE_PROJECT", None),
            "GEE_CREDENTIALS": os.getenv("GEE_CREDENTIALS", None),
            "CACHE_TTL_SEC": int(os.getenv("CACHE_TTL_SEC", 300)),
        }
    )

    if config_overrides:
        app.config.update(config_overrides)

    # Initialize third-party clients / services. Use try/except for graceful fallback
    _init_services(app)

    # Register routes/blueprints
    _register_routes(app)

    # Health check endpoint
    @app.route("/healthz")
    def healthz():
        return jsonify(
            {
                "status": "ok",
                "time": datetime.utcnow().isoformat() + "Z",
                "services": {
                    "gee": bool(app.config.get("GEE_INITIALIZED", False)),
                    "dsa_loaded": bool(app.config.get("DSA_LOADED", False)),
                },
            }
        )

    return app


def _init_services(app):
    """
    Try to import and initialize service modules (detection_service, query_service, alert_service).
    If modules are missing, attach minimal fallback objects onto `app.extensions`.
    """
    app.extensions = getattr(app, "extensions", {})
    # GEE init (optional)
    try:
        import ee  # earthengine-api
        # Only attempt initialization if credentials or interactive auth is configured.
        try:
            if not ee.data._initialized:
                ee.Initialize()  # assumes prior ee.Authenticate() was done
            app.config["GEE_INITIALIZED"] = True
            app.extensions["gee"] = ee
            logger.info("Google Earth Engine initialized.")
        except Exception as e:
            app.config["GEE_INITIALIZED"] = False
            logger.warning("GEE available but could not initialize: %s", e)
    except Exception:
        app.config["GEE_INITIALIZED"] = False
        logger.info("earthengine-api not installed or unavailable; continuing without GEE.")

    # DSA services (R-Tree, IntervalTree, etc.)
    try:
        from data_structures.rtree import DeforestationRTree
        from data_structures.interval_tree import TemporalIndex
        # create in-memory instances and attach
        rtree = DeforestationRTree()
        tindex = TemporalIndex()
        app.extensions["rtree"] = rtree
        app.extensions["tindex"] = tindex
        app.config["DSA_LOADED"] = True
        logger.info("DSA modules loaded: R-Tree & IntervalTree.")
    except Exception as e:
        # Fallback: very simple in-memory store
        app.config["DSA_LOADED"] = False
        logger.warning("DSA modules not available: %s. Using fallback in-memory store.", e)

        class _FallbackStore:
            def __init__(self):
                self._incidents = {}
                self._next_id = 1

            def insert_incident(self, feature):
                fid = str(self._next_id)
                self._next_id += 1
                # minimal normalized incident
                incident = {
                    "id": fid,
                    "geometry": feature.get("geometry"),
                    "properties": feature.get("properties", {}),
                }
                self._incidents[fid] = incident
                return incident

            def all(self):
                return list(self._incidents.values())

            def query_bbox(self, bbox):
                # naive bbox contains test using geometry coordinates (best-effort)
                (minx, miny, maxx, maxy) = bbox
                results = []
                for inc in self._incidents.values():
                    geom = inc["geometry"]
                    coords = None
                    if geom and "coordinates" in geom:
                        coords = geom["coordinates"]
                    if not coords:
                        continue
                    # handle Polygon vs Point quickly: check centroid for inclusion
                    try:
                        import math

                        # flatten coords and get approximate centroid
                        pts = coords[0] if isinstance(coords[0][0], (list, tuple)) else coords
                        xs = [p[0] for p in pts]
                        ys = [p[1] for p in pts]
                        cx = sum(xs) / len(xs)
                        cy = sum(ys) / len(ys)
                        if minx <= cx <= maxx and miny <= cy <= maxy:
                            results.append(inc)
                    except Exception:
                        continue
                return results

        app.extensions["fallback_store"] = _FallbackStore()

    # Attach a simple cache dict (can be replaced by Redis)
    app.extensions["cache"] = {}

    # Try to load sample incidents file if present
    sample_path = os.path.join(os.path.dirname(__file__), "static", "data", "sample_incidents.json")
    if os.path.exists(sample_path):
        try:
            import json

            with open(sample_path, "r") as fh:
                sample = json.load(fh)
            store = app.extensions.get("fallback_store")
            if store:
                # insert into fallback store
                for f in sample.get("features", []):
                    store.insert_incident(f)
            else:
                # if RTree exists, delegate insertion to DSA modules later (they should expose APIs)
                logger.info("Sample incidents present but DSA module available; load them via services later.")
        except Exception as e:
            logger.warning("Failed to load sample incidents: %s", e)


def _register_routes(app):
    """
    Register API endpoints. We prefer to import `api.routes` if present.
    If absent, register minimal endpoints here so the app can be used immediately.
    """
    try:
        # attempts to use user-provided routes blueprint
        from api.routes import api_bp

        app.register_blueprint(api_bp, url_prefix="/api")
        logger.info("Registered api.routes blueprint at /api")
        return
    except Exception as e:
        logger.info("api.routes not found or could not be imported (%s). Registering fallback endpoints.", e)

    # --- Fallback endpoints (minimal functionality) ---
    @app.route("/api/query", methods=["GET"])
    def query_incidents():
        """
        Query incidents.
        Query params:
          - bbox=minx,miny,maxx,maxy (optional)
          - start=YYYY-MM-DD & end=YYYY-MM-DD (optional)
        """
        from flask import request

        bbox = request.args.get("bbox")
        start = request.args.get("start")
        end = request.args.get("end")

        incidents = []
        if app.config.get("DSA_LOADED"):
            # If DSA modules loaded, attempt to use them (they should expose read APIs)
            rtree = app.extensions.get("rtree")
            if rtree:
                if bbox:
                    try:
                        parts = [float(p) for p in bbox.split(",")]
                        incidents = rtree.query_bbox(tuple(parts))
                    except Exception:
                        incidents = list(rtree.meta.values())
                else:
                    incidents = list(rtree.meta.values())
        else:
            store = app.extensions.get("fallback_store")
            if bbox:
                try:
                    parts = [float(p) for p in bbox.split(",")]
                    incidents = store.query_bbox(tuple(parts))
                except Exception:
                    incidents = store.all()
            else:
                incidents = store.all()

        # naive temporal filtering if requested (tries to read properties.date_detected)
        if start and end:
            try:
                sdt = datetime.fromisoformat(start)
                edt = datetime.fromisoformat(end)
                def in_range(inc):
                    props = inc.get("properties", {}) or inc.get("properties", {})
                    dt = props.get("date_detected") or props.get("detected")
                    if not dt:
                        return True
                    try:
                        d = datetime.fromisoformat(dt)
                        return sdt <= d <= edt
                    except Exception:
                        return True

                incidents = [inc for inc in incidents if in_range(inc)]
            except Exception:
                # if parsing fails, ignore temporal filter
                pass

        return jsonify({"count": len(incidents), "incidents": incidents})

    @app.route("/api/alerts", methods=["GET"])
    def get_alerts():
        """
        Return top-N alerts sorted by area (desc). Query param: n (default 10)
        """
        from flask import request

        n = int(request.args.get("n", 10))
        if app.config.get("DSA_LOADED"):
            rtree = app.extensions.get("rtree")
            incidents = list(rtree.meta.values())
        else:
            incidents = app.extensions.get("fallback_store").all()

        # simple severity = area_m2 property (descending)
        def severity_key(i):
            props = i.get("properties") or i
            return props.get("area_m2") or props.get("area") or 0

        incidents.sort(key=severity_key, reverse=True)
        return jsonify({"alerts": incidents[:n]})

    @app.route("/api/detect", methods=["POST"])
    def run_detection():
        """
        Trigger detection pipeline (best-effort fallback).
        If `services.detection_service` exists, call it; otherwise respond with a message.
        """
        try:
            from services import detection_service
            # detection_service should expose `run_detection(aoi, start, end)` returning incidents
            # We'll call with default args if body not provided
            from flask import request

            payload = request.get_json() or {}
            aoi = payload.get("aoi")
            start = payload.get("start")
            end = payload.get("end")
            incidents = detection_service.run_detection(aoi=aoi, start=start, end=end)
            return jsonify({"status": "ok", "found": len(incidents), "incidents": incidents})
        except Exception as e:
            logger.warning("Detection service unavailable: %s", e)
            return jsonify({"status": "error", "message": "Detection service not available on server."}), 501

    @app.route("/api/export", methods=["GET"])
    def export_incidents():
        """
        Export incidents as GeoJSON (basic). Accepts optional `bbox`.
        """
        from flask import request
        bbox = request.args.get("bbox")
        if app.config.get("DSA_LOADED"):
            rtree = app.extensions.get("rtree")
            incidents = list(rtree.meta.values())
        else:
            incidents = app.extensions.get("fallback_store").all()

        # optionally bbox-filter
        if bbox:
            try:
                parts = [float(p) for p in bbox.split(",")]
                if not app.config.get("DSA_LOADED"):
                    incidents = app.extensions.get("fallback_store").query_bbox(tuple(parts))
                else:
                    incidents = rtree.query_bbox(tuple(parts))
            except Exception:
                pass

        # produce GeoJSON FeatureCollection
        features = []
        for inc in incidents:
            geom = inc.get("geometry") or inc.get("geometry")
            props = inc.get("properties", {})
            features.append({"type": "Feature", "geometry": geom, "properties": props})

        return jsonify({"type": "FeatureCollection", "features": features})

    logger.info("Fallback API endpoints registered.")


if __name__ == "__main__":
    app = create_app()
    logger.info("Starting Deforestation Tracker Flask app (debug=%s) on %s:%s", DEBUG, HOST, PORT)
    app.run(host=HOST, port=PORT, debug=DEBUG)
