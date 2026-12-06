"""PRO-POG-MAKER.exe entry: no arguments -> UI; otherwise the CLI (e.g. `PRO-POG-MAKER.exe mcp`)."""
import sys


def run():
    if len(sys.argv) <= 1:
        from .ui.app import main as ui_main
        return ui_main([])
    from .cli import main as cli_main
    return cli_main()


if __name__ == "__main__":
    sys.exit(run())
