"""PRO-POG-MAKER.exe entry: no arguments -> UI; one project file (*.json) -> UI with that project;
otherwise the CLI (e.g. `PRO-POG-MAKER.exe mcp`)."""
import sys


def run():
    args = sys.argv[1:]
    if not args or (len(args) == 1 and args[0].lower().endswith(".json")):
        from .ui.app import main as ui_main
        return ui_main(args)
    from .cli import main as cli_main
    return cli_main()


if __name__ == "__main__":
    sys.exit(run())
