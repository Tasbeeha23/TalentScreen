"""
Run this after installing to confirm your environment is ready:

    python check_setup.py            # checks Python, packages, .env
    python check_setup.py --models   # lists the Gemini models your key can use
    python check_setup.py --ping     # makes ONE tiny real call to Gemini
"""
import importlib
import sys

PACKAGES = [
    ("google.genai", "google-genai"),
    ("fastapi", "fastapi"),
    ("uvicorn", "uvicorn"),
    ("multipart", "python-multipart"),
    ("pydantic", "pydantic"),
    ("dotenv", "python-dotenv"),
    ("httpx", "httpx"),
    ("pypdf", "pypdf"),
    ("docx", "python-docx"),
    ("pandas", "pandas"),
    ("openpyxl", "openpyxl"),
    ("plotly", "plotly"),
    ("reportlab", "reportlab"),
    ("streamlit", "streamlit"),
    ("pytest", "pytest"),
]


def check_python() -> bool:
    v = sys.version_info
    print(f"Python version: {v.major}.{v.minor}.{v.micro}")
    if v < (3, 10):
        print("  [FAIL] Python 3.10 or newer is required.")
        return False
    print("  [OK]")
    return True


def check_packages() -> bool:
    ok = True
    print("\nPackages:")
    for module, pip_name in PACKAGES:
        try:
            mod = importlib.import_module(module)
            version = getattr(mod, "__version__", "")
            print(f"  [OK]   {pip_name} {version}")
        except Exception as exc:  # noqa: BLE001 - we want to report anything
            ok = False
            print(f"  [FAIL] {pip_name}  ({type(exc).__name__}: {exc})")
    return ok


def check_env() -> bool:
    from backend import config

    print("\nConfiguration:")
    print(f"  .env file found: {(config.BASE_DIR / '.env').exists()}")
    print(f"  Model: {config.GEMINI_MODEL}")
    print(f"  Max upload size: {config.MAX_FILE_SIZE_MB} MB")
    if config.api_key_is_configured():
        print("  [OK]   GEMINI_API_KEY is set (value hidden)")
        return True
    print("  [FAIL] GEMINI_API_KEY is missing. Copy .env.example to .env and add your key.")
    return False


def _explain_api_error(exc) -> None:
    """Turn a Gemini SDK error into a plain-English hint (never prints the key)."""
    code = getattr(exc, "code", None)
    if code in (400, 401, 403):
        print(f"  [FAIL] Key rejected or not allowed (HTTP {code}). Check GEMINI_API_KEY in .env.")
    elif code == 404:
        print("  [FAIL] Model not found (HTTP 404). Run 'python check_setup.py --models' "
              "and set GEMINI_MODEL to one from the list.")
    elif code == 429:
        print("  [FAIL] Rate limit or quota reached (HTTP 429). Wait a minute, or check "
              "your quota in Google AI Studio.")
    else:
        print(f"  [FAIL] API error (HTTP {code}): {type(exc).__name__}")


def list_models() -> bool:
    from backend import config
    from google import genai
    from google.genai import errors

    print("\nModels your key can use for text generation:")
    try:
        client = genai.Client(api_key=config.GEMINI_API_KEY)
        names = []
        for m in client.models.list():
            if "generateContent" in (m.supported_actions or []):
                names.append((m.name or "").replace("models/", ""))
        for name in sorted(names):
            print(f"  - {name}")
        print("\nPut your chosen name in .env as GEMINI_MODEL (a 'flash' model is a good "
              "fast/cheap choice).")
        return True
    except errors.APIError as exc:
        _explain_api_error(exc)
    except Exception as exc:  # noqa: BLE001
        print(f"  [FAIL] Could not reach Gemini: {type(exc).__name__}")
    return False


def ping_gemini() -> bool:
    from backend import config
    from google import genai
    from google.genai import errors

    print("\nCalling Gemini with one tiny test message...")
    try:
        client = genai.Client(api_key=config.GEMINI_API_KEY)
        reply = client.models.generate_content(
            model=config.GEMINI_MODEL,
            contents="Reply with the single word: ready",
        )
        text = (reply.text or "").strip()
        if not text:
            print("  [FAIL] Gemini returned an empty reply.")
            return False
        print(f"  [OK]   Gemini replied: {text!r}")
        return True
    except errors.APIError as exc:
        _explain_api_error(exc)
    except Exception as exc:  # noqa: BLE001
        print(f"  [FAIL] Could not reach Gemini: {type(exc).__name__}")
    return False


if __name__ == "__main__":
    results = [check_python()]
    pkgs_ok = check_packages()
    results.append(pkgs_ok)
    if pkgs_ok:
        env_ok = check_env()
        results.append(env_ok)
        if env_ok and "--models" in sys.argv:
            results.append(list_models())
        if env_ok and "--ping" in sys.argv:
            results.append(ping_gemini())
    print("\n" + ("All checks passed." if all(results) else "Some checks failed - see above."))
    sys.exit(0 if all(results) else 1)
