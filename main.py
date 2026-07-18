from __future__ import annotations

import argparse
import sys

from blackboard_archiver.app import BlackboardArchiverApp


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Descarga y organiza materiales de Blackboard Learn Ultra de la UPCH."
    )
    sub = parser.add_subparsers(dest="command")

    run_parser = sub.add_parser("run", help="Descubrir cursos y descargar archivos nuevos.")
    run_parser.add_argument("--year", help="Periodo/año a filtrar, por ejemplo 2026.")
    run_parser.add_argument("--output", help="Carpeta de salida. Puede estar dentro de Google Drive.")
    run_parser.add_argument(
        "--course",
        help="Procesar solo cursos cuyo nombre o identificador contenga este texto.",
    )

    diagnose_parser = sub.add_parser(
        "diagnose", help="Abrir Blackboard y guardar evidencias técnicas sin descargar."
    )
    diagnose_parser.add_argument("--year", help="Periodo/año a filtrar, por ejemplo 2026.")
    diagnose_parser.add_argument(
        "--course",
        help="Diagnosticar solo cursos cuyo nombre o identificador contenga este texto.",
    )

    sub.add_parser("configure", help="Crear o actualizar config.json de forma interactiva.")
    return parser


def main() -> int:
    parser = build_parser()
    args = parser.parse_args()
    command = args.command or "run"

    try:
        app = BlackboardArchiverApp()
        if command == "configure":
            app.configure_interactively()
            return 0
        if command == "diagnose":
            return app.run(
                diagnostic_only=True,
                year_override=getattr(args, "year", None),
                course_filter=getattr(args, "course", None),
            )
        return app.run(
            diagnostic_only=False,
            year_override=getattr(args, "year", None),
            output_override=getattr(args, "output", None),
            course_filter=getattr(args, "course", None),
        )
    except KeyboardInterrupt:
        print("\nOperación cancelada por el usuario.")
        return 130
    except Exception as exc:  # última barrera para dar un error legible en Windows
        print(f"\n[ERROR NO CONTROLADO] {type(exc).__name__}: {exc}")
        print("Revisa la carpeta logs y ejecuta diagnostico.bat si el problema continúa.")
        return 1


if __name__ == "__main__":
    sys.exit(main())
