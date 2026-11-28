#!/usr/bin/env python3
"""把 CloudflareSpeedTest 的 result.csv 转成 best-cf-ips 同款 txt。

输入: result.csv (CFST 输出)
  IP 地址,已发送,已接收,丢包率,平均延迟,下载速度(MB/s),地区码
输出: best-cf-ip-scanned-top{20,50,100,200,400}.txt
  # 20 best cf ips scanned at 2026-11-28 08:10
  172.64.229.58:443#JP 🇯🇵
  ...

用法: python3 scripts/convert.py [result.csv]
规则:
- 只留丢包率为 0、延迟 < 300ms 的
- 按平均延迟从低到高排 (CFST 用 -dd 时本来就是按延迟排, 这里再排一次保险)
- 地区码是 CFST 给的 IATA 机场码 (HKG/SIN/NRT/LAX...), 映射成国家码+国旗
- 注意: 用 -dd (只测延迟、不下载测速) 时 TCP 模式的地区码全是 N/A,
  所以对 N/A 的 IP 再用 ip-api.com 批量查归属国家, 这样才有国家码+国旗;
  -httping 模式能从响应头拿到真实 colo (HKG/TPE/LAX...), 直接用它
- 另外按 colo 分文件: best-cf-ip-HKG.txt / best-cf-ip-TPE.txt /
  best-cf-ip-LAX.txt ... 每份是该 colo 延迟最低的前 20 条
  (美国= LAX/SJC/SEA/SFO/ORD/IAD/JFK..., 香港= HKG, 台湾= TPE/KHH)
- 端口统一用 443, edgetunnel / cfnew 都认
"""
import csv
import json
import sys
import time
import urllib.request
from datetime import datetime, timezone
from pathlib import Path


def flag_for(country: str) -> str:
    if len(country) != 2 or not country.isalpha():
        return ""
    return "".join(chr(0x1F1E6 + ord(c) - 65) for c in country.upper())


def geo_lookup(ips: list) -> dict:
    """用 ip-api.com 批量查国家码, 每批 100 个, 失败就返回空 dict。"""
    out = {}
    for i in range(0, len(ips), 100):
        chunk = ips[i:i + 100]
        try:
            req = urllib.request.Request(
                "http://ip-api.com/batch?fields=query,countryCode,status",
                data=json.dumps(chunk).encode(),
                headers={"Content-Type": "application/json"},
            )
            with urllib.request.urlopen(req, timeout=20) as resp:
                for item in json.loads(resp.read()):
                    if item.get("status") == "success" and item.get("countryCode"):
                        out[item["query"]] = item["countryCode"]
        except Exception as e:
            print(f"warn: geo lookup failed for batch {i // 100 + 1}: {e}", file=sys.stderr)
        time.sleep(1)
    return out

# IATA 机场码 -> (国家码, 国旗)
COLO_TO_COUNTRY = {
    # 亚太
    "HKG": ("HK", "🇭🇰"), "KHH": ("TW", "🇹🇼"), "TPE": ("TW", "🇹🇼"),
    "NRT": ("JP", "🇯🇵"), "HND": ("JP", "🇯🇵"), "KIX": ("JP", "🇯🇵"),
    "ICN": ("KR", "🇰🇷"), "SEL": ("KR", "🇰🇷"),
    "SIN": ("SG", "🇸🇬"),
    "KUL": ("MY", "🇲🇾"),
    "BKK": ("TH", "🇹🇭"),
    "MNL": ("PH", "🇵🇭"),
    "CGK": ("ID", "🇮🇩"),
    "HAN": ("VN", "🇻🇳"), "SGN": ("VN", "🇻🇳"),
    "BOM": ("IN", "🇮🇳"), "DEL": ("IN", "🇮🇳"), "MAA": ("IN", "🇮🇳"),
    "SYD": ("AU", "🇦🇺"), "MEL": ("AU", "🇦🇺"),
    "AKL": ("NZ", "🇳🇿"),
    # 北美
    "LAX": ("US", "🇺🇸"), "SJC": ("US", "🇺🇸"), "SEA": ("US", "🇺🇸"),
    "SFO": ("US", "🇺🇸"), "SAN": ("US", "🇺🇸"), "PHX": ("US", "🇺🇸"),
    "DEN": ("US", "🇺🇸"), "DAL": ("US", "🇺🇸"), "IAH": ("US", "🇺🇸"),
    "ORD": ("US", "🇺🇸"), "ATL": ("US", "🇺🇸"), "MIA": ("US", "🇺🇸"),
    "IAD": ("US", "🇺🇸"), "EWR": ("US", "🇺🇸"), "JFK": ("US", "🇺🇸"),
    "BOS": ("US", "🇺🇸"), "MSP": ("US", "🇺🇸"), "STL": ("US", "🇺🇸"),
    "DTW": ("US", "🇺🇸"), "CLT": ("US", "🇺🇸"), "RDU": ("US", "🇺🇸"),
    "SLC": ("US", "🇺🇸"), "PDX": ("US", "🇺🇸"), "LAS": ("US", "🇺🇸"),
    "MCI": ("US", "🇺🇸"), "CMH": ("US", "🇺🇸"), "IND": ("US", "🇺🇸"),
    "BNA": ("US", "🇺🇸"), "AUS": ("US", "🇺🇸"), "SAT": ("US", "🇺🇸"),
    "MSY": ("US", "🇺🇸"), "TPA": ("US", "🇺🇸"), "MKE": ("US", "🇺🇸"),
    "YYZ": ("CA", "🇨🇦"), "YVR": ("CA", "🇨🇦"), "YUL": ("CA", "🇨🇦"),
    "YOW": ("CA", "🇨🇦"), "YYC": ("CA", "🇨🇦"),
    "MEX": ("MX", "🇲🇽"),
    # 欧洲
    "FRA": ("DE", "🇩🇪"), "MUC": ("DE", "🇩🇪"), "DUS": ("DE", "🇩🇪"),
    "LHR": ("GB", "🇬🇧"), "MAN": ("GB", "🇬🇧"),
    "CDG": ("FR", "🇫🇷"), "MRS": ("FR", "🇫🇷"),
    "AMS": ("NL", "🇳🇱"),
    "BRU": ("BE", "🇧🇪"),
    "ZRH": ("CH", "🇨🇭"),
    "VIE": ("AT", "🇦🇹"),
    "MAD": ("ES", "🇪🇸"), "BCN": ("ES", "🇪🇸"),
    "MXP": ("IT", "🇮🇹"), "FCO": ("IT", "🇮🇹"),
    "WAW": ("PL", "🇵🇱"),
    "ARN": ("SE", "🇸🇪"),
    "OSL": ("NO", "🇳🇴"),
    "CPH": ("DK", "🇩🇰"),
    "HEL": ("FI", "🇫🇮"),
    "DUB": ("IE", "🇮🇪"),
    "LIS": ("PT", "🇵🇹"),
    "ATH": ("GR", "🇬🇷"),
    "IST": ("TR", "🇹🇷"),
    # 中东 / 其他
    "DXB": ("AE", "🇦🇪"),
    "TLV": ("IL", "🇮🇱"),
    "JNB": ("ZA", "🇿🇦"),
    "GRU": ("BR", "🇧🇷"),
    "SCL": ("CL", "🇨🇱"),
    "EZE": ("AR", "🇦🇷"),
    "BOG": ("CO", "🇨🇴"),
}

