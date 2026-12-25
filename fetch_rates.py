import os, json, urllib.request, urllib.parse, datetime

SR_EMAIL = os.environ["SHIPROCKET_EMAIL"]
SR_PASS = os.environ["SHIPROCKET_PASSWORD"]
SB_URL = os.environ["SUPABASE_URL"].rstrip("/")
SB_KEY = os.environ["SUPABASE_KEY"]
WEIGHT = 1.0

def req(url, method="GET", body=None, headers=None):
    data = json.dumps(body).encode() if body is not None else None
    r = urllib.request.Request(url, data=data, method=method)
    r.add_header("Content-Type", "application/json")
    for k, v in (headers or {}).items():
        r.add_header(k, v)
    try:
        with urllib.request.urlopen(r, timeout=60) as resp:
            text = resp.read().decode()
            return json.loads(text) if text else None
    except urllib.error.HTTPError as e:
        raise Exception(f"HTTP {e.code}: {e.read().decode()}")

def sb(path, method="GET", body=None, prefer=None):
    h = {"apikey": SB_KEY}
    if prefer:
        h["Prefer"] = prefer
    return req(f"{SB_URL}/rest/v1/{path}", method, body, h)

run = sb("fetch_runs", "POST",
         {"source_name": "Shiprocket", "status": "running"},
         "return=representation")[0]
run_id = run["run_id"]
print("run_id", run_id)

try:
    auth = req("https://apiv2.shiprocket.in/v1/external/auth/login",
               "POST", {"email": SR_EMAIL, "password": SR_PASS})
    token = auth["token"]

    lanes = sb("lanes?select=*")
    print("lanes", len(lanes))
    rows = []

    for lane in lanes:
        q = urllib.parse.urlencode({
            "pickup_postcode": lane["origin_pincode"],
            "delivery_postcode": lane["destination_pincode"],
            "weight": WEIGHT,
            "cod": 0,
        })
        try:
            res = req(f"https://apiv2.shiprocket.in/v1/external/courier/serviceability/?{q}",
                      headers={"Authorization": f"Bearer {token}"})
        except Exception as e:
            print("lane fail", lane["lane_id"], e)
            continue
        companies = (res.get("data") or {}).get("available_courier_companies") or []
        for c in companies:
            rate = c.get("rate")
            if rate is None:
                continue
            days = c.get("estimated_delivery_days")
            try:
                days = int(str(days).split()[0])
            except Exception:
                days = None
            rows.append({
                "run_id": run_id,
                "lane_id": lane["lane_id"],
                "courier_name": c.get("courier_name"),
                "service_type": "surface",
                "weight_kg": WEIGHT,
                "rate_per_kg": float(rate) / WEIGHT,
                "total_rate": float(rate),
                "is_cod": False,
                "estimated_days": days,
            })
        print(lane["origin_city"], "->", lane["destination_city"], len(companies))

    for i in range(0, len(rows), 500):
        sb("rate_snapshots", "POST", rows[i:i+500], "return=minimal")

    sb(f"fetch_runs?run_id=eq.{run_id}", "PATCH",
       {"status": "success", "rows_inserted": len(rows),
        "finished_at": datetime.datetime.now(datetime.timezone.utc).isoformat()},
       "return=minimal")
    print("inserted", len(rows))

except Exception as e:
    sb(f"fetch_runs?run_id=eq.{run_id}", "PATCH",
       {"status": "failed", "error_message": str(e)[:500],
        "finished_at": datetime.datetime.now(datetime.timezone.utc).isoformat()},
       "return=minimal")
    raise
