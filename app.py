import sys
import argparse

def main():
    parser = argparse.ArgumentParser(description="transit-ai")
    parser.add_argument("--server", action="store_true", help="Run as FastAPI server")
    parser.add_argument("--port", type=int, default=8000)
    args = parser.parse_args()

    if args.server:
        import uvicorn
        from src.server import app
        uvicorn.run(app, host="0.0.0.0", port=args.port)
        return

    from src.setup import needs_setup, SetupWizard
    if needs_setup():
        wizard = SetupWizard()
        completed = wizard.run()
        if not completed:
            return

    from src.ui import TransitApp
    TransitApp().run()

if __name__ == "__main__":
    main()