TOPS = (20, 50, 100, 200, 400)


def main() -> int:
    src = Path(sys.argv[1]) if len(sys.argv) > 1 else Path("result.csv")
    root = Path(__file__).resolve().parent.parent
    rows = []
    with src.open(newline="", encoding="utf-8-sig") as f:
        reader = csv.DictReader(f)
        for r in reader:
            try:
                ip = (r.get("IP 地址") or r.get("IP") or "").strip()
                loss = float(r.get("丢包率") or 0)
                latency = float(r.get("平均延迟") or 9999)
                colo = (r.get("地区码") or "").strip().upper()
            except ValueError:
                continue
            if not ip or loss != 0 or latency >= 300:
                continue
            if colo in COLO_TO_COUNTRY:
                country, flag = COLO_TO_COUNTRY[colo]
            else:
                country, flag = colo or "N/A", ""
            rows.append((latency, ip, country, flag, colo))

    rows.sort(key=lambda x: x[0])
    # 只对前 400 名里地区码是 N/A 的查归属国
    need_geo = [ip for _, ip, c, _, _ in rows[:400] if c in ("N/A", "UNK", "")]
    if need_geo:
        geo = geo_lookup(need_geo)
        rows = [
            (lat, ip, geo.get(ip, c), flag_for(geo[ip]) if ip in geo else f, colo)
            for lat, ip, c, f, colo in rows
        ]
    stamp = datetime.now(timezone.utc).strftime("%Y-%m-%d %H:%M")
    for n in TOPS:
        lines = [f"# {n} best cf ips scanned at {stamp}"]
        for _, ip, country, flag, _ in rows[:n]:
            suffix = f"#{country} {flag}".strip() if flag else f"#{country}"
            lines.append(f"{ip}:443{suffix}")
        (root / f"best-cf-ip-scanned-top{n}.txt").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )
    # 按真实 colo 分文件: 每个 colo 前 20 条 (HKG/TPE/LAX...), N/A 的不分
    from collections import Counter, defaultdict
    by_colo = defaultdict(list)
    for r in rows:
        if r[4] and r[4] not in ("N/A", "UNK"):
            by_colo[r[4]].append(r)
    for colo, items in sorted(by_colo.items(), key=lambda kv: kv[1][0][0]):
        country, flag = COLO_TO_COUNTRY.get(colo, (colo, ""))
        lines = [f"# 20 best cf ips in {colo} ({country} {flag}) scanned at {stamp}".strip()]
        for _, ip, c, f, _ in items[:20]:
            suffix = f"#{c} {f}".strip() if f else f"#{c}"
            lines.append(f"{ip}:443{suffix}")
        (root / f"best-cf-ip-{colo}.txt").write_text(
            "\n".join(lines) + "\n", encoding="utf-8"
        )
    print(f"ok: {len(rows)} ips, wrote top20/50/100/200/400 + per-colo: {dict(Counter(r[4] for r in rows if r[4] not in ('N/A', 'UNK', '')))}")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
