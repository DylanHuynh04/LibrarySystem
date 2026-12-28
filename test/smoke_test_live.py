"""Production smoke test script for LibrarySystem v2.0 (Local or Azure App Service).

Usage:
  python test/smoke_test_live.py
  python test/smoke_test_live.py --url https://library-boncuonsach-e7fueehkd3c6h5aj.eastasia-01.azurewebsites.net
"""
import argparse
import sys
import httpx

DEFAULT_URL = "https://library-boncuonsach-e7fueehkd3c6h5aj.eastasia-01.azurewebsites.net"


def run_smoke_tests(base_url: str) -> int:
    url = base_url.rstrip("/")
    failures = 0

    def check(name: str, fn) -> None:
        nonlocal failures
        try:
            detail = fn()
            print(f"[PASS] {name}" + (f" -> {detail}" if detail else ""))
        except Exception as exc:
            failures += 1
            print(f"[FAIL] {name} -> {exc}")

    with httpx.Client(base_url=url, timeout=30.0, follow_redirects=True) as client:
        def _live():
            r = client.get("/health/live")
            assert r.status_code == 200, f"HTTP {r.status_code}"
            data = r.json()
            assert data.get("status") == "ok", data
            return data

        def _ready():
            r = client.get("/health/ready")
            assert r.status_code == 200, f"HTTP {r.status_code}"
            data = r.json()
            assert data.get("status") == "ready", data
            return data

        def _public_help():
            r = client.get("/api/v1/public/help")
            assert r.status_code == 200, f"HTTP {r.status_code}"
            data = r.json()
            assert "branches" in data and "policies" in data, data
            return f"{len(data['branches'])} branches"

        def _oidc():
            r = client.get("/api/v1/auth/oidc/config")
            assert r.status_code == 200, f"HTTP {r.status_code}"
            return r.json()

        def _login_sv01():
            r = client.post("/api/v1/auth/login", json={"user_code": "SV01", "password": "123456"})
            assert r.status_code == 200, f"HTTP {r.status_code}: {r.text}"
            data = r.json()
            assert data["user"]["user_code"] == "SV01"
            return f"role={data['user']['role']}"

        def _reject_bad_domain():
            r = client.post(
                "/api/v1/auth/register",
                json={
                    "user_code": "SMOKE99",
                    "full_name": "Smoke Test",
                    "email": "smoke@yahoo.com",
                    "password": "password123",
                    "role": "STUDENT",
                },
            )
            assert r.status_code == 400, f"HTTP {r.status_code}: {r.text}"
            return r.json().get("error_code")

        def _spa_home():
            r = client.get("/")
            assert r.status_code == 200, f"HTTP {r.status_code}"
            assert "html" in r.headers.get("content-type", "").lower()
            return "SPA HTML served"

        print(f"Running LibrarySystem v2.0 smoke tests against: {url}")
        check("Health Live", _live)
        check("Health Ready (DB)", _ready)
        check("SPA Home Page", _spa_home)
        check("Public Help / Policies", _public_help)
        check("OIDC Config Endpoint", _oidc)
        check("Login SV01 / 123456", _login_sv01)
        check("Reject @yahoo.com Registration", _reject_bad_domain)

    print(f"\nSummary: {7 - failures}/7 passed, {failures} failed.")
    return 1 if failures else 0


if __name__ == "__main__":
    parser = argparse.ArgumentParser()
    parser.add_argument("--url", default=DEFAULT_URL, help="Target base URL")
    args = parser.parse_args()
    sys.exit(run_smoke_tests(args.url))

