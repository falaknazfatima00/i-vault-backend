import sys
sys.path.insert(0, ".")

try:
    from app.main import app
    print("FastAPI app imported successfully!")
    print(f"\nRoutes ({len([r for r in app.routes if hasattr(r, 'methods')])} endpoints):")
    for r in app.routes:
        if hasattr(r, 'methods'):
            methods = ",".join(r.methods)
            print(f"  {methods:8s} {r.path}")
except Exception as e:
    print(f"IMPORT ERROR: {e}")
    import traceback
    traceback.print_exc()
