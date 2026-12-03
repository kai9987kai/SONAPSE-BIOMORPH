import argparse
import json
from functools import partial
from http.server import SimpleHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path
from urllib.parse import urlsplit

from .core import DEFAULT_DATA, PROTOCOL, ROOT, digest, load_dataset, partitions, read_json
from .inference import infer
from .models import MODELS


def emit(value):
    # ASCII JSON also works in legacy Windows terminals.
    print(json.dumps(value, ensure_ascii=True, indent=2, allow_nan=False))


def serve(port):
    studio = "/applications/research_studio/"
    allowed = {studio + n for n in ("index.html", "style.css", "studio.js", "data.js")}
    allowed.update({"/README.md", "/biomorph/evidence/registry.json", "/docs/architecture/design-basis.json",
                    "/biomorph/evidence/projects.json", "/datasets/manifests/scala_patchseq.json",
                    "/reports/benchmark.json", "/biomorph/capabilities.json", "/reports/study.md",
                    "/docs/architecture/evidence-decisions.md", "/reports/resources.json",
                    "/datasets/manifests/specimen_examples.json", "/reports/sweep-comparison.json",
                    "/datasets/README.md", "/LICENSE"})

    class ReleaseFiles(SimpleHTTPRequestHandler):
        def send_head(self):
            path = urlsplit(self.path).path
            if path in ("/", studio):
                self.send_response(302)
                self.send_header("Location", studio + "index.html")
                self.end_headers()
                return None
            if path not in allowed:
                self.send_error(404)
                return None
            return super().send_head()

    with ThreadingHTTPServer(("127.0.0.1", port), partial(ReleaseFiles, directory=str(ROOT))) as server:
        print(f"Studio at http://127.0.0.1:{server.server_port}/", flush=True)
        server.serve_forever()


def main():
    parser = argparse.ArgumentParser(description="SONAPSE-BIOMORPH local research studio")
    commands = parser.add_subparsers(dest="command", required=True)
    bench = commands.add_parser("benchmark", help="Rebuild all three donor splits and comparisons")
    bench.add_argument("--output", type=Path, default=Path("biomorph-run"))
    studio = commands.add_parser("export-studio", help="Build the offline prediction data script")
    studio.add_argument("--reports", type=Path, default=ROOT / "reports")
    studio.add_argument("--output", type=Path, default=Path("data.js"))
    commands.add_parser("verify", help="Replay data-derived checkpoint, benchmark and prediction rows")
    http = commands.add_parser("serve", help="Serve release files on loopback only")
    http.add_argument("--port", type=int, default=8764)
    commands.add_parser("capabilities", help="Show modality and translation availability")
    predict = commands.add_parser("predict", help="Predict input resistance with a frozen checkpoint")
    g = predict.add_mutually_exclusive_group(required=True)
    g.add_argument("--cell", help="Cell ID in the released subset")
    g.add_argument("--record", type=Path, help="Local JSON with cell_id and compatible expression and/or morphology")
    predict.add_argument("--inputs", nargs="*", choices=["expression", "morphology"], default=["expression", "morphology"])
    predict.add_argument("--model", choices=MODELS, default="equal")
    args = parser.parse_args()
    if args.command == "benchmark":
        from .evaluation import run
        report = run(args.output)
        emit({"output": str(args.output.resolve()), "seeds": [r["seed"] for r in report["runs"]], "cells": report["n_cells"]})
    elif args.command == "verify":
        from .replay import verify
        emit(verify())
    elif args.command == "export-studio":
        from .studio import export_studio
        emit({"cells": export_studio(args.reports, args.output), "file": str(args.output.resolve())})
    elif args.command == "serve":
        serve(args.port)
    elif args.command == "capabilities":
        emit(read_json(Path(__file__).with_name("capabilities.json")))
    else:
        data = load_dataset()
        ck = read_json(ROOT / "reports" / "checkpoint.json")
        if ck["dataset_sha256"] != digest(DEFAULT_DATA) or ck["protocol_sha256"] != digest(PROTOCOL):
            parser.error("Released data and protocol must match the checkpoint hashes")
        role = "external record; transfer performance unknown"
        if args.record:
            if args.record.stat().st_size > 32768:
                parser.error("A single feature record must fit within 32 KiB")
            cell = read_json(args.record)
        else:
            index = next((i for i, c in enumerate(data["cells"]) if c["cell_id"] == args.cell), None)
            if index is None:
                parser.error("Unknown cell ID")
            cell = data["cells"][index]
            parts = partitions(data["cells"], ck["seed"], read_json(PROTOCOL))
            role = next(name for name, idx in parts.items() if index in idx)
        try:
            result = infer(cell, data, ck, args.inputs, args.model)
        except (ValueError, KeyError, TypeError, AttributeError) as error:
            parser.error(str(error))
        emit({**result, "partition": role})


if __name__ == "__main__":
    main()
